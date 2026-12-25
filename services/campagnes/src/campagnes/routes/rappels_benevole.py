"""Les rappels du bénévole dans l'application, et l'alarme de ses missions dans son agenda.

Les mêmes rappels que ceux du bot Telegram (`campagnes.rappels`), calculés à l'ouverture de son
espace : rien n'est envoyé ni enregistré. Pour être prévenu à l'heure, même application fermée,
le bénévole ajoute une mission à l'agenda de son téléphone : le fichier porte une alarme.
"""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from campagnes import acces, digital, horloge, vues
from campagnes.acces import Contexte
from campagnes.models import Activite, Affectation, Campagne, OffreDigitale, PlanDigital
from campagnes.referentiel import (
    FERMEES,
    Cycle,
    Genre,
    Reponse,
    StatutMission,
    StatutPlan,
)
from campagnes.routes import BENEVOLE, campagnes_nommees, fiche_benevole, introuvable, parametres
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["espaces"])

PREUVES_DEPUIS = timedelta(days=6)  # comme le rappel Telegram du soir
A_VENIR = (StatutMission.PROPOSEE, StatutMission.ACCEPTEE, StatutMission.BRIEFEE)
# Une mission digitale sans heure : l'alarme sonne à l'heure d'ouverture des missions (10 h), le
# jour de la publication.
HEURE_DIGITALE = vues.HEURE_OUVERTURE
# Les délais d'alarme proposés, en minutes avant le début.
ALARMES = (0, 15, 30, 60, 120, 1440)


def _proposable(offre: OffreDigitale, campagne: Campagne) -> bool:
    return (
        vues.contenu_approuve(offre.contenu, campagne)
        and offre.contenu.version == offre.contenu_version
    )


def _heure(instant: datetime | None) -> str:
    return instant.astimezone(UTC).strftime("%H:%M") if instant else ""


def _echeance(instant: datetime, aujourdhui: date) -> str:
    """« 10:00 » si c'est aujourd'hui, « demain 10:00 », sinon « le 18/12 à 10:00 »."""
    utc = instant.astimezone(UTC)
    if utc.date() == aujourdhui:
        return f"{utc:%H:%M}"
    if utc.date() == aujourdhui + timedelta(days=1):
        return f"demain {utc:%H:%M}"
    return f"le {utc:%d/%m} à {utc:%H:%M}"


@routeur.get("/espace-benevole/rappels", summary="Mes rappels : ce qui m'attend aujourd'hui")
async def mes_rappels(
    ctx: Contexte = Depends(BENEVOLE), session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    """Missions d'aujourd'hui et de demain, publications à prendre (ou qui ouvriront plus tard
    dans la journée), preuves manquantes des sept derniers jours. Du plus urgent au moins
    urgent."""
    profil = await fiche_benevole(session, ctx)
    aujourdhui = horloge.aujourd_hui()
    maintenant = horloge.maintenant()
    actives = {
        c.id: c
        for c in await campagnes_nommees(session, ctx)
        if c.cycle not in FERMEES and c.cycle != Cycle.EN_PAUSE
    }
    rappels: list[dict[str, Any]] = []
    if not actives:
        return {"rappels": rappels, "nombre": 0}

    missions = list(
        await session.scalars(
            select(Affectation)
            .where(
                Affectation.profil_id == profil.id,
                Affectation.campagne_id.in_(actives),
                Affectation.statut != StatutMission.ANNULEE,
                Affectation.jour.between(aujourdhui - PREUVES_DEPUIS, aujourdhui + timedelta(1)),
            )
            .options(
                selectinload(Affectation.releve),
                selectinload(Affectation.activite),
                selectinload(Affectation.offre).selectinload(OffreDigitale.plan),
            )
            .order_by(Affectation.jour, Affectation.heure_debut, Affectation.id)
        )
    )
    # Les preuves manquantes : une publication prise, dont le jour est venu, sans relevé, tant
    # que la mission accepte les rapports. Le rappel dit jusqu'à quand.
    for m in missions:
        if m.genre == Genre.DIGITALE and m.jour and m.jour <= aujourdhui and m.releve is None:
            plan = m.offre.plan if m.offre else None
            if plan is not None and not vues.rapports_ouverts(plan, maintenant):
                continue
            quand = "aujourd'hui" if m.jour == aujourdhui else f"le {m.jour:%d/%m}"
            limite = f", avant {_echeance(vues.fin_des_rapports(plan), aujourdhui)}" if plan else ""
            rappels.append(
                {
                    "nature": "preuve",
                    "titre": f"Envoyez la preuve de votre publication ({quand}){limite}",
                    "detail": f"{m.titre} · {actives[m.campagne_id].nom}",
                    "lien": "/benevole/aujourdhui",
                    "mission_id": m.id,
                    "urgent": m.jour < aujourdhui,
                }
            )
    # Les missions de terrain d'aujourd'hui et de demain.
    for m in missions:
        if m.genre != Genre.PHYSIQUE or m.statut not in A_VENIR or m.jour is None:
            continue
        if m.jour < aujourdhui or m.reponse == Reponse.REFUSEE:
            continue
        heure = f" à {m.heure_debut:%H:%M}" if m.heure_debut else ""
        quand = "Aujourd'hui" if m.jour == aujourdhui else "Demain"
        lieu = f" · {m.activite.lieu}" if m.activite and m.activite.lieu else ""
        rappels.append(
            {
                "nature": "mission",
                "titre": f"{quand}{heure} : {m.titre}",
                "detail": f"{actives[m.campagne_id].nom}{lieu}"
                + (" · à confirmer" if m.reponse == "" else ""),
                "lien": "/benevole/aujourdhui",
                "mission_id": m.id,
                "urgent": m.jour == aujourdhui,
            }
        )
    # Les publications du jour : ouvertes et pas encore prises, ou qui ouvriront plus tard.
    prises = {m.plan_id for m in missions if m.genre == Genre.DIGITALE}
    for campagne in actives.values():
        for plan in await digital.plans(session, campagne.id, StatutPlan.PUBLIE, depuis=aujourdhui):
            if not vues.couvre(plan, aujourdhui) or plan.id in prises:
                continue
            if not any(
                vues.contenu_approuve(o.contenu, campagne)
                and o.contenu.version == o.contenu_version
                for o in plan.offres
            ):
                continue
            etat = vues.etat_plan(plan, maintenant)
            if etat == "ouvert":
                # Une mission de plusieurs jours ne ferme pas ce soir : pas d'heure à annoncer.
                ferme = vues.fermeture(plan)
                fin = f" jusqu'à {_heure(ferme)}" if ferme.date() == aujourdhui else ""
                titre = f"Les publications du jour sont prêtes{fin}"
            elif etat == "programme":
                titre = f"Les publications du jour ouvrent à {_heure(plan.ouvre_le)}"
            else:
                continue
            rappels.append(
                {
                    "nature": "publication",
                    "titre": titre,
                    "detail": campagne.nom,
                    "lien": "/benevole/aujourdhui",
                    "mission_id": None,
                    "urgent": etat == "ouvert",
                }
            )
    rappels.sort(key=lambda r: not r["urgent"])
    return {"rappels": rappels, "nombre": len(rappels)}


# --- L'alarme dans l'agenda du téléphone ------------------------------------------------------


def _texte_ics(valeur: str) -> str:
    """Un texte d'agenda (RFC 5545) : virgules, points-virgules et retours échappés."""
    return valeur.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _instant_ics(instant: datetime) -> str:
    return instant.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def evenement(
    *,
    uid: str,
    titre: str,
    debut: datetime,
    fin: datetime,
    lieu: str,
    description: str,
    avant: int,
    cree_le: datetime,
) -> str:
    """Un événement d'agenda avec une alarme `avant` minutes avant son début."""
    lignes = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Yasal Sante//Campagnes//FR",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{_instant_ics(cree_le)}",
        f"DTSTART:{_instant_ics(debut)}",
        f"DTEND:{_instant_ics(fin)}",
        f"SUMMARY:{_texte_ics(titre)}",
        *([f"LOCATION:{_texte_ics(lieu)}"] if lieu else []),
        f"DESCRIPTION:{_texte_ics(description)}",
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{_texte_ics(titre)}",
        f"TRIGGER:-PT{avant}M",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(lignes) + "\r\n"


@routeur.get(
    "/espace-benevole/missions/{mission_id}/agenda.ics",
    summary="Ajouter ma mission à l'agenda de mon téléphone, avec une alarme",
)
async def mission_dans_l_agenda(
    mission_id: UUID,
    request: Request,
    avant: int = 60,
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
) -> Response:
    """`avant` : l'alarme sonne tant de minutes avant le début (0 : à l'heure ; 1440 : la
    veille). Une mission digitale commence à l'ouverture de son plan, sinon à 9 h."""
    if avant not in ALARMES:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "L'alarme sonne à l'heure, 15 ou 30 minutes, 1 ou 2 heures avant, ou la veille.",
        )
    profil = await fiche_benevole(session, ctx)
    mission = await session.scalar(
        select(Affectation)
        .where(Affectation.id == mission_id)
        .options(selectinload(Affectation.offre).selectinload(OffreDigitale.contenu))
    )
    if mission is None or mission.profil_id != profil.id or not ctx.couvre(mission.campagne_id):
        raise introuvable("Cette mission ne vous est pas confiée.")
    if mission.jour is None:
        raise introuvable("Cette mission n'a pas encore de date.")
    campagne = await session.get(Campagne, mission.campagne_id)
    assert campagne is not None
    acces.nominatif_ouvert(campagne, parametres(request))
    lieu = ""
    if mission.genre == Genre.PHYSIQUE:
        activite = await session.get(Activite, mission.activite_id) if mission.activite_id else None
        lieu = activite.lieu if activite else ""
        debut = datetime.combine(mission.jour, mission.heure_debut or time(8, 0), tzinfo=UTC)
        fin = (
            datetime.combine(mission.jour, mission.heure_fin, tzinfo=UTC)
            if mission.heure_fin
            else debut + timedelta(hours=2)
        )
        lien = "/benevole/aujourdhui"
    else:
        plan = await session.get(PlanDigital, mission.plan_id) if mission.plan_id else None
        ouverture = plan.ouvre_le if plan and plan.ouvre_le else None
        debut = (
            ouverture.astimezone(UTC)
            if ouverture and ouverture.date() == mission.jour
            else datetime.combine(mission.jour, HEURE_DIGITALE, tzinfo=UTC)
        )
        fin = debut + timedelta(minutes=30)
        lien = "/benevole/aujourdhui"
    adresse = parametres(request).adresse_site.rstrip("/")
    description = "\n".join(
        x
        for x in (
            f"{campagne.nom} ({campagne.reference})",
            f"Référent : {mission.referent}" if mission.referent else "",
            f"{adresse}{lien}" if adresse else "",
        )
        if x
    )
    contenu = evenement(
        uid=f"{mission.id}@campagnes",
        titre=mission.titre,
        debut=debut,
        fin=fin,
        lieu=lieu,
        description=description,
        avant=avant,
        cree_le=horloge.maintenant(),
    )
    return Response(
        contenu,
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="mission-{mission.jour:%Y-%m-%d}.ics"',
            "Cache-Control": "no-store",
        },
    )
