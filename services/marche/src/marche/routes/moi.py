"""Mes données dans le marché : les télécharger, les faire oublier."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from marche import donnees, photos
from marche.models import JournalAudit
from marche.routes import parametres
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1/moi", tags=["mes données"])


class EtatOubli(BaseModel):
    possible: bool
    motif: str


@routeur.get("/donnees", summary="Télécharger mes données")
async def mes_donnees(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    return await donnees.exporter(session, principal.id)


@routeur.get("/oubli", summary="Mes données peuvent-elles être effacées ?")
async def etat(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> EtatOubli:
    motif = await donnees.empechement(session, principal.id)
    return EtatOubli(possible=not motif, motif=motif)


@routeur.post("/oubli", status_code=status.HTTP_204_NO_CONTENT, summary="Effacer mes données")
async def oublier(
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> None:
    if motif := await donnees.empechement(session, principal.id):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Effacement impossible : {motif}")
    fichiers = await donnees.oublier(session, principal.id)
    journaliser(session, JournalAudit, action="compte.oublie", acteur_id=principal.id)
    await session.commit()
    for fichier in fichiers:
        photos.supprimer(fichier, parametres(request))
