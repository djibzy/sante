"""Les questions proposées par les étudiants. Retenue, une question entre dans un brouillon, dont
la relecture par le professionnel de santé est alors à refaire."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from formation import acces
from formation.models import (
    Inscription,
    JournalAudit,
    Proposition,
    Question,
    StatutProposition,
    StatutSerie,
)
from formation.routes import GESTION, adresse_ip
from formation.schemas import (
    DecisionProposition,
    PropositionEquipe,
    PropositionVue,
    QuestionSaisie,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["questions proposées"])
EN_ATTENTE_MAX = 10
QUESTIONS_MAX = 100
DEJA_VUES_MAX = 200


def _pour_equipe(proposition: Proposition) -> PropositionEquipe:
    return PropositionEquipe(
        **PropositionVue.model_validate(proposition).model_dump(),
        pseudonyme=proposition.inscription.pseudonyme,
    )


@routeur.get("/promotions/{promotion_id}/propositions", summary="Mes questions proposées")
async def les_miennes(
    promotion_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> list[PropositionVue]:
    moi = await acces.membre(session, promotion_id, principal.id)
    lignes = await session.scalars(
        select(Proposition)
        .where(Proposition.inscription_id == moi.id)
        .order_by(Proposition.cree_le.desc(), Proposition.id.desc())
    )
    return [PropositionVue.model_validate(p) for p in lignes]


@routeur.post(
    "/promotions/{promotion_id}/propositions",
    status_code=status.HTTP_201_CREATED,
    summary="Proposer une question",
)
async def proposer(
    promotion_id: UUID,
    question: QuestionSaisie,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> PropositionVue:
    moi = await acces.membre(session, promotion_id, principal.id)
    await session.refresh(moi, with_for_update=True)  # deux envois ne passent pas la limite
    en_attente = await session.scalar(
        select(func.count())
        .select_from(Proposition)
        .where(
            Proposition.inscription_id == moi.id,
            Proposition.statut == StatutProposition.EN_ATTENTE,
        )
    )
    if (en_attente or 0) >= EN_ATTENTE_MAX:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Vous avez déjà {EN_ATTENTE_MAX} questions en attente : l'équipe va les lire",
        )
    proposition = Proposition(
        inscription_id=moi.id, statut=StatutProposition.EN_ATTENTE, **question.model_dump()
    )
    session.add(proposition)
    await session.commit()
    return PropositionVue.model_validate(proposition)


@routeur.get(
    "/equipe/promotions/{promotion_id}/propositions", summary="Questions à trier, ou déjà vues"
)
async def a_trier(
    promotion_id: UUID,
    deja_vues: bool = False,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> list[PropositionEquipe]:
    await acces.promotion(session, promotion_id)
    ordre = (
        (Proposition.modifie_le.desc(), Proposition.id.desc())
        if deja_vues
        else (Proposition.cree_le.asc(), Proposition.id.asc())
    )
    lignes = await session.scalars(
        select(Proposition)
        .join(Proposition.inscription)
        .options(contains_eager(Proposition.inscription))
        .where(
            Inscription.promotion_id == promotion_id,
            (Proposition.statut != StatutProposition.EN_ATTENTE)
            if deja_vues
            else (Proposition.statut == StatutProposition.EN_ATTENTE),
        )
        .order_by(*ordre)
        .limit(DEJA_VUES_MAX if deja_vues else None)
    )
    return [_pour_equipe(p) for p in lignes]


@routeur.post("/equipe/propositions/{proposition_id}/decision", summary="Retenir ou refuser")
async def decider(
    proposition_id: UUID,
    decision: DecisionProposition,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> PropositionEquipe:
    proposition = await session.scalar(
        select(Proposition)
        .join(Proposition.inscription)
        .options(contains_eager(Proposition.inscription))
        .where(Proposition.id == proposition_id)
        .with_for_update(of=Proposition)
    )
    if proposition is None:
        raise acces.introuvable("Question")
    if proposition.statut != StatutProposition.EN_ATTENTE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette question est déjà triée")
    if decision.statut == StatutProposition.RETENUE and decision.serie_id:
        serie = await acces.serie(session, decision.serie_id, verrou=True)
        if serie.promotion_id != proposition.inscription.promotion_id:
            raise acces.introuvable("Série")
        if serie.statut == StatutSerie.PUBLIEE:
            raise HTTPException(status.HTTP_409_CONFLICT, "Une série publiée ne se modifie plus")
        if len(serie.questions) >= QUESTIONS_MAX:
            raise HTTPException(status.HTTP_409_CONFLICT, "Cette série est pleine")
        serie.questions.append(
            Question(
                rang=max((q.rang for q in serie.questions), default=0) + 1,
                enonce=proposition.enonce,
                choix=proposition.choix,
                bonnes=proposition.bonnes,
                explication=proposition.explication,
            )
        )
        serie.statut, serie.relue_par, serie.relue_le = StatutSerie.BROUILLON, "", None
    proposition.statut = decision.statut
    proposition.motif = decision.motif if decision.statut == StatutProposition.REFUSEE else ""
    journaliser(
        session,
        JournalAudit,
        action="proposition.decidee",
        acteur_id=principal.id,
        objet_type="proposition",
        objet_id=proposition.id,
        details={"statut": decision.statut},
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return _pour_equipe(proposition)
