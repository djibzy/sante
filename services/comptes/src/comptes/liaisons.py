"""Relier une conversation Telegram à un compte : une conversation par compte, et l'inverse."""

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from comptes import numero
from comptes.models import LiaisonTelegram, Utilisateur


async def poser(
    session: AsyncSession,
    utilisateur: Utilisateur,
    chat_id: int,
    nom_telegram: str,
    *,
    telephone: str | None = None,
) -> LiaisonTelegram:
    """La conversation passe à ce compte, qui quitte la précédente. Le numéro de ce Telegram, s'il
    est connu ou vient d'être donné, suit la conversation."""
    connu = await session.scalar(
        select(LiaisonTelegram.telephone).where(LiaisonTelegram.chat_id == chat_id)
    )
    await session.execute(
        delete(LiaisonTelegram).where(
            (LiaisonTelegram.chat_id == chat_id)
            | (LiaisonTelegram.utilisateur_id == utilisateur.id)
        )
    )
    await session.flush()
    liaison = LiaisonTelegram(
        utilisateur_id=utilisateur.id, chat_id=chat_id, nom_telegram=nom_telegram
    )
    session.add(liaison)
    await session.flush()
    if a_noter := telephone or connu:
        await numero.noter_celui_du_telegram(session, liaison, a_noter)
    return liaison
