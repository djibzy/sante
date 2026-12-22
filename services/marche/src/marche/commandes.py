"""Chiffrer un panier, passer la commande, la faire avancer.

Le serveur recalcule tout : le téléphone n'envoie que des identifiants et des quantités. Le stock
se prend et se rend sous le verrou des produits, toujours dans le même ordre : deux clients ne
prennent jamais la dernière pièce."""

import hashlib
import secrets
from collections import defaultdict
from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager, selectinload

from marche.models import (
    Boutique,
    Commande,
    Ligne,
    ModeRemise,
    Produit,
    SourceBoutique,
    SousCommande,
    StatutCommande,
)
from marche.schemas import (
    BoutiqueVue,
    LigneChiffree,
    LigneDemandee,
    NouvelleCommande,
    PanierChiffre,
    PartChiffree,
)

ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sans 0, O, 1, I ni L : la référence se dicte
PARTS = (
    selectinload(Commande.parts).selectinload(SousCommande.boutique),
    selectinload(Commande.parts).selectinload(SousCommande.lignes),
)
# Ce qui peut suivre chaque état, côté vendeur.
SUITES: dict[str, frozenset[str]] = {
    StatutCommande.RECUE: frozenset({StatutCommande.PRETE, StatutCommande.ANNULEE}),
    StatutCommande.PRETE: frozenset({StatutCommande.REMISE, StatutCommande.ANNULEE}),
}


def maintenant() -> datetime:
    return datetime.now(UTC)


def chez_bibou(boutique: Boutique) -> bool:
    """Son stock se tient dans Bibou : on lui dit ce qui se vend et s'annule ici."""
    return boutique.source == SourceBoutique.BIBOU


def empreinte(cle: str) -> str:
    return hashlib.sha256(cle.encode()).hexdigest()


async def _produits(
    session: AsyncSession, lignes: list[LigneDemandee], *, verrou: bool
) -> dict[UUID, Produit]:
    requete = (
        select(Produit)
        .join(Produit.boutique)
        .options(contains_eager(Produit.boutique))
        .where(Produit.id.in_({ligne.produit_id for ligne in lignes}))
        .order_by(Produit.id)
    )
    if verrou:
        requete = requete.with_for_update(of=Produit)
    return {p.id: p for p in await session.scalars(requete)}


def _chiffrer_ligne(ligne: LigneDemandee, produit: Produit, demande: int) -> LigneChiffree:
    """``demande`` : la quantité de ce produit dans tout le panier, tous choix confondus."""
    choix = next((c for c in produit.choix if c["cle"] == ligne.choix), None)
    probleme = ""
    if (
        not produit.boutique.est_en_vente
        or not (produit.est_visible and produit.est_disponible)
        or produit.motif_retrait
        or produit.attend_sa_photo
    ):
        probleme = "N'est plus en vente"
    elif bool(produit.choix) != (choix is not None) or (ligne.choix and choix is None):
        probleme = "Choisissez de nouveau la taille ou la couleur"
    elif produit.stock == 0 or (choix is not None and not choix["disponible"]):
        probleme = "Épuisé"
    elif produit.stock is not None and demande > produit.stock:
        probleme = f"Il n'en reste que {produit.stock}"
    return LigneChiffree(
        produit_id=produit.id,
        choix=ligne.choix,
        nom=produit.nom,
        libelle_choix=choix["libelle"] if choix else "",
        photo=produit.photo,
        prix=choix["prix"] if choix else produit.prix,
        quantite=ligne.quantite,
        probleme=probleme,
    )


async def chiffrer(
    session: AsyncSession, lignes: list[LigneDemandee], mode: ModeRemise, *, verrou: bool = False
) -> tuple[PanierChiffre, dict[UUID, Produit]]:
    produits = await _produits(session, lignes, verrou=verrou)
    demandes: dict[UUID, int] = defaultdict(int)
    for ligne in lignes:
        demandes[ligne.produit_id] += ligne.quantite
    par_boutique: dict[UUID, list[LigneChiffree]] = defaultdict(list)
    boutiques: dict[UUID, Boutique] = {}
    for ligne in lignes:
        if produit := produits.get(ligne.produit_id):
            boutiques[produit.boutique_id] = produit.boutique
            par_boutique[produit.boutique_id].append(
                _chiffrer_ligne(ligne, produit, demandes[produit.id])
            )
    parts = []
    for identifiant, siennes in par_boutique.items():
        boutique = boutiques[identifiant]
        en_livraison = mode == ModeRemise.LIVRAISON
        probleme = ""
        if en_livraison and not boutique.livre:
            probleme = "Cette boutique ne livre pas : choisissez le retrait"
        elif not en_livraison and not boutique.retrait:
            probleme = "Cette boutique livre seulement : choisissez la livraison"
        parts.append(
            PartChiffree(
                boutique=BoutiqueVue.model_validate(boutique),
                lignes=siennes,
                produits=sum(x.prix * x.quantite for x in siennes),
                livraison=boutique.frais_livraison if en_livraison else 0,
                probleme=probleme,
            )
        )
    somme = sum(p.produits for p in parts)
    livraison = sum(p.livraison for p in parts)
    disparus = [i for i in demandes if i not in produits]
    chiffre = PanierChiffre(
        parts=parts,
        disparus=disparus,
        produits=somme,
        livraison=livraison,
        total=somme + livraison,
        commandable=bool(parts)
        and not disparus
        and not any(p.probleme or any(x.probleme for x in p.lignes) for p in parts),
    )
    return chiffre, produits


async def par_cle(session: AsyncSession, cle: str) -> Commande | None:
    trouvee: Commande | None = await session.scalar(
        select(Commande)
        .options(*PARTS)
        .where(Commande.cle_empreinte == empreinte(cle))
        .execution_options(populate_existing=True)
    )
    return trouvee


async def passer(
    session: AsyncSession, demande: NouvelleCommande, compte_id: UUID | None
) -> Commande:
    """Écrit la commande et prend le stock ; l'appelant enregistre."""
    if demande.mode == ModeRemise.LIVRAISON and len(demande.adresse) < 5:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Dites où livrer : quartier, rue, repère"
        )
    panier, produits = await chiffrer(session, demande.lignes, demande.mode, verrou=True)
    if not panier.commandable or panier.total != demande.total_attendu:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Le panier a changé (prix ou stock) : relisez-le, puis commandez de nouveau",
        )
    commande = Commande(
        reference="M" + "".join(secrets.choice(ALPHABET) for _ in range(7)),
        cle_empreinte=empreinte(demande.cle),
        compte_id=compte_id,
        nom=demande.nom,
        telephone=demande.telephone,
        mode=demande.mode,
        adresse=demande.adresse if demande.mode == ModeRemise.LIVRAISON else "",
        paiement=demande.paiement,
        parts=[
            SousCommande(
                boutique_id=part.boutique.id,
                frais_livraison=part.livraison,
                total_produits=part.produits,
                stock_a_dire=chez_bibou(produits[part.lignes[0].produit_id].boutique),
                lignes=[
                    Ligne(
                        produit_id=x.produit_id,
                        nom=x.nom,
                        choix=x.libelle_choix[:120],
                        cle_choix=(x.choix or "")[:60],
                        prix_unitaire=x.prix,
                        quantite=x.quantite,
                    )
                    for x in part.lignes
                ],
            )
            for part in panier.parts
        ],
    )
    session.add(commande)
    for ligne in demande.lignes:
        produit = produits[ligne.produit_id]
        if produit.stock is not None:
            produit.stock -= ligne.quantite
    return commande


async def part_verrouillee(session: AsyncSession, identifiant: UUID) -> SousCommande | None:
    trouvee: SousCommande | None = await session.scalar(
        select(SousCommande)
        .options(
            selectinload(SousCommande.commande),
            selectinload(SousCommande.boutique),
            selectinload(SousCommande.lignes),
        )
        .where(SousCommande.id == identifiant)
        .with_for_update(of=SousCommande)
        .execution_options(populate_existing=True)
    )
    return trouvee


async def avancer(session: AsyncSession, part: SousCommande, statut: str, motif: str = "") -> None:
    if statut not in SUITES.get(part.statut, frozenset()):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Cette commande a déjà changé : rechargez la page"
        )
    part.statut = statut
    if statut == StatutCommande.PRETE:
        part.prete_le = maintenant()
        return
    part.close_le = maintenant()
    if statut == StatutCommande.ANNULEE:
        part.motif = motif
        part.stock_a_dire = chez_bibou(part.boutique)
        # Le stock revient, dans l'ordre des produits (comme à la commande).
        for ligne in sorted(part.lignes, key=lambda x: str(x.produit_id)):
            await session.execute(
                update(Produit)
                .where(Produit.id == ligne.produit_id, Produit.stock.is_not(None))
                .values(stock=Produit.stock + ligne.quantite)
            )
