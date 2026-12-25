"""Le catalogue des missions : ce qui est ouvert, ce qui arrive, ce qui vient de finir. Tout le
monde le lit ; on s'inscrit avec son espace.

Une mission y entre quand l'équipe lui donne un nombre de places. Sans compte, seules les
campagnes au recrutement ouvert se montrent. Un bénévole voit aussi celles de son accès ; un
partenaire, celles qui sont partagées avec sa structure.
"""

from collections import Counter, defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, time, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, digital, horloge, vues
from campagnes.acces import Contexte
from campagnes.models import (
    Activite,
    Affectation,
    Campagne,
    PlanDigital,
    Proposition,
    Structure,
)
from campagnes.referentiel import (
    CLASSEMENT_MISSIONS,
    LIBELLES_FAMILLE,
    Cycle,
    StatutActivite,
    StatutMission,
    StatutPlan,
    StatutProposition,
)
from campagnes.routes import BENEVOLE, PARTENAIRE, fiche_benevole, introuvable, parametres
from campagnes.routes.espaces import LIMITE_SAISIES, OUVERTES, membre_a_rattacher, places_prises
from socle.db import session_db
from socle.limites import LimiteDebit

routeur = APIRouter(prefix="/api/v1", tags=["catalogue"])
# Un brouillon ne s'annonce pas ; une campagne finie n'a plus rien à proposer.
ANNONCEES = (Cycle.PRET, Cycle.EN_COURS, Cycle.EN_PAUSE)
# Les missions passées restent un temps : on voit ce qui se fait ici.
PASSEES = timedelta(days=60)
MISSIONS_MAX = 300
CAMPAGNES_MAX = 100


@dataclass(frozen=True)
class _Cadre:
    """Les campagnes annoncées à la personne qui regarde, et ce qu'il faut pour les dire."""

    campagnes: dict[UUID, Campagne]
    organisateurs: dict[UUID, str]
    # Celles qui prennent des inscriptions : en cours, datées, dans leur délai de conservation.
    ouvertes: frozenset[UUID]
    connecte: bool


async def _cadre(
    session: AsyncSession, request: Request, visibles: ColumnElement[bool], connecte: bool
) -> _Cadre:
    aujourd_hui = horloge.aujourd_hui()
    reglages = parametres(request)
    lignes = list(
        await session.execute(
            select(Campagne, Structure.nom)
            .outerjoin(Structure, Structure.id == Campagne.structure_id)
            .where(
                Campagne.cycle.in_(ANNONCEES),
                visibles,
                or_(Campagne.fin_le.is_(None), Campagne.fin_le >= aujourd_hui),
            )
            .order_by(Campagne.debut_le.nulls_last(), Campagne.numero)
            .limit(CAMPAGNES_MAX)
        )
    )
    ouvertes = set()
    for c, _ in lignes:
        fin = acces.fin_de_conservation(c, reglages)
        if c.cycle == Cycle.EN_COURS and c.fin_le and fin and fin >= aujourd_hui:
            ouvertes.add(c.id)
    return _Cadre(
        {c.id: c for c, _ in lignes},
        {c.id: nom or reglages.nom_service for c, nom in lignes},
        frozenset(ouvertes),
        connecte,
    )


async def _activites(session: AsyncSession, cadre: _Cadre) -> list[dict[str, Any]]:
    """Le terrain, les formations, la création de contenu et les directs."""
    aujourd_hui = horloge.aujourd_hui()
    missions = []
    for a, prises in await session.execute(
        select(Activite, places_prises())
        .where(
            Activite.campagne_id.in_(cadre.campagnes),
            Activite.places.is_not(None),
            Activite.jour >= aujourd_hui - PASSEES,
            Activite.statut.in_((*OUVERTES, StatutActivite.REALISEE)),
        )
        # Trop nombreuses, ce sont les plus anciennes qui manquent.
        .order_by(Activite.jour.desc(), Activite.id)
        .limit(MISSIONS_MAX)
    ):
        c = cadre.campagnes[a.campagne_id]
        libres = max((a.places or 0) - prises, 0)
        if a.statut == StatutActivite.REALISEE or a.jour < aujourd_hui:
            etat = "passee"
        elif c.id not in cadre.ouvertes:
            etat = "a_venir"
        else:
            etat = "ouverte" if libres else "complete"
        missions.append(
            vues.activite_du_catalogue(
                a, c, cadre.organisateurs[c.id], etat, libres, connecte=cadre.connecte
            )
        )
    return missions


async def _publications(session: AsyncSession, cadre: _Cadre) -> list[dict[str, Any]]:
    """Les missions de publication. Un plan programmé reste caché jusqu'à son heure, et une offre
    sans texte validé ne se montre pas : les mêmes règles que l'écran du bénévole."""
    aujourd_hui = horloge.aujourd_hui()
    chaines: dict[UUID, str] = {}
    lignes = list(
        await session.scalars(
            select(PlanDigital)
            .where(
                PlanDigital.campagne_id.in_(cadre.campagnes),
                PlanDigital.statut.in_((StatutPlan.PUBLIE, StatutPlan.FERME)),
                func.coalesce(PlanDigital.fin, PlanDigital.jour) >= aujourd_hui - PASSEES,
            )
            .options(digital.AVEC_OFFRES)
            .order_by(PlanDigital.jour.desc(), PlanDigital.id)
            .limit(MISSIONS_MAX)
        )
    )
    structures = {p.structure_id for p in lignes if p.structure_id}
    if structures:
        for identifiant, nom in await session.execute(
            select(Structure.id, Structure.nom).where(Structure.id.in_(structures))
        ):
            chaines[identifiant] = nom
    missions = []
    for p in lignes:
        c = cadre.campagnes[p.campagne_id]
        etat_du_plan = vues.etat_plan(p)
        offres = [
            o
            for o in p.offres
            if vues.contenu_approuve(o.contenu, c) and o.contenu.version == o.contenu_version
        ]
        if etat_du_plan == "programme" or not offres:
            continue
        if etat_du_plan == "ferme":
            etat = "passee"
        else:
            etat = "ouverte" if c.id in cadre.ouvertes else "a_venir"
        organisateur = chaines.get(p.structure_id) if p.structure_id else None
        missions.append(
            vues.publication_du_catalogue(
                p,
                offres,
                c,
                organisateur or cadre.organisateurs[c.id],
                etat,
                connecte=cadre.connecte,
            )
        )
    return missions


def _ordre(mission: dict[str, Any]) -> tuple[Any, ...]:
    """Les jours à venir d'abord, du plus proche au plus lointain ; puis le passé, le plus récent
    en tête."""
    passee = mission["etat"] == "passee"
    jour: date = mission["jour"]
    # Une publication commencée et toujours ouverte se range à aujourd'hui.
    rang = -jour.toordinal() if passee else max(jour, horloge.aujourd_hui()).toordinal()
    return passee, rang, mission["heure_debut"] or time.max, mission["titre"], str(mission["id"])


async def _catalogue(
    session: AsyncSession, request: Request, visibles: ColumnElement[bool], *, connecte: bool
) -> dict[str, Any]:
    cadre = await _cadre(session, request, visibles, connecte)
    missions = sorted(
        [*await _activites(session, cadre), *await _publications(session, cadre)], key=_ordre
    )
    # Ce qu'une campagne propose encore : ses missions passées ne gonflent pas ses chiffres.
    types: dict[str, Counter[str]] = defaultdict(Counter)
    ouvertes: Counter[str] = Counter()
    for m in missions:
        if m["etat"] != "passee":
            types[m["campagne"]][m["type"]] += 1
        ouvertes[m["campagne"]] += m["etat"] == "ouverte"
    aujourd_hui = horloge.aujourd_hui()
    return {
        "missions": missions,
        "campagnes": [
            vues.campagne_du_catalogue(
                c,
                cadre.organisateurs[c.id],
                "a_venir"
                if c.cycle == Cycle.PRET or (c.debut_le and c.debut_le > aujourd_hui)
                else "en_cours",
                types[c.reference],
                ouvertes[c.reference],
            )
            for c in cadre.campagnes.values()
        ],
        # Le classement entier, dans l'ordre de l'écran, même pour un type sans mission.
        "types": [
            {"cle": t, "libelle": libelle, "famille": f, "libelle_famille": LIBELLES_FAMILLE[f]}
            for t, (f, libelle) in CLASSEMENT_MISSIONS.items()
        ],
    }


def _recrute_ou(campagnes: Collection[UUID], *conditions: ColumnElement[bool]) -> Any:
    return or_(Campagne.recrutement_ouvert, and_(Campagne.id.in_(campagnes), *conditions))


@routeur.get(
    "/catalogue",
    summary="Les missions et les campagnes annoncées (ouvert à tous, sans compte)",
    dependencies=[Depends(LimiteDebit("catalogue", nombre=120, secondes=600))],
)
async def catalogue_public(
    request: Request, session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    return await _catalogue(session, request, _recrute_ou(()), connecte=False)


@routeur.get("/espace-benevole/catalogue", summary="Le catalogue, et mes inscriptions")
async def catalogue_du_benevole(
    request: Request,
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    profil = await fiche_benevole(session, ctx)
    # Un membre de l'équipe ne rejoint pas une campagne par une mission : il voit les siennes.
    membre_equipe = await acces.est_de_l_equipe(session, ctx)
    visibles = Campagne.id.in_(ctx.campagnes) if membre_equipe else _recrute_ou(ctx.campagnes)
    catalogue = await _catalogue(session, request, visibles, connecte=True)
    miennes: set[UUID | None] = set()
    for activite, plan in await session.execute(
        select(Affectation.activite_id, Affectation.plan_id).where(
            Affectation.profil_id == profil.id, Affectation.statut != StatutMission.ANNULEE
        )
    ):
        miennes.add(activite or plan)
    for m in catalogue["missions"]:
        m["inscrit"] = m["id"] in miennes
    rejointes = {
        f"CA-{n}"
        for n in await session.scalars(
            select(Campagne.numero).where(Campagne.id.in_(ctx.campagnes))
        )
    }
    for c in catalogue["campagnes"]:
        c["rejointe"] = c["reference"] in rejointes
    return catalogue


@routeur.post(
    "/espace-benevole/campagnes/{reference}/inscription",
    summary="Rejoindre une campagne dont le recrutement est ouvert",
    dependencies=[LIMITE_SAISIES],
)
async def rejoindre(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    await fiche_benevole(session, ctx)
    campagne = await session.scalar(
        select(Campagne).where(Campagne.numero == acces.numero(reference))
    )
    if campagne is None:
        raise introuvable(acces.INCONNUE)
    if not ctx.couvre(campagne.id):
        membre = await membre_a_rattacher(session, ctx, campagne)
        if membre is None or campagne.cycle not in ANNONCEES:
            raise introuvable(acces.INCONNUE)
        if campagne not in membre.campagnes:  # un second appui au même instant
            membre.campagnes.append(campagne)
            acces.tracer(session, ctx, request, "campagne.rejointe", "campagne", campagne.reference)
            await session.commit()
    return {"reference": campagne.reference, "rejointe": True}


@routeur.get("/espace-partenaire/catalogue", summary="Le catalogue, et ce que j'ai proposé")
async def catalogue_du_partenaire(
    request: Request,
    ctx: Contexte = Depends(PARTENAIRE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    visibles = _recrute_ou(ctx.campagnes, Campagne.portail_partenaire.is_(True))
    catalogue = await _catalogue(session, request, visibles, connecte=True)
    proposees = {
        activite: statut
        for activite, statut in await session.execute(
            select(Proposition.activite_id, Proposition.statut).where(
                Proposition.structure_id == ctx.structure_id,
                Proposition.statut.in_((StatutProposition.EN_ATTENTE, StatutProposition.ACCEPTEE)),
            )
        )
    }
    partagees = {
        f"CA-{n}"
        for n in await session.scalars(
            select(Campagne.numero).where(
                Campagne.id.in_(ctx.campagnes), Campagne.portail_partenaire.is_(True)
            )
        )
    }
    for c in catalogue["campagnes"]:
        c["rejointe"] = c["reference"] in partagees
    for m in catalogue["missions"]:
        # Le partenaire traite avec la direction, pas avec le référent du jour.
        m["referent"] = ""
        m["proposition"] = proposees.get(m["id"])
    return catalogue
