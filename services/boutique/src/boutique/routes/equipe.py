"""Équipe et partenaires, depuis la gestion : ajouter une personne par son numéro (gestion,
atelier, atelier de couture ou imprimeur partenaire), changer son rôle, la retirer, et lui
confier une commande ; créer les postes de l'équipe et cocher ce que chacun permet.

La personne crée d'abord son compte ; la gestion lui donne ensuite son rôle (service Comptes),
qui prend effet à son prochain renouvellement de session (15 minutes au plus).
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from boutique.commandes import acces, operations
from boutique.commandes.cycle import FINIES, Statut
from boutique.commandes.schemas import CommandeGestion
from boutique.commandes.vues import vue_gestion
from boutique.config import ROLE_ADMIN_BOUTIQUE
from boutique.equipe import autorisations as droits
from boutique.equipe.annuaire import Annuaire, AnnuaireIndisponible, SansCompte
from boutique.equipe.autorisations import Autorisation, exiger
from boutique.equipe.etats import (
    LIBELLES_METIER,
    LIBELLES_ROLE,
    ROLES_COMPTE,
    Metier,
    RoleMembre,
)
from boutique.models import Commande, JournalAudit, MembreEquipe, PosteEquipe
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal, exiger_role

routeur = APIRouter(prefix="/api/v1/admin", tags=["équipe"])
gestion = exiger_role(ROLE_ADMIN_BOUTIQUE)
voir_equipe = exiger(
    Autorisation.EQUIPE_MEMBRES, Autorisation.EQUIPE_POSTES, Autorisation.COMMANDES_CONFIER
)
membres = exiger(Autorisation.EQUIPE_MEMBRES)
postes = exiger(Autorisation.EQUIPE_POSTES)
confiance = exiger(Autorisation.COMMANDES_CONFIER)
NON_RELIEE = (
    "La boutique n'est pas encore reliée au service des comptes : les rôles se donnent en "
    "ligne de commande en attendant (voir docs/securite.md)"
)
INDISPONIBLE = "Le service des comptes ne répond pas : réessayez dans un instant"
TROP_DE_DROITS = "Vous ne pouvez pas donner une autorisation que vous n'avez pas vous-même"
PLUS_DE_DROITS = "Cette personne a des autorisations que vous n'avez pas : demandez à la gérance"
POSTE_INTROUVABLE = "Ce poste n'existe plus"


class NouveauMembre(BaseModel):
    telephone: str = Field(min_length=6, max_length=30)
    role: RoleMembre
    metier: Metier | None = Field(None, description="Pour un partenaire : son métier")
    poste_id: UUID | None = Field(None, description="Pour la gestion : vide, tous les droits")


class ModificationMembre(BaseModel):
    role: RoleMembre | None = None
    metier: Metier | None = None
    est_actif: bool | None = None
    poste_id: UUID | None = Field(
        None, description="Pour la gestion ; donné vide (null) : tous les droits"
    )


class MembreVue(BaseModel):
    id: UUID
    nom: str
    telephone: str
    role: RoleMembre
    role_libelle: str
    metier: Metier | None
    metier_libelle: str | None
    est_actif: bool
    poste_id: UUID | None
    poste_nom: str | None
    commandes_confiees: int = Field(description="Commandes en cours qui lui sont confiées")


class Equipe(BaseModel):
    reliee: bool = Field(description="Faux : la boutique n'est pas reliée au service des comptes")
    membres: list[MembreVue]


class AutorisationVue(BaseModel):
    code: Autorisation
    libelle: str


class GroupeAutorisations(BaseModel):
    titre: str
    autorisations: list[AutorisationVue]


class PosteVue(BaseModel):
    id: UUID
    nom: str
    description: str | None
    autorisations: list[Autorisation]
    membres: int = Field(description="Personnes actives qui ont ce poste")


class Postes(BaseModel):
    groupes: list[GroupeAutorisations] = Field(description="Les autorisations, par groupe")
    postes: list[PosteVue]
    mes_autorisations: list[Autorisation]


class NouveauPoste(BaseModel):
    nom: str = Field(min_length=2, max_length=60)
    description: str | None = Field(None, max_length=300)
    autorisations: list[Autorisation] = Field(max_length=len(Autorisation))


class ModificationPoste(BaseModel):
    nom: str | None = Field(None, min_length=2, max_length=60)
    description: str | None = Field(None, max_length=300)
    autorisations: list[Autorisation] | None = Field(None, max_length=len(Autorisation))


class Moi(BaseModel):
    nom: str
    poste: str | None = Field(description="Vide : tous les droits")
    autorisations: list[Autorisation]
    proprietaire: bool = Field(description="Règle le numéro WhatsApp et le prix des logos")


class Confier(BaseModel):
    membre_id: UUID | None = Field(None, description="Vide : la commande n'est plus confiée")


def _annuaire(request: Request) -> Annuaire:
    annuaire: Annuaire | None = request.app.state.annuaire
    if annuaire is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, NON_RELIEE)
    return annuaire


def _vue(membre: MembreEquipe, confiees: int = 0) -> MembreVue:
    role = RoleMembre(membre.role)
    metier = Metier(membre.metier) if membre.metier else None
    return MembreVue(
        id=membre.id,
        nom=membre.nom,
        telephone=membre.telephone,
        role=role,
        role_libelle=LIBELLES_ROLE[role],
        metier=metier,
        metier_libelle=LIBELLES_METIER[metier] if metier else None,
        est_actif=membre.est_actif,
        poste_id=membre.poste_id,
        poste_nom=membre.poste.nom if membre.poste else None,
        commandes_confiees=confiees,
    )


def _droits_du_poste(poste: PosteEquipe | None) -> frozenset[Autorisation]:
    return droits.TOUTES if poste is None else frozenset(droits.valeurs(poste.autorisations))


PROPRIETAIRE = "proprietaire"  # sans poste : les réglages de la boutique en plus


def _droits_donnes(role: RoleMembre, actif: bool, poste: PosteEquipe | None) -> frozenset[str]:
    """Ce que la personne pourra faire en gestion : rien pour l'atelier et les partenaires.
    Sans poste, elle est propriétaire : seul un propriétaire en fait un autre."""
    if not actif or role != RoleMembre.GESTION:
        return frozenset()
    if poste is None:
        return droits.TOUTES | {PROPRIETAIRE}
    return _droits_du_poste(poste)


async def _mes_droits(session: AsyncSession, principal: Principal) -> frozenset[str]:
    mes_droits: frozenset[str] = await droits.droits_de(session, principal)
    if await droits.est_proprietaire(session, principal):
        mes_droits |= {PROPRIETAIRE}
    return mes_droits


async def _poste(session: AsyncSession, poste_id: UUID | None) -> PosteEquipe | None:
    if poste_id is None:
        return None
    poste = await session.get(PosteEquipe, poste_id)
    if poste is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, POSTE_INTROUVABLE)
    return poste


async def _membre(session: AsyncSession, membre_id: UUID) -> MembreEquipe | None:
    return await session.scalar(
        select(MembreEquipe)
        .where(MembreEquipe.id == membre_id)
        .options(selectinload(MembreEquipe.poste))
        .with_for_update(of=MembreEquipe)
    )


async def _changer(
    annuaire: Annuaire, telephone: str, role: RoleMembre, retirer: bool, principal: Principal
) -> None:
    try:
        await annuaire.changer_role(
            telephone, ROLES_COMPTE[role], retirer=retirer, demande_par=principal.id
        )
    except SansCompte as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except AnnuaireIndisponible as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, INDISPONIBLE) from exc


@routeur.get("/equipe", summary="L'équipe et les partenaires")
async def lister(
    request: Request,
    _: Principal = Depends(voir_equipe),
    session: AsyncSession = Depends(session_db),
) -> Equipe:
    requete = (
        select(Commande.confiee_a_id, func.count(Commande.id))
        .where(Commande.confiee_a_id.is_not(None), Commande.statut.not_in(FINIES))
        .group_by(Commande.confiee_a_id)
    )
    confiees: dict[UUID, int] = {}
    for membre_id, nombre in await session.execute(requete):
        if membre_id is not None:
            confiees[membre_id] = nombre
    personnes = await session.scalars(
        select(MembreEquipe)
        .options(selectinload(MembreEquipe.poste))
        .order_by(MembreEquipe.est_actif.desc(), MembreEquipe.nom)
    )
    return Equipe(
        reliee=request.app.state.annuaire is not None,
        membres=[_vue(m, confiees.get(m.id, 0)) for m in personnes],
    )


@routeur.post(
    "/equipe", status_code=status.HTTP_201_CREATED, summary="Ajouter une personne par son numéro"
)
async def ajouter(
    donnees: NouveauMembre,
    request: Request,
    principal: Principal = Depends(membres),
    session: AsyncSession = Depends(session_db),
) -> MembreVue:
    mes_droits = await _mes_droits(session, principal)
    poste = await _poste(session, donnees.poste_id if donnees.role == RoleMembre.GESTION else None)
    if not _droits_donnes(donnees.role, True, poste) <= mes_droits:
        raise HTTPException(status.HTTP_403_FORBIDDEN, TROP_DE_DROITS)
    annuaire = _annuaire(request)
    try:
        compte = await annuaire.changer_role(
            donnees.telephone,
            ROLES_COMPTE[donnees.role],
            retirer=False,
            demande_par=principal.id,
        )
    except SansCompte as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except AnnuaireIndisponible as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, INDISPONIBLE) from exc
    metier = donnees.metier if donnees.role == RoleMembre.PARTENAIRE else None
    membre = await session.scalar(
        select(MembreEquipe)
        .where(MembreEquipe.compte_id == compte.compte_id)
        .options(selectinload(MembreEquipe.poste))
    )
    if membre is not None and not (
        _droits_donnes(RoleMembre(membre.role), membre.est_actif, membre.poste) <= mes_droits
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, PLUS_DE_DROITS)
    if membre is not None and membre.est_actif and membre.role != donnees.role:
        # Déjà là avec un autre rôle : le nouveau remplace l'ancien.
        await _changer(annuaire, compte.telephone, RoleMembre(membre.role), True, principal)
    if membre is None:
        membre = MembreEquipe(compte_id=compte.compte_id)
        session.add(membre)
    membre.nom = compte.nom
    membre.telephone = compte.telephone
    membre.role = donnees.role
    membre.metier = metier
    membre.poste = poste
    membre.est_actif = True
    await session.flush()
    journaliser(
        session,
        JournalAudit,
        action="equipe.ajout",
        acteur_id=principal.id,
        objet_type="membre_equipe",
        objet_id=membre.id,
        details={
            "role": donnees.role.value,
            "metier": metier.value if metier else None,
            "poste_id": str(poste.id) if poste else None,
        },
    )
    await session.commit()
    return _vue(membre)


@routeur.patch("/equipe/{membre_id}", summary="Changer le rôle d'une personne, ou la retirer")
async def modifier(
    membre_id: UUID,
    donnees: ModificationMembre,
    request: Request,
    principal: Principal = Depends(membres),
    session: AsyncSession = Depends(session_db),
) -> MembreVue:
    membre = await _membre(session, membre_id)
    if membre is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Personne introuvable")
    change_de_poste = "poste_id" in donnees.model_fields_set and donnees.poste_id != membre.poste_id
    if membre.compte_id == principal.id and (
        donnees.est_actif is False
        or (donnees.role and donnees.role != RoleMembre.GESTION)
        or change_de_poste
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Vous ne pouvez pas retirer vos propres droits : demandez à une autre personne de "
            "la gestion",
        )
    mes_droits = await _mes_droits(session, principal)
    ancien = RoleMembre(membre.role)
    if not _droits_donnes(ancien, membre.est_actif, membre.poste) <= mes_droits:
        raise HTTPException(status.HTTP_403_FORBIDDEN, PLUS_DE_DROITS)
    role = donnees.role or ancien
    actif = membre.est_actif if donnees.est_actif is None else donnees.est_actif
    poste = await _poste(session, donnees.poste_id) if change_de_poste else membre.poste
    if role != RoleMembre.GESTION:
        poste = None
    if not _droits_donnes(role, actif, poste) <= mes_droits:
        raise HTTPException(status.HTTP_403_FORBIDDEN, TROP_DE_DROITS)
    annuaire = _annuaire(request)
    if membre.est_actif and (not actif or role != ancien):
        await _changer(annuaire, membre.telephone, ancien, True, principal)
    if actif and (not membre.est_actif or role != ancien):
        await _changer(annuaire, membre.telephone, role, False, principal)
    membre.role = role
    if donnees.metier is not None or role != RoleMembre.PARTENAIRE:
        membre.metier = donnees.metier if role == RoleMembre.PARTENAIRE else None
    membre.est_actif = actif
    membre.poste = poste
    journaliser(
        session,
        JournalAudit,
        action="equipe.modification",
        acteur_id=principal.id,
        objet_type="membre_equipe",
        objet_id=membre.id,
        details=donnees.model_dump(mode="json", exclude_unset=True),
    )
    await session.commit()
    return _vue(membre)


@routeur.put(
    "/commandes/{reference}/confiee",
    summary="Confier la commande à un partenaire ou à un membre de l'équipe",
)
async def confier(
    reference: str,
    donnees: Confier,
    principal: Principal = Depends(confiance),
    session: AsyncSession = Depends(session_db),
) -> CommandeGestion:
    commande = await acces.charger(session, reference)
    if Statut(commande.statut) in FINIES:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette commande est terminée")
    membre = None
    if donnees.membre_id is not None:
        membre = await session.get(MembreEquipe, donnees.membre_id)
        if membre is None or not membre.est_actif:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "Cette personne ne fait plus partie de l'équipe",
            )
    if commande.confiee_a_id == (membre.id if membre else None):
        return vue_gestion(commande)
    commande.confiee_a_id = membre.id if membre else None
    note = f"Confiée à {membre.nom}" if membre else "N'est plus confiée"
    if membre and membre.metier:
        note += f" ({LIBELLES_METIER[Metier(membre.metier)].lower()})"
    operations.evenement(
        commande, Statut(commande.statut), principal.id, note, visible_client=False
    )
    journaliser(
        session,
        JournalAudit,
        action="commande.confiee",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=commande.reference,
        details={"membre_id": str(membre.id) if membre else None},
    )
    await session.commit()
    return vue_gestion(await acces.charger(session, reference))


@routeur.get("/moi", summary="Mon poste et mes autorisations dans la gestion")
async def moi(
    principal: Principal = Depends(gestion), session: AsyncSession = Depends(session_db)
) -> Moi:
    membre = await session.scalar(
        select(MembreEquipe)
        .where(MembreEquipe.compte_id == principal.id)
        .options(selectinload(MembreEquipe.poste))
    )
    mes_droits = await droits.droits_de(session, principal)
    poste = membre.poste.nom if membre and membre.poste and mes_droits != droits.TOUTES else None
    return Moi(
        nom=principal.nom,
        poste=poste,
        autorisations=droits.valeurs(mes_droits),
        proprietaire=await droits.est_proprietaire(session, principal),
    )


async def _vue_postes(session: AsyncSession, principal: Principal) -> Postes:
    nombres: dict[UUID, int] = {}
    requete = (
        select(MembreEquipe.poste_id, func.count(MembreEquipe.id))
        .where(MembreEquipe.poste_id.is_not(None), MembreEquipe.est_actif)
        .group_by(MembreEquipe.poste_id)
    )
    for poste_id, nombre in await session.execute(requete):
        if poste_id is not None:
            nombres[poste_id] = nombre
    liste = await session.scalars(select(PosteEquipe).order_by(PosteEquipe.nom))
    return Postes(
        groupes=[
            GroupeAutorisations(
                titre=titre,
                autorisations=[AutorisationVue(code=a, libelle=droits.LIBELLES[a]) for a in codes],
            )
            for titre, codes in droits.GROUPES
        ],
        postes=[
            PosteVue(
                id=p.id,
                nom=p.nom,
                description=p.description,
                autorisations=droits.valeurs(p.autorisations),
                membres=nombres.get(p.id, 0),
            )
            for p in liste
        ],
        mes_autorisations=droits.valeurs(await droits.droits_de(session, principal)),
    )


@routeur.get("/postes-equipe", summary="Les postes de l'équipe et ce que chacun permet")
async def lister_postes(
    principal: Principal = Depends(voir_equipe), session: AsyncSession = Depends(session_db)
) -> Postes:
    return await _vue_postes(session, principal)


async def _nom_libre(session: AsyncSession, nom: str, sauf: UUID | None = None) -> None:
    requete = select(PosteEquipe.id).where(func.lower(PosteEquipe.nom) == nom.lower())
    if sauf is not None:
        requete = requete.where(PosteEquipe.id != sauf)
    if await session.scalar(requete) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Un poste porte déjà ce nom")


@routeur.post(
    "/postes-equipe", status_code=status.HTTP_201_CREATED, summary="Créer un poste de l'équipe"
)
async def creer_poste(
    donnees: NouveauPoste,
    principal: Principal = Depends(postes),
    session: AsyncSession = Depends(session_db),
) -> Postes:
    if not set(donnees.autorisations) <= await droits.droits_de(session, principal):
        raise HTTPException(status.HTTP_403_FORBIDDEN, TROP_DE_DROITS)
    nom = donnees.nom.strip()
    await _nom_libre(session, nom)
    poste = PosteEquipe(
        nom=nom,
        description=(donnees.description or "").strip() or None,
        autorisations=[a.value for a in droits.valeurs(frozenset(donnees.autorisations))],
    )
    session.add(poste)
    await session.flush()
    journaliser(
        session,
        JournalAudit,
        action="equipe.poste_cree",
        acteur_id=principal.id,
        objet_type="poste_equipe",
        objet_id=poste.id,
        details={"nom": poste.nom, "autorisations": poste.autorisations},
    )
    await session.commit()
    return await _vue_postes(session, principal)


async def _poste_modifiable(
    session: AsyncSession, poste_id: UUID, principal: Principal
) -> tuple[PosteEquipe, frozenset[Autorisation]]:
    poste = await session.get(PosteEquipe, poste_id, with_for_update=True)
    if poste is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, POSTE_INTROUVABLE)
    mien = await session.scalar(
        select(MembreEquipe.id).where(
            MembreEquipe.compte_id == principal.id, MembreEquipe.poste_id == poste.id
        )
    )
    if mien is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Vous ne pouvez pas modifier votre propre poste : demandez à une autre personne",
        )
    mes_droits = await droits.droits_de(session, principal)
    if not _droits_du_poste(poste) <= mes_droits:
        raise HTTPException(status.HTTP_403_FORBIDDEN, PLUS_DE_DROITS)
    return poste, mes_droits


@routeur.patch(
    "/postes-equipe/{poste_id}", summary="Renommer un poste ou changer ses autorisations"
)
async def modifier_poste(
    poste_id: UUID,
    donnees: ModificationPoste,
    principal: Principal = Depends(postes),
    session: AsyncSession = Depends(session_db),
) -> Postes:
    poste, mes_droits = await _poste_modifiable(session, poste_id, principal)
    if donnees.nom is not None:
        nom = donnees.nom.strip()
        await _nom_libre(session, nom, sauf=poste.id)
        poste.nom = nom
    if "description" in donnees.model_fields_set:
        poste.description = (donnees.description or "").strip() or None
    if donnees.autorisations is not None:
        if not set(donnees.autorisations) <= mes_droits:
            raise HTTPException(status.HTTP_403_FORBIDDEN, TROP_DE_DROITS)
        poste.autorisations = [a.value for a in droits.valeurs(frozenset(donnees.autorisations))]
    journaliser(
        session,
        JournalAudit,
        action="equipe.poste_modifie",
        acteur_id=principal.id,
        objet_type="poste_equipe",
        objet_id=poste.id,
        details=donnees.model_dump(mode="json", exclude_unset=True),
    )
    await session.commit()
    return await _vue_postes(session, principal)


@routeur.delete("/postes-equipe/{poste_id}", summary="Supprimer un poste que personne n'occupe")
async def supprimer_poste(
    poste_id: UUID,
    principal: Principal = Depends(postes),
    session: AsyncSession = Depends(session_db),
) -> Postes:
    poste, _ = await _poste_modifiable(session, poste_id, principal)
    occupants = list(
        await session.scalars(select(MembreEquipe).where(MembreEquipe.poste_id == poste.id))
    )
    if any(m.est_actif for m in occupants):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Des personnes ont encore ce poste : donnez-leur d'abord un autre poste",
        )
    for ancien in occupants:
        ancien.poste_id = None
    await session.flush()
    nom = poste.nom
    await session.delete(poste)
    journaliser(
        session,
        JournalAudit,
        action="equipe.poste_supprime",
        acteur_id=principal.id,
        objet_type="poste_equipe",
        objet_id=poste_id,
        details={"nom": nom},
    )
    await session.commit()
    return await _vue_postes(session, principal)
