"""Les moyens d'une campagne : son budget par poste et ses partenariats.

Des montants déclarés par la direction, en FCFA : l'outil ne touche pas à l'argent, il dit ce
qui est prévu, engagé, payé, demandé, promis, reçu. Réservé au pilotage ; un partenaire voit sa
propre ligne dans son espace.
"""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, moyens, vues
from campagnes.acces import Contexte
from campagnes.models import Campagne, LigneBudget, Partenariat, Structure
from campagnes.routes import PILOTE, conflit, introuvable, invalide, parametres
from campagnes.schemas import LigneBudgetEntree, PartenariatEntree
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["moyens"])
SANS_CONTENU = status.HTTP_204_NO_CONTENT


@routeur.get("/campagnes/{reference}/moyens", summary="Budget, partenariats et trésorerie")
async def lire_les_moyens(
    reference: str,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    return await moyens.tableau(session, campagne)


# --- Budget -------------------------------------------------------------------------------------


@routeur.post(
    "/campagnes/{reference}/budget",
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter un poste au budget",
)
async def creer_un_poste(
    reference: str,
    donnees: LigneBudgetEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.evaluable(campagne)
    nombre, derniere = (
        await session.execute(
            select(func.count(), func.coalesce(func.max(LigneBudget.position), 0)).where(
                LigneBudget.campagne_id == campagne.id
            )
        )
    ).one()
    if nombre >= parametres(request).budget_lignes_max:
        raise conflit("Ce budget a atteint son nombre maximal de postes.")
    ligne = LigneBudget(
        campagne_id=campagne.id,
        position=derniere + 1,
        **donnees.model_dump(exclude={"revision_attendue"}),
    )
    session.add(ligne)
    await session.flush()
    # Le journal dit qu'un poste a été créé ou modifié ; les montants restent dans le budget.
    acces.tracer(session, ctx, request, "budget.cree", "budget", ligne.id, {"campagne": reference})
    await session.commit()
    return vues.ligne_budget(ligne)


async def _poste(
    session: AsyncSession, ctx: Contexte, ligne_id: UUID
) -> tuple[LigneBudget, Campagne]:
    ligne = await session.get(LigneBudget, ligne_id, with_for_update=True)
    if ligne is None or not ctx.couvre(ligne.campagne_id):
        raise introuvable("Poste inconnu")
    return ligne, await acces.campagne_par_id(session, ctx, ligne.campagne_id)


@routeur.patch("/budget/{ligne_id}", summary="Corriger un poste, noter l'engagé et le payé")
async def modifier_un_poste(
    ligne_id: UUID,
    donnees: LigneBudgetEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    ligne, campagne = await _poste(session, ctx, ligne_id)
    acces.verifier_revision(ligne, donnees.revision_attendue)
    acces.evaluable(campagne)
    for champ, valeur in donnees.model_dump(exclude={"revision_attendue"}).items():
        setattr(ligne, champ, valeur)
    ligne.revision += 1
    acces.tracer(
        session, ctx, request, "budget.modifie", "budget", ligne.id,
        {"campagne": campagne.reference},
    )  # fmt: skip
    await session.commit()
    return vues.ligne_budget(ligne)


@routeur.delete("/budget/{ligne_id}", status_code=SANS_CONTENU, summary="Retirer un poste")
async def supprimer_un_poste(
    ligne_id: UUID,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> None:
    ligne, campagne = await _poste(session, ctx, ligne_id)
    acces.evaluable(campagne)
    if ligne.paye:
        raise conflit("Un poste déjà payé reste au budget : corrigez-le plutôt que de le retirer.")
    acces.tracer(
        session, ctx, request, "budget.supprime", "budget", ligne.id,
        {"campagne": campagne.reference},
    )  # fmt: skip
    await session.delete(ligne)
    await session.commit()


# --- Partenariats -------------------------------------------------------------------------------


async def _structure(session: AsyncSession, structure_id: UUID) -> Structure:
    structure = await session.get(Structure, structure_id)
    if structure is None:
        raise invalide(
            "Choisissez une structure de la liste (à créer d'abord dans « Structures »)."
        )
    return structure


@routeur.post(
    "/campagnes/{reference}/partenariats",
    status_code=status.HTTP_201_CREATED,
    summary="Noter un partenariat",
)
async def creer_un_partenariat(
    reference: str,
    donnees: PartenariatEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.evaluable(campagne)
    structure = await _structure(session, donnees.structure_id)
    nombre = await session.scalar(
        select(func.count()).select_from(Partenariat).where(Partenariat.campagne_id == campagne.id)
    )
    if (nombre or 0) >= parametres(request).partenariats_max_par_campagne:
        raise conflit("Cette campagne a atteint son nombre maximal de partenariats.")
    partenariat = Partenariat(
        campagne_id=campagne.id, **donnees.model_dump(exclude={"revision_attendue"})
    )
    session.add(partenariat)
    await session.flush()
    acces.tracer(
        session, ctx, request, "partenariat.cree", "partenariat", partenariat.id,
        {"campagne": reference, "structure": str(structure.id)},
    )  # fmt: skip
    await session.commit()
    return vues.partenariat(partenariat, structure)


async def _partenariat(
    session: AsyncSession, ctx: Contexte, partenariat_id: UUID
) -> tuple[Partenariat, Campagne]:
    partenariat = await session.get(Partenariat, partenariat_id, with_for_update=True)
    if partenariat is None or not ctx.couvre(partenariat.campagne_id):
        raise introuvable("Partenariat inconnu")
    return partenariat, await acces.campagne_par_id(session, ctx, partenariat.campagne_id)


@routeur.patch("/partenariats/{partenariat_id}", summary="Suivre un partenariat")
async def modifier_un_partenariat(
    partenariat_id: UUID,
    donnees: PartenariatEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    partenariat, campagne = await _partenariat(session, ctx, partenariat_id)
    acces.verifier_revision(partenariat, donnees.revision_attendue)
    acces.evaluable(campagne)
    structure = await _structure(session, donnees.structure_id)
    for champ, valeur in donnees.model_dump(exclude={"revision_attendue"}).items():
        setattr(partenariat, champ, valeur)
    partenariat.revision += 1
    acces.tracer(
        session, ctx, request, "partenariat.modifie", "partenariat", partenariat.id,
        {"campagne": campagne.reference, "statut": partenariat.statut},
    )  # fmt: skip
    await session.commit()
    return vues.partenariat(partenariat, structure)


@routeur.delete(
    "/partenariats/{partenariat_id}", status_code=SANS_CONTENU, summary="Retirer un partenariat"
)
async def supprimer_un_partenariat(
    partenariat_id: UUID,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> None:
    partenariat, campagne = await _partenariat(session, ctx, partenariat_id)
    acces.evaluable(campagne)
    if partenariat.montant_recu:
        raise conflit(
            "Un soutien reçu reste noté : passez ce partenariat à « Clos » plutôt que de le "
            "retirer."
        )
    acces.tracer(
        session, ctx, request, "partenariat.supprime", "partenariat", partenariat.id,
        {"campagne": campagne.reference},
    )  # fmt: skip
    await session.delete(partenariat)
    await session.commit()
