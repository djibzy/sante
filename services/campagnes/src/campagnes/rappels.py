"""Rappels par le bot Telegram : les missions du lendemain, chaque soir ; et, chaque matin, les
publications du jour prêtes à être choisies.

À `heure_rappels` (18 h à Bamako par défaut), chaque bénévole relié au bot reçoit un message qui
liste ses missions du lendemain : heure, titre, lieu, référent, campagne. Une mission refusée,
annulée, ou d'une campagne close n'est pas rappelée. Les rappels d'un jour ne partent qu'une fois
(réglage « rappels_telegram »), même si le service redémarre.

À `heure_rappel_matin` (10 h par défaut, l'heure d'ouverture des missions), chaque bénévole d'une
campagne qui a un plan digital publié ce jour-là, et qui n'y a encore rien pris, reçoit « les
publications du jour sont prêtes ». Une fois par jour aussi (réglage « rappels_matin_telegram ») ;
tant qu'aucune mission n'est publiée, rien ne part et le service réessaie : une mission lancée à
la main quelques minutes après l'heure est annoncée quand même.

À `heure_rappels` aussi, chaque bénévole qui a pris une publication sans en déclarer la preuve
(lien, chiffres, capture), et dont la mission accepte encore les rapports, reçoit « il manque la
preuve de vos publications ». Une fois par jour (réglage « rappels_preuves_telegram »). Rien ne
part pour une campagne en pause.

Les bénévoles sans Telegram reçoivent les deux premiers par SMS, en version courte (un rappel et
un lien, ni titre ni lieu), si le relais SMS du service Comptes est allumé (SMS_RELAIS=true).

    python -m campagnes.rappels    (service campagnes-rappels)
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, date, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import contains_eager, selectinload

from campagnes import horloge, vues
from campagnes.config import ParametresCampagnes
from campagnes.messager import Bilan, Messager, messager_pour
from campagnes.models import (
    Activite,
    Affectation,
    Campagne,
    JournalAudit,
    Membre,
    OffreDigitale,
    PlanDigital,
    Reglage,
    ReleveDigital,
)
from campagnes.referentiel import (
    FERMEES,
    Cycle,
    Genre,
    Reponse,
    StatutMembre,
    StatutMission,
    StatutPlan,
    nom_reseau,
)
from campagnes.routes.annonces import benevoles_habilites
from socle.audit import journaliser
from socle.db import creer_moteur, fabrique_sessions
from socle.journaux import configurer_journaux

journal = logging.getLogger(__name__)

CLE = "rappels_telegram"
CLE_MATIN = "rappels_matin_telegram"
CLE_PREUVES = "rappels_preuves_telegram"
# Une publication sans preuve est rappelée pendant une semaine, puis la relance passe par le
# référent (classement « À relancer »).
PREUVES_DEPUIS = timedelta(days=6)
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
            Campagne.cycle.not_in([c.value for c in (*FERMEES, Cycle.EN_PAUSE)]),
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


async def messages_du_matin(
    session: AsyncSession, jour: date, adresse_site: str = ""
) -> list[tuple[UUID, str]]:
    """Un message par bénévole d'une campagne ouverte qui a un plan publié ce jour, avec au moins
    une offre au texte validé, et qui n'a encore pris aucune offre de ce plan. Un plan déjà fermé
    n'est pas annoncé ; un plan programmé plus tard dans la journée l'est avec son heure."""
    plans = await session.execute(
        select(PlanDigital, Campagne)
        .join(Campagne, Campagne.id == PlanDigital.campagne_id)
        .where(
            PlanDigital.jour <= jour,
            func.coalesce(PlanDigital.fin, PlanDigital.jour) >= jour,
            PlanDigital.statut == StatutPlan.PUBLIE,
            Campagne.cycle.not_in([c.value for c in (*FERMEES, Cycle.EN_PAUSE)]),
            Campagne.nominatif_efface_le.is_(None),
        )
        .options(selectinload(PlanDigital.offres).selectinload(OffreDigitale.contenu))
        .order_by(PlanDigital.campagne_id)
    )
    par_compte: dict[UUID, list[str]] = {}
    maintenant = horloge.maintenant()
    for plan, campagne in plans.all():
        if vues.fermeture(plan) <= maintenant:
            continue  # déjà fermé : rien à proposer
        # Programmé plus tard dans la journée : le message dit l'heure d'ouverture.
        ouverture = (
            f" — à partir de {plan.ouvre_le.astimezone(UTC):%H:%M}"
            if plan.ouvre_le is not None and plan.ouvre_le > maintenant
            else ""
        )
        proposables = [
            o
            for o in plan.offres
            if vues.contenu_approuve(o.contenu, campagne) and o.contenu.version == o.contenu_version
        ]
        if not proposables:
            continue
        deja = set(
            await session.scalars(
                select(Affectation.profil_id).where(
                    Affectation.plan_id == plan.id,
                    Affectation.genre == Genre.DIGITALE,
                    Affectation.statut != StatutMission.ANNULEE,
                )
            )
        )
        reseaux = ", ".join(dict.fromkeys(nom_reseau(o.reseau) for o in proposables))
        for membre in await benevoles_habilites(session, campagne):
            if membre.profil_id is None or membre.profil_id in deja:
                continue
            par_compte.setdefault(membre.compte_id, []).append(
                f"• {campagne.nom} ({campagne.reference}) : {reseaux}{ouverture}"
            )
    entete = f"📣 Les publications du jour sont prêtes, {jour_en_clair(jour)}"
    lien = f"{adresse_site.rstrip('/')}/benevole/aujourdhui" if adresse_site else ""
    pied = (
        "Votre publication du jour vous attend"
        + (f" : {lien}" if lien else ".")
        + "\nCopiez le texte, publiez, puis touchez « J'ai publié ». Merci !"
    )
    return [
        (compte_id, "\n\n".join([entete, "\n".join(lignes), pied]))
        for compte_id, lignes in par_compte.items()
    ]


async def messages_des_preuves(
    session: AsyncSession, jour: date, adresse_site: str = ""
) -> list[tuple[UUID, str]]:
    """Un message par bénévole qui a pris une publication ces sept derniers jours (aujourd'hui
    compris) sans en avoir encore déclaré la preuve, tant que sa mission accepte les rapports.
    Rien pour une campagne close ou en pause."""
    lignes = await session.execute(
        select(Affectation, Campagne, Membre.compte_id)
        .join(Campagne, Campagne.id == Affectation.campagne_id)
        .join(
            Membre,
            (Membre.profil_id == Affectation.profil_id) & (Membre.statut == StatutMembre.ACTIF),
        )
        .outerjoin(ReleveDigital, ReleveDigital.affectation_id == Affectation.id)
        .where(
            Affectation.genre == Genre.DIGITALE,
            Affectation.jour.between(jour - PREUVES_DEPUIS, jour),
            Affectation.statut != StatutMission.ANNULEE,
            ReleveDigital.id.is_(None),
            Campagne.cycle.not_in([c.value for c in (*FERMEES, Cycle.EN_PAUSE)]),
            Campagne.nominatif_efface_le.is_(None),
        )
        .options(selectinload(Affectation.offre).selectinload(OffreDigitale.plan))
        .order_by(Membre.compte_id, Affectation.jour, Affectation.id)
    )
    par_compte: dict[UUID, list[str]] = {}
    maintenant = horloge.maintenant()
    for mission, campagne, compte_id in lignes:
        # Rapports fermés : la preuve ne passerait plus, inutile de la réclamer.
        plan = mission.offre.plan if mission.offre else None
        if plan is not None and not vues.rapports_ouverts(plan, maintenant):
            continue
        quand = "aujourd'hui" if mission.jour == jour else jour_en_clair(mission.jour or jour)
        par_compte.setdefault(compte_id, []).append(
            f"• {mission.titre} — {quand} ({campagne.nom}, {campagne.reference})"
        )
    entete = "📸 Il manque la preuve de vos publications"
    lien = f"{adresse_site.rstrip('/')}/benevole/aujourdhui" if adresse_site else ""
    pied = (
        "Touchez « J'ai publié », collez le lien de votre publication et joignez une capture "
        "d'écran" + (f" : {lien}" if lien else ".") + "\nMerci pour votre engagement !"
    )
    return [
        (compte_id, "\n\n".join([entete, "\n".join(manques), pied]))
        for compte_id, manques in par_compte.items()
    ]


async def _une_fois(
    sessions: async_sessionmaker[AsyncSession],
    messager: Messager,
    cle: str,
    jour: date,
    action: str,
    composer: Callable[[AsyncSession], Awaitable[list[tuple[UUID, str]]]],
    texte_sms: str | None = None,
    *,
    attendre: bool = False,
) -> Bilan | None:
    """Envoie les messages d'un jour sous la clé `cle`, s'ils ne sont pas déjà partis.
    `texte_sms` : le rappel court que reçoivent par SMS ceux qui n'ont pas Telegram.
    `attendre` : tant qu'il n'y a rien à dire, le jour n'est pas compté comme fait, et le
    prochain passage réessaie."""
    async with sessions() as session:
        reglage = await session.get(Reglage, cle, with_for_update=True)
        if reglage is not None and reglage.valeur.get("jour") == jour.isoformat():
            return None
        messages = await composer(session)
        if attendre and not messages:
            return None
        bilan = await messager.ecrire(messages, texte_sms) if messages else Bilan()
        if reglage is None:
            session.add(Reglage(cle=cle, valeur={"jour": jour.isoformat()}))
        else:
            reglage.valeur = {"jour": jour.isoformat()}
        journaliser(
            session,
            JournalAudit,
            action=action,
            objet_type="rappels",
            objet_id=jour.isoformat(),
            details={
                "benevoles": len(messages),
                "sur_telegram": bilan.relies,
                "par_sms": bilan.par_sms,
            },
        )
        await session.commit()
        return bilan


def sms_lendemain(demain: date, adresse_site: str = "") -> str:
    """Le SMS des missions du lendemain : sans titre ni lieu (le détail est dans l'espace)."""
    lien = f" : {adresse_site.rstrip('/')}/benevole/aujourdhui" if adresse_site else "."
    return f"Yasal Campagnes. Rappel : vous avez une mission {jour_en_clair(demain)}{lien}"[:160]


def sms_matin(adresse_site: str = "") -> str:
    """Le SMS du matin : la publication du jour est prête."""
    lien = f" : {adresse_site.rstrip('/')}/benevole/aujourdhui" if adresse_site else "."
    return f"Yasal Campagnes. Votre publication du jour est prête{lien}"[:160]


async def rappeler(
    sessions: async_sessionmaker[AsyncSession],
    messager: Messager,
    demain: date,
    adresse_site: str = "",
) -> Bilan | None:
    """Envoie les rappels pour `demain`, s'ils ne sont pas déjà partis ; rien sinon."""
    return await _une_fois(
        sessions,
        messager,
        CLE,
        demain,
        "rappels.envoyes",
        lambda session: messages_du_jour(session, demain),
        sms_lendemain(demain, adresse_site),
    )


async def rappeler_le_matin(
    sessions: async_sessionmaker[AsyncSession],
    messager: Messager,
    jour: date,
    adresse_site: str = "",
) -> Bilan | None:
    """Envoie « les publications du jour sont prêtes » pour `jour`, une seule fois."""
    return await _une_fois(
        sessions,
        messager,
        CLE_MATIN,
        jour,
        "rappels.matin_envoyes",
        lambda session: messages_du_matin(session, jour, adresse_site),
        sms_matin(adresse_site),
        attendre=True,
    )


async def rappeler_les_preuves(
    sessions: async_sessionmaker[AsyncSession],
    messager: Messager,
    jour: date,
    adresse_site: str = "",
) -> Bilan | None:
    """Envoie « il manque la preuve de vos publications » pour `jour`, une seule fois."""
    return await _une_fois(
        sessions,
        messager,
        CLE_PREUVES,
        jour,
        "rappels.preuves_envoyes",
        lambda session: messages_des_preuves(session, jour, adresse_site),
    )


async def veiller(
    parametres: ParametresCampagnes,
    sessions: async_sessionmaker[AsyncSession],
    messager: Messager,
) -> None:
    """Toutes les cinq minutes : passé l'heure du matin, le message des publications du jour part
    une fois, dès qu'une mission est publiée (jusqu'à l'heure du soir) ; passé l'heure du soir,
    les rappels du lendemain aussi."""
    while True:
        maintenant = horloge.maintenant()
        if parametres.heure_rappel_matin <= maintenant.hour < parametres.heure_rappels:
            try:
                bilan = await rappeler_le_matin(
                    sessions, messager, maintenant.date(), parametres.adresse_site
                )
                if bilan is not None:
                    journal.info(
                        "Rappels du matin envoyés : %s par Telegram, %s par SMS",
                        bilan.relies,
                        bilan.par_sms,
                    )
            except Exception:  # noqa: BLE001 - Comptes injoignable : nouvel essai plus tard
                journal.exception("Rappels du matin non envoyés")
        if maintenant.hour >= parametres.heure_rappels:
            try:
                bilan = await rappeler(
                    sessions,
                    messager,
                    maintenant.date() + timedelta(days=1),
                    parametres.adresse_site,
                )
                if bilan is not None:
                    journal.info(
                        "Rappels envoyés : %s par Telegram, %s par SMS", bilan.relies, bilan.par_sms
                    )
            except Exception:  # noqa: BLE001 - Comptes injoignable : nouvel essai plus tard
                journal.exception("Rappels non envoyés")
            try:
                bilan = await rappeler_les_preuves(
                    sessions, messager, maintenant.date(), parametres.adresse_site
                )
                if bilan is not None:
                    journal.info("Rappels des preuves envoyés : %s par Telegram", bilan.relies)
            except Exception:  # noqa: BLE001 - Comptes injoignable : nouvel essai plus tard
                journal.exception("Rappels des preuves non envoyés")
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
