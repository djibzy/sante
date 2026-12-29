"""Durées de conservation (loi n° 2013-015 sur les données personnelles), appliquées chaque nuit
par `python -m campagnes.entretien`. C'est ce que la notice promet à chaque personne :

- une demande d'espace refusée, ou restée sans décision, est effacée après
  `demandes_conservation_jours` ; un accès retiré depuis ce même délai aussi, avec sa demande ;
- quand la conservation d'une campagne est finie (sa fin + `conservation_jours`, ou la date
  fixée par la direction), ce qui y désigne des bénévoles est effacé : missions, relevés,
  signalements, accès des bénévoles qui n'avaient qu'elle (avec leur demande), fiches de ceux
  qui n'ont plus ni mission ni accès ailleurs. Son bilan est figé juste avant : il ne contient
  que des totaux ;
- une inscription à un événement est effacée trente jours après lui ;
- une fiche sans mission ni accès, que personne n'a reprise depuis `fiches_sans_suite_jours`
  (une liste importée dont les personnes ne sont pas venues), est effacée ;
- les adresses IP du journal d'audit sont retirées après un an ; l'action reste tracée.

Le cadrage, les activités, les contenus et les plans restent : ils ne désignent aucun bénévole.
La direction, le responsable des bénévoles et le partenaire gardent leur accès à la campagne
close, pour en lire le bilan ; c'est le propriétaire qui retire ces accès.
"""

import logging
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from sqlalchemy import CursorResult, Integer, and_, cast, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from campagnes import acces, bilans, capacite, horloge, identite
from campagnes.config import ParametresCampagnes
from campagnes.models import (
    Affectation,
    AvisDonne,
    Campagne,
    Conversation,
    DemandeAcces,
    Evenement,
    InscriptionEvenement,
    JournalAudit,
    Membre,
    Profil,
    Proposition,
    ReleveDigital,
    Signalement,
    membres_campagnes,
)
from campagnes.referentiel import (
    FERMEES,
    Cycle,
    Role,
    StatutDemande,
    StatutMembre,
    StatutProposition,
)
from socle.audit import journaliser

INSCRIPTIONS_GARDEES = timedelta(days=30)
UN_AN = timedelta(days=365)
journal = logging.getLogger(__name__)


@dataclass
class Bilan:
    demandes: int = 0
    acces_retires: int = 0
    campagnes: int = 0
    erreurs: int = 0
    missions: int = 0
    releves: int = 0
    acces: int = 0
    fiches: int = 0
    fiches_sans_suite: int = 0
    adresses_ip: int = 0


def _lignes(resultat: object) -> int:
    return resultat.rowcount if isinstance(resultat, CursorResult) else 0


async def conserver(
    sessions: async_sessionmaker[AsyncSession], parametres: ParametresCampagnes
) -> Bilan:
    bilan = Bilan()
    maintenant = horloge.maintenant()
    async with sessions() as session:
        limite = maintenant - timedelta(days=parametres.demandes_conservation_jours)
        bilan.demandes = _lignes(
            await session.execute(
                delete(DemandeAcces).where(
                    or_(
                        and_(
                            DemandeAcces.statut == StatutDemande.REFUSEE,
                            DemandeAcces.decide_le < limite,
                        ),
                        # Sans décision depuis son dernier envoi (l'accord y est daté).
                        and_(
                            DemandeAcces.statut == StatutDemande.EN_ATTENTE,
                            DemandeAcces.consenti_le < limite,
                        ),
                    )
                )
            )
        )
        # Une proposition de partenaire déclinée ou retirée suit la même règle.
        await session.execute(
            delete(Proposition).where(
                Proposition.statut.in_((StatutProposition.DECLINEE, StatutProposition.RETIREE)),
                Proposition.modifie_le < limite,
            )
        )
        # Trente jours après un événement, on ne sait plus qui y était inscrit : reste son compte.
        await session.execute(
            delete(InscriptionEvenement).where(
                InscriptionEvenement.evenement_id.in_(
                    select(Evenement.id).where(
                        Evenement.jour < horloge.aujourd_hui() - INSCRIPTIONS_GARDEES
                    )
                )
            )
        )
        # Un accès retiré ne sert plus : passé le délai, il s'efface avec la demande qui
        # l'avait ouvert. La fiche d'un bénévole, elle, suit ses campagnes.
        retires = select(Membre.compte_id).where(
            Membre.statut == StatutMembre.RETIRE, Membre.modifie_le < limite
        )
        await session.execute(delete(DemandeAcces).where(DemandeAcces.compte_id.in_(retires)))
        bilan.acces_retires = _lignes(
            await session.execute(
                delete(Membre).where(
                    Membre.statut == StatutMembre.RETIRE, Membre.modifie_le < limite
                )
            )
        )
        # Une fiche que rien ne rattache à une campagne ne reste pas indéfiniment.
        ancienne = maintenant - timedelta(days=parametres.fiches_sans_suite_jours)
        sans_suite = list(
            await session.scalars(
                select(Profil.id)
                .where(
                    Profil.modifie_le < ancienne,
                    ~select(Affectation.id).where(Affectation.profil_id == Profil.id).exists(),
                    ~select(Membre.id).where(Membre.profil_id == Profil.id).exists(),
                )
                .with_for_update()
            )
        )
        if sans_suite:
            bilan.fiches_sans_suite = _lignes(
                await session.execute(delete(Profil).where(Profil.id.in_(sans_suite)))
            )
            await capacite.liberer(session, "profils", bilan.fiches_sans_suite)
        bilan.adresses_ip = _lignes(
            await session.execute(
                update(JournalAudit)
                .where(
                    JournalAudit.cree_le < maintenant - UN_AN, JournalAudit.adresse_ip.is_not(None)
                )
                .values(adresse_ip=None)
            )
        )
        if bilan.demandes or bilan.acces_retires or bilan.fiches_sans_suite:
            journaliser(
                session,
                JournalAudit,
                action="demandes.effacees",
                objet_type="demande",
                details={
                    "par": "conservation",
                    "demandes": bilan.demandes,
                    "acces_retires": bilan.acces_retires,
                    "fiches_sans_suite": bilan.fiches_sans_suite,
                },
            )
        echues = list(
            await session.scalars(
                select(Campagne.id)
                .where(
                    Campagne.nominatif_efface_le.is_(None),
                    func.coalesce(
                        Campagne.conservation_jusqu_au,
                        Campagne.fin_le + cast(parametres.conservation_jours, Integer),
                    )
                    < horloge.aujourd_hui(),
                )
                .order_by(Campagne.numero)
            )
        )
        await session.commit()

    # Une transaction par campagne : une erreur sur l'une est notée, annulée, et n'empêche pas
    # les autres ; elle sera retentée la nuit suivante.
    for campagne_id in echues:
        async with sessions() as session:
            try:
                campagne = await session.get(Campagne, campagne_id, with_for_update=True)
                if campagne is None or campagne.nominatif_efface_le is not None:
                    continue
                fin = acces.fin_de_conservation(campagne, parametres)
                if fin is None or horloge.aujourd_hui() <= fin:
                    continue
                effacement = await _effacer(session, campagne)
                await session.commit()
            except Exception:
                await session.rollback()
                bilan.erreurs += 1
                journal.exception("Effacement impossible", extra={"campagne": str(campagne_id)})
                continue
        bilan.campagnes += 1
        bilan.missions += effacement.missions
        bilan.releves += effacement.releves
        bilan.acces += effacement.acces
        bilan.fiches += effacement.fiches
    return bilan


async def _effacer(session: AsyncSession, campagne: Campagne) -> Bilan:
    """Efface ce qui désigne des personnes dans cette campagne, après avoir figé ses totaux.
    Rend ce qui a été effacé ; rien n'est définitif avant la validation de la transaction."""
    campagne.bilan_fige = await bilans.calculer(session, campagne)

    # Les fiches à revoir à la fin : celles qui ont une mission ici, ou un accès bénévole ici.
    fiches: set[UUID] = set(
        await session.scalars(
            select(Affectation.profil_id).where(Affectation.campagne_id == campagne.id).distinct()
        )
    )
    benevoles = list(
        await session.scalars(
            select(Membre)
            .where(
                Membre.role == Role.BENEVOLE,
                Membre.id.in_(
                    select(membres_campagnes.c.membre_id).where(
                        membres_campagnes.c.campagne_id == campagne.id
                    )
                ),
            )
            .options(selectinload(Membre.campagnes))
            .with_for_update(of=Membre)
        )
    )
    fiches |= {m.profil_id for m in benevoles if m.profil_id}

    releves = _lignes(
        await session.execute(delete(ReleveDigital).where(ReleveDigital.campagne_id == campagne.id))
    )
    missions = _lignes(
        await session.execute(delete(Affectation).where(Affectation.campagne_id == campagne.id))
    )
    await capacite.liberer(session, "affectations", missions)
    # Les signalements portent un texte et un auteur ; la marque « a donné son avis » un compte.
    # Les totaux des avis, eux, sont dans le bilan figé.
    signalements = _lignes(
        await session.execute(delete(Signalement).where(Signalement.campagne_id == campagne.id))
    )
    await session.execute(delete(AvisDonne).where(AvisDonne.campagne_id == campagne.id))
    # Les discussions portent des noms et des textes : salons et conversations privées, avec
    # leurs messages et où chacun en était.
    discussions = _lignes(
        await session.execute(delete(Conversation).where(Conversation.campagne_id == campagne.id))
    )
    # Les attestations remises restent vérifiables par leur numéro, sans le nom du titulaire.
    await identite.oublier_campagne(session, campagne)

    # La campagne sort du périmètre des bénévoles. Celui qui n'en garde aucune autre n'a plus
    # d'accès : il s'efface avec la demande qui l'avait ouvert, et la personne pourra en refaire
    # une pour une autre campagne.
    clos = 0
    for membre in benevoles:
        membre.campagnes = [c for c in membre.campagnes if c.id != campagne.id]
        if membre.campagnes:
            continue
        await session.execute(
            delete(DemandeAcces).where(DemandeAcces.compte_id == membre.compte_id)
        )
        await session.delete(membre)
        clos += 1
    await session.flush()

    effacees = 0
    if fiches:
        sans_suite = (
            select(Profil.id)
            .where(
                Profil.id.in_(fiches),
                ~select(Affectation.id).where(Affectation.profil_id == Profil.id).exists(),
                ~select(Membre.id).where(Membre.profil_id == Profil.id).exists(),
            )
            .with_for_update()
        )
        orphelines = list(await session.scalars(sans_suite))
        if orphelines:
            effacees = _lignes(
                await session.execute(delete(Profil).where(Profil.id.in_(orphelines)))
            )
            await capacite.liberer(session, "profils", effacees)

    avant = campagne.cycle
    if campagne.cycle not in FERMEES:
        campagne.cycle = Cycle.CLOTUREE
    if campagne.cloturee_le is None:
        campagne.cloturee_le = horloge.maintenant()
    campagne.nominatif_efface_le = horloge.maintenant()
    campagne.revision += 1
    journaliser(
        session,
        JournalAudit,
        action="campagne.nominatif_efface",
        objet_type="campagne",
        objet_id=campagne.reference,
        details={
            "par": "conservation",
            "missions": missions,
            "releves": releves,
            "signalements": signalements,
            "discussions": discussions,
            "acces": clos,
            "fiches": effacees,
            "cycle_avant": avant,
        },
    )
    return Bilan(missions=missions, releves=releves, acces=clos, fiches=effacees)
