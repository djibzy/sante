"""Le bilan d'une campagne : ce qui était prévu, ce qui est déclaré, ce qui est relu. Des
totaux seulement ; un total qui contient « moins de 5 » n'est pas donné exact."""

from collections import defaultdict
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, digital, vues
from campagnes.acces import Contexte
from campagnes.comptages import Cumul, composer
from campagnes.models import Activite, Affectation, Campagne
from campagnes.referentiel import LIBELLES_MISSION, Genre, StatutActivite, StatutMission
from campagnes.routes import PILOTE
from socle.db import session_db
from socle.tableurs import en_csv

routeur = APIRouter(prefix="/api/v1", tags=["bilan"])


async def _bilan(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    activites = list(
        await session.scalars(select(Activite).where(Activite.campagne_id == campagne.id))
    )
    tenues = [a for a in activites if a.statut != StatutActivite.ANNULEE]
    observe = Cumul()
    for activite in tenues:
        if activite.statut == StatutActivite.REALISEE:
            observe.ajouter(composer(activite.observe, activite.observe_petit))
    missions: dict[str, dict[str, int]] = {g.value: defaultdict(int) for g in Genre}
    for genre, statut, nombre in await session.execute(
        select(Affectation.genre, Affectation.statut, func.count())
        .where(Affectation.campagne_id == campagne.id)
        .group_by(Affectation.genre, Affectation.statut)
    ):
        missions[genre][statut] = nombre
    mobilises, heures = (
        await session.execute(
            select(
                func.count(func.distinct(Affectation.profil_id)),
                func.coalesce(
                    func.sum(Affectation.heures).filter(
                        Affectation.statut == StatutMission.REALISEE
                    ),
                    0,
                ),
            ).where(
                Affectation.campagne_id == campagne.id,
                Affectation.statut != StatutMission.ANNULEE,
            )
        )
    ).one()
    return {
        "campagne": vues.campagne_resume(campagne),
        "activites": {
            "nombre": len(tenues),
            "realisees": sum(1 for a in tenues if a.statut == StatutActivite.REALISEE),
            "annulees": len(activites) - len(tenues),
            "participations_prevues": sum(a.prevu or 0 for a in tenues),
            "participations_observees": observe.vue(),
        },
        "missions": {
            genre: [
                {"statut": s.value, "libelle": LIBELLES_MISSION[s], "nombre": par_statut[s.value]}
                for s in StatutMission
            ]
            for genre, par_statut in missions.items()
        },
        "benevoles_mobilises": mobilises,
        "heures_declarees": float(heures or 0),
        "digital": await digital.synthese(session, campagne),
        "lecture": (
            "Participations et vues ne sont pas des personnes différentes. Présences et heures "
            "sont déclarées par la coordination, sans contrôle indépendant."
        ),
    }


@routeur.get("/campagnes/{reference}/bilan", summary="Bilan : prévu, déclaré, relu")
async def bilan(
    reference: str,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    return await _bilan(session, await acces.campagne(session, ctx, reference))


@routeur.get("/campagnes/{reference}/bilan.csv", summary="Le bilan digital en tableur")
async def bilan_csv(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> Response:
    campagne = await acces.campagne(session, ctx, reference)
    donnees = await _bilan(session, campagne)
    lignes = [
        (
            ligne["nom_reseau"],
            ligne["nom_format"],
            ligne["libelle"],
            ligne["cible"],
            ligne["declare"]["affichage"],
            ligne["declare"]["parts"],
            ligne["relu"]["affichage"],
            ligne["relu"]["parts"],
        )
        for ligne in donnees["digital"]["lignes"]
    ]
    acces.tracer(session, ctx, request, "bilan.exporte", "campagne", campagne.reference)
    await session.commit()
    contenu = en_csv(
        ("Réseau", "Format", "Compteur", "Cible", "Déclaré", "Relevés", "Relu", "Relevés relus"),
        lignes,
    )
    return Response(
        contenu,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="bilan-{campagne.reference}.csv"',
            "Cache-Control": "no-store",
        },
    )
