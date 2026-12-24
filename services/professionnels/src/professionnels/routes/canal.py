"""Le canal privé : les professionnels vérifiés échangent, les modérateurs veillent. Rien sur un
patient : un message qui en parle se retire, et son texte disparaît de la base."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from professionnels import acces, effectif, horloge
from professionnels.models import Message, Metier, Profil, RoleMembre
from professionnels.routes import MODERATION, parametres, tracer
from professionnels.schemas import DiscussionVue, MessageVue, SaisieMessage
from socle.db import session_db
from socle.ids import uuid7
from socle.limites import LimiteParCompte
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1", tags=["canal"])
ENVOIS = LimiteParCompte("message", 30, 3600)
PAR_PAGE = 50
Salon = Metier | Literal["general"]
Recherche = Annotated[str, Query(max_length=80)]


def _vue(message: Message, profil: Profil | None) -> MessageVue:
    auteur = message.auteur
    return MessageVue(
        id=message.id,
        auteur=auteur.nom if auteur else "Équipe Yasal Santé",
        metier=auteur.metier if auteur else "",
        equipe=auteur is None,
        texte=message.texte,
        retire=message.retire_le is not None,
        le_mien=profil is not None and message.auteur_id == profil.id,
        signale=message.signale and profil is None,
        cree_le=message.cree_le,
    )


async def _discussions(
    session: AsyncSession, racines: list[Message], profil: Profil | None
) -> list[DiscussionVue]:
    """Chaque discussion avec toutes ses réponses, dans l'ordre où elles sont venues."""
    reponses: dict[UUID, list[MessageVue]] = {m.id: [] for m in racines}
    lignes = await session.scalars(
        select(Message)
        .options(selectinload(Message.auteur))
        .where(Message.reponse_a.in_(reponses))
        .order_by(Message.id)
    )
    for reponse in lignes:
        if reponse.reponse_a is not None:
            reponses[reponse.reponse_a].append(_vue(reponse, profil))
    return [
        DiscussionVue(
            **_vue(m, profil).model_dump(),
            sujet=m.sujet,
            salon=m.salon,
            dernier_id=m.dernier_id,
            reponses=reponses[m.id],
        )
        for m in racines
    ]


async def _page(
    session: AsyncSession,
    profil: Profil | None,
    avant: UUID | None,
    salon: Salon | None,
    q: str,
) -> list[DiscussionVue]:
    """Les discussions où l'on a écrit le plus récemment d'abord."""
    requete = (
        select(Message)
        .options(selectinload(Message.auteur))
        .where(Message.reponse_a.is_(None))
        .order_by(Message.dernier_id.desc())
    )
    if avant is not None:
        requete = requete.where(Message.dernier_id < avant)
    if salon is not None:
        requete = requete.where(Message.salon == ("" if salon == "general" else salon))
    if cherche := q.strip():
        trouves = select(func.coalesce(Message.reponse_a, Message.id)).where(
            or_(
                Message.texte.icontains(cherche, autoescape=True),
                Message.sujet.icontains(cherche, autoescape=True),
            )
        )
        requete = requete.where(Message.id.in_(trouves))
    return await _discussions(session, list(await session.scalars(requete.limit(PAR_PAGE))), profil)


async def _ecrire(session: AsyncSession, saisie: SaisieMessage, profil: Profil | None) -> Message:
    """Un message, ou une réponse. Répondre à une réponse, c'est répondre à la discussion."""
    identifiant = uuid7()
    message = Message(
        id=identifiant,
        dernier_id=identifiant,
        texte=saisie.texte,
        sujet=saisie.sujet,
        salon=saisie.salon,
        auteur=profil,
    )
    if saisie.reponse_a is not None:
        cible = await session.get(Message, saisie.reponse_a)
        if cible is not None and cible.reponse_a is not None:
            cible = await session.get(Message, cible.reponse_a)
        if cible is None:
            raise acces.introuvable("Message")
        racine = await session.get(Message, cible.id, with_for_update=True)
        if racine is None:
            raise acces.introuvable("Message")
        racine.dernier_id = identifiant
        message.reponse_a, message.salon, message.sujet = racine.id, racine.salon, ""
    session.add(message)
    await session.flush()
    return message


async def _trouver(session: AsyncSession, identifiant: UUID) -> Message:
    message = await session.get(Message, identifiant, with_for_update=True)
    if message is None or message.retire_le is not None:
        raise acces.introuvable("Message")
    return message


def _retirer(message: Message) -> None:
    message.texte = message.sujet = ""
    message.signale = False
    message.retire_le = horloge.maintenant()


@routeur.get("/canal", summary="Les discussions, la dernière active d'abord")
async def lire(
    avant: UUID | None = None,
    salon: Salon | None = None,
    q: Recherche = "",
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> list[DiscussionVue]:
    return await _page(session, profil, avant, salon, q)


@routeur.post(
    "/canal",
    status_code=status.HTTP_201_CREATED,
    summary="Ouvrir une discussion, ou répondre",
    dependencies=[Depends(ENVOIS)],
)
async def ecrire(
    saisie: SaisieMessage,
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> MessageVue:
    message = await _ecrire(session, saisie, profil)
    await session.commit()
    return _vue(message, profil)


@routeur.post(
    "/canal/{message_id}/signalement",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Signaler un message aux modérateurs",
)
async def signaler(
    message_id: UUID,
    request: Request,
    _: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> None:
    message = await _trouver(session, message_id)
    deja = message.signale
    message.signale = True
    await session.commit()
    if not deja:  # ni l'auteur ni le texte dans Telegram : il parle peut-être d'un patient
        p = parametres(request)
        texte = f"Un message du canal est signalé : à lire sans attendre. {p.url_publique}"
        await effectif.prevenir(session, p, RoleMembre.MODERATION, f"{texte}/equipe/canal")


@routeur.delete(
    "/canal/{message_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer mon message",
)
async def retirer_le_mien(
    message_id: UUID,
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> None:
    message = await _trouver(session, message_id)
    if message.auteur_id != profil.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ce message n'est pas le vôtre")
    _retirer(message)
    await session.commit()


@routeur.get("/equipe/canal", summary="Le canal, vu par les modérateurs")
async def lire_equipe(
    avant: UUID | None = None,
    salon: Salon | None = None,
    q: Recherche = "",
    _: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> list[DiscussionVue]:
    return await _page(session, None, avant, salon, q)


@routeur.get("/equipe/canal/signales", summary="Les messages signalés, tous âges confondus")
async def signales(
    _: Principal = Depends(MODERATION), session: AsyncSession = Depends(session_db)
) -> list[MessageVue]:
    lignes = await session.scalars(
        select(Message)
        .options(selectinload(Message.auteur))
        .where(Message.signale)
        .order_by(Message.id.desc())
        .limit(PAR_PAGE)
    )
    return [_vue(m, None) for m in lignes]


@routeur.post(
    "/equipe/canal",
    status_code=status.HTTP_201_CREATED,
    summary="Écrire au nom de l'équipe",
)
async def ecrire_equipe(
    saisie: SaisieMessage,
    request: Request,
    principal: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> MessageVue:
    message = await _ecrire(session, saisie, None)
    tracer(session, request, principal, "message.equipe", "message", message.id)
    await session.commit()
    return _vue(message, None)


@routeur.delete(
    "/equipe/canal/{message_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer un message",
)
async def retirer(
    message_id: UUID,
    request: Request,
    principal: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> None:
    message = await _trouver(session, message_id)
    _retirer(message)
    tracer(session, request, principal, "message.retire", "message", message.id)
    await session.commit()


@routeur.post(
    "/equipe/canal/{message_id}/garde",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Garder un message signalé",
)
async def garder(
    message_id: UUID,
    request: Request,
    principal: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> None:
    message = await _trouver(session, message_id)
    message.signale = False
    tracer(session, request, principal, "message.garde", "message", message.id)
    await session.commit()
