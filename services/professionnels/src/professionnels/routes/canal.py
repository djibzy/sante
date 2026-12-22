"""Le canal privé : les professionnels vérifiés échangent, les modérateurs veillent. Rien sur un
patient : un message qui en parle se retire, et son texte disparaît de la base."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from professionnels import acces, horloge
from professionnels.models import Message, Profil
from professionnels.routes import MODERATION, tracer
from professionnels.schemas import MessageVue, SaisieMessage
from socle.db import session_db
from socle.limites import LimiteParCompte
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1", tags=["canal"])
ENVOIS = LimiteParCompte("message", 30, 3600)
PAR_PAGE = 50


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


async def _page(
    session: AsyncSession, avant: UUID | None, profil: Profil | None
) -> list[MessageVue]:
    """Les plus récents d'abord ; les identifiants (UUID v7) suivent l'ordre d'écriture."""
    requete = select(Message).options(selectinload(Message.auteur)).order_by(Message.id.desc())
    if avant is not None:
        requete = requete.where(Message.id < avant)
    return [_vue(m, profil) for m in await session.scalars(requete.limit(PAR_PAGE))]


async def _trouver(session: AsyncSession, identifiant: UUID) -> Message:
    message = await session.get(Message, identifiant, with_for_update=True)
    if message is None or message.retire_le is not None:
        raise acces.introuvable("Message")
    return message


def _retirer(message: Message) -> None:
    message.texte = ""
    message.signale = False
    message.retire_le = horloge.maintenant()


@routeur.get("/canal", summary="Les messages, du plus récent au plus ancien")
async def lire(
    avant: UUID | None = None,
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> list[MessageVue]:
    return await _page(session, avant, profil)


@routeur.post(
    "/canal",
    status_code=status.HTTP_201_CREATED,
    summary="Écrire",
    dependencies=[Depends(ENVOIS)],
)
async def ecrire(
    saisie: SaisieMessage,
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> MessageVue:
    message = Message(texte=saisie.texte, auteur=profil)
    session.add(message)
    await session.commit()
    return _vue(message, profil)


@routeur.post(
    "/canal/{message_id}/signalement",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Signaler un message aux modérateurs",
)
async def signaler(
    message_id: UUID,
    _: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> None:
    message = await _trouver(session, message_id)
    message.signale = True
    await session.commit()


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
    _: Principal = Depends(MODERATION),
    session: AsyncSession = Depends(session_db),
) -> list[MessageVue]:
    return await _page(session, avant, None)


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
    message = Message(texte=saisie.texte, auteur=None)
    session.add(message)
    await session.flush()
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
