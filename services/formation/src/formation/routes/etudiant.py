"""L'étudiant : entrer dans sa promotion, voir ses inscriptions, effacer ses données."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation import passage
from formation.models import (
    Expose,
    Inscription,
    JournalAudit,
    Orateur,
    Promotion,
    Proposition,
    Serie,
    StatutInscription,
    Tentative,
)
from formation.schemas import (
    NOTICE_VERSION,
    DemandeInscription,
    InscriptionVue,
    PromotionVue,
    PropositionVue,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteParCompte
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["étudiant"])
# Un code de promotion ne se devine pas par essais.
ESSAIS_CODE = LimiteParCompte("inscription", 10, 3600)


def _vue(inscription: Inscription) -> InscriptionVue:
    acceptee = inscription.statut == StatutInscription.ACCEPTEE
    return InscriptionVue(
        id=inscription.id,
        statut=inscription.statut,
        matricule=inscription.matricule,
        pseudonyme=inscription.pseudonyme,
        promotion=PromotionVue.model_validate(inscription.promotion),
        lien_telegram=inscription.promotion.lien_telegram if acceptee else "",
    )


async def _les_miennes(session: AsyncSession, principal: Principal) -> list[Inscription]:
    return list(
        await session.scalars(
            select(Inscription)
            .options(selectinload(Inscription.promotion))
            .where(Inscription.compte_id == principal.id)
            .order_by(Inscription.cree_le)
        )
    )


@routeur.get("/inscriptions", summary="Mes inscriptions")
async def mes_inscriptions(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> list[InscriptionVue]:
    return [_vue(i) for i in await _les_miennes(session, principal)]


@routeur.post(
    "/inscriptions",
    status_code=status.HTTP_201_CREATED,
    summary="Demander à entrer dans une promotion, avec son code",
    dependencies=[Depends(ESSAIS_CODE)],
)
async def demander(
    demande: DemandeInscription,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> InscriptionVue:
    if not demande.accepte_notice:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Lisez et acceptez la notice pour vous inscrire"
        )
    promotion = await session.scalar(
        select(Promotion).where(
            Promotion.code == demande.code.upper().replace(" ", ""), Promotion.est_ouverte
        )
    )
    if promotion is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Code inconnu : vérifiez-le auprès de l'équipe"
        )
    deja = await session.scalar(
        select(Inscription.id).where(
            Inscription.promotion_id == promotion.id, Inscription.compte_id == principal.id
        )
    )
    if deja is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Vous avez déjà demandé cette promotion")
    inscription = Inscription(
        promotion=promotion,
        compte_id=principal.id,
        nom=principal.nom[:120],
        pseudonyme=demande.pseudonyme,
        statut=StatutInscription.EN_ATTENTE,
        notice_version=NOTICE_VERSION,
        notice_acceptee_le=passage.maintenant(),
    )
    session.add(inscription)
    await session.commit()
    return _vue(inscription)


@routeur.get("/moi/donnees", summary="Télécharger mes données de Formation")
async def mes_donnees(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    inscriptions = await _les_miennes(session, principal)
    lignes = await session.execute(
        select(Tentative, Serie)
        .join(Serie, Serie.id == Tentative.serie_id)
        .options(selectinload(Tentative.reponses))
        .where(Tentative.inscription_id.in_([i.id for i in inscriptions]))
        .order_by(Tentative.commencee_le)
    )
    instant = passage.maintenant()
    return {
        "inscriptions": [
            {
                **_vue(i).model_dump(mode="json"),
                "nom": i.nom,
                "demandee_le": i.cree_le.isoformat(),
                "notice_version": i.notice_version,
            }
            for i in inscriptions
        ],
        "exposes": [
            {
                "titre": e.titre,
                "prevu_le": e.prevu_le.isoformat(),
                "note": e.note,
                "appreciation": e.appreciation,
            }
            for e in await session.scalars(
                select(Expose)
                .join(Orateur, Orateur.expose_id == Expose.id)
                .where(Orateur.inscription_id.in_([i.id for i in inscriptions]))
                .order_by(Expose.prevu_le)
            )
        ],
        "questions_proposees": [
            PropositionVue.model_validate(p).model_dump(mode="json")
            for p in await session.scalars(
                select(Proposition)
                .where(Proposition.inscription_id.in_([i.id for i in inscriptions]))
                .order_by(Proposition.cree_le)
            )
        ],
        "tentatives": [
            {
                "serie": serie.titre,
                "commencee_le": essai.commencee_le.isoformat(),
                "terminee_le": essai.terminee_le.isoformat() if essai.terminee_le else None,
                "reponses_envoyees": sum(r.repondue_le is not None for r in essai.reponses),
                # Un quiz encore ouvert ne livre pas son score par ce chemin.
                "score": essai.score if passage.resultats_visibles(serie, instant) else None,
            }
            for essai, serie in lignes.all()
        ],
    }


@routeur.delete(
    "/moi/donnees", status_code=status.HTTP_204_NO_CONTENT, summary="Effacer mes données"
)
async def effacer(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> None:
    """Inscriptions, tentatives, réponses et questions proposées ; l'étudiant sort de la liste
    des orateurs. Le journal garde qu'un effacement a eu lieu."""
    await session.execute(delete(Inscription).where(Inscription.compte_id == principal.id))
    journaliser(session, JournalAudit, action="etudiant.efface", acteur_id=principal.id)
    await session.commit()
