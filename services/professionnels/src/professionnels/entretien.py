"""Durées de conservation, chaque nuit :

- les photos d'un diplôme, 30 jours après la décision (la fiche garde seulement le résultat) ;
- la fiche d'une demande refusée et sans suite, après 90 jours ;
- les adresses IP du journal, après un an.

Il rejoue aussi le retrait du prix professionnel de Bibou pour les fiches suspendues, au cas où le
service Comptes ne répondait pas le jour de la suspension.

    python -m professionnels.entretien
"""

import asyncio
import logging
from datetime import timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from professionnels import horloge, prix_bibou
from professionnels.config import ParametresProfessionnels
from professionnels.models import JournalAudit, Photo, Profil, StatutProfil
from socle.db import creer_moteur, fabrique_sessions
from socle.journaux import configurer_journaux

journal = logging.getLogger("professionnels.entretien")


async def passer(
    sessions: async_sessionmaker[AsyncSession], parametres: ParametresProfessionnels
) -> dict[str, int]:
    instant = horloge.maintenant()

    def limite(jours: int) -> object:
        return instant - timedelta(days=jours)

    decidees = select(Profil.id).where(
        Profil.statut != StatutProfil.EN_ATTENTE,
        Profil.decide_le < limite(parametres.photos_jours_apres_decision),
    )
    async with sessions() as session:
        photos = await session.execute(
            delete(Photo).where(Photo.profil_id.in_(decidees)).returning(Photo.id)
        )
        refus = await session.execute(
            delete(Profil)
            .where(
                Profil.statut == StatutProfil.REFUSE,
                Profil.decide_le < limite(parametres.refus_jours),
            )
            .returning(Profil.id)
        )
        adresses = await session.execute(
            update(JournalAudit)
            .where(
                JournalAudit.adresse_ip.is_not(None),
                JournalAudit.cree_le < limite(parametres.adresses_ip_jours),
            )
            .values(adresse_ip=None)
            .returning(JournalAudit.id)
        )
        bilan = {
            "photos": len(photos.all()),
            "refus": len(refus.all()),
            "adresses": len(adresses.all()),
        }
        suspendus = list(
            await session.scalars(
                select(Profil.compte_id).where(Profil.statut == StatutProfil.SUSPENDU)
            )
        )
        await session.commit()
    bilan["prix_retires"] = await prix_bibou.retirer(parametres, suspendus)
    return bilan


async def principal() -> None:
    configurer_journaux("professionnels-entretien")
    parametres = ParametresProfessionnels()
    moteur = creer_moteur(parametres.database_url, pool=False)
    bilan = await passer(fabrique_sessions(moteur), parametres)
    await moteur.dispose()
    journal.info("Effacés : %s", bilan)


if __name__ == "__main__":
    asyncio.run(principal())
