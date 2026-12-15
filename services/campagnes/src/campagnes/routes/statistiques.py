"""Les statistiques des chaînes : la direction voit chaque chaîne de la campagne (YASAL et ses
partenaires) ; un partenaire ne voit que la sienne, quoi qu'il demande."""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, horloge, statistiques
from campagnes.acces import Contexte
from campagnes.models import PlanDigital, Structure
from campagnes.referentiel import PILOTAGE, Role
from campagnes.routes import introuvable
from campagnes.routes.bibliotheque import CHAINE_YASAL
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["statistiques"])
LISENT = acces.exiger(*PILOTAGE, Role.PARTENAIRE)
YASAL = "yasal"


@routeur.get(
    "/campagnes/{reference}/statistiques", summary="Les statistiques d'une chaîne sur une période"
)
async def statistiques_de_chaine(
    reference: str,
    chaine: Annotated[str, Query(max_length=40)] = YASAL,
    jours: Annotated[int, Query(ge=1, le=90)] = 28,
    ctx: Contexte = Depends(LISENT),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    if jours not in statistiques.PERIODES:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Période attendue : 7, 28 ou 90 jours."
        )
    campagne = await acces.campagne(session, ctx, reference)
    structure_id: UUID | None
    if ctx.role == Role.PARTENAIRE:
        if ctx.structure_id is None:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Votre accès n'est rattaché à aucune structure."
            )
        structure_id = ctx.structure_id
    elif chaine == YASAL:
        structure_id = None
    else:
        try:
            structure_id = UUID(chaine)
        except ValueError:
            raise introuvable("Chaîne inconnue") from None

    # Les chaînes de la campagne : YASAL, puis chaque structure qui y a publié une mission.
    publiantes = set(
        await session.scalars(
            select(PlanDigital.structure_id)
            .where(PlanDigital.campagne_id == campagne.id, PlanDigital.structure_id.is_not(None))
            .distinct()
        )
    )
    if structure_id is not None and structure_id not in publiantes:
        if ctx.role != Role.PARTENAIRE:
            raise introuvable("Chaîne inconnue")
        publiantes.add(structure_id)  # sa chaîne, même avant sa première mission
    noms = {
        s.id: s.nom
        for s in await session.scalars(select(Structure).where(Structure.id.in_(publiantes)))
    }
    if structure_id is not None and structure_id not in noms:
        raise introuvable("Chaîne inconnue")
    chaines: list[dict[str, Any]]
    if ctx.role == Role.PARTENAIRE:
        chaines = [{"id": structure_id, "nom": noms[structure_id]}] if structure_id else []
    else:
        chaines = [{"id": None, "nom": CHAINE_YASAL}] + sorted(
            ({"id": i, "nom": n} for i, n in noms.items()), key=lambda c: str(c["nom"])
        )

    debut, fin = statistiques.bornes(jours, horloge.aujourd_hui())
    return {
        "campagne": {"reference": campagne.reference, "nom": campagne.nom},
        "chaine": {
            "id": structure_id,
            "nom": noms[structure_id] if structure_id else CHAINE_YASAL,
        },
        "chaines": chaines,
        "jours": jours,
        "periodes": list(statistiques.PERIODES),
        **await statistiques.chaine(session, campagne, structure_id, debut, fin),
    }
