"""Durées de conservation, chaque nuit :

- les photos d'un diplôme, 30 jours après la décision (la fiche garde seulement le résultat) ;
- la fiche d'une demande refusée et sans suite, après 90 jours ;
- « Je cherche un poste », sans nouvelle de la personne depuis 90 jours ;
- les inscriptions à une formation, 60 jours après sa fin ;
- les discussions des groupes anonymes, un an après leur dernière réponse ;
- les exclusions de ces groupes, une fois finies ;
- les adresses IP du journal, après un an.

Il envoie le rappel « Plus que trois jours pour répondre », une fois par annonce.

Il rejoue aussi le retrait du prix professionnel de Bibou pour les fiches suspendues, au cas où le
service Comptes ne répondait pas le jour de la suspension.

    python -m professionnels.entretien
"""

import asyncio
import logging
from datetime import timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from professionnels import horloge, prix_bibou
from professionnels.config import ParametresProfessionnels
from professionnels.messager import annoncer
from professionnels.models import (
    Annonce,
    Changement,
    ExclusionGroupe,
    Inscrit,
    JournalAudit,
    MessageGroupe,
    Photo,
    Profil,
    StatutAnnonce,
    StatutProfil,
)
from professionnels.routes.annonces import comptes_vises
from socle.db import creer_moteur, fabrique_sessions
from socle.journaux import configurer_journaux

journal = logging.getLogger("professionnels.entretien")


async def rappeler(
    sessions: async_sessionmaker[AsyncSession], parametres: ParametresProfessionnels
) -> int:
    """« Plus que trois jours pour répondre », à qui a demandé les alertes de ce métier. Rien pour
    une annonce parue depuis moins d'un jour : l'alerte vient de partir. Notée avant l'envoi : une
    panne fait manquer un rappel, jamais en envoyer deux."""
    instant = horloge.maintenant()
    jour = instant.date()
    async with sessions() as session:
        annonces = list(
            await session.scalars(
                select(Annonce)
                .where(
                    Annonce.statut == StatutAnnonce.PUBLIEE,
                    Annonce.inscriptions_ouvertes.is_(True),
                    Annonce.rappel_envoye_le.is_(None),
                    Annonce.publiee_le < instant - timedelta(days=1),
                    Annonce.date_limite > jour,
                    Annonce.date_limite <= jour + timedelta(days=parametres.rappel_jours_avant),
                )
                .with_for_update(skip_locked=True)
            )
        )
        envois = []
        for annonce in annonces:
            annonce.rappel_envoye_le = instant
            assert annonce.date_limite is not None
            restant = (annonce.date_limite - jour).days
            quand = "Dernier jour demain" if restant == 1 else f"Plus que {restant} jours"
            texte = (
                f"{quand} pour répondre : {annonce.titre}, {annonce.lieu}. "
                f"{parametres.url_publique}/annonces?type={annonce.type}"
            )
            envois.append((await comptes_vises(session, annonce), texte))
        await session.commit()
    for comptes, texte in envois:
        await annoncer(parametres, comptes, texte)
    return len(envois)


async def passer(
    sessions: async_sessionmaker[AsyncSession], parametres: ParametresProfessionnels
) -> dict[str, int]:
    instant = horloge.maintenant()

    def limite(jours: int) -> object:
        return instant - timedelta(days=jours)

    decidees = select(Profil.id).where(
        Profil.statut != StatutProfil.EN_ATTENTE,
        Profil.decide_le < limite(parametres.photos_jours_apres_decision),
        # Un nouveau diplôme attend sa décision : ses photos servent encore.
        Profil.id.not_in(
            select(Changement.profil_id).where(Changement.statut == StatutProfil.EN_ATTENTE)
        ),
    )
    changements_refuses = select(Profil.id).where(Profil.decide_le < limite(parametres.refus_jours))
    fin = func.coalesce(Annonce.fin_le, Annonce.debut_le, Annonce.date_limite)
    formations_finies = select(Annonce.id).where(
        fin < instant.date() - timedelta(days=parametres.inscrits_jours_apres_formation)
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
        await session.execute(
            delete(Changement).where(
                Changement.statut == StatutProfil.REFUSE,
                Changement.profil_id.in_(changements_refuses),
            )
        )
        disponibles = list(
            await session.scalars(
                update(Profil)
                .where(Profil.disponible_le < limite(parametres.disponible_jours))
                .values(disponible_le=None, disponible_contact="")
                .returning(Profil.compte_id)
            )
        )
        inscrits = await session.execute(
            delete(Inscrit).where(Inscrit.annonce_id.in_(formations_finies)).returning(Inscrit.id)
        )
        # Les réponses et les signalements partent avec la question.
        dernieres = (
            select(func.coalesce(MessageGroupe.reponse_a, MessageGroupe.id).label("racine"))
            .group_by("racine")
            .having(func.max(MessageGroupe.cree_le) < limite(30 * parametres.groupes_mois))
        )
        discussions = await session.execute(
            delete(MessageGroupe).where(MessageGroupe.id.in_(dernieres)).returning(MessageGroupe.id)
        )
        await session.execute(delete(ExclusionGroupe).where(ExclusionGroupe.jusqu_au < instant))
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
            "disponibilites": len(disponibles),
            "inscrits": len(inscrits.all()),
            "discussions_anonymes": len(discussions.all()),
            "adresses": len(adresses.all()),
        }
        suspendus = list(
            await session.scalars(
                select(Profil.compte_id).where(Profil.statut == StatutProfil.SUSPENDU)
            )
        )
        await session.commit()
    bilan["prix_retires"] = await prix_bibou.retirer(parametres, suspendus)
    await annoncer(
        parametres,
        disponibles,
        "Vous n'êtes plus indiqué comme cherchant un poste. Si vous cherchez toujours, dites-le de "
        f"nouveau dans votre espace. {parametres.url_publique}/espace",
    )
    bilan["rappels"] = await rappeler(sessions, parametres)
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
