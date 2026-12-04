"""« Mon compte » : relier son compte au bot Telegram, voir la liaison, la défaire.

Voir comptes.telegram pour le parcours complet.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from comptes import codes
from comptes import telegram as bot
from comptes.models import JournalAudit, LiaisonTelegram, Utilisateur
from comptes.routes.auth import _ip, _parametres
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteDebit
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1/auth/telegram", tags=["telegram"])

BOT_ABSENT = "Le bot Telegram n'est pas encore installé sur ce site."


class EtatTelegram(BaseModel):
    disponible: bool
    bot: str | None = None
    relie: bool = False
    nom_telegram: str | None = None
    relie_le: datetime | None = None


class LienLiaison(BaseModel):
    lien: str
    expire_dans_minutes: int


async def _compte(session: AsyncSession, principal: Principal) -> Utilisateur:
    utilisateur = await session.get(Utilisateur, principal.id, with_for_update=True)
    if utilisateur is None or not utilisateur.est_actif:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Compte introuvable")
    return utilisateur


@routeur.get("", summary="Mon compte est-il relié à Telegram ?")
async def etat(
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> EtatTelegram:
    p = _parametres(request)
    liaison = await session.scalar(
        select(LiaisonTelegram).where(LiaisonTelegram.utilisateur_id == principal.id)
    )
    return EtatTelegram(
        disponible=p.telegram_actif,
        bot=p.telegram_bot or None,
        relie=liaison is not None,
        nom_telegram=liaison.nom_telegram if liaison else None,
        relie_le=liaison.relie_le if liaison else None,
    )


@routeur.post(
    "/liaison",
    summary="Obtenir le lien qui relie mon compte au bot Telegram",
    dependencies=[Depends(LimiteDebit("telegram", nombre=10, secondes=600))],
)
async def lien(
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> LienLiaison:
    p = _parametres(request)
    if not p.telegram_actif:
        raise HTTPException(status.HTTP_409_CONFLICT, BOT_ABSENT)
    utilisateur = await _compte(session, principal)
    code = await codes.creer(
        session, utilisateur, "telegram", p, validite_minutes=p.telegram_liaison_minutes
    )
    if code is None:
        await session.rollback()
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Trop de liens demandés en une heure. Réessayez plus tard.",
        )
    journaliser(
        session,
        JournalAudit,
        action="telegram.lien_demande",
        acteur_id=utilisateur.id,
        objet_type="utilisateur",
        objet_id=utilisateur.id,
        adresse_ip=_ip(request),
    )
    await session.commit()
    return LienLiaison(
        lien=bot.lien_liaison(p, utilisateur.id, code),
        expire_dans_minutes=p.telegram_liaison_minutes,
    )


@routeur.delete("", status_code=status.HTTP_204_NO_CONTENT, summary="Délier mon compte de Telegram")
async def delier(
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Response:
    liaison = await session.scalar(
        select(LiaisonTelegram).where(LiaisonTelegram.utilisateur_id == principal.id)
    )
    if liaison is not None:
        await session.delete(liaison)
        journaliser(
            session,
            JournalAudit,
            action="telegram.delie",
            acteur_id=principal.id,
            objet_type="utilisateur",
            objet_id=principal.id,
            adresse_ip=_ip(request),
        )
        await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
