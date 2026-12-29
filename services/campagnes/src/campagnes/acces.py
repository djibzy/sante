"""Qui agit, avec quel rôle et sur quelles campagnes. Tout se vérifie ici, sur le serveur :
masquer un bouton ne protège rien.

Le compte et la connexion viennent du service Comptes (jeton signé). Le propriétaire porte le rôle
`campagnes:proprietaire` dans son jeton ; les quatre autres rôles sont des habilitations locales
(table membres), limitées à des campagnes. Un compte sans habilitation ne voit que la notice et
sa propre demande.
"""

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from campagnes import droits, horloge
from campagnes.config import ROLE_PROPRIETAIRE, ParametresCampagnes
from campagnes.models import Campagne, JournalAudit, Membre, Profil, Reglage
from campagnes.referentiel import (
    COORDINATION,
    DOUBLE_CASQUETTE,
    FERMEES,
    LIBELLES_ROLE,
    PILOTAGE,
    Cycle,
    Espace,
    Role,
    StatutDemande,
    StatutMembre,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal, principal_requis, refus_second_code

REFUS = "Votre niveau d'accès ne permet pas cette action."
INCONNUE = "Campagne inconnue"
EDITEUR = "editeur_annuaire"
GENRE_MISSION = "campagnes:mission"


@dataclass(frozen=True)
class Contexte:
    compte_id: UUID
    nom: str
    role: Role | None = None
    toutes_campagnes: bool = False
    campagnes: frozenset[UUID] = frozenset()
    membre_id: UUID | None = None
    structure_id: UUID | None = None
    profil_id: UUID | None = None
    telephone: str = ""  # celui du compte, lu dans son jeton
    espaces: frozenset[Espace] = frozenset()  # direction limitée à ces espaces ; vide : tous
    second_facteur: bool = False  # la session a été ouverte avec le second code de connexion
    publie: bool = False  # la direction générale le laisse publier une mission sans son accord

    def a(self, *roles: Role) -> bool:
        return self.role in roles

    def couvre(self, campagne_id: UUID) -> bool:
        return self.toutes_campagnes or campagne_id in self.campagnes

    @property
    def limite(self) -> bool:
        """Un membre de la direction qui n'a que certains espaces (un trésorier, par exemple)."""
        return self.role == Role.DIRECTION and bool(self.espaces)

    def ouvre(self, espace: Espace) -> bool:
        """Cet espace est-il à lui ? Le propriétaire et une direction entière les ont tous."""
        if self.limite:
            return espace in self.espaces
        return self.role in PILOTAGE or (
            self.role == Role.RESPONSABLE and espace == Espace.BENEVOLES
        )

    @property
    def casquette_benevole(self) -> bool:
        """La direction et le responsable des bénévoles prennent aussi des missions, comme un
        bénévole, sans changer d'accès : leur fiche se crée à leur premier passage."""
        return self.role in DOUBLE_CASQUETTE

    @property
    def gere_les_acces(self) -> bool:
        """Le propriétaire, ou une direction entière habilitée sur toutes les campagnes. Un membre
        limité à certains espaces ne donne aucun accès : il s'ouvrirait lui-même le reste."""
        return self.role == Role.PROPRIETAIRE or (
            self.role == Role.DIRECTION and self.toutes_campagnes and not self.limite
        )


async def contexte_sans_exigence(
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Contexte:
    """Qui appelle, sans condition sur sa façon de se connecter : pour « moi » et pour les droits
    d'une personne sur ses propres données. Partout ailleurs : `contexte`."""
    nom = principal.nom or ""
    # Rôle explicite : `a_role` accepterait aussi l'administrateur du socle, qui n'a pas à lire
    # l'annuaire des bénévoles.
    if ROLE_PROPRIETAIRE in principal.roles:
        return Contexte(
            principal.id,
            nom,
            Role.PROPRIETAIRE,
            toutes_campagnes=True,
            telephone=principal.telephone,
            second_facteur=principal.second_facteur,
        )
    membre = await session.scalar(
        select(Membre)
        .where(Membre.compte_id == principal.id, Membre.statut == StatutMembre.ACTIF)
        .options(selectinload(Membre.campagnes))
    )
    if membre is None or (membre.expire_le and membre.expire_le <= horloge.maintenant()):
        return Contexte(
            principal.id,
            nom,
            telephone=principal.telephone,
            second_facteur=principal.second_facteur,
        )
    return Contexte(
        principal.id,
        membre.nom or nom,
        Role(membre.role),
        membre.toutes_campagnes,
        frozenset(c.id for c in membre.campagnes),
        membre.id,
        membre.structure_id,
        membre.profil_id,
        principal.telephone,
        frozenset(Espace(e) for e in membre.espaces),
        principal.second_facteur,
        principal.publie_seul(GENRE_MISSION),
    )


def second_code_manquant(ctx: Contexte, parametres: ParametresCampagnes) -> bool:
    """Le réglage l'exige, le rôle voit les données des autres, et la session n'a que le mot de
    passe."""
    return parametres.second_facteur_exige and ctx.role in COORDINATION and not ctx.second_facteur


async def contexte(request: Request, ctx: Contexte = Depends(contexte_sans_exigence)) -> Contexte:
    """Qui appelle, pour agir. Si l'installation l'exige, un rôle de coordination connecté sans
    second code est refusé partout, sauf sur « moi » et sur ses propres données. Un membre limité à
    certains espaces n'appelle que leurs routes (`campagnes.droits`)."""
    if second_code_manquant(ctx, request.app.state.parametres):
        raise refus_second_code()
    if ctx.limite and not droits.permise(ctx.espaces, request.method, request.scope["route"].path):
        raise HTTPException(status.HTTP_403_FORBIDDEN, REFUS)
    return ctx


def exiger(*roles: Role) -> Callable[..., Awaitable[Contexte]]:
    """Dépendance : le compte doit porter l'un de ces rôles."""

    async def dependance(ctx: Contexte = Depends(contexte)) -> Contexte:
        if ctx.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, REFUS)
        return ctx

    return dependance


async def _fiche_de_l_equipe(session: AsyncSession, ctx: Contexte, request: Request) -> UUID:
    """La fiche d'un membre de l'équipe qui n'en a pas encore : celle de l'annuaire qui porte son
    numéro (approuvée, liée à aucun autre compte), sinon une fiche créée à son nom, approuvée
    d'office. Elle est liée à son accès, une fois pour toutes."""
    membre = await session.get(Membre, ctx.membre_id, with_for_update=True)
    if membre is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, REFUS)
    if membre.profil_id is not None:  # une autre requête vient de la lier
        return membre.profil_id
    profil = None
    if ctx.telephone:
        prises = select(Membre.profil_id).where(
            Membre.profil_id.is_not(None),
            Membre.statut == StatutMembre.ACTIF,
            Membre.id != membre.id,
        )
        profil = await session.scalar(
            select(Profil)
            .where(
                Profil.telephone == ctx.telephone,
                Profil.statut_demande == StatutDemande.APPROUVEE,
                Profil.efface_le.is_(None),
                Profil.id.not_in(prises),
            )
            .order_by(Profil.id)
            .limit(1)
        )
    creee = profil is None
    if profil is None:
        prenom, _, nom = (ctx.nom or membre.nom).strip().partition(" ")
        role = LIBELLES_ROLE[ctx.role] if ctx.role else ""
        profil = Profil(
            prenom=(prenom or role or "Équipe")[:80],
            nom=nom.strip()[:80],
            telephone=ctx.telephone,
            role=role,
            statut_demande=StatutDemande.APPROUVEE,
            cree_par=ctx.compte_id,
        )
        session.add(profil)
        await session.flush()
    membre.profil_id = profil.id
    tracer(
        session, ctx, request, "annuaire.fiche_equipe", "profil", profil.id,
        {"creee": creee},
    )  # fmt: skip
    await session.commit()
    return profil.id


async def comme_benevole(
    request: Request,
    ctx: Contexte = Depends(contexte),
    session: AsyncSession = Depends(session_db),
) -> Contexte:
    """Dépendance des écrans du bénévole. Un bénévole y entre tel quel ; la direction ou le
    responsable des bénévoles y entre sous sa casquette de bénévole (sa fiche se crée au premier
    passage) : le contexte rendu porte le rôle
    de bénévole, si bien que chaque règle de ces écrans (ses missions, sa fiche, ses supports) le
    traite comme les autres bénévoles. Ses campagnes sont celles de son accès ; s'il les a
    toutes, elles sont nommées une à une (hors archivées), comme pour un bénévole."""
    if ctx.role == Role.BENEVOLE:
        return ctx
    if not ctx.casquette_benevole:
        raise HTTPException(status.HTTP_403_FORBIDDEN, REFUS)
    if ctx.profil_id is None:
        ctx = replace(ctx, profil_id=await _fiche_de_l_equipe(session, ctx, request))
    campagnes = ctx.campagnes
    if ctx.toutes_campagnes:
        campagnes = frozenset(
            await session.scalars(select(Campagne.id).where(Campagne.cycle != Cycle.ARCHIVEE))
        )
    return replace(ctx, role=Role.BENEVOLE, toutes_campagnes=False, campagnes=campagnes)


async def est_de_l_equipe(session: AsyncSession, ctx: Contexte) -> bool:
    """Le contexte d'un bénévole cache parfois une casquette : le rôle donné, lui, est en base."""
    role = await session.scalar(select(Membre.role).where(Membre.id == ctx.membre_id))
    return role != Role.BENEVOLE


def refuser(message: str = REFUS) -> HTTPException:
    return HTTPException(status.HTTP_403_FORBIDDEN, message)


def numero(reference: str) -> int:
    """« CA-101 », « ca 101 » ou « 101 » : 101."""
    trouve = re.fullmatch(r"(?:CA[-\s]?)?(\d{1,9})", reference.strip(), re.IGNORECASE)
    if not trouve:
        raise HTTPException(status.HTTP_404_NOT_FOUND, INCONNUE)
    return int(trouve.group(1))


async def campagne(
    session: AsyncSession, ctx: Contexte, reference: str, *, verrou: bool = False
) -> Campagne:
    """La campagne, si elle est dans le périmètre ; sinon « inconnue », sans dire si elle existe."""
    requete = select(Campagne).where(Campagne.numero == numero(reference))
    if verrou:
        requete = requete.with_for_update()
    trouvee = await session.scalar(requete)
    if trouvee is None or not ctx.couvre(trouvee.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, INCONNUE)
    return trouvee


async def campagne_par_id(
    session: AsyncSession, ctx: Contexte, campagne_id: UUID, *, verrou: bool = False
) -> Campagne:
    if not ctx.couvre(campagne_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, INCONNUE)
    trouvee = await session.get(Campagne, campagne_id, with_for_update=verrou)
    if trouvee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, INCONNUE)
    return trouvee


def ouverte(campagne_: Campagne) -> None:
    if campagne_.cycle in FERMEES:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Cette campagne est clôturée : elle ne reçoit plus de modifications.",
        )


def active(campagne_: Campagne) -> None:
    """Une campagne en pause ne donne plus de nouvelle mission à ses bénévoles."""
    if campagne_.cycle == Cycle.EN_PAUSE:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Cette campagne est en pause : les missions reprendront à sa réactivation.",
        )


def evaluable(campagne_: Campagne) -> None:
    """Mesurer et évaluer continuent après la clôture : les derniers chiffres et les leçons
    arrivent une fois la campagne finie. Une campagne archivée, elle, ne bouge plus."""
    if campagne_.cycle == Cycle.ARCHIVEE:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Cette campagne est archivée : elle ne reçoit plus de modifications.",
        )


def fin_de_conservation(campagne_: Campagne, parametres: ParametresCampagnes) -> date | None:
    """Dernier jour où les données nominatives de la campagne se modifient."""
    if campagne_.conservation_jusqu_au:
        return campagne_.conservation_jusqu_au
    if campagne_.fin_le:
        return campagne_.fin_le + timedelta(days=parametres.conservation_jours)
    return None


def datee(campagne_: Campagne) -> None:
    """Une mission ne se confie que dans une campagne qui a une fin : c'est elle qui fixe
    l'effacement des missions et des fiches."""
    if campagne_.fin_le is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Donnez d'abord ses dates à la campagne : sa fin fixe l'effacement des missions.",
        )


def nominatif_ouvert(campagne_: Campagne, parametres: ParametresCampagnes) -> None:
    fin = fin_de_conservation(campagne_, parametres)
    if fin and horloge.aujourd_hui() > fin:
        raise refuser("La conservation nominative de cette campagne est terminée.")


def verifier_revision(objet: Any, attendue: int | None) -> None:
    """Une ancienne saisie n'écrase jamais une version plus récente : le conflit est dit."""
    if attendue is None or objet.revision != attendue:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {
                "code": "conflit",
                "message": (
                    "Cette fiche a changé depuis votre lecture. Rien n'a été enregistré : "
                    "rechargez-la, puis reprenez votre saisie."
                ),
                "revision": objet.revision,
            },
        )


async def editeur_annuaire(session: AsyncSession) -> UUID | None:
    reglage = await session.get(Reglage, EDITEUR)
    valeur = reglage.valeur.get("compte_id") if reglage else None
    return UUID(valeur) if valeur else None


async def exiger_editeur(session: AsyncSession, ctx: Contexte) -> None:
    """Un seul compte modifie l'annuaire ; un suppléant attend une relève explicite."""
    if ctx.role not in COORDINATION:
        raise refuser()
    editeur = await editeur_annuaire(session)
    if editeur is None:
        raise refuser(
            "Le propriétaire doit nommer le responsable de l'annuaire avant toute modification."
        )
    if editeur != ctx.compte_id:
        raise refuser("Seul le responsable nommé de l'annuaire peut modifier les fiches.")


def tracer(
    session: AsyncSession,
    ctx: Contexte,
    request: Request,
    action: str,
    objet_type: str,
    objet_id: object,
    details: dict[str, Any] | None = None,
) -> None:
    """Journal d'audit, dans la transaction de l'action : qui, quoi, sur quelle fiche — jamais le
    contenu de la fiche."""
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=ctx.compte_id,
        objet_type=objet_type,
        objet_id=objet_id,
        details={"role": ctx.role.value if ctx.role else "", **(details or {})},
        adresse_ip=request.client.host if request.client else None,
    )
