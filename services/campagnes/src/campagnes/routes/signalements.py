"""« Signaler un problème » : un bénévole prévient le pilotage d'un danger, d'un comportement
déplacé, d'un souci de matériel ou d'organisation.

Le message est court et ne porte aucune information de santé. Il est lu par le propriétaire et
la direction de la campagne, pas par le référent du bénévole : le problème peut le concerner.
Ce n'est pas un numéro d'urgence ; l'écran le dit.
"""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, horloge, vues
from campagnes.acces import Contexte
from campagnes.models import Activite, Affectation, Campagne, Profil, Signalement
from campagnes.referentiel import (
    LIBELLES_SIGNALEMENT,
    Cycle,
    Genre,
    NatureSignalement,
    StatutSignalement,
)
from campagnes.routes import (
    BENEVOLE,
    PILOTE,
    Limite,
    conflit,
    fiche_benevole,
    introuvable,
    invalide,
    parametres,
)
from campagnes.schemas import AVERTISSEMENT, SignalementEntree, SuiviSignalement
from socle.db import session_db
from socle.limites import LimiteParCompte

routeur = APIRouter(prefix="/api/v1", tags=["signalements"])
LIMITE = Depends(LimiteParCompte("signalements", nombre=10, secondes=600))
URGENCE = (
    "En cas de danger immédiat, prévenez d'abord les secours ou votre référent : ce message "
    "n'est pas lu à la minute."
)
LECTEURS = (
    "Votre message est lu par la direction de la campagne, pas par votre référent. Vous verrez "
    "ici sa réponse."
)
SANS_FICHE = "Bénévole (fiche effacée)"


@routeur.get("/espace-benevole/signalements", summary="Mes signalements et leurs réponses")
async def mes_signalements(
    ctx: Contexte = Depends(BENEVOLE), session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    await fiche_benevole(session, ctx)
    lignes = await session.execute(
        select(Signalement, Campagne, Activite.titre)
        .join(Campagne, Campagne.id == Signalement.campagne_id)
        .outerjoin(Activite, Activite.id == Signalement.activite_id)
        .where(Signalement.auteur_compte == ctx.compte_id)
        .order_by(Signalement.id.desc())
        .limit(50)
    )
    return {
        "signalements": [
            vues.signalement(s, campagne, activite_=titre or "") for s, campagne, titre in lignes
        ],
        "natures": [
            {"cle": n.value, "libelle": LIBELLES_SIGNALEMENT[n]} for n in NatureSignalement
        ],
        "urgence": URGENCE,
        "lecteurs": LECTEURS,
        "avertissement": AVERTISSEMENT,
    }


@routeur.post(
    "/espace-benevole/signalements",
    status_code=status.HTTP_201_CREATED,
    summary="Signaler un problème au pilotage de la campagne",
    dependencies=[LIMITE],
)
async def signaler(
    donnees: SignalementEntree,
    request: Request,
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    profil = await fiche_benevole(session, ctx)
    campagne = await acces.campagne(session, ctx, donnees.campagne)
    # Après la clôture aussi : un problème du dernier jour se signale encore, tant que les
    # données nominatives de la campagne sont ouvertes.
    if campagne.cycle == Cycle.ARCHIVEE:
        raise conflit("Cette campagne est archivée : elle ne reçoit plus de signalement.")
    acces.nominatif_ouvert(campagne, parametres(request))
    activite: Activite | None = None
    if donnees.mission_id:
        mission = await session.get(Affectation, donnees.mission_id)
        if (
            mission is None
            or mission.profil_id != profil.id
            or mission.campagne_id != campagne.id
            or mission.genre != Genre.PHYSIQUE
        ):
            raise invalide("Choisissez une de vos missions de terrain dans cette campagne.")
        activite = await session.get(Activite, mission.activite_id)
    nombre = await session.scalar(
        select(func.count()).select_from(Signalement).where(Signalement.campagne_id == campagne.id)
    )
    if (nombre or 0) >= parametres(request).signalements_max_par_campagne:
        raise conflit("Cette campagne a reçu son nombre maximal de signalements.")
    signalement = Signalement(
        campagne_id=campagne.id,
        profil_id=profil.id,
        auteur_compte=ctx.compte_id,
        activite_id=activite.id if activite else None,
        nature=donnees.nature,
        message=donnees.message,
    )
    session.add(signalement)
    await session.flush()
    # Le journal dit qu'un signalement existe et de quelle nature ; jamais son texte.
    acces.tracer(
        session, ctx, request, "signalement.recu", "signalement", signalement.id,
        {"campagne": campagne.reference, "nature": signalement.nature},
    )  # fmt: skip
    await session.commit()
    return vues.signalement(signalement, campagne, activite_=activite.titre if activite else "")


@routeur.get(
    "/campagnes/{reference}/signalements", summary="Les signalements reçus pour cette campagne"
)
async def lister_les_signalements(
    reference: str,
    statut: StatutSignalement | None = None,
    apres: UUID | None = None,
    limite: Limite = 25,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    requete = (
        select(Signalement, Profil, Activite.titre)
        .outerjoin(Profil, Profil.id == Signalement.profil_id)
        .outerjoin(Activite, Activite.id == Signalement.activite_id)
        .where(Signalement.campagne_id == campagne.id)
        # Les premiers reçus d'abord : un signalement n'attend pas derrière les suivants.
        .order_by(Signalement.id)
        .limit(limite + 1)
    )
    if statut:
        requete = requete.where(Signalement.statut == statut)
    if apres:
        requete = requete.where(Signalement.id > apres)
    lignes = (await session.execute(requete)).all()
    page = lignes[:limite]
    a_traiter = await session.scalar(
        select(func.count())
        .select_from(Signalement)
        .where(Signalement.campagne_id == campagne.id, Signalement.statut != StatutSignalement.CLOS)
    )
    return {
        "signalements": [
            vues.signalement(
                s,
                campagne,
                auteur=f"{p.prenom} {p.nom}" if p and not p.efface_le else SANS_FICHE,
                activite_=titre or "",
            )
            for s, p, titre in page
        ],
        "suivant": page[-1][0].id if len(lignes) > limite else None,
        "a_traiter": a_traiter or 0,
    }


@routeur.patch("/signalements/{signalement_id}", summary="Prendre en charge, répondre, clore")
async def suivre_un_signalement(
    signalement_id: UUID,
    donnees: SuiviSignalement,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    signalement = await session.get(Signalement, signalement_id, with_for_update=True)
    if signalement is None or not ctx.couvre(signalement.campagne_id):
        raise introuvable("Signalement inconnu")
    campagne = await acces.campagne_par_id(session, ctx, signalement.campagne_id)
    acces.verifier_revision(signalement, donnees.revision_attendue)
    if donnees.statut == StatutSignalement.CLOS and not donnees.reponse:
        raise invalide("Écrivez une réponse avant de clore : la personne la lira.")
    signalement.statut, signalement.reponse = donnees.statut, donnees.reponse
    signalement.traite_par, signalement.traite_le = ctx.compte_id, horloge.maintenant()
    signalement.revision += 1
    acces.tracer(
        session, ctx, request, "signalement.suivi", "signalement", signalement.id,
        {"campagne": campagne.reference, "statut": signalement.statut},
    )  # fmt: skip
    await session.commit()
    profil = await session.get(Profil, signalement.profil_id) if signalement.profil_id else None
    activite = (
        await session.get(Activite, signalement.activite_id) if signalement.activite_id else None
    )
    return vues.signalement(
        signalement,
        campagne,
        auteur=f"{profil.prenom} {profil.nom}" if profil and not profil.efface_le else SANS_FICHE,
        activite_=activite.titre if activite else "",
    )
