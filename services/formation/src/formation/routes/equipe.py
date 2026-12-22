"""L'équipe : promotions et inscriptions."""

import logging
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation import abonnements, acces, staffs
from formation.messager import Refus, annoncer, dans_le_groupe
from formation.models import (
    GenrePromotion,
    Inscription,
    JournalAudit,
    Promotion,
    StatutInscription,
)
from formation.routes import EQUIPE, GESTION, adresse_ip, parametres
from formation.schemas import (
    DecisionInscription,
    InscriptionEquipe,
    ModificationPromotion,
    NouvellePromotion,
    PromotionEquipe,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/equipe", tags=["équipe"])
journal = logging.getLogger("formation.equipe")


@routeur.get("/promotions", summary="Toutes les promotions")
async def lister(
    _: Principal = Depends(EQUIPE), session: AsyncSession = Depends(session_db)
) -> list[PromotionEquipe]:
    promotions = list(await session.scalars(select(Promotion).order_by(Promotion.cree_le.desc())))
    lignes = await session.execute(
        select(Inscription.promotion_id, Inscription.statut, func.count()).group_by(
            Inscription.promotion_id, Inscription.statut
        )
    )
    nombres = {(promotion, statut): n for promotion, statut, n in lignes.all()}
    return [
        PromotionEquipe.model_validate(p).model_copy(
            update={
                "en_attente": nombres.get((p.id, StatutInscription.EN_ATTENTE), 0),
                "acceptes": nombres.get((p.id, StatutInscription.ACCEPTEE), 0),
            }
        )
        for p in promotions
    ]


@routeur.post(
    "/promotions", status_code=status.HTTP_201_CREATED, summary="Créer une promotion et son code"
)
async def creer(
    donnees: NouvellePromotion,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> PromotionEquipe:
    promotion = Promotion(
        **donnees.model_dump(),
        code=abonnements.nouveau_code(),
        est_ouverte=True,
    )
    session.add(promotion)
    await session.flush()
    journaliser(
        session,
        JournalAudit,
        action="promotion.creee",
        acteur_id=principal.id,
        objet_type="promotion",
        objet_id=promotion.id,
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return PromotionEquipe.model_validate(promotion)


@routeur.patch("/promotions/{promotion_id}", summary="Lien du groupe, ouverture des inscriptions")
async def modifier(
    promotion_id: UUID,
    donnees: ModificationPromotion,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> PromotionEquipe:
    promotion = await acces.promotion(session, promotion_id)
    if promotion.genre == GenrePromotion.PACK:
        raise HTTPException(status.HTTP_409_CONFLICT, "Un pack se règle dans ses propres réglages")
    changements = donnees.model_dump(exclude_none=True)
    for champ, valeur in changements.items():
        setattr(promotion, champ, valeur)
    journaliser(
        session,
        JournalAudit,
        action="promotion.modifiee",
        acteur_id=principal.id,
        objet_type="promotion",
        objet_id=promotion.id,
        details={"champs": sorted(changements)},
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return PromotionEquipe.model_validate(promotion)


@routeur.get("/promotions/{promotion_id}/inscriptions", summary="Étudiants d'une promotion")
async def inscriptions(
    promotion_id: UUID,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> list[InscriptionEquipe]:
    await acces.promotion(session, promotion_id)
    lignes = await session.scalars(
        select(Inscription)
        .where(Inscription.promotion_id == promotion_id)
        .order_by((Inscription.statut == StatutInscription.EN_ATTENTE).desc(), Inscription.numero)
    )
    return [InscriptionEquipe.model_validate(i) for i in lignes]


@routeur.post("/inscriptions/{inscription_id}/decision", summary="Accepter ou refuser un étudiant")
async def decider(
    inscription_id: UUID,
    decision: DecisionInscription,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> InscriptionEquipe:
    inscription = await session.scalar(
        select(Inscription)
        .options(selectinload(Inscription.promotion))
        .where(Inscription.id == inscription_id)
    )
    if inscription is None:
        raise acces.introuvable("Inscription")
    if decision.statut == StatutInscription.ACCEPTEE:
        await abonnements.verifier_place(session, inscription)
    acceptee = (
        decision.statut == StatutInscription.ACCEPTEE and inscription.statut != decision.statut
    )
    sortie = (
        decision.statut == StatutInscription.REFUSEE
        and inscription.statut == StatutInscription.ACCEPTEE
    )
    inscription.statut = decision.statut
    journaliser(
        session,
        JournalAudit,
        action="inscription.decidee",
        acteur_id=principal.id,
        objet_type="inscription",
        objet_id=inscription.id,
        details={"statut": decision.statut},
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    reglages = parametres(request)
    if acceptee:
        texte = f"Votre inscription est acceptée : votre espace est ouvert. {reglages.url_publique}"
        if inscription.promotion.lien_telegram:
            texte += f"\n\nLe groupe Telegram : {inscription.promotion.lien_telegram}"
        await annoncer(reglages, [inscription.compte_id], texte.strip())
    groupe = await staffs.groupe_de(session, inscription.promotion_id) if sortie else None
    if groupe is not None:
        try:
            compte = str(inscription.compte_id)
            await dans_le_groupe(reglages, groupe.id, "exclure", compte_id=compte)
        except (httpx.HTTPError, Refus) as exc:  # l'accès est fermé ; il reste à sortir à la main
            journal.warning("Sortie du groupe non faite : %s", type(exc).__name__)
    return InscriptionEquipe.model_validate(inscription)
