"""Les packs : la vitrine, la demande d'un étudiant, et les réglages de l'équipe."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from formation import abonnements, acces, passage
from formation.models import (
    GenrePromotion,
    Inscription,
    JournalAudit,
    Promotion,
    Question,
    Serie,
    StatutInscription,
    StatutSerie,
    TypeSerie,
)
from formation.routes import GESTION, adresse_ip
from formation.routes.etudiant import exiger_notice, vue_inscription
from formation.schemas import (
    NOTICE_VERSION,
    DemandePack,
    InscriptionVue,
    ModificationPack,
    NouveauPack,
    PackVue,
    PromotionEquipe,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["packs"])


@routeur.get("/packs", summary="Packs en vente")
async def vitrine(session: AsyncSession = Depends(session_db)) -> list[PackVue]:
    packs = await session.scalars(
        select(Promotion)
        .where(Promotion.genre == GenrePromotion.PACK, Promotion.est_ouverte)
        .order_by(Promotion.cree_le)
    )
    lignes = await session.execute(
        select(
            Serie.promotion_id,
            func.count(Serie.id.distinct()).filter(Serie.type == TypeSerie.EXAMEN),
            func.count(Question.id),
            func.count(Serie.id.distinct()).filter(Serie.est_libre),
        )
        .join(Question, Question.serie_id == Serie.id)
        .where(Serie.statut == StatutSerie.PUBLIEE)
        .group_by(Serie.promotion_id)
    )
    contenu = {p: (examens, questions, extraits) for p, examens, questions, extraits in lignes}
    vues = []
    for pack in packs:
        examens, questions, extraits = contenu.get(pack.id, (0, 0, 0))
        vues.append(
            PackVue.model_validate(pack).model_copy(
                update={"examens": examens, "questions": questions, "extraits": extraits}
            )
        )
    return vues


@routeur.post(
    "/packs/{pack_id}/demande",
    status_code=status.HTTP_201_CREATED,
    summary="Demander un pack : ses extraits s'ouvrent, le reste après le paiement",
)
async def demander(
    pack_id: UUID,
    demande: DemandePack,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> InscriptionVue:
    exiger_notice(demande.accepte_notice)
    pack = await _pack(session, pack_id)
    if not pack.est_ouverte:
        raise acces.introuvable("Pack")
    deja = await session.scalar(
        select(Inscription.id).where(
            Inscription.promotion_id == pack.id, Inscription.compte_id == principal.id
        )
    )
    if deja is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Vous avez déjà demandé ce pack")
    inscription = Inscription(
        promotion=pack,
        compte_id=principal.id,
        nom=principal.nom[:120],
        pseudonyme=demande.pseudonyme,
        statut=StatutInscription.EN_ATTENTE,
        notice_version=NOTICE_VERSION,
        notice_acceptee_le=passage.maintenant(),
    )
    session.add(inscription)
    await session.commit()
    return vue_inscription(inscription)


async def _pack(session: AsyncSession, identifiant: UUID) -> Promotion:
    pack = await session.get(Promotion, identifiant)
    if pack is None or pack.genre != GenrePromotion.PACK:
        raise acces.introuvable("Pack")
    return pack


@routeur.post(
    "/equipe/packs", status_code=status.HTTP_201_CREATED, summary="Créer un pack, pas encore vendu"
)
async def creer(
    donnees: NouveauPack,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> PromotionEquipe:
    pack = Promotion(
        **donnees.model_dump(),
        genre=GenrePromotion.PACK,
        ecole="Yasal Santé",
        code=abonnements.nouveau_code(),
        est_ouverte=False,
    )
    session.add(pack)
    await session.flush()
    journaliser(
        session,
        JournalAudit,
        action="pack.cree",
        acteur_id=principal.id,
        objet_type="promotion",
        objet_id=pack.id,
        details={"prix_fcfa": pack.prix_fcfa, "duree_jours": pack.duree_jours},
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return PromotionEquipe.model_validate(pack)


@routeur.patch("/equipe/packs/{pack_id}", summary="Prix, durée, consignes, mise en vente")
async def modifier(
    pack_id: UUID,
    donnees: ModificationPack,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> PromotionEquipe:
    pack = await _pack(session, pack_id)
    changements = donnees.model_dump(exclude_none=True)
    for champ, valeur in changements.items():
        setattr(pack, champ, valeur)
    if pack.est_ouverte and pack.prix_fcfa and not pack.comment_payer:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Écrivez comment payer avant de mettre ce pack en vente"
        )
    journaliser(
        session,
        JournalAudit,
        action="pack.modifie",
        acteur_id=principal.id,
        objet_type="promotion",
        objet_id=pack.id,
        details={
            "champs": sorted(changements),
            "prix_fcfa": pack.prix_fcfa,
            "duree_jours": pack.duree_jours,
        },
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return PromotionEquipe.model_validate(pack)
