"""Rappels par le bot Telegram, chacun une seule fois (table « rappels_envoyes ») :

- une série publiée à l'avance vient d'ouvrir ;
- un quiz ferme bientôt : à qui ne l'a pas terminé ;
- un quiz vient de fermer : la correction et le classement sont ouverts, à qui l'a passé ;
- un exposé a lieu dans les 24 heures : à toute la promotion ;
- l'accès à un pack se termine dans les sept jours : à qui l'a payé ;
- plus aucune réponse depuis sept jours : un mot doux, une fois par absence, sauf à qui l'a refusé.

Le quiz s'ouvre et se ferme à l'heure sans ce programme : seuls les messages en dépendent.

Ce programme conduit aussi les staffs dans les groupes Telegram (formation.conduite), à un rythme
plus serré.

    python -m formation.rappels
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from formation import acces, conduite, medias, passage, reglages
from formation.config import ParametresFormation
from formation.messager import ecrire
from formation.models import (
    Expose,
    Groupe,
    Inscription,
    Promotion,
    Question,
    RappelEnvoye,
    Serie,
    Staff,
    StatutInscription,
    StatutSerie,
    Tentative,
    TypeSerie,
)
from socle.db import creer_moteur, fabrique_sessions
from socle.journaux import configurer_journaux

journal = logging.getLogger("formation.rappels")
# Un programme arrêté plus longtemps que cela n'envoie pas de vieux rappels en repartant.
RETARD_MAX = timedelta(hours=2)
VEILLE = timedelta(days=1)
FIN_ACCES = timedelta(days=7)
ABSENCE = timedelta(days=7)
HEURES_POLIES = (8, 20)  # à Bamako, à l'heure UTC


NOMS = {
    TypeSerie.EXERCICE.value: "Exercice",
    TypeSerie.QUIZ.value: "Quiz",
    TypeSerie.EXAMEN.value: "Examen blanc",
}


def nom_genre(serie: Serie) -> str:
    if serie.est_mensuelle:
        return "Grand exercice du mois"
    return NOMS[serie.type]


async def _comptes_par_passage(
    session: AsyncSession, serie: Serie, *, ont_participe: bool
) -> list[UUID]:
    """Les comptes acceptés qui ont commencé cette série, ou ceux qui ne l'ont pas terminée."""
    condition = [Tentative.serie_id == serie.id, Tentative.inscription_id == Inscription.id]
    if not ont_participe:
        condition.append(Tentative.terminee_le.is_not(None))
    trouvee = select(Tentative.id).where(*condition).exists()
    return list(
        await session.scalars(
            select(Inscription.compte_id).where(
                Inscription.promotion_id == serie.promotion_id,
                acces.est_ouvert(passage.maintenant()),
                trouvee if ont_participe else ~trouvee,
            )
        )
    )


async def _a_envoyer(
    session: AsyncSession, parametres: ParametresFormation, instant: datetime
) -> list[tuple[str, list[UUID], str]]:
    messages: list[tuple[str, list[UUID], str]] = []
    series = await session.scalars(
        select(Serie).where(
            Serie.statut == StatutSerie.PUBLIEE,
            Serie.ouvre_le <= instant,
            (Serie.ouvre_le > instant - RETARD_MAX) | (Serie.ferme_le > instant - RETARD_MAX),
        )
    )
    avance = timedelta(hours=parametres.rappel_fermeture_heures)
    for serie in series.all():
        nom = f"{nom_genre(serie)} : {serie.titre}"
        if serie.ouvre_le > instant - RETARD_MAX and (
            serie.ferme_le is None or instant < serie.ferme_le
        ):
            comptes = await acces.comptes_acceptes(session, serie.promotion_id)
            messages.append((f"ouverture:{serie.id}", comptes, f"C'est ouvert. {nom}."))
        if serie.type == TypeSerie.EXERCICE or serie.ferme_le is None:
            continue
        # Un quiz court (une heure) n'est rappelé qu'à mi-parcours, pas dès son ouverture.
        limite = serie.ferme_le - min(avance, (serie.ferme_le - serie.ouvre_le) / 2)
        if limite <= instant < serie.ferme_le:
            comptes = await _comptes_par_passage(session, serie, ont_participe=False)
            quand = f"{serie.ferme_le:%d/%m à %H:%M}"  # Bamako est à l'heure UTC
            messages.append((f"fermeture:{serie.id}", comptes, f"Ferme le {quand}. {nom}."))
        elif instant >= serie.ferme_le:
            comptes = await _comptes_par_passage(session, serie, ont_participe=True)
            quoi = (
                "et le classement sont ouverts" if serie.type == TypeSerie.QUIZ else "est ouverte"
            )
            texte = f"La correction {quoi}. {nom}."
            messages.append((f"resultats:{serie.id}", comptes, texte))
    # Un staff dont le groupe Telegram est relié s'annonce dans ce groupe (formation.conduite).
    staff_annonce = (
        select(Staff.id)
        .join(Groupe, Groupe.promotion_id == Staff.promotion_id)
        .where(Staff.expose_id == Expose.id)
        .exists()
    )
    exposes = await session.scalars(
        select(Expose).where(
            Expose.prevu_le > instant, Expose.prevu_le <= instant + VEILLE, ~staff_annonce
        )
    )
    for expose in exposes.all():
        lieu = f", {expose.lieu}" if expose.lieu else ""
        texte = f"Exposé le {expose.prevu_le:%d/%m à %H:%M}{lieu} : {expose.titre}."
        comptes = await acces.comptes_acceptes(session, expose.promotion_id)
        # L'heure est dans la clé : un exposé déplacé est rappelé à sa nouvelle date.
        cle = f"expose:{expose.id}:{expose.prevu_le:%Y%m%d%H%M}"
        messages.append((cle, comptes, texte))
    fins = await session.scalars(
        select(Inscription)
        .options(selectinload(Inscription.promotion))
        .where(
            Inscription.statut == StatutInscription.ACCEPTEE,
            Inscription.expire_le > instant,
            Inscription.expire_le <= instant + FIN_ACCES,
        )
    )
    for inscription in fins.all():
        fin = inscription.expire_le
        texte = f"Votre accès à « {inscription.promotion.titre} » se termine le {fin:%d/%m}."
        # La date est dans la clé : un accès prolongé est rappelé à sa nouvelle fin.
        cle = f"acces:{inscription.id}:{fin:%Y%m%d}"
        messages.append((cle, [inscription.compte_id], texte))
    return messages + await _absents(session, instant)


async def _absents(session: AsyncSession, instant: datetime) -> list[tuple[str, list[UUID], str]]:
    """Une semaine sans réponse, et il reste un exercice à faire. Jamais la nuit, jamais après deux
    semaines : passé ce délai, insister n'aide plus."""
    if not HEURES_POLIES[0] <= instant.hour < HEURES_POLIES[1]:
        return []
    fait = (
        select(Tentative.id)
        .where(Tentative.serie_id == Serie.id, Tentative.inscription_id == Inscription.id)
        .exists()
    )
    a_faire = (
        select(Serie.id)
        .where(
            Serie.promotion_id == Inscription.promotion_id,
            Serie.statut == StatutSerie.PUBLIEE,
            Serie.type == TypeSerie.EXERCICE,
            Serie.ouvre_le <= instant,
            Serie.ferme_le.is_(None) | (Serie.ferme_le > instant),
            select(Question.id)
            .where(Question.serie_id == Serie.id, Question.retiree_le.is_(None))
            .exists(),
            ~fait,
        )
        .exists()
    )
    derniere = func.coalesce(Inscription.active_le, Inscription.cree_le)
    absents = await session.scalars(
        select(Inscription)
        .join(Promotion, Promotion.id == Inscription.promotion_id)
        .where(
            acces.est_ouvert(instant),
            Promotion.archivee_le.is_(None),
            Inscription.relances,
            derniere <= instant - ABSENCE,
            derniere > instant - 2 * ABSENCE,
            a_faire,
        )
    )
    return [
        (
            f"relance:{i.id}:{i.active_le or i.cree_le:%Y%m%d}",
            [i.compte_id],
            "Un exercice vous attend : cinq minutes suffisent pour reprendre. "
            "Pour ne plus recevoir ce rappel, voyez « Mon compte ».",
        )
        for i in absents
    ]


async def passer(
    sessions: async_sessionmaker[AsyncSession], parametres: ParametresFormation
) -> int:
    """Envoie les rappels dus ; renvoie leur nombre. La clé et l'envoi vont ensemble : si Comptes
    ne répond pas, rien n'est noté et le rappel repart au passage suivant."""
    instant = passage.maintenant()
    async with sessions() as session:
        await reglages.noter_passage(session, instant)
        await medias.nettoyer(session, instant)
        await session.commit()
        dus = await _a_envoyer(session, parametres, instant)
    nombre = 0
    for cle, comptes, texte in dus:
        async with sessions() as session:
            nouvelle = await session.scalar(
                insert(RappelEnvoye)
                .values(cle=cle, envoye_le=instant)
                .on_conflict_do_nothing()
                .returning(RappelEnvoye.cle)
            )
            if nouvelle is None:
                continue
            await ecrire(parametres, comptes, f"{texte} {parametres.url_publique}".strip())
            await session.commit()
            nombre += 1
    return nombre


async def principal() -> None:
    configurer_journaux("formation-rappels")
    parametres = ParametresFormation()
    if not (parametres.url_comptes and parametres.cle_services.get_secret_value()):
        journal.info("Telegram non réglé : pas de rappel (voir docs/formation.md)")
        await asyncio.Event().wait()
        return
    sessions = fabrique_sessions(creer_moteur(parametres.database_url))
    await asyncio.gather(
        _sans_fin("Rappels envoyés", lambda: passer(sessions, parametres), 60),
        # Trois secondes : une étape de staff commence à l'heure, pas une minute après.
        _sans_fin("Pas de staff", lambda: conduite.passer(sessions, parametres), 3),
    )


async def _sans_fin(nom: str, passer_une_fois: Callable[[], Awaitable[int]], pause: float) -> None:
    while True:
        try:
            if nombre := await passer_une_fois():
                journal.info("%s : %s", nom, nombre)
        except Exception:  # noqa: BLE001 - Comptes ou la base injoignable : nouvel essai
            journal.exception("%s : échec", nom)
        await asyncio.sleep(pause)


if __name__ == "__main__":
    asyncio.run(principal())
