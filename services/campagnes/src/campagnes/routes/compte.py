"""« Mon compte » : ce que Campagnes garde sur moi, et l'effacer.

Le compte lui-même (numéro, mot de passe) se supprime dans le service Comptes ; l'interface
appelle les deux, l'un après l'autre.
"""

from typing import Any

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, oubli
from campagnes.acces import Contexte
from campagnes.routes import conflit
from socle.db import session_db
from socle.limites import LimiteParCompte

routeur = APIRouter(prefix="/api/v1", tags=["mon compte"])


@routeur.get("/moi/donnees", summary="Toutes mes données dans Campagnes")
async def lire_mes_donnees(
    ctx: Contexte = Depends(acces.contexte_sans_exigence),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    return await oubli.donnees(session, ctx)


@routeur.get("/moi/oubli", summary="Ce que Campagnes garde sur moi, et si je peux l'effacer")
async def lire_mon_oubli(
    ctx: Contexte = Depends(acces.contexte_sans_exigence),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    return await oubli.etat(session, ctx)


@routeur.post(
    "/moi/oubli",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Effacer ma demande, mon accès et ma fiche",
    dependencies=[Depends(LimiteParCompte("oubli", nombre=5, secondes=600))],
)
async def effacer_mes_donnees(
    request: Request,
    ctx: Contexte = Depends(acces.contexte_sans_exigence),
    session: AsyncSession = Depends(session_db),
) -> None:
    motif = await oubli.blocage(session, ctx)
    if motif:
        raise conflit(motif)
    await oubli.effacer(session, ctx, request)
    await session.commit()
