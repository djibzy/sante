"""Les réglages : « Vos données », les conditions de vente, et l'état du bot Telegram."""

import logging
from datetime import timedelta

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from formation import messager, passage, reglages
from formation.config import ParametresFormation
from formation.models import GenrePromotion, JournalAudit, Promotion, Reglages
from formation.routes import GESTION, adresse_ip, parametres
from formation.schemas import EssaiBot, EtatBot, ReglagesEquipe, ReglagesPublics, SaisieReglages
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1", tags=["réglages"])
journal = logging.getLogger("formation.reglages")
# Le programme des rappels passe chaque minute.
SILENCE = timedelta(minutes=10)


async def _etat_du_bot(parametres: ParametresFormation, ligne: Reglages) -> EtatBot:
    nom, joignable = "", False
    if messager.regle(parametres):
        try:
            nom = str((await messager.le_bot(parametres)).get("nom", ""))
            joignable = bool(nom)
        except (httpx.HTTPError, messager.Refus) as exc:
            journal.warning("État du bot illisible : %s", type(exc).__name__)
    passe = ligne.rappels_passes_le
    return EtatBot(
        regle=messager.regle(parametres),
        joignable=joignable,
        nom=nom,
        rappels_passes_le=passe,
        rappels_en_marche=passe is not None and passe > passage.maintenant() - SILENCE,
    )


async def _vue(request: Request, ligne: Reglages) -> ReglagesEquipe:
    return ReglagesEquipe(
        **ReglagesPublics.model_validate(ligne).model_dump(),
        emetteur=ligne.emetteur,
        bot=await _etat_du_bot(parametres(request), ligne),
    )


@routeur.get("/reglages", summary="Responsable des données, contact, conditions de vente")
async def publics(session: AsyncSession = Depends(session_db)) -> ReglagesPublics:
    ligne = await session.get(Reglages, 1)
    return ReglagesPublics.model_validate(ligne) if ligne else ReglagesPublics()


@routeur.get("/equipe/reglages", summary="Réglages, et si les messages partent")
async def lire(
    request: Request,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ReglagesEquipe:
    ligne = await reglages.lire(session)
    await session.commit()
    return await _vue(request, ligne)


@routeur.put("/equipe/reglages", summary="Écrire les réglages")
async def ecrire(
    saisie: SaisieReglages,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ReglagesEquipe:
    ligne = await reglages.lire(session, verrou=True)
    if ligne.conditions_vente and not saisie.conditions_vente:
        en_vente = await session.scalar(
            select(Promotion.titre).where(
                Promotion.genre == GenrePromotion.PACK,
                Promotion.est_ouverte,
                Promotion.prix_fcfa > 0,
            )
        )
        if en_vente is not None:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"« {en_vente} » est en vente : ses conditions ne peuvent pas être vides",
            )
    changes = [c for c, v in saisie.model_dump().items() if getattr(ligne, c) != v]
    for champ in changes:
        setattr(ligne, champ, getattr(saisie, champ))
    journaliser(
        session,
        JournalAudit,
        action="reglages.modifies",
        acteur_id=principal.id,
        objet_type="reglages",
        details={"champs": sorted(changes)},
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return await _vue(request, ligne)


@routeur.post("/equipe/reglages/essai-telegram", summary="M'envoyer un message d'essai")
async def essayer(request: Request, principal: Principal = Depends(GESTION)) -> EssaiBot:
    reglages_service = parametres(request)
    if not messager.regle(reglages_service):
        return EssaiBot(
            recu=False,
            message="Le bot n'est pas réglé sur le serveur : aucun message ne part.",
        )
    try:
        remis = await messager.ecrire(
            reglages_service, [principal.id], "Essai de Formation : le bot vous écrit bien."
        )
    except (httpx.HTTPError, messager.Refus) as exc:
        journal.warning("Essai Telegram : %s", type(exc).__name__)
        return EssaiBot(recu=False, message="Le service qui tient le bot ne répond pas.")
    if not remis:
        return EssaiBot(
            recu=False,
            message="Votre compte n'est pas relié à Telegram : faites-le dans « Mon compte ».",
        )
    return EssaiBot(recu=True, message="Message envoyé : regardez votre Telegram.")
