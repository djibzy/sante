"""Ce que Campagnes montre à l'espace de gestion, sous la même forme que les autres outils
(`socle.publication`) : les missions qui attendent l'accord du propriétaire, les brouillons, les
demandes d'accès, et la direction avec ses comptes.

L'accord lui-même est celui des missions (`digital.donner_accord`) : ici, rien de plus n'est
gardé."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, digital, horloge, messager
from campagnes.acces import GENRE_MISSION, Contexte
from campagnes.models import (
    Campagne,
    DemandeAcces,
    Membre,
    PlanDigital,
    Profil,
    Signalement,
)
from campagnes.referentiel import (
    FERMEES,
    Role,
    StatutDemande,
    StatutMembre,
    StatutPlan,
    StatutSignalement,
    nom_reseau,
)
from campagnes.routes import PILOTE, PROPRIETAIRE_SEUL, introuvable, parametres
from socle.db import session_db
from socle.publication import (
    A_CHANGE,
    APPROUVEE,
    EN_ATTENTE,
    RENVOYEE,
    Brouillon,
    Decision,
    Demande,
    File,
    Ligne,
    Tableau,
)

routeur = APIRouter(prefix="/api/v1/accords", tags=["accords de publication"])


class MembreDirection(BaseModel):
    """Qui publie dans Campagnes. Son droit de publier seul se règle dans l'espace de gestion."""

    compte_id: UUID
    nom: str


def _chemin(campagne: Campagne) -> str:
    return f"/campagnes/{campagne.reference}/publications"


def _demande(plan: PlanDigital, campagne: Campagne, etat: str) -> Demande:
    jours = f"{plan.jour:%d/%m/%Y}" + (f" au {plan.fin:%d/%m/%Y}" if plan.fin else "")
    lignes = [
        Ligne(nom="Campagne", valeur=campagne.nom),
        Ligne(nom="Jour", valeur=jours),
        Ligne(
            nom="Réseaux",
            valeur=", ".join(dict.fromkeys(nom_reseau(o.reseau) for o in plan.offres)),
        ),
    ]
    for contenu in {o.contenu_id: o.contenu for o in plan.offres}.values():
        lignes.append(Ligne(nom="Texte à publier", valeur=contenu.texte_publication))
        lignes += [
            Ligne(nom=f"Légende {nom_reseau(reseau)}", valeur=texte)
            for reseau, texte in contenu.legendes.items()
        ]
    modifie = max([plan.modifie_le, *(o.contenu.modifie_le for o in plan.offres)])
    return Demande(
        id=plan.id,
        genre=GENRE_MISSION,
        nom="Mission pour les bénévoles",
        titre=_titre(plan),
        auteur_id=plan.auteur_id,
        cree_le=plan.modifie_le,
        etat=etat,
        chemin=_chemin(campagne),
        version=modifie,
        lignes=lignes,
    )


def _titre(plan: PlanDigital) -> str:
    return plan.offres[0].contenu.titre if plan.offres else f"Mission du {plan.jour:%d/%m/%Y}"


async def _plans(session: AsyncSession, *conditions: Any) -> list[tuple[PlanDigital, Campagne]]:
    lignes = await session.execute(
        select(PlanDigital, Campagne)
        .join(Campagne, Campagne.id == PlanDigital.campagne_id)
        .where(Campagne.cycle.not_in(FERMEES), *conditions)
        .options(digital.AVEC_OFFRES)
        .order_by(PlanDigital.jour, PlanDigital.id)
        .limit(100)
    )
    return [(plan, campagne) for plan, campagne in lignes.all()]


@routeur.get("", summary="Ce qui attend le propriétaire, et les brouillons")
async def tableau(
    _: Contexte = Depends(PROPRIETAIRE_SEUL), session: AsyncSession = Depends(session_db)
) -> Tableau:
    attente = await _plans(session, PlanDigital.statut == StatutPlan.A_VALIDER)
    brouillons = await _plans(
        session,
        PlanDigital.statut == StatutPlan.BROUILLON,
        func.coalesce(PlanDigital.fin, PlanDigital.jour) >= horloge.aujourd_hui(),
    )

    async def compter(condition: Any) -> int:
        return await session.scalar(select(func.count()).where(condition)) or 0

    files = [
        File(
            nom="Demandes d'accès",
            nombre=await compter(DemandeAcces.statut == StatutDemande.EN_ATTENTE),
            chemin="/acces",
        ),
        File(
            nom="Fiches de bénévoles à accepter",
            nombre=await compter(
                (Profil.statut_demande == StatutDemande.EN_ATTENTE) & Profil.efface_le.is_(None)
            ),
            chemin="/annuaire",
        ),
        File(
            nom="Problèmes signalés",
            nombre=await compter(Signalement.statut == StatutSignalement.OUVERT),
            chemin="/campagnes",
        ),
    ]
    return Tableau(
        a_approuver=[_demande(p, c, EN_ATTENTE) for p, c in attente],
        brouillons=[
            Brouillon(
                id=p.id,
                titre=_titre(p),
                genre=GENRE_MISSION,
                chemin=_chemin(c),
                auteur_id=p.auteur_id,
                modifie_le=p.modifie_le,
                reste=f"Mission du {p.jour:%d/%m/%Y}, à finir et à envoyer",
            )
            for p, c in brouillons
        ],
        files=[f for f in files if f.nombre],
    )


@routeur.get("/equipe", summary="Qui publie dans Campagnes, avec le compte de chacun")
async def equipe(
    _: Contexte = Depends(PROPRIETAIRE_SEUL), session: AsyncSession = Depends(session_db)
) -> list[MembreDirection]:
    lignes = await session.scalars(
        select(Membre)
        .where(
            Membre.statut == StatutMembre.ACTIF,
            Membre.role == Role.DIRECTION,
            Membre.compte_id.is_not(None),
        )
        .order_by(Membre.nom, Membre.id)
    )
    return [MembreDirection(compte_id=m.compte_id, nom=m.nom) for m in lignes]


@routeur.get("/miennes", summary="Mes missions envoyées, et leur réponse")
async def miennes(
    ctx: Contexte = Depends(PILOTE), session: AsyncSession = Depends(session_db)
) -> list[Demande]:
    plans = await _plans(
        session, PlanDigital.auteur_id == ctx.compte_id, PlanDigital.statut == StatutPlan.A_VALIDER
    )
    return [_demande(p, c, EN_ATTENTE) for p, c in plans if ctx.couvre(c.id)]


@routeur.post("/{plan_id}/decision", summary="Publier la mission, ou la renvoyer à son auteur")
async def decider(
    plan_id: UUID,
    decision: Decision,
    request: Request,
    ctx: Contexte = Depends(PROPRIETAIRE_SEUL),
    session: AsyncSession = Depends(session_db),
) -> Demande:
    plan = await session.scalar(
        select(PlanDigital)
        .where(PlanDigital.id == plan_id)
        .options(digital.AVEC_OFFRES)
        .with_for_update(of=PlanDigital)
    )
    if plan is None:
        raise introuvable("Mission inconnue")
    motif = decision.motif.strip()
    if not decision.accepte and not motif:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Dites ce qui est à revoir, en quelques mots"
        )
    campagne = await acces.campagne_par_id(session, ctx, plan.campagne_id)
    acces.ouverte(campagne)
    vue = _demande(plan, campagne, APPROUVEE if decision.accepte else RENVOYEE)
    if decision.accepte and decision.version != vue.version:
        raise HTTPException(status.HTTP_409_CONFLICT, A_CHANGE)
    await digital.donner_accord(session, ctx, campagne, plan, decision.accepte)
    acces.tracer(
        session, ctx, request,
        "digital.mission_validee" if decision.accepte else "digital.mission_refusee",
        "plan", plan.id, {"campagne": campagne.reference},
    )  # fmt: skip
    auteur = plan.auteur_id
    await session.commit()
    envoi = messager.messager_pour(
        parametres(request), getattr(request.app.state, "messager", None)
    )
    if envoi and auteur and auteur != ctx.compte_id:
        suite = "est publiée." if decision.accepte else f"est à revoir : {motif}"
        await messager.prevenir(envoi, auteur, f"Votre mission « {vue.titre} » {suite}")
    vue.motif = motif
    return vue
