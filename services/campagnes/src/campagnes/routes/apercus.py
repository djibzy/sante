"""Aperçus : le propriétaire et la direction voient une campagne comme la voient un bénévole et un
partenaire, sans changer de compte. Lecture seule : rien n'est choisi, déclaré ni enregistré.

L'aperçu rend les mêmes données que l'espace réel (`espaces`, `fichiers`), calculées par les mêmes
fonctions : ce que l'on voit ici est ce que le bénévole ou le partenaire reçoit, ni plus ni moins.
Le bénévole de l'aperçu n'a encore pris aucune mission ; le partenaire est celui d'une structure
choisie parmi les partenariats de la campagne, ou un partenaire sans partenariat consigné.
"""

from dataclasses import replace
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, horloge
from campagnes.acces import Contexte
from campagnes.models import Partenariat, Structure
from campagnes.referentiel import FERMEES, Cycle, Role
from campagnes.routes import PILOTE, introuvable, parametres
from campagnes.routes.espaces import RECENT, digital_de_la_campagne, partenaire_de_la_campagne
from campagnes.routes.fichiers import supports_de_la_campagne
from campagnes.schemas import AVERTISSEMENT
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["aperçus"])


@routeur.get(
    "/campagnes/{reference}/apercu/benevole",
    summary="La campagne telle que la voit un bénévole (lecture seule)",
)
async def apercu_benevole(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    depuis = horloge.aujourd_hui() - RECENT
    digital = await digital_de_la_campagne(session, campagne, [], depuis)
    # Les fichiers passent par la règle appliquée aux bénévoles, pas par celle de l'équipe.
    comme_benevole = replace(ctx, role=Role.BENEVOLE, toutes_campagnes=False)
    supports = (
        [await supports_de_la_campagne(session, comme_benevole, campagne, parametres(request))]
        if campagne.cycle != Cycle.BROUILLON
        else []
    )
    return {
        "reference": campagne.reference,
        "nom": campagne.nom,
        "brouillon": campagne.cycle == Cycle.BROUILLON,
        "ouverte": campagne.cycle not in FERMEES,
        "digital": {
            "campagnes": [digital],
            "depuis": depuis,
            "plus_anciennes": False,
            "petit_nombre": "moins de 5",
            "avertissement": AVERTISSEMENT,
        },
        "supports": {"campagnes": supports},
    }


@routeur.get(
    "/campagnes/{reference}/apercu/partenaire",
    summary="La campagne telle que la voit un partenaire (lecture seule)",
)
async def apercu_partenaire(
    reference: str,
    structure: UUID | None = None,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    # Les structures qui soutiennent la campagne : chacune voit sa propre ligne de partenariat.
    structures = list(
        (
            await session.execute(
                select(Structure.id, Structure.nom)
                .join(Partenariat, Partenariat.structure_id == Structure.id)
                .where(Partenariat.campagne_id == campagne.id)
                .distinct()
                .order_by(Structure.nom)
            )
        ).all()
    )
    choisie = next((s for s in structures if s.id == structure), None)
    if structure is not None and choisie is None:
        raise introuvable("Cette structure ne soutient pas cette campagne.")
    return {
        "structure": choisie.nom if choisie else "Un partenaire",
        "structure_id": choisie.id if choisie else None,
        "structures": [{"id": s.id, "nom": s.nom} for s in structures],
        # Fermé, l'espace ne montre rien de la campagne au vrai partenaire : l'aperçu le dit.
        "portail_ouvert": campagne.portail_partenaire,
        "campagnes": [
            await partenaire_de_la_campagne(session, campagne, choisie.id if choisie else None)
        ],
        "note": "Vous voyez uniquement ce que la direction partage avec votre structure.",
    }
