"""« Mon compte » : relier son compte au bot Telegram, voir la liaison, la défaire.

Voir comptes.telegram pour le parcours complet.
"""

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from comptes import codes
from comptes import telegram as bot
from comptes.config import ROLES_EQUIPE
from comptes.models import JournalAudit, LiaisonTelegram, Utilisateur
from comptes.routes.auth import _emettre_jetons, _ip, _parametres
from comptes.schemas import Jetons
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
    sms: bool = False  # un code peut-il partir par SMS ? Sinon l'écran ne le promet pas


class MiniApp(BaseModel):
    """Les données signées par Telegram que la mini-app reçoit à son ouverture (initData)."""

    init_data: str = Field(min_length=1, max_length=4096)
    appareil: str | None = Field(default=None, max_length=120)


NON_RELIE = {
    "code": "non_relie",
    "message": "Ce Telegram n'est relié à aucun compte. Connectez-vous, ou achetez sans compte.",
}
CONNEXION_REQUISE = {
    "code": "connexion_requise",
    "message": "Ce compte se connecte avec son mot de passe (et son second code).",
}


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
        sms=codes.sms_en_place(request.app),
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


def _utilisateur_telegram(request: Request, donnees: MiniApp) -> dict[str, Any]:
    p = _parametres(request)
    utilisateur = bot.verifier_init_data(
        p.telegram_jeton.get_secret_value(), donnees.init_data, p.telegram_mini_app_secondes
    )
    if utilisateur is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Ouvrez cette page depuis le bot Telegram, puis réessayez.",
        )
    return utilisateur


@routeur.post(
    "/mini-app",
    summary="Ouvrir une session depuis la mini-app Telegram (compte relié au bot)",
    dependencies=[Depends(LimiteDebit("connexion", nombre=200, secondes=600))],
)
async def connexion_mini_app(
    donnees: MiniApp,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(session_db),
) -> Jetons:
    """La conversation privée avec le bot porte le numéro de l'utilisateur Telegram : un compte
    relié s'ouvre donc sans mot de passe. Pas un compte de l'équipe, ni un compte protégé par un
    second code : ceux-là passent par la connexion habituelle."""
    tg = _utilisateur_telegram(request, donnees)
    liaison = await session.scalar(
        select(LiaisonTelegram).where(LiaisonTelegram.chat_id == tg["id"])
    )
    if liaison is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NON_RELIE)
    utilisateur = await session.get(Utilisateur, liaison.utilisateur_id, with_for_update=True)
    if utilisateur is None or not utilisateur.est_actif:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NON_RELIE)
    if utilisateur.second_facteur_actif or set(utilisateur.roles) & ROLES_EQUIPE:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, CONNEXION_REQUISE)
    utilisateur.derniere_connexion = datetime.now(UTC)
    journaliser(
        session,
        JournalAudit,
        action="connexion.telegram",
        acteur_id=utilisateur.id,
        objet_type="utilisateur",
        objet_id=utilisateur.id,
        adresse_ip=_ip(request),
    )
    jetons, _ = await _emettre_jetons(
        request, response, session, utilisateur, donnees.appareil or "Telegram"
    )
    await session.commit()
    return jetons


@routeur.post(
    "/mini-app/liaison",
    summary="Relier mon compte au Telegram qui a ouvert la mini-app",
    dependencies=[Depends(LimiteDebit("telegram", nombre=10, secondes=600))],
)
async def lier_depuis_la_mini_app(
    donnees: MiniApp,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> EtatTelegram:
    """Connectée dans la mini-app, la personne relie ce Telegram à son compte sans lien à
    ouvrir : la signature de Telegram prouve le Telegram, la session prouve le compte."""
    tg = _utilisateur_telegram(request, donnees)
    utilisateur = await _compte(session, principal)
    chat_id = int(str(tg["id"]))
    await session.execute(
        delete(LiaisonTelegram).where(
            (LiaisonTelegram.chat_id == chat_id)
            | (LiaisonTelegram.utilisateur_id == utilisateur.id)
        )
    )
    await session.flush()
    session.add(
        LiaisonTelegram(
            utilisateur_id=utilisateur.id, chat_id=chat_id, nom_telegram=bot.nom_affiche(tg)
        )
    )
    journaliser(
        session,
        JournalAudit,
        action="telegram.relie",
        acteur_id=utilisateur.id,
        objet_type="utilisateur",
        objet_id=utilisateur.id,
        details={"depuis": "mini-app"},
        adresse_ip=_ip(request),
    )
    await session.commit()
    return await etat(request, principal, session)
