"""Retirer ce qui a été créé par erreur : une campagne en brouillon, une activité, un contenu, un
plan digital, une structure. Seul le propriétaire supprime définitivement une campagne qui a
servi, en retapant sa référence ; les bénévoles restent.

Rien de ce qui a servi ne se supprime : une campagne lancée se clôture puis s'archive, une
activité tenue garde son comptage, un plan où des bénévoles ont choisi se ferme. Chaque
suppression est journalisée.
"""

from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, capacite, fichiers
from campagnes.acces import Contexte
from campagnes.models import (
    Activite,
    Affectation,
    Campagne,
    Contenu,
    DemandeAcces,
    Fichier,
    Membre,
    OffreDigitale,
    Partenariat,
    PlanDigital,
    Proposition,
    ReleveDigital,
    Structure,
    membres_campagnes,
)
from campagnes.referentiel import (
    LANCEES,
    Cycle,
    Mode,
    StatutActivite,
    StatutContenu,
    StatutDemande,
)
from campagnes.routes import (
    COORDINATEUR,
    PILOTE,
    PROPRIETAIRE_SEUL,
    conflit,
    introuvable,
    invalide,
    parametres,
)
from campagnes.schemas import SuppressionDefinitive
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["suppressions"])
SANS_CONTENU = status.HTTP_204_NO_CONTENT


async def _fichiers_a_retirer(
    session: AsyncSession, request: Request, *conditions: Any
) -> Callable[[], Awaitable[None]]:
    """Les fichiers que la suppression emporte (leurs lignes partent en cascade) : la fonction
    rendue les efface du disque, une fois la suppression enregistrée."""
    dossier = fichiers.dossier(parametres(request))
    chemins = [
        fichiers.chemin(dossier, f)
        for f in await session.scalars(select(Fichier).where(*conditions))
    ]

    async def retirer() -> None:
        await run_in_threadpool(fichiers.retirer, dossier, chemins)

    return retirer


@routeur.delete(
    "/campagnes/{reference}",
    status_code=SANS_CONTENU,
    summary="Supprimer une campagne en brouillon",
)
async def supprimer_une_campagne(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> None:
    if not ctx.toutes_campagnes:
        raise acces.refuser("Supprimer une campagne demande un accès à toutes les campagnes.")
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    if campagne.cycle != Cycle.BROUILLON:
        raise conflit(
            "Seule une campagne en brouillon se supprime : une campagne lancée se clôture, puis "
            "s'archive."
        )
    if await session.scalar(
        select(Affectation.id).where(Affectation.campagne_id == campagne.id).limit(1)
    ):
        raise conflit("Cette campagne a déjà des missions : elle ne se supprime plus.")
    if await session.scalar(
        select(membres_campagnes.c.membre_id)
        .where(membres_campagnes.c.campagne_id == campagne.id)
        .limit(1)
    ):
        raise conflit(
            "Des accès nomment cette campagne : retirez-la d'abord de ces accès, dans « Accès »."
        )
    if await session.scalar(
        select(DemandeAcces.id)
        .where(
            DemandeAcces.campagne_id == campagne.id,
            DemandeAcces.statut == StatutDemande.EN_ATTENTE,
        )
        .limit(1)
    ):
        raise conflit(
            "Des personnes ont demandé à rejoindre cette campagne : répondez d'abord à leurs "
            "demandes."
        )
    acces.tracer(
        session, ctx, request, "campagne.supprimee", "campagne", campagne.reference,
        {"nom": campagne.nom},
    )  # fmt: skip
    retirer = await _fichiers_a_retirer(session, request, Fichier.campagne_id == campagne.id)
    # Les plans d'abord : leurs offres citent des contenus de la campagne.
    await session.execute(delete(PlanDigital).where(PlanDigital.campagne_id == campagne.id))
    await session.delete(campagne)
    await session.commit()
    await retirer()


@routeur.post(
    "/campagnes/{reference}/suppression-definitive",
    status_code=SANS_CONTENU,
    summary="Supprimer définitivement une campagne, quel que soit son état (propriétaire)",
)
async def supprimer_definitivement(
    reference: str,
    corps: SuppressionDefinitive,
    request: Request,
    ctx: Contexte = Depends(PROPRIETAIRE_SEUL),
    session: AsyncSession = Depends(session_db),
) -> None:
    """Le geste du propriétaire, sans retour : la campagne part avec ses missions, relevés,
    activités, contenus, plans, fichiers, budget, partenariats, indicateurs, messagerie et
    attestations. Les bénévoles restent : leurs fiches de l'annuaire, leurs comptes et leurs
    accès (qui ne nomment plus la campagne), comme les demandes reçues et les structures."""
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    if corps.confirmation.upper() != campagne.reference.upper():
        raise invalide(
            f"Pour confirmer, retapez la référence de la campagne : {campagne.reference}."
        )
    missions = int(
        await session.scalar(
            select(func.count(Affectation.id)).where(Affectation.campagne_id == campagne.id)
        )
        or 0
    )
    acces.tracer(
        session, ctx, request, "campagne.supprimee_definitivement", "campagne",
        campagne.reference, {"nom": campagne.nom, "cycle": campagne.cycle, "missions": missions},
    )  # fmt: skip
    retirer = await _fichiers_a_retirer(session, request, Fichier.campagne_id == campagne.id)
    dossier = fichiers.dossier(parametres(request))
    captures = [
        chemin
        for releve in await session.scalars(
            select(ReleveDigital).where(
                ReleveDigital.campagne_id == campagne.id, ReleveDigital.capture_id.is_not(None)
            )
        )
        if (chemin := fichiers.chemin_capture(dossier, releve)) is not None
    ]
    # Dans cet ordre : les missions citent les activités, les plans et leurs offres ; les offres
    # citent les contenus. Le reste part avec la campagne, en cascade.
    await session.execute(delete(ReleveDigital).where(ReleveDigital.campagne_id == campagne.id))
    await session.execute(delete(Affectation).where(Affectation.campagne_id == campagne.id))
    await session.execute(delete(PlanDigital).where(PlanDigital.campagne_id == campagne.id))
    await capacite.liberer(session, "affectations", missions)
    await session.delete(campagne)
    await session.commit()
    await retirer()
    await run_in_threadpool(fichiers.retirer, dossier, captures)


@routeur.delete(
    "/activites/{activite_id}", status_code=SANS_CONTENU, summary="Supprimer une activité"
)
async def supprimer_une_activite(
    activite_id: UUID,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> None:
    activite = await session.get(Activite, activite_id, with_for_update=True)
    if activite is None or not ctx.couvre(activite.campagne_id):
        raise introuvable("Activité inconnue")
    campagne = await acces.campagne_par_id(session, ctx, activite.campagne_id)
    acces.ouverte(campagne)
    tenue = activite.statut == StatutActivite.REALISEE or activite.observe is not None
    if tenue or activite.observe_petit:
        raise conflit("Une activité tenue garde son comptage : elle ne se supprime pas.")
    if await session.scalar(
        select(Affectation.id).where(Affectation.activite_id == activite.id).limit(1)
    ):
        raise conflit(
            "Des missions sont rattachées à cette activité : passez-la plutôt en « Annulée »."
        )
    if campagne.cycle in LANCEES and campagne.mode != Mode.DIGITALE:
        autres = await session.scalar(
            select(func.count())
            .select_from(Activite)
            .where(Activite.campagne_id == campagne.id, Activite.id != activite.id)
        )
        if not autres:
            raise conflit("Une campagne de terrain lancée garde au moins une activité.")
    acces.tracer(
        session, ctx, request, "activite.supprimee", "activite", activite.id,
        {"campagne": campagne.reference},
    )  # fmt: skip
    await session.delete(activite)
    await session.commit()


@routeur.delete("/contenus/{contenu_id}", status_code=SANS_CONTENU, summary="Supprimer un contenu")
async def supprimer_un_contenu(
    contenu_id: UUID,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> None:
    contenu = await session.get(Contenu, contenu_id, with_for_update=True)
    if contenu is None or not ctx.couvre(contenu.campagne_id):
        raise introuvable("Contenu inconnu")
    campagne = await acces.campagne_par_id(session, ctx, contenu.campagne_id)
    acces.ouverte(campagne)
    if contenu.statut == StatutContenu.PUBLIE:
        raise conflit("Un contenu publié fait partie de la campagne : il ne se supprime pas.")
    if await session.scalar(
        select(OffreDigitale.id).where(OffreDigitale.contenu_id == contenu.id).limit(1)
    ):
        raise conflit("Ce contenu est cité par un plan digital : retirez-le d'abord du plan.")
    acces.tracer(
        session, ctx, request, "contenu.supprime", "contenu", contenu.id,
        {"campagne": campagne.reference, "version": contenu.version},
    )  # fmt: skip
    retirer = await _fichiers_a_retirer(session, request, Fichier.contenu_id == contenu.id)
    await session.delete(contenu)
    await session.commit()
    await retirer()


@routeur.delete(
    "/plans-digitaux/{plan_id}", status_code=SANS_CONTENU, summary="Supprimer un plan digital"
)
async def supprimer_un_plan(
    plan_id: UUID,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> None:
    plan = await session.get(PlanDigital, plan_id, with_for_update=True)
    if plan is None or not ctx.couvre(plan.campagne_id):
        raise introuvable("Plan inconnu")
    campagne = await acces.campagne_par_id(session, ctx, plan.campagne_id)
    acces.ouverte(campagne)
    if await session.scalar(select(Affectation.id).where(Affectation.plan_id == plan.id).limit(1)):
        raise conflit(
            "Des bénévoles ont déjà choisi dans ce plan : fermez-le plutôt que de le supprimer."
        )
    acces.tracer(
        session, ctx, request, "digital.plan_supprime", "plan", plan.id,
        {"campagne": campagne.reference, "jour": str(plan.jour)},
    )  # fmt: skip
    # Les offres partent avec le plan (clé étrangère en cascade).
    await session.execute(delete(PlanDigital).where(PlanDigital.id == plan.id))
    await session.commit()


@routeur.delete(
    "/structures/{structure_id}", status_code=SANS_CONTENU, summary="Supprimer une structure"
)
async def supprimer_une_structure(
    structure_id: UUID,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> None:
    structure = await session.get(Structure, structure_id, with_for_update=True)
    if structure is None:
        raise introuvable("Structure inconnue")
    liee = (
        await session.scalar(
            select(Campagne.id).where(Campagne.structure_id == structure.id).limit(1)
        )
        or await session.scalar(
            select(Membre.id).where(Membre.structure_id == structure.id).limit(1)
        )
        or await session.scalar(
            select(Partenariat.id).where(Partenariat.structure_id == structure.id).limit(1)
        )
        or await session.scalar(
            select(Contenu.id).where(Contenu.structure_id == structure.id).limit(1)
        )
        or await session.scalar(
            select(PlanDigital.id).where(PlanDigital.structure_id == structure.id).limit(1)
        )
        or await session.scalar(
            select(Proposition.id).where(Proposition.structure_id == structure.id).limit(1)
        )
    )
    if liee:
        raise conflit(
            "Cette structure est liée à une campagne, à un accès, à un partenariat ou à sa "
            "chaîne : elle ne se supprime pas."
        )
    acces.tracer(session, ctx, request, "structure.supprimee", "structure", structure.id)
    await session.delete(structure)
    await session.commit()
