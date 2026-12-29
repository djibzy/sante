"""Durées de conservation (loi n° 2013-015 sur les données personnelles) : ce qui n'a plus à
être gardé est effacé ou anonymisé, chaque nuit, par le processus d'envoi.

- SMS : effacés 3 ans après leur création.
- Messages du fil d'une commande : effacés 3 ans après la fin de l'affaire (commande remise,
  annulée, devis refusé), images comprises. Les propositions acceptées, qui font foi, restent
  avec la commande jusqu'à son anonymisation.
- Commandes sans suite (annulées, devis refusés ou restés sans réponse, jamais confirmées) :
  anonymisées 3 ans après leur dernière modification ; commandes facturées : 10 ans après la
  facture (obligation comptable OHADA). Montants, articles et facture restent, pour les
  comptes ; nom, téléphone, adresse, courriel, notes et textes brodés disparaissent.
- Logos envoyés pour une broderie : effacés avec la commande anonymisée, ou au bout d'une
  semaine si aucune commande ne les reprend.
- Avis refusés : effacés 30 jours après la décision (ils peuvent contenir ce qu'on a refusé
  de publier, une information médicale par exemple).
- Tentatives de paiement en ligne jamais abouties : effacées après 90 jours.
- Photos jointes aux demandes de tenue (on y voit souvent une personne) : effacées 30 jours après
  le traitement de la demande, et au plus tard 6 mois après leur envoi ; la demande reste.
- Codes de parrainage : le téléphone et le compte sont retirés 3 ans après la fin du code. Cartes
  cadeaux : les noms sont retirés 10 ans après la vente, comme pour les factures.
- Adresses IP du journal d'audit : effacées après un an ; l'action reste tracée.
"""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from sqlalchemy import ColumnElement, CursorResult, and_, delete, exists, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from boutique import logos, photos_demandes
from boutique.commandes.cycle import Statut
from boutique.messagerie import images
from boutique.messagerie.etats import EtatProposition
from boutique.models import (
    Avis,
    AvisEquipe,
    CarteCadeau,
    CodePromo,
    Commande,
    DemandeContact,
    EvenementCommande,
    Facture,
    JournalAudit,
    LigneCommande,
    Message,
    Notification,
    OrdreFabrication,
    TransactionPaiement,
)
from socle.audit import journaliser

ANONYME = "anonyme"
NOM_ANONYME = "Client anonymisé"
SANS_SUITE = (
    Statut.ANNULEE,
    Statut.DEVIS_REFUSE,
    Statut.DEVIS_DEMANDE,
    Statut.DEVIS_ENVOYE,
    Statut.EN_ATTENTE,
    Statut.ACOMPTE_ATTENDU,
)
# L'affaire est finie : plus rien ne se passera sur cette commande.
CLOSES = (Statut.LIVREE, Statut.ANNULEE, Statut.DEVIS_REFUSE)
ANS = timedelta(days=365)


@dataclass
class Bilan:
    sms: int = 0
    commandes: int = 0
    messages: int = 0
    avis: int = 0
    tentatives: int = 0
    adresses_ip: int = 0
    photos_demandes: int = 0
    logos: int = 0  # logos orphelins effacés du disque


def _nombre(resultat: object) -> int:
    return resultat.rowcount if isinstance(resultat, CursorResult) else 0


async def effacer_messages(
    session: AsyncSession, commandes: list[UUID], *, garder_les_accords: bool
) -> tuple[int, list[str]]:
    """Efface les messages de ces commandes. Renvoie leur nombre et les images à supprimer du
    disque une fois la transaction validée (voir supprimer_images)."""
    if not commandes:
        return 0, []
    condition: ColumnElement[bool] = Message.commande_id.in_(commandes)
    if garder_les_accords:
        condition = and_(
            condition, or_(Message.etat.is_(None), Message.etat != EtatProposition.ACCEPTEE)
        )
    fichiers = [
        nom
        for nom in await session.scalars(
            select(Message.image).where(condition, Message.image.is_not(None))
        )
        if nom
    ]
    efface = await session.execute(delete(Message).where(condition))
    return _nombre(efface), fichiers


def supprimer_images(dossier_medias: Path | None, fichiers: list[str]) -> None:
    """Images des messages et logos des clients (noms uniques : chacun n'est que dans l'un
    des deux dossiers)."""
    if dossier_medias is not None:
        for nom in fichiers:
            images.supprimer(dossier_medias, nom)
        logos.supprimer(dossier_medias, fichiers)


async def anonymiser(session: AsyncSession, commandes: list[UUID]) -> list[str]:
    """Retire des commandes tout ce qui désigne la personne ; montants et articles restent.
    Renvoie les images de leurs messages et leurs logos, à supprimer du disque après
    validation."""
    if not commandes:
        return []
    envoyes = [
        nom
        for nom in await session.scalars(
            select(LigneCommande.logo).where(
                LigneCommande.commande_id.in_(commandes), LigneCommande.logo.is_not(None)
            )
        )
        if nom
    ]
    await session.execute(
        update(Commande)
        .where(Commande.id.in_(commandes))
        .values(
            nom_client=NOM_ANONYME,
            telephone=ANONYME,
            email=None,
            adresse="",
            note_client="",
            client_id=None,
            ordres_verifies=[],
            epreuve_validee=None,
            cadeau=None,
        )
    )
    await session.execute(
        update(LigneCommande)
        .where(LigneCommande.commande_id.in_(commandes))
        .values(
            personnalisation=None, logo=None, emplacement_logo=None, en_tete=None, creation=None
        )
    )
    await session.execute(
        update(OrdreFabrication)
        .where(OrdreFabrication.commande_id.in_(commandes))
        .values(personnalisation=None, logo=None, emplacement_logo=None)
    )
    await session.execute(
        update(EvenementCommande)
        .where(EvenementCommande.commande_id.in_(commandes))
        .values(note="")
    )
    # Les avis de l'équipe peuvent citer le client : ils partent avec ce qui le désigne.
    await session.execute(delete(AvisEquipe).where(AvisEquipe.commande_id.in_(commandes)))
    _, fichiers = await effacer_messages(session, commandes, garder_les_accords=False)
    return fichiers + envoyes


async def _anonymiser_commandes(
    session: AsyncSession, maintenant: datetime
) -> tuple[int, list[str]]:
    facturee = exists().where(Facture.commande_id == Commande.id)
    facture_ancienne = exists().where(
        Facture.commande_id == Commande.id, Facture.emise_le < maintenant - 10 * ANS
    )
    cibles = list(
        await session.scalars(
            select(Commande.id).where(
                Commande.telephone != ANONYME,
                or_(
                    and_(
                        Commande.statut.in_(SANS_SUITE),
                        Commande.modifie_le < maintenant - 3 * ANS,
                        ~facturee,
                    ),
                    facture_ancienne,
                ),
            )
        )
    )
    return len(cibles), await anonymiser(session, cibles)


async def _effacer_vieux_messages(
    session: AsyncSession, maintenant: datetime
) -> tuple[int, list[str]]:
    closes = list(
        await session.scalars(
            select(Commande.id).where(
                Commande.statut.in_(CLOSES),
                Commande.statut_le < maintenant - 3 * ANS,
                exists().where(Message.commande_id == Commande.id),
            )
        )
    )
    return await effacer_messages(session, closes, garder_les_accords=True)


async def entretenir(
    sessions: async_sessionmaker[AsyncSession],
    maintenant: datetime | None = None,
    dossier_medias: Path | None = None,
) -> Bilan:
    maintenant = maintenant or datetime.now(UTC)
    bilan = Bilan()
    fichiers: list[str] = []
    async with sessions() as session:
        bilan.sms = _nombre(
            await session.execute(
                delete(Notification).where(Notification.cree_le < maintenant - 3 * ANS)
            )
        )
        bilan.commandes, fichiers = await _anonymiser_commandes(session, maintenant)
        bilan.messages, vieux = await _effacer_vieux_messages(session, maintenant)
        fichiers += vieux
        bilan.avis = _nombre(
            await session.execute(
                delete(Avis).where(
                    Avis.statut == "refuse", Avis.modere_le < maintenant - timedelta(days=30)
                )
            )
        )
        bilan.tentatives = _nombre(
            await session.execute(
                delete(TransactionPaiement).where(
                    TransactionPaiement.statut == "initiee",
                    TransactionPaiement.cree_le < maintenant - timedelta(days=90),
                )
            )
        )
        bilan.adresses_ip = _nombre(
            await session.execute(
                update(JournalAudit)
                .where(
                    JournalAudit.cree_le < maintenant - ANS, JournalAudit.adresse_ip.is_not(None)
                )
                .values(adresse_ip=None)
            )
        )
        await session.execute(
            update(CodePromo)
            .where(CodePromo.fin < (maintenant - 3 * ANS).date(), CodePromo.telephone.is_not(None))
            .values(telephone=None, client_id=None)
        )
        await session.execute(
            update(CarteCadeau)
            .where(CarteCadeau.cree_le < maintenant - 10 * ANS, CarteCadeau.acheteur != ANONYME)
            .values(acheteur=ANONYME, beneficiaire="")
        )
        photos_finies = await _retirer_photos_demandes(session, maintenant)
        bilan.photos_demandes = len(photos_finies)
        if any(asdict(bilan).values()):
            journaliser(
                session,
                JournalAudit,
                action="entretien.conservation",
                objet_type="boutique",
                details=asdict(bilan),
            )
        await session.commit()
        supprimer_images(dossier_medias, fichiers)
        if dossier_medias is not None:
            photos_demandes.supprimer(dossier_medias, photos_finies)
            bilan.logos = logos.supprimer_orphelins(
                dossier_medias, await _logos_repris(session), maintenant.timestamp()
            )
    return bilan


async def _retirer_photos_demandes(session: AsyncSession, maintenant: datetime) -> list[str]:
    """Détache les photos dont la demande n'a plus besoin ; renvoie les fichiers à effacer."""
    demandes = list(
        await session.scalars(
            select(DemandeContact).where(
                DemandeContact.photo.is_not(None),
                or_(
                    DemandeContact.traitee_le < maintenant - timedelta(days=30),
                    DemandeContact.cree_le < maintenant - timedelta(days=182),
                ),
            )
        )
    )
    fichiers = [d.photo for d in demandes if d.photo]
    for demande in demandes:
        demande.photo = None
    return fichiers


async def _logos_repris(session: AsyncSession) -> set[str]:
    """Logos qu'une commande ou un ordre de fabrication reprend encore."""
    lignes = await session.scalars(
        select(LigneCommande.logo).where(LigneCommande.logo.is_not(None))
    )
    ordres = await session.scalars(
        select(OrdreFabrication.logo).where(OrdreFabrication.logo.is_not(None))
    )
    return {nom for nom in [*lignes, *ordres] if nom}
