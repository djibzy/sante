"""Centre de messagerie d'une campagne : qui lit quel fil, qui y écrit, qui est prévenu.

Trois salons par campagne, créés à la première lecture : l'équipe de coordination, les bénévoles
(avec la coordination), les partenaires (avec la coordination). Une conversation privée réunit
deux comptes de la campagne, dont l'un au moins la coordonne : deux bénévoles ne s'écrivent pas
en privé dans l'outil, ni deux partenaires.

Rien de qui lit un salon n'est écrit dans le fil : le rôle et le périmètre de chacun sont relus à
chaque appel, si bien qu'un accès retiré ferme aussitôt les salons de la campagne. Un message
n'est jamais modifié ; il se retire, avec un motif journalisé, et son texte disparaît.

Telegram prévient d'un nouveau message sans jamais en porter le texte, une seule fois tant que la
personne n'a pas ouvert le fil, et jamais dans un fil qu'elle a mis en sourdine.
"""

from bisect import bisect_left
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import Select, and_, delete, func, or_, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import horloge
from campagnes.acces import Contexte
from campagnes.config import ParametresCampagnes
from campagnes.models import (
    Campagne,
    Conversation,
    LectureConversation,
    Membre,
    MessageConversation,
    Reglage,
    membres_campagnes,
)
from campagnes.referentiel import (
    COORDINATION,
    LIBELLES_ROLE,
    LIBELLES_SALON,
    PUBLIC_SALON,
    Cycle,
    Ecriture,
    Role,
    Salon,
    StatutMembre,
)
from socle.ids import uuid7

PROPRIETAIRES = "proprietaires_messagerie"  # réglage : comptes propriétaires vus ici, et leur nom
EXTRAIT = 90
INCONNU = "Conversation inconnue"


def salons_de(role: Role | None) -> tuple[Salon, ...]:
    """Les salons qu'un rôle lit dans chaque campagne de son périmètre."""
    if role in COORDINATION:
        return tuple(Salon)
    return tuple(s for s, public in PUBLIC_SALON.items() if role in public)


def roles_du_salon(salon: Salon) -> tuple[Role, ...]:
    return (*COORDINATION, *PUBLIC_SALON[salon])


def cle_privee(a: UUID, b: UUID) -> tuple[UUID, UUID, str]:
    premier, second = sorted((a, b))
    return premier, second, f"{premier}:{second}"


def campagne_vivante(campagne: Campagne) -> bool:
    """Une campagne archivée, ou dont les données nominatives sont effacées, n'a plus de fil."""
    return campagne.cycle != Cycle.ARCHIVEE and campagne.nominatif_efface_le is None


def ouverte_a(ctx: Contexte, campagne: Campagne) -> bool:
    """Un partenaire ne voit une campagne que si son espace partenaire est ouvert."""
    return ctx.couvre(campagne.id) and (ctx.role != Role.PARTENAIRE or campagne.portail_partenaire)


def peut_lire(ctx: Contexte, conversation: Conversation) -> bool:
    if ctx.role is None or not ctx.couvre(conversation.campagne_id):
        return False
    if conversation.salon:
        return ctx.role in roles_du_salon(Salon(conversation.salon))
    return ctx.compte_id in (conversation.compte_a, conversation.compte_b)


def refus_ecriture(ctx: Contexte, conversation: Conversation, campagne: Campagne) -> str:
    """Pourquoi ce compte ne peut pas écrire ici ; vide s'il le peut."""
    if not campagne_vivante(campagne):
        return "Cette campagne est archivée : ses discussions sont closes."
    if conversation.salon is None and None in (conversation.compte_a, conversation.compte_b):
        return "L'autre personne a effacé ses données : cette conversation est close."
    if conversation.ecriture == Ecriture.COORDINATION and ctx.role not in COORDINATION:
        return "Dans ce salon, seule la coordination écrit : répondez-lui en privé."
    return ""


def titre(conversation: Conversation, pour: UUID) -> str:
    if conversation.salon:
        return LIBELLES_SALON[Salon(conversation.salon)]
    if conversation.compte_a == pour:
        return conversation.nom_b or "Compte effacé"
    return conversation.nom_a or "Compte effacé"


def avec(conversation: Conversation, pour: UUID) -> UUID | None:
    """L'autre personne d'une conversation privée."""
    if conversation.salon:
        return None
    return conversation.compte_b if conversation.compte_a == pour else conversation.compte_a


# --- Périmètre --------------------------------------------------------------------------------


async def campagnes_lisibles(session: AsyncSession, ctx: Contexte) -> list[Campagne]:
    """Les campagnes vivantes du périmètre ; les plus récentes d'abord."""
    requete = select(Campagne).where(
        Campagne.cycle != Cycle.ARCHIVEE, Campagne.nominatif_efface_le.is_(None)
    )
    if not ctx.toutes_campagnes:
        requete = requete.where(Campagne.id.in_(ctx.campagnes))
    if ctx.role == Role.PARTENAIRE:
        requete = requete.where(Campagne.portail_partenaire)
    return list(await session.scalars(requete.order_by(Campagne.numero.desc())))


async def noter_proprietaire(session: AsyncSession, ctx: Contexte) -> None:
    """Le propriétaire n'a pas de fiche d'accès dans Campagnes (son rôle vient de Comptes) : on
    note son compte ici, pour que les bénévoles puissent lui écrire et qu'il soit prévenu."""
    if ctx.role != Role.PROPRIETAIRE:
        return
    reglage = await session.get(Reglage, PROPRIETAIRES, with_for_update=True)
    connus = dict(reglage.valeur) if reglage else {}
    if connus.get(str(ctx.compte_id)) == ctx.nom:
        return
    connus[str(ctx.compte_id)] = ctx.nom
    if reglage is None:
        session.add(Reglage(cle=PROPRIETAIRES, valeur=connus))
    else:
        reglage.valeur = connus


async def proprietaires(session: AsyncSession) -> dict[UUID, str]:
    reglage = await session.get(Reglage, PROPRIETAIRES)
    return {UUID(c): str(n) for c, n in (reglage.valeur if reglage else {}).items()}


async def oublier_proprietaire(session: AsyncSession, compte_id: UUID) -> None:
    reglage = await session.get(Reglage, PROPRIETAIRES, with_for_update=True)
    if reglage and str(compte_id) in reglage.valeur:
        reglage.valeur = {c: n for c, n in reglage.valeur.items() if c != str(compte_id)}


async def membres_de(
    session: AsyncSession, campagne: Campagne, roles: tuple[Role, ...]
) -> list[Membre]:
    """Les accès actifs qui ont l'un de ces rôles sur la campagne."""
    sur_la_campagne = select(membres_campagnes.c.membre_id).where(
        membres_campagnes.c.campagne_id == campagne.id
    )
    return list(
        await session.scalars(
            select(Membre)
            .where(
                Membre.statut == StatutMembre.ACTIF,
                Membre.role.in_([r.value for r in roles if r != Role.PROPRIETAIRE]),
                or_(Membre.toutes_campagnes, Membre.id.in_(sur_la_campagne)),
                or_(Membre.expire_le.is_(None), Membre.expire_le > horloge.maintenant()),
            )
            .order_by(Membre.nom)
        )
    )


async def participants(
    session: AsyncSession, campagne: Campagne, conversation: Conversation
) -> dict[UUID, str]:
    """Qui lit ce fil aujourd'hui : compte et nom."""
    if conversation.salon is None:
        return {
            c: n
            for c, n in (
                (conversation.compte_a, conversation.nom_a),
                (conversation.compte_b, conversation.nom_b),
            )
            if c is not None
        }
    roles = roles_du_salon(Salon(conversation.salon))
    trouves = {m.compte_id: m.nom for m in await membres_de(session, campagne, roles)}
    return {**await proprietaires(session), **trouves}


@dataclass
class Contact:
    compte_id: UUID
    nom: str
    role: str


async def contacts(session: AsyncSession, ctx: Contexte, campagne: Campagne) -> list[Contact]:
    """À qui ce compte peut écrire en privé dans cette campagne. La coordination écrit à tout
    le monde ; un bénévole ou un partenaire, à la coordination seulement."""
    if not ouverte_a(ctx, campagne):
        return []
    if ctx.role in COORDINATION:
        roles: tuple[Role, ...] = (*COORDINATION, Role.BENEVOLE, Role.PARTENAIRE)
    else:
        roles = COORDINATION
    trouves = [
        Contact(m.compte_id, m.nom or "Sans nom", m.role)
        for m in await membres_de(session, campagne, roles)
    ]
    trouves += [
        Contact(c, n or "Propriétaire", Role.PROPRIETAIRE)
        for c, n in (await proprietaires(session)).items()
    ]
    ordre = {r: i for i, r in enumerate(Role)}
    return sorted(
        (c for c in trouves if c.compte_id != ctx.compte_id),
        key=lambda c: (ordre.get(Role(c.role), 9), c.nom.lower()),
    )


def libelle_role(role: str) -> str:
    try:
        return LIBELLES_ROLE[Role(role)]
    except ValueError:
        return ""


# --- Fils ---------------------------------------------------------------------------------------


async def assurer_salons(session: AsyncSession, ctx: Contexte, campagnes: list[Campagne]) -> None:
    """Crée les salons qui manquent : une instruction, sans erreur si un autre appel les crée en
    même temps."""
    salons = salons_de(ctx.role)
    lignes = [
        {"id": uuid7(), "campagne_id": c.id, "salon": s.value, "dernier_numero": 0}
        for c in campagnes
        for s in salons
    ]
    if lignes:
        await session.execute(
            insert(Conversation)
            .values(lignes)
            .on_conflict_do_nothing(constraint="uq_conversations_salon")
        )


def requete_lisibles(ctx: Contexte, campagnes: list[Campagne]) -> Select[Conversation]:
    ids = [c.id for c in campagnes]
    salons = [s.value for s in salons_de(ctx.role)]
    return select(Conversation).where(
        Conversation.campagne_id.in_(ids),
        or_(
            Conversation.salon.in_(salons),
            Conversation.compte_a == ctx.compte_id,
            Conversation.compte_b == ctx.compte_id,
        ),
    )


def non_lus_sql(compte_id: UUID) -> Any:
    """Nombre de messages d'autrui, non retirés, après le dernier lu, par fil."""
    # Corrélée au message, et non au fil : la sous-requête ne voit que la requête qui l'entoure.
    lu = (
        select(LectureConversation.lu_jusqu_a)
        .where(
            LectureConversation.conversation_id == MessageConversation.conversation_id,
            LectureConversation.compte_id == compte_id,
        )
        .scalar_subquery()
    )
    return (
        select(func.count())
        .select_from(MessageConversation)
        .where(
            MessageConversation.conversation_id == Conversation.id,
            MessageConversation.numero > func.coalesce(lu, 0),
            MessageConversation.retire_le.is_(None),
            or_(
                MessageConversation.auteur_compte.is_(None),
                MessageConversation.auteur_compte != compte_id,
            ),
        )
        .scalar_subquery()
    )


async def conversation_lisible(
    session: AsyncSession, ctx: Contexte, conversation_id: UUID, *, verrou: bool = False
) -> tuple[Conversation, Campagne]:
    conversation = await session.get(Conversation, conversation_id, with_for_update=verrou)
    if conversation is None or not peut_lire(ctx, conversation):
        raise HTTPException(status.HTTP_404_NOT_FOUND, INCONNU)
    campagne = await session.get(Campagne, conversation.campagne_id)
    if campagne is None or not ouverte_a(ctx, campagne):
        raise HTTPException(status.HTTP_404_NOT_FOUND, INCONNU)
    return conversation, campagne


async def lecture(
    session: AsyncSession, conversation_id: UUID, compte_id: UUID
) -> LectureConversation:
    trouvee = await session.get(LectureConversation, (conversation_id, compte_id))
    if trouvee is None:
        trouvee = LectureConversation(
            conversation_id=conversation_id, compte_id=compte_id, lu_jusqu_a=0
        )
        session.add(trouvee)
        await session.flush()
    return trouvee


async def marquer_lu(
    session: AsyncSession, conversation: Conversation, compte_id: UUID, jusqu_a: int | None
) -> int:
    """Avance le dernier lu (jamais en arrière) ; une nouvelle alerte pourra partir."""
    numero = min(jusqu_a if jusqu_a is not None else conversation.dernier_numero,
                 conversation.dernier_numero)  # fmt: skip
    await session.execute(
        insert(LectureConversation)
        .values(
            conversation_id=conversation.id,
            compte_id=compte_id,
            lu_jusqu_a=numero,
            prevenu=False,
            muet=False,
        )  # fmt: skip
        .on_conflict_do_update(
            index_elements=["conversation_id", "compte_id"],
            set_={
                "lu_jusqu_a": func.greatest(LectureConversation.lu_jusqu_a, numero),
                "prevenu": False,
            },
        )
    )
    return numero


class Lecteurs:
    """« Lu par » : combien d'autres personnes ont lu chaque message, d'après où chacun en est."""

    def __init__(self, lectures: list[tuple[UUID, int]]) -> None:
        self.lectures = lectures
        self.positions = sorted(n for _, n in lectures)

    def nombre(self, message: MessageConversation) -> int:
        lus = len(self.positions) - bisect_left(self.positions, message.numero)
        auteur_inclus = any(
            c == message.auteur_compte and n >= message.numero for c, n in self.lectures
        )
        return lus - (1 if auteur_inclus else 0)


async def lecteurs(session: AsyncSession, conversation: Conversation) -> Lecteurs:
    lignes = await session.execute(
        select(LectureConversation.compte_id, LectureConversation.lu_jusqu_a).where(
            LectureConversation.conversation_id == conversation.id
        )
    )
    return Lecteurs([(c, n) for c, n in lignes])


async def destinataires_alerte(
    session: AsyncSession, campagne: Campagne, conversation: Conversation, auteur: UUID
) -> list[UUID]:
    """Qui prévenir d'un nouveau message : les lecteurs du fil, sauf l'auteur, ceux qui l'ont mis
    en sourdine et ceux qui ont déjà été prévenus sans avoir lu depuis."""
    lecteurs_ = [c for c in await participants(session, campagne, conversation) if c != auteur]
    if not lecteurs_:
        return []
    deja = set(
        await session.scalars(
            select(LectureConversation.compte_id).where(
                LectureConversation.conversation_id == conversation.id,
                LectureConversation.compte_id.in_(lecteurs_),
                or_(LectureConversation.muet, LectureConversation.prevenu),
            )
        )
    )
    retenus = [c for c in lecteurs_ if c not in deja]
    if retenus:
        await session.execute(
            insert(LectureConversation)
            .values(
                [
                    {
                        "conversation_id": conversation.id,
                        "compte_id": c,
                        "lu_jusqu_a": 0,
                        "prevenu": True,
                        "muet": False,
                    }
                    for c in retenus
                ]
            )  # fmt: skip
            .on_conflict_do_update(
                index_elements=["conversation_id", "compte_id"], set_={"prevenu": True}
            )
        )
    return retenus


def texte_alerte(
    campagne: Campagne,
    conversation: Conversation,
    message: MessageConversation,
    destinataire: UUID,
    parametres: ParametresCampagnes,
) -> str:
    """Le message Telegram : qui a écrit et où, jamais quoi."""
    ou = (
        f"le salon « {LIBELLES_SALON[Salon(conversation.salon)]} »"
        if conversation.salon
        else "une conversation privée"
    )
    entete = "⚠️ Message important" if message.important else "💬 Nouveau message"
    lien = (
        f"\n{parametres.adresse_site.rstrip('/')}/messages?fil={conversation.id}"
        if parametres.adresse_site
        else ""
    )
    return (
        f"{entete} de {message.auteur_nom or 'la coordination'} dans {ou} de la campagne "
        f"{campagne.nom} ({campagne.reference}).\n"
        f"Ouvrez Yasal Campagnes pour le lire.{lien}"
    )


def extrait(message: MessageConversation | None) -> str:
    if message is None:
        return ""
    if message.retire_le is not None:
        return "Message retiré"
    texte = " ".join(message.texte.split())
    return texte if len(texte) <= EXTRAIT else texte[: EXTRAIT - 1].rstrip() + "…"


async def derniers_messages(
    session: AsyncSession, conversations: list[Conversation]
) -> dict[UUID, MessageConversation]:
    paires = [(c.id, c.dernier_numero) for c in conversations if c.dernier_numero]
    if not paires:
        return {}
    trouves = await session.scalars(
        select(MessageConversation).where(
            tuple_(MessageConversation.conversation_id, MessageConversation.numero).in_(paires)
        )
    )
    return {m.conversation_id: m for m in trouves}


def filtre_recherche(motif: str) -> Any:
    return and_(MessageConversation.retire_le.is_(None), MessageConversation.texte.ilike(motif))


# --- Effacement et « Mes données » ------------------------------------------------------


def libelle_salon(salon: str | None) -> str:
    return LIBELLES_SALON[Salon(salon)] if salon else "Conversation privée"


async def oublier(session: AsyncSession, compte_id: UUID) -> int:
    """Effacement demandé par la personne : ses messages perdent leur texte et son nom, ses
    conversations privées son compte, ses lectures disparaissent. Rend le nombre de messages."""
    maintenant = horloge.maintenant()
    resultat = await session.execute(
        update(MessageConversation)
        .where(MessageConversation.auteur_compte == compte_id)
        .values(
            auteur_compte=None,
            auteur_nom="Compte effacé",
            texte="",
            epingle=False,
            retire_le=func.coalesce(MessageConversation.retire_le, maintenant),
            retire_par="son auteur",
            motif_retrait="Données effacées à la demande de la personne",
        )
    )
    await session.execute(
        update(Conversation)
        .where(Conversation.compte_a == compte_id)
        .values(compte_a=None, nom_a="Compte effacé")
    )
    await session.execute(
        update(Conversation)
        .where(Conversation.compte_b == compte_id)
        .values(compte_b=None, nom_b="Compte effacé")
    )
    await session.execute(
        delete(LectureConversation).where(LectureConversation.compte_id == compte_id)
    )
    await oublier_proprietaire(session, compte_id)
    return int(getattr(resultat, "rowcount", 0) or 0)


async def mes_messages(session: AsyncSession, compte_id: UUID) -> list[dict[str, Any]]:
    """Pour « Télécharger mes données » : les messages que j'ai écrits (2 000 au plus récents)."""
    lignes = await session.execute(
        select(MessageConversation, Conversation, Campagne.numero)
        .join(Conversation, Conversation.id == MessageConversation.conversation_id)
        .join(Campagne, Campagne.id == Conversation.campagne_id)
        .where(MessageConversation.auteur_compte == compte_id)
        .order_by(MessageConversation.envoye_le.desc())
        .limit(2000)
    )
    return [
        {
            "campagne": f"CA-{numero}",
            "fil": (libelle_salon(c.salon) if c.salon else f"Privé avec {titre(c, compte_id)}"),
            "envoye_le": m.envoye_le,
            "texte": m.texte,
            "retire": m.retire_le is not None,
        }
        for m, c, numero in lignes
    ]
