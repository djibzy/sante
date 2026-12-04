"""Rappel des missions du lendemain, chaque soir, par le bot Telegram.

À `heure_rappels` (18 h à Bamako par défaut), chaque bénévole relié au bot reçoit un message qui
liste ses missions du lendemain : heure, titre, lieu, référent, campagne. Une mission refusée,
annulée, ou d'une campagne close n'est pas rappelée. Les rappels d'un jour ne partent qu'une fois
(réglage « rappels_telegram »), même si le service redémarre.

    python -m campagnes.rappels    (service campagnes-rappels)
"""

import asyncio
import logging
from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import contains_eager

from campagnes import horloge
from campagnes.config import ParametresCampagnes
from campagnes.messager import Bilan, Messager, messager_pour
from campagnes.models import Activite, Affectation, Campagne, JournalAudit, Membre, Reglage
from campagnes.referentiel import FERMEES, Reponse, StatutMembre, StatutMission
from socle.audit import journaliser
from socle.db import creer_moteur, fabrique_sessions
from socle.journaux import configurer_journaux

journal = logging.getLogger(__name__)

CLE = "rappels_telegram"
A_RAPPELER = (StatutMission.PROPOSEE, StatutMission.ACCEPTEE, StatutMission.BRIEFEE)
JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MOIS = (
    "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
    "octobre", "novembre", "décembre",
)  # fmt: skip


def jour_en_clair(jour: date) -> str:
    return f"{JOURS[jour.weekday()]} {jour.day} {MOIS[jour.month - 1]}"


def ligne(mission: Affectation, campagne: Campagne) -> str:
    heures = ""
    if mission.heure_debut:
        heures = mission.heure_debut.strftime("%H:%M")
        if mission.heure_fin:
            heures += "–" + mission.heure_fin.strftime("%H:%M")
        heures += " · "
    texte = f"• {heures}{mission.titre}"
    if mission.activite is not None and mission.activite.lieu:
        texte += f", {mission.activite.lieu}"
    texte += f" ({campagne.nom}, {campagne.reference})"
    if mission.referent:
        texte += f"\n   Référent : {mission.referent}"
    if mission.reponse != Reponse.ACCEPTEE and mission.statut == StatutMission.PROPOSEE:
        texte += "\n   À accepter dans votre espace bénévole."
    return texte


async def messages_du_jour(session: AsyncSession, jour: date) -> list[tuple[UUID, str]]:
    """Un message par bénévole qui a au moins une mission ce jour-là."""
    lignes = await session.execute(
        select(Affectation, Campagne, Membre.compte_id)
        .join(Campagne, Campagne.id == Affectation.campagne_id)
        .join(
            Membre,
            (Membre.profil_id == Affectation.profil_id) & (Membre.statut == StatutMembre.ACTIF),
        )
        .outerjoin(Activite, Activite.id == Affectation.activite_id)
        .options(contains_eager(Affectation.activite))
        .where(
            Affectation.jour == jour,
            Affectation.statut.in_([s.value for s in A_RAPPELER]),
            Affectation.reponse != Reponse.REFUSEE,
            Campagne.cycle.not_in([c.value for c in FERMEES]),
            Campagne.nominatif_efface_le.is_(None),
        )
        .order_by(Membre.compte_id, Affectation.heure_debut, Affectation.id)
    )
    par_compte: dict[UUID, list[str]] = {}
    for mission, campagne, compte_id in lignes:
        par_compte.setdefault(compte_id, []).append(ligne(mission, campagne))
    entete = f"⏰ Rappel : vos missions de demain, {jour_en_clair(jour)}"
    pied = "Un empêchement ? Prévenez votre référent au plus tôt. Merci !"
    return [
        (compte_id, "\n\n".join([entete, "\n".join(missions), pied]))
        for compte_id, missions in par_compte.items()
    ]


async def rappeler(
    sessions: async_sessionmaker[AsyncSession], messager: Messager, demain: date
) -> Bilan | None:
    """Envoie les rappels pour `demain`, s'ils ne sont pas déjà partis ; rien sinon."""
    async with sessions() as session:
        reglage = await session.get(Reglage, CLE, with_for_update=True)
        if reglage is not None and reglage.valeur.get("jour") == demain.isoformat():
            return None
        messages = await messages_du_jour(session, demain)
        bilan = await messager.ecrire(messages) if messages else Bilan()
        if reglage is None:
            session.add(Reglage(cle=CLE, valeur={"jour": demain.isoformat()}))
        else:
            reglage.valeur = {"jour": demain.isoformat()}
        journaliser(
            session,
            JournalAudit,
            action="rappels.envoyes",
            objet_type="rappels",
            objet_id=demain.isoformat(),
            details={"benevoles": len(messages), "sur_telegram": bilan.relies},
        )
        await session.commit()
        return bilan


async def veiller(
    parametres: ParametresCampagnes,
    sessions: async_sessionmaker[AsyncSession],
    messager: Messager,
) -> None:
    """Toutes les cinq minutes : passé l'heure des rappels, ceux du lendemain partent une fois."""
    while True:
        maintenant = horloge.maintenant()
        if maintenant.hour >= parametres.heure_rappels:
            try:
                bilan = await rappeler(sessions, messager, maintenant.date() + timedelta(days=1))
                if bilan is not None:
                    journal.info("Rappels envoyés : %s par Telegram", bilan.relies)
            except Exception:  # noqa: BLE001 - Comptes injoignable : nouvel essai plus tard
                journal.exception("Rappels non envoyés")
        await asyncio.sleep(300)


async def principal() -> None:
    configurer_journaux("campagnes-rappels")
    parametres = ParametresCampagnes()
    messager = messager_pour(parametres)
    if messager is None:
        journal.info("Telegram non réglé : pas de rappel (voir docs/telegram.md)")
        await asyncio.Event().wait()
        return
    moteur = creer_moteur(parametres.database_url)
    await veiller(parametres, fabrique_sessions(moteur), messager)


if __name__ == "__main__":
    asyncio.run(principal())
