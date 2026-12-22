"""Les versements reçus, notés à la main par l'équipe : un pack s'ouvre pour sa durée, une école
règle son abonnement. Une erreur s'annule ; rien ne s'efface."""

from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation import acces, passage
from formation.messager import annoncer
from formation.models import (
    Abonnement,
    GenrePromotion,
    Inscription,
    JournalAudit,
    Paiement,
    StatutInscription,
)
from formation.routes import GESTION, adresse_ip, parametres
from formation.schemas import InscriptionEquipe, NouveauPaiement, PaiementVue
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/equipe", tags=["paiements"])


async def _enregistrer(
    session: AsyncSession, request: Request, principal: Principal, paiement: Paiement
) -> None:
    session.add(paiement)
    try:
        await session.flush()
    except IntegrityError as exc:
        if "uq_paiements_reference" not in str(exc.orig):
            raise
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Cette référence de paiement est déjà enregistrée"
        ) from None
    _tracer(session, request, principal, "paiement.enregistre", paiement)


def _tracer(
    session: AsyncSession, request: Request, principal: Principal, action: str, paiement: Paiement
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type="paiement",
        objet_id=paiement.id,
        details={"montant_fcfa": paiement.montant_fcfa, "moyen": paiement.moyen},
        adresse_ip=adresse_ip(request),
    )


async def _inscription(session: AsyncSession, identifiant: UUID) -> Inscription:
    trouvee = await session.scalar(
        select(Inscription)
        .options(selectinload(Inscription.promotion))
        .where(Inscription.id == identifiant)
        .with_for_update(of=Inscription)
        .execution_options(populate_existing=True)
    )
    if trouvee is None:
        raise acces.introuvable("Inscription")
    return trouvee


@routeur.get("/promotions/{promotion_id}/paiements", summary="Paiements d'un pack")
async def lister(
    promotion_id: UUID,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> list[PaiementVue]:
    await acces.promotion(session, promotion_id)
    lignes = await session.scalars(
        select(Paiement)
        .where(Paiement.promotion_id == promotion_id)
        .order_by(Paiement.enregistre_le.desc(), Paiement.id.desc())
    )
    return [PaiementVue.model_validate(p) for p in lignes]


@routeur.post(
    "/inscriptions/{inscription_id}/paiements",
    status_code=status.HTTP_201_CREATED,
    summary="Noter un paiement : l'accès s'ouvre, ou se prolonge",
)
async def payer_pack(
    inscription_id: UUID,
    donnees: NouveauPaiement,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> InscriptionEquipe:
    inscription = await _inscription(session, inscription_id)
    pack = inscription.promotion
    if pack.genre != GenrePromotion.PACK or pack.duree_jours is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Une classe ne se paie pas par étudiant")
    instant = passage.maintenant()
    await _enregistrer(
        session,
        request,
        principal,
        Paiement(
            **donnees.model_dump(),
            inscription_id=inscription.id,
            promotion_id=pack.id,
            jours=pack.duree_jours,
            enregistre_le=instant,
        ),
    )
    depart = max(instant, inscription.expire_le or instant)
    inscription.expire_le = depart + timedelta(days=pack.duree_jours)
    inscription.statut = StatutInscription.ACCEPTEE
    await session.commit()
    reglages = parametres(request)
    texte = (
        f"Paiement reçu : « {pack.titre} » est ouvert jusqu'au "
        f"{inscription.expire_le:%d/%m/%Y}. {reglages.url_publique}"
    )
    await annoncer(reglages, [inscription.compte_id], texte.strip())
    return InscriptionEquipe.model_validate(inscription)


@routeur.post(
    "/abonnements/{abonnement_id}/paiements",
    status_code=status.HTTP_201_CREATED,
    summary="Noter un versement d'école",
)
async def payer_abonnement(
    abonnement_id: UUID,
    donnees: NouveauPaiement,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> PaiementVue:
    if await session.get(Abonnement, abonnement_id) is None:
        raise acces.introuvable("Abonnement")
    paiement = Paiement(
        **donnees.model_dump(),
        abonnement_id=abonnement_id,
        jours=0,
        enregistre_le=passage.maintenant(),
    )
    await _enregistrer(session, request, principal, paiement)
    await session.commit()
    return PaiementVue.model_validate(paiement)


@routeur.post("/paiements/{paiement_id}/annulation", summary="Annuler un paiement noté par erreur")
async def annuler(
    paiement_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> PaiementVue:
    """Pour un pack, les jours donnés sont repris ; sans autre paiement, l'accès se referme."""
    paiement = await session.scalar(
        select(Paiement).where(Paiement.id == paiement_id).with_for_update()
    )
    if paiement is None:
        raise acces.introuvable("Paiement")
    if paiement.annule_le is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ce paiement est déjà annulé")
    paiement.annule_le = passage.maintenant()
    if paiement.inscription_id is not None:
        inscription = await _inscription(session, paiement.inscription_id)
        await session.flush()
        restants = await session.scalar(
            select(func.count())
            .select_from(Paiement)
            .where(Paiement.inscription_id == inscription.id, Paiement.annule_le.is_(None))
        )
        if not restants:
            inscription.expire_le = None
            if inscription.statut == StatutInscription.ACCEPTEE:
                inscription.statut = StatutInscription.EN_ATTENTE
        elif inscription.expire_le is not None:
            inscription.expire_le -= timedelta(days=paiement.jours)
    _tracer(session, request, principal, "paiement.annule", paiement)
    await session.commit()
    return PaiementVue.model_validate(paiement)
