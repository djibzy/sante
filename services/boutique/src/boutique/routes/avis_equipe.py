"""Avis de l'équipe sur une commande ou un devis : chacun dit s'il est favorable, et
pourquoi, avant que la gestion décide. Interne : le client ne le voit jamais."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.commandes import acces
from boutique.equipe.autorisations import Autorisation, exiger
from boutique.equipe.etats import LIBELLES_AVIS, SensAvis
from boutique.models import AvisEquipe, Commande, JournalAudit
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/admin/commandes", tags=["équipe"])
lecture = exiger(Autorisation.COMMANDES_VOIR, Autorisation.COMMANDES_AVIS)
avis_requis = exiger(Autorisation.COMMANDES_AVIS)


class NouvelAvis(BaseModel):
    sens: SensAvis
    commentaire: str = Field("", max_length=1000)


class AvisVue(BaseModel):
    id: UUID
    auteur: str
    est_le_mien: bool
    sens: SensAvis
    sens_libelle: str
    commentaire: str
    modifie_le: datetime


async def _commande_id(session: AsyncSession, reference: str) -> UUID:
    commande_id = await session.scalar(
        select(Commande.id).where(Commande.numero == acces.numero(reference))
    )
    if commande_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, acces.INTROUVABLE)
    return commande_id


async def _liste(session: AsyncSession, commande_id: UUID, moi: UUID) -> list[AvisVue]:
    tous = await session.scalars(
        select(AvisEquipe)
        .where(AvisEquipe.commande_id == commande_id)
        .order_by(AvisEquipe.modifie_le.desc())
    )
    return [
        AvisVue(
            id=a.id,
            auteur=a.auteur_nom,
            est_le_mien=a.auteur_id == moi,
            sens=SensAvis(a.sens),
            sens_libelle=LIBELLES_AVIS[SensAvis(a.sens)],
            commentaire=a.commentaire,
            modifie_le=a.modifie_le,
        )
        for a in tous
    ]


@routeur.get("/{reference}/avis-equipe", summary="Les avis de l'équipe sur la commande")
async def lister(
    reference: str,
    principal: Principal = Depends(lecture),
    session: AsyncSession = Depends(session_db),
) -> list[AvisVue]:
    return await _liste(session, await _commande_id(session, reference), principal.id)


@routeur.put("/{reference}/avis-equipe", summary="Donner ou changer mon avis sur la commande")
async def donner(
    reference: str,
    donnees: NouvelAvis,
    principal: Principal = Depends(avis_requis),
    session: AsyncSession = Depends(session_db),
) -> list[AvisVue]:
    commande_id = await _commande_id(session, reference)
    avis = await session.scalar(
        select(AvisEquipe)
        .where(AvisEquipe.commande_id == commande_id, AvisEquipe.auteur_id == principal.id)
        .with_for_update()
    )
    if avis is None:
        avis = AvisEquipe(commande_id=commande_id, auteur_id=principal.id)
        session.add(avis)
    avis.auteur_nom = principal.nom[:120] or "Équipe"
    avis.sens = donnees.sens
    avis.commentaire = donnees.commentaire.strip()
    await session.flush()
    journaliser(
        session,
        JournalAudit,
        action="commande.avis_equipe",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=reference,
        details={"sens": donnees.sens.value},
    )
    await session.commit()
    return await _liste(session, commande_id, principal.id)


@routeur.delete(
    "/{reference}/avis-equipe",
    summary="Retirer mon avis sur la commande",
)
async def retirer(
    reference: str,
    principal: Principal = Depends(avis_requis),
    session: AsyncSession = Depends(session_db),
) -> list[AvisVue]:
    commande_id = await _commande_id(session, reference)
    await session.execute(
        delete(AvisEquipe).where(
            AvisEquipe.commande_id == commande_id, AvisEquipe.auteur_id == principal.id
        )
    )
    journaliser(
        session,
        JournalAudit,
        action="commande.avis_equipe_retire",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=reference,
        details={},
    )
    await session.commit()
    return await _liste(session, commande_id, principal.id)
