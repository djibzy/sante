"""Entretien de la nuit : applique les durées de conservation (campagnes.conservation) et
retire du disque les fichiers qu'aucune campagne ne cite plus.

python -m campagnes.entretien
"""

import asyncio
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from campagnes import fichiers
from campagnes.config import ParametresCampagnes
from campagnes.conservation import conserver
from campagnes.models import Fichier, ReleveDigital
from socle.db import creer_moteur, fabrique_sessions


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
        ramasses = await ramasser_les_fichiers(sessions, fichiers.dossier(parametres))
    finally:
        await moteur.dispose()
    return (
        f"Effacés : {bilan.demandes} demande(s), {bilan.acces_retires} accès retiré(s) ; "
        f"{bilan.campagnes} campagne(s) arrivée(s) à échéance ({bilan.missions} mission(s), "
        f"{bilan.releves} relevé(s), {bilan.acces} accès, {bilan.fiches} fiche(s)) ; "
        f"{bilan.fiches_sans_suite} fiche(s) sans suite ; adresses IP retirées du journal : "
        f"{bilan.adresses_ip} ; fichiers sans ligne retirés du disque : {ramasses}"
        + (
            f" ; {bilan.erreurs} campagne(s) en erreur, à relire dans les journaux"
            if bilan.erreurs
            else ""
        )
    )


if __name__ == "__main__":
    print(asyncio.run(entretien()))
