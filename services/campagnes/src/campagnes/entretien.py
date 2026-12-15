"""Entretien de la nuit : applique les durées de conservation (campagnes.conservation), efface
les vidéos des campagnes clôturées depuis plus d'un jour et retire du disque les fichiers
qu'aucune campagne ne cite plus.

python -m campagnes.entretien
"""

import asyncio
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from campagnes import fichiers, horloge
from campagnes.config import ParametresCampagnes
from campagnes.conservation import conserver
from campagnes.models import Campagne, Fichier, JournalAudit, ReleveDigital
from campagnes.referentiel import FERMEES
from socle.audit import journaliser
from socle.db import creer_moteur, fabrique_sessions


@dataclass(frozen=True)
class VideosEffacees:
    campagnes: int = 0
    fichiers: int = 0
    octets: int = 0


async def effacer_les_videos(
    sessions: async_sessionmaker[AsyncSession], parametres: ParametresCampagnes
) -> VideosEffacees:
    """Les vidéos (et leurs miniatures) des campagnes clôturées ou archivées depuis plus de
    `videos_jours_apres_cloture` jours : effacées de la base, puis du disque. Le reste des
    fichiers (affiches, PDF, logos de l'attestation) est gardé."""
    dossier = fichiers.dossier(parametres)
    limite = horloge.maintenant() - timedelta(days=parametres.videos_jours_apres_cloture)
    bilan = VideosEffacees()
    async with sessions() as session:
        echues = list(
            await session.scalars(
                select(Campagne).where(
                    Campagne.cycle.in_(FERMEES),
                    Campagne.cloturee_le.is_not(None),
                    Campagne.cloturee_le <= limite,
                )
            )
        )
    for campagne in echues:
        async with sessions() as session, session.begin():
            videos = select(Fichier.id).where(
                Fichier.campagne_id == campagne.id, Fichier.type_mime.startswith("video/")
            )
            lignes = list(
                await session.scalars(
                    select(Fichier)
                    .where(
                        Fichier.campagne_id == campagne.id,
                        or_(Fichier.id.in_(videos), Fichier.miniature_de.in_(videos)),
                    )
                    .with_for_update()
                )
            )
            if not lignes:
                continue
            chemins = [fichiers.chemin(dossier, f) for f in lignes]
            octets = sum(f.taille for f in lignes)
            for f in sorted(lignes, key=lambda f: f.miniature_de is None):
                await session.delete(f)  # les miniatures d'abord
            journaliser(
                session,
                JournalAudit,
                action="fichier.videos_effacees",
                objet_type="campagne",
                objet_id=campagne.reference,
                details={"par": "entretien", "fichiers": len(lignes), "octets": octets},
            )
        # Après l'enregistrement : un effacement interrompu est repris par le ramassage.
        fichiers.retirer(dossier, chemins)
        bilan = VideosEffacees(
            bilan.campagnes + 1, bilan.fichiers + len(lignes), bilan.octets + octets
        )
    return bilan


async def ramasser_les_fichiers(sessions: async_sessionmaker[AsyncSession], dossier: Path) -> int:
    """Efface du disque les fichiers qu'aucune ligne ne cite plus : un dépôt interrompu avant
    son enregistrement, une suppression dont l'effacement n'a pas abouti, la capture d'un relevé
    effacé ou remplacée."""
    connus: dict[UUID, set[str]] = {}
    async with sessions() as session:
        for fichier in await session.scalars(select(Fichier)):
            connus.setdefault(fichier.campagne_id, set()).add(
                fichiers.chemin(dossier, fichier).name
            )
        # Les captures jointes aux relevés : effacées du disque avec leur relevé.
        for releve in await session.scalars(
            select(ReleveDigital).where(ReleveDigital.capture_id.is_not(None))
        ):
            capture = fichiers.chemin_capture(dossier, releve)
            if capture is not None:
                connus.setdefault(releve.campagne_id, set()).add(capture.name)
    perdus = fichiers.orphelins(dossier, connus)
    fichiers.retirer(dossier, perdus)
    return len(perdus)


async def entretien(database_url: str | None = None) -> str:
    parametres = ParametresCampagnes()
    moteur = creer_moteur(database_url or parametres.database_url, pool=False)
    try:
        sessions = fabrique_sessions(moteur)
        bilan = await conserver(sessions, parametres)
        videos = await effacer_les_videos(sessions, parametres)
        ramasses = await ramasser_les_fichiers(sessions, fichiers.dossier(parametres))
    finally:
        await moteur.dispose()
    return (
        f"Effacés : {bilan.demandes} demande(s), {bilan.acces_retires} accès retiré(s) ; "
        f"{bilan.campagnes} campagne(s) arrivée(s) à échéance ({bilan.missions} mission(s), "
        f"{bilan.releves} relevé(s), {bilan.acces} accès, {bilan.fiches} fiche(s)) ; "
        f"{bilan.fiches_sans_suite} fiche(s) sans suite ; adresses IP retirées du journal : "
        f"{bilan.adresses_ip} ; vidéos effacées après la clôture : {videos.fichiers} fichier(s), "
        f"{videos.octets // (1024 * 1024)} Mo, {videos.campagnes} campagne(s) ; "
        f"fichiers sans ligne retirés du disque : {ramasses}"
        + (
            f" ; {bilan.erreurs} campagne(s) en erreur, à relire dans les journaux"
            if bilan.erreurs
            else ""
        )
    )


if __name__ == "__main__":
    print(asyncio.run(entretien()))
