"""Le bilan d'une campagne, pour le pilotage : à l'écran et en tableur."""

from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, bilans
from campagnes.acces import Contexte
from campagnes.routes import PILOTE
from socle.db import session_db
from socle.tableurs import en_csv

routeur = APIRouter(prefix="/api/v1", tags=["bilan"])


@routeur.get("/campagnes/{reference}/bilan", summary="Bilan : prévu, déclaré, relu")
async def bilan(
    reference: str,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    return await bilans.lire(session, await acces.campagne(session, ctx, reference))


@routeur.get("/campagnes/{reference}/bilan.csv", summary="Le bilan digital en tableur")
async def bilan_csv(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> Response:
    campagne = await acces.campagne(session, ctx, reference)
    donnees = await bilans.lire(session, campagne)
    lignes = [
        (
            ligne["nom_reseau"],
            ligne["nom_format"],
            ligne["libelle"],
            ligne["cible"],
            ligne["declare"]["affichage"],
            ligne["declare"]["parts"],
            ligne["relu"]["affichage"],
            ligne["relu"]["parts"],
        )
        for ligne in donnees["digital"]["lignes"]
    ]
    acces.tracer(session, ctx, request, "bilan.exporte", "campagne", campagne.reference)
    await session.commit()
    contenu = en_csv(
        ("Réseau", "Format", "Compteur", "Cible", "Déclaré", "Relevés", "Relu", "Relevés relus"),
        lignes,
    )
    return Response(
        contenu,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="bilan-{campagne.reference}.csv"'},
    )
