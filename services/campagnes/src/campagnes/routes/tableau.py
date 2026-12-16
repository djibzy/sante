"""Le tableau du jour des coordinateurs : ce qui attend une action, pour toute l'équipe qui
coordonne (propriétaire, direction, responsable des bénévoles).

Des nombres et des titres, sans nom de bénévole : les noms sont un clic plus loin (classement,
publications du jour, missions), là où chaque écran vérifie ses droits.
"""

from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, horloge, vues
from campagnes.acces import Contexte
from campagnes.models import (
    Activite,
    Affectation,
    DemandeAcces,
    PlanDigital,
    ReleveDigital,
)
from campagnes.referentiel import (
    LIBELLES_CYCLE,
    Cycle,
    Genre,
    Mode,
    Presence,
    StatutDemande,
    StatutMission,
    StatutPlan,
    StatutReleve,
)
from campagnes.routes import COORDINATEUR, parametres
from campagnes.routes.classement import participations
from campagnes.routes.coordination import _habilites
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["coordination"])

SEMAINE = timedelta(days=7)
PREUVES_DEPUIS = timedelta(days=6)  # comme le rappel Telegram du soir


async def _nombre(session: AsyncSession, requete: Any) -> int:
    return await session.scalar(select(func.count()).select_from(requete.subquery())) or 0


@routeur.get(
    "/campagnes/{reference}/tableau-du-jour",
    summary="Le tableau du jour des coordinateurs : ce qui attend une action",
)
async def tableau_du_jour(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    acces.nominatif_ouvert(campagne, parametres(request))
    aujourdhui = horloge.aujourd_hui()
    digital = campagne.mode != Mode.PHYSIQUE
    terrain = campagne.mode != Mode.DIGITALE

    # Les plans digitaux : celui du jour, ceux qui ouvriront, les jours de la semaine sans plan.
    plans = list(
        await session.scalars(
            select(PlanDigital)
            .where(
                PlanDigital.campagne_id == campagne.id,
                PlanDigital.jour <= aujourdhui + SEMAINE,
                func.coalesce(PlanDigital.fin, PlanDigital.jour) >= aujourdhui,
            )
            .order_by(PlanDigital.jour)
        )
    )

    def resume(p: PlanDigital) -> dict[str, Any]:
        etat = vues.etat_plan(p)
        return {
            "id": p.id,
            "jour": p.jour,
            "etat": etat,
            "libelle_etat": vues.ETATS_PLAN[etat],
            "ouvre_le": p.ouvre_le,
            "ferme_le": p.ferme_le,
            "fermeture": vues.fermeture(p),
        }

    du_jour = next((p for p in plans if vues.couvre(p, aujourdhui)), None)
    fin = campagne.fin_le or aujourdhui + SEMAINE
    debut = max(campagne.debut_le or aujourdhui, aujourdhui)
    publies = [p for p in plans if p.statut not in (StatutPlan.BROUILLON, StatutPlan.A_VALIDER)]
    sans_plan = [
        debut + timedelta(days=i)
        for i in range(8)
        if debut + timedelta(days=i) <= min(fin, aujourdhui + SEMAINE)
        and not any(vues.couvre(p, debut + timedelta(days=i)) for p in publies)
    ]

    # Les publications : prises aujourd'hui, et preuves attendues sur sept jours.
    digitales = (
        select(Affectation.id, Affectation.profil_id, ReleveDigital.id.label("releve"))
        .outerjoin(ReleveDigital, ReleveDigital.affectation_id == Affectation.id)
        .where(
            Affectation.campagne_id == campagne.id,
            Affectation.genre == Genre.DIGITALE,
            Affectation.statut != StatutMission.ANNULEE,
        )
    )
    prises = (await session.execute(digitales.where(Affectation.jour == aujourdhui))).all()
    manquantes = (
        await session.execute(
            digitales.where(
                Affectation.jour.between(aujourdhui - PREUVES_DEPUIS, aujourdhui),
                ReleveDigital.id.is_(None),
            )
        )
    ).all()

    # Le terrain : activités des trois prochains jours, présences à noter.
    activites = list(
        await session.scalars(
            select(Activite)
            .where(
                Activite.campagne_id == campagne.id,
                Activite.jour.between(aujourdhui, aujourdhui + timedelta(days=3)),
            )
            .order_by(Activite.jour, Activite.heure_debut)
            .limit(20)
        )
    )
    confiees = (
        dict(
            (
                await session.execute(
                    select(Affectation.activite_id, func.count())
                    .where(
                        Affectation.activite_id.in_([a.id for a in activites]),
                        Affectation.statut != StatutMission.ANNULEE,
                    )
                    .group_by(Affectation.activite_id)
                )
            ).all()
        )
        if activites
        else {}
    )
    presences_a_noter = await _nombre(
        session,
        select(Affectation.activite_id)
        .where(
            Affectation.campagne_id == campagne.id,
            Affectation.genre == Genre.PHYSIQUE,
            Affectation.statut != StatutMission.ANNULEE,
            Affectation.presence == Presence.A_CONFIRMER,
            Affectation.jour < aujourdhui,
        )
        .distinct(),
    )

    # Les bénévoles : combien, et combien à relancer.
    parts = await participations(session, campagne, (Genre.PHYSIQUE, Genre.DIGITALE))
    a_relancer = sum(1 for p in parts.values() if p.raisons_de_relancer())
    habilites = await _nombre(session, _habilites([campagne.id]))

    return {
        "campagne": {
            "reference": campagne.reference,
            "cycle": campagne.cycle,
            "libelle_cycle": LIBELLES_CYCLE[Cycle(campagne.cycle)],
            "en_pause": campagne.cycle == Cycle.EN_PAUSE,
            "digital": digital,
            "terrain": terrain,
        },
        "demandes": await _nombre(
            session,
            select(DemandeAcces.id).where(
                DemandeAcces.campagne_id == campagne.id,
                DemandeAcces.statut == StatutDemande.EN_ATTENTE,
            ),
        ),
        "benevoles": {"habilites": habilites, "a_relancer": a_relancer},
        "digital": {
            "plan_du_jour": resume(du_jour) if du_jour else None,
            "programmes": [resume(p) for p in plans if vues.etat_plan(p) == "programme"][:5],
            "jours_sans_plan": sans_plan if digital and campagne.cycle != Cycle.BROUILLON else [],
            "prises_aujourdhui": len(prises),
            "declarees_aujourdhui": sum(1 for p in prises if p.releve is not None),
            "preuves_manquantes": len(manquantes),
            "benevoles_sans_preuve": len({p.profil_id for p in manquantes}),
            "releves_a_relire": await _nombre(
                session,
                select(ReleveDigital.id).where(
                    ReleveDigital.campagne_id == campagne.id,
                    ReleveDigital.statut == StatutReleve.SOUMIS,
                ),
            ),
        },
        "terrain": {
            "activites": [
                {
                    "id": a.id,
                    "titre": a.titre,
                    "jour": a.jour,
                    "heure_debut": a.heure_debut,
                    "lieu": a.lieu,
                    "benevoles": confiees.get(a.id, 0),
                }
                for a in activites
            ],
            "presences_a_noter": presences_a_noter,
        },
    }
