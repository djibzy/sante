"""Centre de messagerie : salons et conversations privées des campagnes (campagnes.messagerie).

Chaque route relit le rôle et le périmètre de qui appelle ; une conversation hors de sa portée
est « inconnue », sans dire si elle existe. Les réponses sont écrites à la main : jamais le
téléphone d'une personne, seulement son nom et son rôle.
"""

import logging
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, horloge, messagerie
from campagnes.acces import Contexte
from campagnes.messager import Messager, messager_pour
from campagnes.models import (
    Campagne,
    Conversation,
    LectureConversation,
    MessageConversation,
)
from campagnes.referentiel import COORDINATION
from campagnes.routes import Recherche, conflit, contient, introuvable, invalide, parametres
from socle.db import session_db
from socle.limites import LimiteParCompte

routeur = APIRouter(prefix="/api/v1/messagerie", tags=["messagerie"])
journal = logging.getLogger(__name__)

PAGE = 40
AVERTISSEMENT = (
    "Pas d'information de santé dans les messages : ni la vôtre, ni celle d'une personne "
    "rencontrée. Les discussions s'effacent avec les données nominatives de la campagne."
)


async def membre_de_campagnes(ctx: Contexte = Depends(acces.contexte)) -> Contexte:
    """Toute personne habilitée dans Campagnes ; un compte sans rôle n'a pas de messagerie."""
    if ctx.role is None:
        raise acces.refuser("La messagerie s'ouvre une fois votre demande d'espace acceptée.")
    return ctx


MEMBRE = Depends(membre_de_campagnes)


class Fermee(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MessageEntree(Fermee):
    texte: str = Field(min_length=1, max_length=1000)
    reponse_a: UUID | None = None
    important: bool = False

    @field_validator("texte")
    @classmethod
    def pas_vide(cls, valeur: str) -> str:
        valeur = valeur.strip()
        if not valeur:
            raise ValueError("Écrivez un message avant de l'envoyer.")
        return valeur


class PriveEntree(Fermee):
    campagne: str = Field(max_length=20)
    compte_id: UUID


class LuEntree(Fermee):
    jusqu_a: int | None = Field(default=None, ge=0)


class RetraitEntree(Fermee):
    motif: str = Field(min_length=3, max_length=200)


class EpingleEntree(Fermee):
    epingle: bool


class ReglagesEntree(Fermee):
    muet: bool | None = None
    ecriture: Literal["tous", "coordination"] | None = None


# --- Projections --------------------------------------------------------------------------------


def vue_conversation(
    conversation: Conversation,
    campagne: Campagne,
    ctx: Contexte,
    non_lus: int,
    dernier: MessageConversation | None,
    muet: bool,
) -> dict[str, Any]:
    return {
        "id": conversation.id,
        "nature": "salon" if conversation.salon else "prive",
        "salon": conversation.salon,
        "titre": messagerie.titre(conversation, ctx.compte_id),
        "campagne": campagne.reference,
        "nom_campagne": campagne.nom,
        "couleur": campagne.couleur or "",
        "ecriture": conversation.ecriture,
        "dernier_le": conversation.dernier_le,
        "dernier_auteur": dernier.auteur_nom if dernier else "",
        "extrait": messagerie.extrait(dernier),
        "non_lus": non_lus,
        "muet": muet,
    }


def vue_message(
    message: MessageConversation,
    ctx: Contexte,
    lecteurs: messagerie.Lecteurs | None,
    citations: dict[UUID, MessageConversation],
    prive: bool,
) -> dict[str, Any]:
    retire = message.retire_le is not None
    mien = message.auteur_compte == ctx.compte_id and message.auteur_compte is not None
    cite = citations.get(message.reponse_a) if message.reponse_a else None
    vue: dict[str, Any] = {
        "id": message.id,
        "numero": message.numero,
        "auteur": message.auteur_nom or "Compte effacé",
        "role": messagerie.libelle_role(message.auteur_role),
        "coordination": message.auteur_role in COORDINATION,
        "mien": mien,
        "texte": "" if retire else message.texte,
        "envoye_le": message.envoye_le,
        "important": message.important,
        "epingle": message.epingle,
        "retire": retire,
        "retrait": (f"Retiré par {message.retire_par} : {message.motif_retrait}" if retire else ""),
        "reponse_a": (
            {
                "id": cite.id,
                "auteur": cite.auteur_nom or "Compte effacé",
                "extrait": messagerie.extrait(cite),
            }
            if cite
            else None
        ),
        "peut_retirer": not retire and (mien or ctx.role in COORDINATION),
    }
    # « Lu par » : pour l'auteur, et pour la coordination qui veut savoir si une consigne passe.
    if lecteurs is not None and (mien or ctx.role in COORDINATION):
        nombre = lecteurs.nombre(message)
        vue["lu_par"] = (1 if nombre else 0) if prive else nombre
    return vue


async def citations_de(
    session: AsyncSession, messages: list[MessageConversation]
) -> dict[UUID, MessageConversation]:
    ids = {m.reponse_a for m in messages if m.reponse_a}
    if not ids:
        return {}
    return {
        m.id: m
        for m in await session.scalars(
            select(MessageConversation).where(MessageConversation.id.in_(ids))
        )
    }


# --- Routes ---------------------------------------------------------------------------------------


@routeur.get("", summary="Mes salons et mes conversations privées, les plus récents d'abord")
async def liste(
    campagne: Annotated[str | None, Query(max_length=20)] = None,
    ctx: Contexte = MEMBRE,
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagnes = await messagerie.campagnes_lisibles(session, ctx)
    if campagne:
        choisie = await acces.campagne(session, ctx, campagne)
        campagnes = [c for c in campagnes if c.id == choisie.id]
    await messagerie.noter_proprietaire(session, ctx)
    await messagerie.assurer_salons(session, ctx, campagnes)
    await session.commit()
    par_id = {c.id: c for c in campagnes}
    muet = (
        select(LectureConversation.muet)
        .where(
            LectureConversation.conversation_id == Conversation.id,
            LectureConversation.compte_id == ctx.compte_id,
        )
        .scalar_subquery()
    )
    lignes = (
        await session.execute(
            messagerie.requete_lisibles(ctx, campagnes)
            .add_columns(messagerie.non_lus_sql(ctx.compte_id), func.coalesce(muet, False))
            .order_by(Conversation.dernier_le.desc().nulls_last(), Conversation.salon)
        )
    ).all()
    derniers = await messagerie.derniers_messages(session, [c for c, _, _ in lignes])
    conversations = [
        vue_conversation(c, par_id[c.campagne_id], ctx, n, derniers.get(c.id), m)
        for c, n, m in lignes
    ]
    return {
        "conversations": conversations,
        "non_lus": sum(c["non_lus"] for c in conversations if not c["muet"]),
        "campagnes": [{"reference": c.reference, "nom": c.nom} for c in campagnes],
        "coordination": ctx.role in COORDINATION,
        "avertissement": AVERTISSEMENT,
    }


@routeur.get("/non-lus", summary="Nombre de messages à lire (pour la pastille de l'en-tête)")
async def non_lus(
    ctx: Contexte = Depends(acces.contexte), session: AsyncSession = Depends(session_db)
) -> dict[str, int]:
    if ctx.role is None:
        return {"non_lus": 0}
    campagnes = await messagerie.campagnes_lisibles(session, ctx)
    sous = (
        messagerie.requete_lisibles(ctx, campagnes)
        .outerjoin(
            LectureConversation,
            (LectureConversation.conversation_id == Conversation.id)
            & (LectureConversation.compte_id == ctx.compte_id),
        )
        .where(or_(LectureConversation.muet.is_(None), ~LectureConversation.muet))
        .with_only_columns(messagerie.non_lus_sql(ctx.compte_id).label("n"))
        .subquery()
    )
    total = await session.scalar(select(func.coalesce(func.sum(sous.c.n), 0)))
    return {"non_lus": int(total or 0)}


@routeur.get("/contacts", summary="À qui je peux écrire en privé dans cette campagne")
async def contacts(
    campagne: Annotated[str, Query(max_length=20)],
    ctx: Contexte = MEMBRE,
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    trouvee = await acces.campagne(session, ctx, campagne)
    liste_ = await messagerie.contacts(session, ctx, trouvee)
    return {
        "campagne": trouvee.reference,
        "contacts": [
            {"compte_id": c.compte_id, "nom": c.nom, "role": messagerie.libelle_role(c.role)}
            for c in liste_
        ],
    }


@routeur.post("/prives", summary="Ouvrir (ou retrouver) une conversation privée")
async def ouvrir_prive(
    donnees: PriveEntree,
    ctx: Contexte = MEMBRE,
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, donnees.campagne)
    if not messagerie.campagne_vivante(campagne):
        raise conflit("Cette campagne est archivée : on n'y ouvre plus de conversation.")
    contact = next(
        (
            c
            for c in await messagerie.contacts(session, ctx, campagne)
            if c.compte_id == donnees.compte_id
        ),
        None,
    )
    if contact is None:
        raise acces.refuser(
            "Vous ne pouvez écrire en privé qu'à la coordination de la campagne, ou, pour la "
            "coordination, à une personne habilitée sur la campagne."
        )
    a, b, cle = messagerie.cle_privee(ctx.compte_id, contact.compte_id)
    noms = {ctx.compte_id: ctx.nom or "Sans nom", contact.compte_id: contact.nom}
    conversation = await session.scalar(
        select(Conversation).where(
            Conversation.campagne_id == campagne.id, Conversation.prive_cle == cle
        )
    )
    if conversation is None:
        conversation = Conversation(
            campagne_id=campagne.id, compte_a=a, compte_b=b, nom_a=noms[a], nom_b=noms[b],
            prive_cle=cle, dernier_numero=0,
        )  # fmt: skip
        session.add(conversation)
        try:
            await session.commit()
        except Exception:  # noqa: BLE001 - l'autre personne l'a ouverte au même instant
            await session.rollback()
            conversation = await session.scalar(
                select(Conversation).where(
                    Conversation.campagne_id == campagne.id, Conversation.prive_cle == cle
                )
            )
            if conversation is None:
                raise
    return vue_conversation(conversation, campagne, ctx, 0, None, False)


@routeur.get("/conversations/{conversation_id}", summary="Les messages d'un fil, par page")
async def fil(
    conversation_id: UUID,
    avant: Annotated[int | None, Query(ge=1)] = None,
    ctx: Contexte = MEMBRE,
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    conversation, campagne = await messagerie.conversation_lisible(session, ctx, conversation_id)
    requete = select(MessageConversation).where(
        MessageConversation.conversation_id == conversation.id
    )
    if avant is not None:
        requete = requete.where(MessageConversation.numero < avant)
    page = list(
        await session.scalars(requete.order_by(MessageConversation.numero.desc()).limit(PAGE + 1))
    )
    plus_anciens = len(page) > PAGE
    page = list(reversed(page[:PAGE]))
    epingles = list(
        await session.scalars(
            select(MessageConversation)
            .where(
                MessageConversation.conversation_id == conversation.id,
                MessageConversation.epingle,
                MessageConversation.retire_le.is_(None),
            )
            .order_by(MessageConversation.numero.desc())
            .limit(10)
        )
    )
    citations = await citations_de(session, page + epingles)
    prive = conversation.salon is None
    ma_lecture = await session.get(LectureConversation, (conversation.id, ctx.compte_id))
    lu_avant = ma_lecture.lu_jusqu_a if ma_lecture else 0
    muet = bool(ma_lecture and ma_lecture.muet)
    if avant is None:  # ouvrir le fil sur ses derniers messages, c'est les avoir lus
        await messagerie.marquer_lu(session, conversation, ctx.compte_id, None)
        await session.commit()
    lecteurs = await messagerie.lecteurs(session, conversation)
    nombre = len(await messagerie.participants(session, campagne, conversation))
    return {
        "conversation": vue_conversation(conversation, campagne, ctx, 0, None, muet),
        "messages": [vue_message(m, ctx, lecteurs, citations, prive) for m in page],
        "epingles": [vue_message(m, ctx, None, citations, prive) for m in epingles],
        "plus_anciens": plus_anciens,
        "lu_jusqu_a": lu_avant,  # avant cette lecture : où placer « nouveaux messages »
        "participants": nombre,
        "peut_ecrire": not messagerie.refus_ecriture(ctx, conversation, campagne),
        "refus_ecriture": messagerie.refus_ecriture(ctx, conversation, campagne),
        "peut_regler": conversation.salon is not None and ctx.role in COORDINATION,
        "peut_epingler": ctx.role in COORDINATION,
        "peut_marquer_important": ctx.role in COORDINATION,
        "avertissement": AVERTISSEMENT,
    }


@routeur.post(
    "/conversations/{conversation_id}/messages",
    status_code=201,
    summary="Écrire dans un fil",
    dependencies=[Depends(LimiteParCompte("messages", nombre=120, secondes=3600))],
)
async def ecrire(
    conversation_id: UUID,
    donnees: MessageEntree,
    request: Request,
    taches: BackgroundTasks,
    ctx: Contexte = MEMBRE,
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    conversation, campagne = await messagerie.conversation_lisible(
        session, ctx, conversation_id, verrou=True
    )
    refus = messagerie.refus_ecriture(ctx, conversation, campagne)
    if refus:
        raise conflit(refus)
    if donnees.important and ctx.role not in COORDINATION:
        raise acces.refuser("Seule la coordination marque un message comme important.")
    cite: MessageConversation | None = None
    if donnees.reponse_a:
        cite = await session.get(MessageConversation, donnees.reponse_a)
        if cite is None or cite.conversation_id != conversation.id:
            raise invalide("Le message auquel vous répondez n'est pas dans cette conversation.")
    conversation.dernier_numero += 1
    maintenant = horloge.maintenant()
    conversation.dernier_le = maintenant
    if conversation.salon is None:  # le nom affiché suit celui de l'accès
        if conversation.compte_a == ctx.compte_id and ctx.nom:
            conversation.nom_a = ctx.nom
        elif conversation.compte_b == ctx.compte_id and ctx.nom:
            conversation.nom_b = ctx.nom
    message = MessageConversation(
        conversation_id=conversation.id,
        numero=conversation.dernier_numero,
        auteur_compte=ctx.compte_id,
        auteur_nom=ctx.nom or "Sans nom",
        auteur_role=ctx.role.value if ctx.role else "",
        texte=donnees.texte,
        reponse_a=cite.id if cite else None,
        important=donnees.important,
        epingle=False,
        envoye_le=maintenant,
    )
    session.add(message)
    await session.flush()
    await messagerie.marquer_lu(session, conversation, ctx.compte_id, message.numero)
    messager = messager_pour(parametres(request), getattr(request.app.state, "messager", None))
    alertes: list[tuple[UUID, str]] = []
    if messager is not None:
        for compte in await messagerie.destinataires_alerte(
            session, campagne, conversation, ctx.compte_id
        ):
            alertes.append(
                (
                    compte,
                    messagerie.texte_alerte(
                        campagne, conversation, message, compte, parametres(request)
                    ),
                )
            )
    await session.commit()
    if messager is not None and alertes:
        taches.add_task(_prevenir, messager, alertes)
    citations = {cite.id: cite} if cite else {}
    return vue_message(message, ctx, None, citations, conversation.salon is None)


async def _prevenir(messager: Messager, alertes: list[tuple[UUID, str]]) -> None:
    """Les alertes Telegram partent après la réponse : un service Comptes lent ou absent ne
    retient pas le message, qui est déjà enregistré."""
    try:
        await messager.ecrire(alertes)
    except Exception:  # noqa: BLE001 - une alerte perdue ne perd pas le message
        journal.warning("Alertes de messagerie non remises : %d", len(alertes))


@routeur.post("/conversations/{conversation_id}/lu", summary="Marquer le fil comme lu")
async def lu(
    conversation_id: UUID,
    donnees: LuEntree,
    ctx: Contexte = MEMBRE,
    session: AsyncSession = Depends(session_db),
) -> dict[str, int]:
    conversation, _ = await messagerie.conversation_lisible(session, ctx, conversation_id)
    numero = await messagerie.marquer_lu(session, conversation, ctx.compte_id, donnees.jusqu_a)
    await session.commit()
    return {"lu_jusqu_a": numero}


@routeur.put("/conversations/{conversation_id}/reglages", summary="Sourdine, et qui écrit")
async def regler(
    conversation_id: UUID,
    donnees: ReglagesEntree,
    request: Request,
    ctx: Contexte = MEMBRE,
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    conversation, campagne = await messagerie.conversation_lisible(
        session, ctx, conversation_id, verrou=True
    )
    if donnees.ecriture is not None:
        if conversation.salon is None or ctx.role not in COORDINATION:
            raise acces.refuser("Seule la coordination règle qui écrit dans un salon.")
        if conversation.ecriture != donnees.ecriture:
            conversation.ecriture = donnees.ecriture
            acces.tracer(
                session, ctx, request, "messagerie.reglee", "campagne", campagne.id,
                {"campagne": campagne.reference, "salon": conversation.salon,
                 "ecriture": donnees.ecriture},
            )  # fmt: skip
    ma_lecture = await messagerie.lecture(session, conversation.id, ctx.compte_id)
    if donnees.muet is not None:
        ma_lecture.muet = donnees.muet
    await session.commit()
    return {"muet": ma_lecture.muet, "ecriture": conversation.ecriture}


async def message_lisible(
    session: AsyncSession, ctx: Contexte, message_id: UUID
) -> tuple[MessageConversation, Conversation, Campagne]:
    message = await session.get(MessageConversation, message_id, with_for_update=True)
    if message is None:
        raise introuvable("Message inconnu")
    conversation, campagne = await messagerie.conversation_lisible(
        session, ctx, message.conversation_id
    )
    return message, conversation, campagne


@routeur.post("/messages/{message_id}/retrait", summary="Retirer un message, avec un motif")
async def retirer(
    message_id: UUID,
    donnees: RetraitEntree,
    request: Request,
    ctx: Contexte = MEMBRE,
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    message, conversation, campagne = await message_lisible(session, ctx, message_id)
    mien = message.auteur_compte == ctx.compte_id
    if not mien and ctx.role not in COORDINATION:
        raise acces.refuser("Vous ne pouvez retirer que vos propres messages.")
    if message.retire_le is not None:
        raise conflit("Ce message est déjà retiré.")
    message.texte = ""
    message.epingle = False
    message.retire_le = horloge.maintenant()
    message.retire_par = "son auteur" if mien else (ctx.nom or "la coordination")
    message.motif_retrait = donnees.motif.strip()
    acces.tracer(
        session, ctx, request, "message.retire", "message", message.id,
        {"campagne": campagne.reference, "fil": conversation.salon or "prive",
         "par": "auteur" if mien else "coordination", "motif": message.motif_retrait},
    )  # fmt: skip
    await session.commit()
    return vue_message(message, ctx, None, {}, conversation.salon is None)


@routeur.post("/messages/{message_id}/epingle", summary="Épingler un message en haut du fil")
async def epingler(
    message_id: UUID,
    donnees: EpingleEntree,
    request: Request,
    ctx: Contexte = MEMBRE,
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    if ctx.role not in COORDINATION:
        raise acces.refuser("Seule la coordination épingle un message.")
    message, conversation, campagne = await message_lisible(session, ctx, message_id)
    if message.retire_le is not None:
        raise conflit("Un message retiré ne s'épingle pas.")
    if message.epingle != donnees.epingle:
        message.epingle = donnees.epingle
        acces.tracer(
            session, ctx, request, "message.epingle", "message", message.id,
            {"campagne": campagne.reference, "epingle": donnees.epingle},
        )  # fmt: skip
    await session.commit()
    return vue_message(message, ctx, None, {}, conversation.salon is None)


@routeur.get("/recherche", summary="Chercher un mot dans mes discussions")
async def rechercher(
    q: Recherche,
    campagne: Annotated[str | None, Query(max_length=20)] = None,
    ctx: Contexte = MEMBRE,
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    q = q.strip()
    if len(q) < 2:
        raise invalide("Tapez au moins deux lettres.")
    campagnes = await messagerie.campagnes_lisibles(session, ctx)
    if campagne:
        choisie = await acces.campagne(session, ctx, campagne)
        campagnes = [c for c in campagnes if c.id == choisie.id]
    lisibles = messagerie.requete_lisibles(ctx, campagnes).with_only_columns(Conversation.id)
    lignes = (
        await session.execute(
            select(MessageConversation, Conversation)
            .join(Conversation, Conversation.id == MessageConversation.conversation_id)
            .where(
                MessageConversation.conversation_id.in_(lisibles),
                messagerie.filtre_recherche(contient(q)),
            )
            .order_by(MessageConversation.envoye_le.desc())
            .limit(30)
        )
    ).all()
    par_id = {c.id: c for c in campagnes}
    return {
        "resultats": [
            {
                "message_id": m.id,
                "numero": m.numero,
                "conversation_id": c.id,
                "titre": messagerie.titre(c, ctx.compte_id),
                "campagne": par_id[c.campagne_id].reference,
                "auteur": m.auteur_nom or "Compte effacé",
                "extrait": messagerie.extrait(m),
                "envoye_le": m.envoye_le,
            }
            for m, c in lignes
        ]
    }
