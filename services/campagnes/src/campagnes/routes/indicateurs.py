"""Les indicateurs d'une campagne : les définir, saisir leurs valeurs par semaine, les lire.

La direction (ou le propriétaire) écrit ; le responsable des bénévoles lit. Les valeurs se
saisissent encore après la clôture (les derniers chiffres arrivent une fois la campagne finie),
jusqu'à l'archivage.
"""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from campagnes import acces, indicateurs, pilotage
from campagnes.acces import Contexte
from campagnes.models import Campagne, Indicateur
from campagnes.referentiel import LIBELLES_CALCUL, LIBELLES_NIVEAU, Calcul, Niveau
from campagnes.routes import COORDINATEUR, PILOTE, conflit, introuvable, parametres
from campagnes.schemas import IndicateurEntree, ValeursEntree
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["indicateurs"])


async def _tableau(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    return {
        **await indicateurs.lire(session, campagne),
        "fige": bool((campagne.bilan_fige or {}).get("indicateurs")),
        "niveaux": [{"cle": n.value, "libelle": LIBELLES_NIVEAU[n]} for n in Niveau],
        "calculs": [{"cle": c.value, "libelle": LIBELLES_CALCUL[c]} for c in Calcul],
    }


@routeur.get("/campagnes/{reference}/indicateurs", summary="Les indicateurs, semaine par semaine")
async def lire_les_indicateurs(
    reference: str,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    return await _tableau(session, await acces.campagne(session, ctx, reference))


@routeur.post(
    "/campagnes/{reference}/indicateurs",
    status_code=status.HTTP_201_CREATED,
    summary="Définir un indicateur",
)
async def creer_un_indicateur(
    reference: str,
    donnees: IndicateurEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.ouverte(campagne)
    nombre, derniere = (
        await session.execute(
            select(func.count(), func.coalesce(func.max(Indicateur.position), 0)).where(
                Indicateur.campagne_id == campagne.id
            )
        )
    ).one()
    if nombre >= parametres(request).indicateurs_max_par_campagne:
        raise conflit("Cette campagne a atteint son nombre maximal d'indicateurs.")
    indicateur = Indicateur(campagne_id=campagne.id, position=derniere + 1, valeurs=[])
    indicateurs.remplir(indicateur, donnees)
    indicateur.code = indicateur.code or f"I{indicateur.position}"
    session.add(indicateur)
    await session.flush()
    acces.tracer(
        session, ctx, request, "indicateur.cree", "indicateur", indicateur.id,
        {"campagne": reference},
    )  # fmt: skip
    await session.commit()
    return await _tableau(session, campagne)


@routeur.post(
    "/campagnes/{reference}/indicateurs/jeu-type",
    status_code=status.HTTP_201_CREATED,
    summary="Proposer un jeu d'indicateurs type, à corriger",
)
async def proposer_des_indicateurs(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.ouverte(campagne)
    if await session.scalar(
        select(Indicateur.id).where(Indicateur.campagne_id == campagne.id).limit(1)
    ):
        raise conflit(
            "Cette campagne a déjà des indicateurs : le jeu type se propose sur une liste vide."
        )
    crees = await pilotage.proposer_les_indicateurs(session, campagne)
    acces.tracer(
        session, ctx, request, "indicateur.jeu_type", "campagne", campagne.reference,
        {"indicateurs": len(crees)},
    )  # fmt: skip
    await session.commit()
    return await _tableau(session, campagne)


async def _indicateur(
    session: AsyncSession, ctx: Contexte, indicateur_id: UUID
) -> tuple[Indicateur, Campagne]:
    indicateur = await session.scalar(
        select(Indicateur)
        .where(Indicateur.id == indicateur_id)
        .options(selectinload(Indicateur.valeurs))
        .with_for_update(of=Indicateur)
    )
    if indicateur is None or not ctx.couvre(indicateur.campagne_id):
        raise introuvable("Indicateur inconnu")
    return indicateur, await acces.campagne_par_id(session, ctx, indicateur.campagne_id)


@routeur.patch("/indicateurs/{indicateur_id}", summary="Corriger la définition d'un indicateur")
async def modifier_un_indicateur(
    indicateur_id: UUID,
    donnees: IndicateurEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    indicateur, campagne = await _indicateur(session, ctx, indicateur_id)
    acces.verifier_revision(indicateur, donnees.revision_attendue)
    acces.ouverte(campagne)
    indicateurs.remplir(indicateur, donnees)
    indicateur.revision += 1
    acces.tracer(
        session, ctx, request, "indicateur.modifie", "indicateur", indicateur.id,
        {"campagne": campagne.reference},
    )  # fmt: skip
    await session.commit()
    return await _tableau(session, campagne)


@routeur.put("/indicateurs/{indicateur_id}/valeurs", summary="Saisir des valeurs par semaine")
async def saisir_des_valeurs(
    indicateur_id: UUID,
    donnees: ValeursEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """Une valeur vide efface celle de la semaine. Un indicateur qui compte des personnes
    prend « moins de 5 » pour 0 à 4."""
    indicateur, campagne = await _indicateur(session, ctx, indicateur_id)
    acces.verifier_revision(indicateur, donnees.revision_attendue)
    acces.evaluable(campagne)
    indicateurs.enregistrer_valeurs(campagne, indicateur, donnees.valeurs, ctx.compte_id)
    indicateur.revision += 1
    # Le journal dit quelles semaines ont été saisies, pas les valeurs.
    acces.tracer(
        session, ctx, request, "indicateur.valeurs", "indicateur", indicateur.id,
        {"campagne": campagne.reference, "semaines": sorted(v.semaine for v in donnees.valeurs)},
    )  # fmt: skip
    await session.commit()
    return await _tableau(session, campagne)


@routeur.delete(
    "/indicateurs/{indicateur_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer un indicateur et ses valeurs",
)
async def supprimer_un_indicateur(
    indicateur_id: UUID,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> None:
    indicateur, campagne = await _indicateur(session, ctx, indicateur_id)
    acces.ouverte(campagne)
    acces.tracer(
        session, ctx, request, "indicateur.supprime", "indicateur", indicateur.id,
        {"campagne": campagne.reference, "valeurs": len(indicateur.valeurs)},
    )  # fmt: skip
    await session.delete(indicateur)
    await session.commit()
