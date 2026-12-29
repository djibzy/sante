"""Le droit à l'effacement, exercé par la personne elle-même depuis « Mon compte ».

Ce que Campagnes garde sur un compte : sa demande d'espace, son accès et, pour un bénévole, sa
fiche, ses missions, ses signalements ; pour tous, ses messages. Tout s'efface ; les missions
déjà tenues restent comme des lignes sans nom, pour que les totaux de la campagne ne changent pas
(campagnes.annuaire.effacer), et un signalement encore suivi reste sans auteur.

Deux personnes ne s'effacent pas d'ici : le propriétaire (son rôle vient du service Comptes) et
le responsable de l'annuaire (l'annuaire resterait sans personne pour l'écrire).
"""

from typing import Any

from fastapi import Request
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from campagnes import acces, annuaire, messagerie, vues
from campagnes.acces import Contexte
from campagnes.models import (
    Affectation,
    AvisDonne,
    Campagne,
    DemandeAcces,
    Evenement,
    InscriptionEvenement,
    Membre,
    MessageConversation,
    Profil,
    Proposition,
    Signalement,
)
from campagnes.referentiel import Role, StatutProposition, StatutSignalement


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
    signalements = await session.scalar(
        select(func.count())
        .select_from(Signalement)
        .where(Signalement.auteur_compte == ctx.compte_id)
    )
    messages = await session.scalar(
        select(func.count())
        .select_from(MessageConversation)
        .where(MessageConversation.auteur_compte == ctx.compte_id)
    )
    propositions = await session.scalar(
        select(func.count()).select_from(Proposition).where(Proposition.compte_id == ctx.compte_id)
    )
    evenements = await session.scalar(
        select(func.count())
        .select_from(InscriptionEvenement)
        .where(InscriptionEvenement.compte_id == ctx.compte_id)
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
            "signalements": signalements or 0,
            "messages": messages or 0,
            "propositions": propositions or 0,
            "evenements": evenements or 0,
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
    signalements = await session.execute(
        select(Signalement, Campagne)
        .join(Campagne, Campagne.id == Signalement.campagne_id)
        .where(Signalement.auteur_compte == ctx.compte_id)
        .order_by(Signalement.id)
    )
    avis = await session.scalars(
        select(Campagne.numero)
        .join(AvisDonne, AvisDonne.campagne_id == Campagne.id)
        .where(AvisDonne.compte_id == ctx.compte_id)
        .order_by(Campagne.numero)
    )
    propositions = await session.scalars(
        select(Proposition).where(Proposition.compte_id == ctx.compte_id).order_by(Proposition.id)
    )
    evenements = await session.execute(
        select(Evenement.titre, Evenement.jour, InscriptionEvenement.nom)
        .join(InscriptionEvenement, InscriptionEvenement.evenement_id == Evenement.id)
        .where(InscriptionEvenement.compte_id == ctx.compte_id)
        .order_by(Evenement.jour, Evenement.id)
    )
    return {
        "compte_id": ctx.compte_id,
        "demande": vues.demande(demande, propre=True) if demande else None,
        "acces": vues.membre(membre) if membre else None,
        "fiche": vues.profil_personnel(profil) if profil else None,
        "missions": missions,
        "signalements": [vues.signalement(s, c) for s, c in signalements],
        "propositions": [vues.proposition_personnelle(p) for p in propositions],
        "evenements": [{"titre": t, "jour": j, "nom": n} for t, j, n in evenements],
        # Vos réponses ne sont pas gardées avec votre nom : seulement le fait d'avoir répondu.
        "avis_donnes": [f"CA-{numero}" for numero in avis],
        "messages": await messagerie.mes_messages(session, ctx.compte_id),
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
    # Un signalement clos s'efface. Un signalement encore suivi reste, sans auteur : il peut
    # concerner la sécurité d'autres personnes, et il s'effacera avec la campagne.
    await session.execute(
        delete(Signalement).where(
            Signalement.auteur_compte == ctx.compte_id, Signalement.statut == StatutSignalement.CLOS
        )
    )
    await session.execute(
        update(Signalement)
        .where(Signalement.auteur_compte == ctx.compte_id)
        .values(auteur_compte=None, profil_id=None)
    )
    # Une proposition sans réponse part avec son auteur ; une proposition décidée reste celle de la
    # structure, sans compte.
    await session.execute(
        delete(Proposition).where(
            Proposition.compte_id == ctx.compte_id,
            Proposition.statut != StatutProposition.ACCEPTEE,
        )
    )
    await session.execute(
        update(Proposition).where(Proposition.compte_id == ctx.compte_id).values(compte_id=None)
    )
    await session.execute(
        delete(InscriptionEvenement).where(InscriptionEvenement.compte_id == ctx.compte_id)
    )
    await session.execute(delete(AvisDonne).where(AvisDonne.compte_id == ctx.compte_id))
    # Les messages écrits restent à leur place dans les fils, sans texte ni nom.
    details["messages_effaces"] = await messagerie.oublier(session, ctx.compte_id)
    acces.tracer(session, ctx, request, "compte.oublie", "compte", ctx.compte_id, details)
    return details
