"""Le droit à l'effacement, exercé par la personne elle-même depuis « Mon compte ».

Ce que Campagnes garde sur un compte : sa demande d'espace, son accès et, pour un bénévole, sa
fiche et ses missions. Tout s'efface ; les missions déjà tenues restent comme des lignes sans
nom, pour que les totaux de la campagne ne changent pas (campagnes.annuaire.effacer).

Deux personnes ne s'effacent pas d'ici : le propriétaire (son rôle vient du service Comptes) et
le responsable de l'annuaire (l'annuaire resterait sans personne pour l'écrire).
"""

from typing import Any

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from campagnes import acces, annuaire, vues
from campagnes.acces import Contexte
from campagnes.models import Affectation, Campagne, DemandeAcces, Membre, Profil
from campagnes.referentiel import Role


async def blocage(session: AsyncSession, ctx: Contexte) -> str:
    if ctx.role == Role.PROPRIETAIRE:
        return (
            "Vous êtes propriétaire de Campagnes : transmettez d'abord ce rôle, il se retire "
            "dans le service Comptes."
        )
    if await acces.editeur_annuaire(session) == ctx.compte_id:
        return (
            "Vous tenez l'annuaire des bénévoles : le propriétaire doit d'abord nommer un autre "
            "responsable."
        )
    return ""


async def etat(session: AsyncSession, ctx: Contexte) -> dict[str, Any]:
    """Ce que Campagnes garde sur ce compte, en clair, avant qu'il ne décide."""
    membre = await session.scalar(select(Membre).where(Membre.compte_id == ctx.compte_id))
    demande = await session.scalar(
        select(DemandeAcces.id).where(DemandeAcces.compte_id == ctx.compte_id)
    )
    missions = 0
    if membre and membre.profil_id:
        missions = (
            await session.scalar(
                select(func.count())
                .select_from(Affectation)
                .where(Affectation.profil_id == membre.profil_id)
            )
            or 0
        )
    motif = await blocage(session, ctx)
    return {
        "possible": not motif,
        "motif": motif,
        "garde": {
            "demande": demande is not None,
            "acces": membre is not None,
            "fiche": bool(membre and membre.profil_id),
            "missions": missions,
        },
    }


async def donnees(session: AsyncSession, ctx: Contexte) -> dict[str, Any]:
    """Tout ce que Campagnes garde sur ce compte, pour que la personne le lise ou le garde."""
    membre = await session.scalar(
        select(Membre)
        .where(Membre.compte_id == ctx.compte_id)
        .options(selectinload(Membre.campagnes), selectinload(Membre.structure))
    )
    demande = await session.scalar(
        select(DemandeAcces).where(DemandeAcces.compte_id == ctx.compte_id)
    )
    profil = await session.get(Profil, membre.profil_id) if membre and membre.profil_id else None
    missions: list[dict[str, Any]] = []
    if profil is not None:
        lignes = await session.execute(
            select(Affectation, Campagne.numero)
            .join(Campagne, Campagne.id == Affectation.campagne_id)
            .where(Affectation.profil_id == profil.id)
            .options(selectinload(Affectation.releve))
            .order_by(Affectation.jour.nulls_last(), Affectation.id)
        )
        for mission, numero in lignes:
            ligne = vues.affectation(mission)
            missions.append(
                {
                    "campagne": f"CA-{numero}",
                    **{
                        champ: ligne[champ]
                        for champ in (
                            "genre",
                            "titre",
                            "jour",
                            "heure_debut",
                            "heure_fin",
                            "referent",
                            "libelle_statut",
                            "libelle_presence",
                            "heures",
                            "reponse",
                            "repondu_le",
                        )  # fmt: skip
                    },
                    "releve": (
                        vues.releve(mission.releve, equipe=False) if mission.releve else None
                    ),
                }
            )
    return {
        "compte_id": ctx.compte_id,
        "demande": vues.demande(demande, propre=True) if demande else None,
        "acces": vues.membre(membre) if membre else None,
        "fiche": vues.profil_personnel(profil) if profil else None,
        "missions": missions,
    }


async def effacer(session: AsyncSession, ctx: Contexte, request: Request) -> dict[str, Any]:
    membre = await session.scalar(
        select(Membre).where(Membre.compte_id == ctx.compte_id).with_for_update()
    )
    details: dict[str, Any] = {"fiche": "", "missions_annulees": 0}
    if membre is not None:
        profil = (
            await session.get(Profil, membre.profil_id, with_for_update=True)
            if membre.profil_id
            else None
        )
        if profil is not None:
            details = await annuaire.effacer(session, profil)
        await session.flush()
        await session.delete(membre)
    demande = await session.scalar(
        select(DemandeAcces).where(DemandeAcces.compte_id == ctx.compte_id).with_for_update()
    )
    if demande is not None:
        await session.delete(demande)
    acces.tracer(session, ctx, request, "compte.oublie", "compte", ctx.compte_id, details)
    return details
