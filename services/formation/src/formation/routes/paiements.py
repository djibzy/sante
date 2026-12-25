"""Les versements reçus, notés à la main par l'équipe : un pack s'ouvre pour sa durée, une école
règle son abonnement. Une erreur s'annule ; rien ne s'efface."""

from datetime import datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager, selectinload

from formation import abonnements, acces, passage
from formation.messager import annoncer
from formation.models import (
    Abonnement,
    DeclarationPaiement,
    GenrePromotion,
    Inscription,
    JournalAudit,
    MoyenPaiement,
    Paiement,
    StatutDeclaration,
    StatutInscription,
)
from formation.routes import GESTION, adresse_ip, parametres
from formation.schemas import (
    DecisionDeclaration,
    DeclarationEquipe,
    DeclarationVue,
    InscriptionEquipe,
    NouveauPaiement,
    PaiementVue,
)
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
    return await _crediter(session, request, principal, inscription, donnees)


async def _crediter(
    session: AsyncSession,
    request: Request,
    principal: Principal,
    inscription: Inscription,
    donnees: NouveauPaiement,
) -> InscriptionEquipe:
    """Le paiement est noté, l'accès s'ouvre ou se prolonge, l'ami qui a invité est remercié."""
    pack = inscription.promotion
    if pack.genre != GenrePromotion.PACK or pack.duree_jours is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Une classe ne se paie pas par étudiant")
    instant = passage.maintenant()
    parrain = await _parrain_a_remercier(session, inscription, donnees)
    jours = pack.duree_jours + (pack.jours_parrainage if parrain else 0)
    await _enregistrer(
        session,
        request,
        principal,
        Paiement(
            **donnees.model_dump(),
            inscription_id=inscription.id,
            promotion_id=pack.id,
            jours=jours,
            enregistre_le=instant,
        ),
    )
    _prolonger(inscription, instant, jours)
    inscription.statut = StatutInscription.ACCEPTEE
    inscription.code_parrain = inscription.code_parrain or abonnements.nouveau_code()
    if parrain is not None:
        inscription.parrainage_compte_le = instant
        cadeau = Paiement(
            montant_fcfa=0,
            moyen=MoyenPaiement.OFFERT,
            reference=f"Parrainage {inscription.matricule}",
            inscription_id=parrain.id,
            promotion_id=pack.id,
            jours=pack.jours_parrainage,
            enregistre_le=instant,
        )
        await _enregistrer(session, request, principal, cadeau)
        _prolonger(parrain, instant, pack.jours_parrainage)
    await session.commit()
    reglages = parametres(request)
    texte = (
        f"Paiement reçu : « {pack.titre} » est ouvert jusqu'au "
        f"{inscription.expire_le:%d/%m/%Y}. {reglages.url_publique}"
    )
    await annoncer(reglages, [inscription.compte_id], texte.strip())
    if parrain is not None:
        merci = (
            f"Votre ami a pris « {pack.titre} » : vous gagnez {pack.jours_parrainage} jours, "
            f"jusqu'au {parrain.expire_le:%d/%m/%Y}. {reglages.url_publique}"
        )
        await annoncer(reglages, [parrain.compte_id], merci.strip())
    return InscriptionEquipe.model_validate(inscription)


def _prolonger(inscription: Inscription, instant: datetime, jours: int) -> None:
    depart = max(instant, inscription.expire_le or instant)
    inscription.expire_le = depart + timedelta(days=jours)


async def _parrain_a_remercier(
    session: AsyncSession, inscription: Inscription, donnees: NouveauPaiement
) -> Inscription | None:
    """Au premier vrai paiement du filleul, et une seule fois. Un accès offert ne rapporte rien ;
    un parrain dont l'accès a été retiré non plus."""
    if (
        inscription.parrain_id is None
        or inscription.parrainage_compte_le is not None
        or donnees.moyen == MoyenPaiement.OFFERT
        or not inscription.promotion.jours_parrainage
    ):
        return None
    parrain = await _inscription(session, inscription.parrain_id)
    return parrain if parrain.statut == StatutInscription.ACCEPTEE else None


@routeur.get("/promotions/{promotion_id}/declarations", summary="Paiements déclarés, à vérifier")
async def declarations(
    promotion_id: UUID,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> list[DeclarationEquipe]:
    lignes = await session.scalars(
        select(DeclarationPaiement)
        .join(DeclarationPaiement.inscription)
        .options(contains_eager(DeclarationPaiement.inscription))
        .where(
            Inscription.promotion_id == promotion_id,
            DeclarationPaiement.statut == StatutDeclaration.EN_ATTENTE,
        )
        .order_by(DeclarationPaiement.declaree_le)
    )
    return [
        DeclarationEquipe(
            **DeclarationVue.model_validate(d).model_dump(),
            inscription_id=d.inscription_id,
            nom=d.inscription.nom,
        )
        for d in lignes
    ]


@routeur.post("/declarations/{declaration_id}/decision", summary="Argent reçu, ou non")
async def trancher(
    declaration_id: UUID,
    decision: DecisionDeclaration,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> InscriptionEquipe:
    """Confirmée, elle devient un paiement au prix du pack. À vérifier d'abord sur le téléphone où
    l'argent arrive : la référence donnée par l'étudiant ne prouve rien."""
    declaration = await session.scalar(
        select(DeclarationPaiement)
        .where(DeclarationPaiement.id == declaration_id)
        .with_for_update()
    )
    if declaration is None:
        raise acces.introuvable("Déclaration")
    if declaration.statut != StatutDeclaration.EN_ATTENTE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette déclaration est déjà traitée")
    inscription = await _inscription(session, declaration.inscription_id)
    declaration.statut = (
        StatutDeclaration.CONFIRMEE if decision.confirmee else StatutDeclaration.REFUSEE
    )
    declaration.motif = "" if decision.confirmee else decision.motif
    journaliser(
        session,
        JournalAudit,
        action="declaration.decidee",
        acteur_id=principal.id,
        objet_type="declaration",
        objet_id=declaration.id,
        details={"statut": declaration.statut},
        adresse_ip=adresse_ip(request),
    )
    if decision.confirmee:
        prix = inscription.promotion.prix_fcfa or 0
        if prix == 0:
            raise HTTPException(status.HTTP_409_CONFLICT, "Ce pack est gratuit")
        paiement = NouveauPaiement(
            montant_fcfa=prix,
            moyen=MoyenPaiement(declaration.moyen),
            reference=declaration.reference,
        )
        return await _crediter(session, request, principal, inscription, paiement)
    await session.commit()
    reglages = parametres(request)
    texte = (
        f"Votre paiement pour « {inscription.promotion.titre} » n'a pas été retrouvé : "
        f"{decision.motif} {reglages.url_publique}"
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
