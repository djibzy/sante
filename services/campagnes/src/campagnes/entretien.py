"""Entretien de la nuit : applique les durées de conservation (campagnes.conservation).

python -m campagnes.entretien
"""

import asyncio

from campagnes.config import ParametresCampagnes
from campagnes.conservation import conserver
from socle.db import creer_moteur, fabrique_sessions


async def entretien(database_url: str | None = None) -> str:
    parametres = ParametresCampagnes()
    moteur = creer_moteur(database_url or parametres.database_url, pool=False)
    try:
        bilan = await conserver(fabrique_sessions(moteur), parametres)
    finally:
        await moteur.dispose()
    return (
        f"Effacés : {bilan.demandes} demande(s), {bilan.acces_retires} accès retiré(s) ; "
        f"{bilan.campagnes} campagne(s) arrivée(s) à échéance ({bilan.missions} mission(s), "
        f"{bilan.releves} relevé(s), {bilan.acces} accès, {bilan.fiches} fiche(s)) ; "
        f"{bilan.fiches_sans_suite} fiche(s) sans suite ; adresses IP retirées du journal : "
        f"{bilan.adresses_ip}"
        + (
            f" ; {bilan.erreurs} campagne(s) en erreur, à relire dans les journaux"
            if bilan.erreurs
            else ""
        )
    )


if __name__ == "__main__":
    print(asyncio.run(entretien()))
