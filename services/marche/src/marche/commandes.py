"""Chiffrer un panier, passer la commande, la faire avancer.

Le serveur recalcule tout : le téléphone n'envoie que des identifiants et des quantités. Le stock
se prend et se rend sous le verrou des produits, toujours dans le même ordre : deux clients ne
prennent jamais la dernière pièce."""

import hashlib
import secrets
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any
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
    PanierDemande,
    PartChiffree,
)

ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sans 0, O, 1, I ni L : la référence se dicte
ANNULEE_PAR_LE_CLIENT = "Annulée par le client"
PARTS = (
    selectinload(Commande.parts).selectinload(SousCommande.boutique),
    selectinload(Commande.parts).selectinload(SousCommande.lignes),
)
# Ce qui peut suivre chaque état, côté vendeur.
SUITES: dict[str, frozenset[str]] = {
    StatutCommande.RECUE: frozenset({StatutCommande.PRETE, StatutCommande.ANNULEE}),
    StatutCommande.PRETE: frozenset(
        {StatutCommande.EN_LIVRAISON, StatutCommande.REMISE, StatutCommande.ANNULEE}
    ),
    StatutCommande.EN_LIVRAISON: frozenset({StatutCommande.REMISE, StatutCommande.ANNULEE}),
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


def bouger_stock(produit: Produit, cle_choix: str | None, nombre: int) -> None:
    """Ajoute (ou retire, si négatif) au stock du produit et à celui de sa taille, quand ils sont
    comptés. Le produit est verrouillé par l'appelant."""
    if produit.stock is not None:
        produit.stock += nombre
    if cle_choix and any(
        c["cle"] == cle_choix and c.get("stock") is not None for c in produit.choix
    ):
        # Une nouvelle liste : la base ne voit pas un changement fait à l'intérieur de l'ancienne.
        produit.choix = [
            {**c, "stock": max(0, c["stock"] + nombre)} if c["cle"] == cle_choix else c
            for c in produit.choix
        ]


def _chiffrer_ligne(
    ligne: LigneDemandee, produit: Produit, demande: int, demande_du_choix: int
) -> LigneChiffree:
    """``demande`` : la quantité de ce produit dans tout le panier, tous choix confondus."""
    choix: dict[str, Any] | None = next((c for c in produit.choix if c["cle"] == ligne.choix), None)
    stock_du_choix = choix.get("stock") if choix else None
    probleme = ""
    if (
        not produit.boutique.est_en_vente
        or not (produit.est_visible and produit.est_disponible)
        or produit.motif_retrait
        or produit.attend_sa_photo
        or not produit.est_relu
    ):
        probleme = "N'est plus en vente"
    elif bool(produit.choix) != (choix is not None) or (ligne.choix and choix is None):
        probleme = "Choisissez de nouveau la taille ou la couleur"
    elif produit.stock == 0 or (
        choix is not None and (not choix["disponible"] or stock_du_choix == 0)
    ):
        probleme = "Épuisé"
    elif produit.stock is not None and demande > produit.stock:
        probleme = f"Il n'en reste que {produit.stock}"
    elif stock_du_choix is not None and demande_du_choix > stock_du_choix:
        probleme = f"Il n'en reste que {stock_du_choix}"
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


def _remise(boutique: Boutique, mode: ModeRemise, zone: str) -> tuple[int, str]:
    """Les frais de livraison, et ce qui empêche de recevoir la commande ainsi."""
    if mode == ModeRemise.RETRAIT:
        if boutique.retrait:
            return 0, ""
        return 0, "Cette boutique livre seulement : choisissez la livraison"
    if not boutique.livre:
        return 0, "Cette boutique ne livre pas : choisissez le retrait"
    if not boutique.zones_livraison:
        return boutique.frais_livraison, ""
    choisie = next((z for z in boutique.zones_livraison if z["nom"] == zone), None)
    if choisie is None:
        return boutique.frais_livraison, "Choisissez votre zone de livraison"
    return int(choisie["prix"]), ""


async def chiffrer(
    session: AsyncSession, demande: PanierDemande, *, verrou: bool = False
) -> tuple[PanierChiffre, dict[UUID, Produit]]:
    lignes = demande.lignes
    produits = await _produits(session, lignes, verrou=verrou)
    demandes: dict[UUID, int] = defaultdict(int)
    demandes_choix: dict[tuple[UUID, str | None], int] = defaultdict(int)
    for ligne in lignes:
        demandes[ligne.produit_id] += ligne.quantite
        demandes_choix[ligne.produit_id, ligne.choix] += ligne.quantite
    par_boutique: dict[UUID, list[LigneChiffree]] = defaultdict(list)
    boutiques: dict[UUID, Boutique] = {}
    for ligne in lignes:
        if produit := produits.get(ligne.produit_id):
            boutiques[produit.boutique_id] = produit.boutique
            par_boutique[produit.boutique_id].append(
                _chiffrer_ligne(
                    ligne,
                    produit,
                    demandes[produit.id],
                    demandes_choix[produit.id, ligne.choix],
                )
            )
    parts = []
    for identifiant, siennes in par_boutique.items():
        boutique = boutiques[identifiant]
        mode = demande.modes.get(identifiant, demande.mode)
        a_des_zones = mode == ModeRemise.LIVRAISON and bool(boutique.zones_livraison)
        zone = demande.zones.get(identifiant, "") if a_des_zones else ""
        frais, probleme = _remise(boutique, mode, zone)
        parts.append(
            PartChiffree(
                boutique=BoutiqueVue.model_validate(boutique),
                lignes=siennes,
                mode=mode,
                zone=zone,
                produits=sum(x.prix * x.quantite for x in siennes),
                livraison=frais,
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
    panier, produits = await chiffrer(session, demande, verrou=True)
    a_livrer = any(p.mode == ModeRemise.LIVRAISON for p in panier.parts)
    if a_livrer and len(demande.adresse) < 5:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Dites où livrer : quartier, rue, repère"
        )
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
        mode=ModeRemise.LIVRAISON if a_livrer else ModeRemise.RETRAIT,
        adresse=demande.adresse if a_livrer else "",
        paiement=demande.paiement,
        parts=[
            SousCommande(
                boutique_id=part.boutique.id,
                mode=part.mode,
                zone=part.zone,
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
        bouger_stock(produits[ligne.produit_id], ligne.choix, -ligne.quantite)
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
    if statut not in SUITES.get(part.statut, frozenset()) or (
        statut == StatutCommande.EN_LIVRAISON and part.mode != ModeRemise.LIVRAISON
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Cette commande a déjà changé : rechargez la page"
        )
    part.statut = statut
    if statut == StatutCommande.PRETE:
        part.prete_le = maintenant()
        return
    if statut == StatutCommande.EN_LIVRAISON:
        return
    part.close_le = maintenant()
    if statut == StatutCommande.ANNULEE:
        part.motif = motif
        part.stock_a_dire = chez_bibou(part.boutique)
        # Le stock revient ; un produit qui manquait n'y retourne pas.
        lignes = [x for x in part.lignes if not x.retiree]
        produits = await _verrouiller(session, lignes)
        for ligne in lignes:
            if ligne.produit_id in produits:
                bouger_stock(produits[ligne.produit_id], ligne.cle_choix, ligne.quantite)


async def _verrouiller(session: AsyncSession, lignes: list[Ligne]) -> dict[UUID | None, Produit]:
    """Toujours dans l'ordre des produits, comme à la commande."""
    return {
        p.id: p
        for p in await session.scalars(
            select(Produit)
            .where(Produit.id.in_({x.produit_id for x in lignes if x.produit_id}))
            .order_by(Produit.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    }


async def retirer_ligne(session: AsyncSession, part: SousCommande, ligne_id: UUID) -> Ligne:
    """Un produit manque à la préparation : le client garde le reste. Son stock tombe à zéro,
    puisqu'il n'y en a plus."""
    ligne = next((x for x in part.lignes if x.id == ligne_id and not x.retiree), None)
    if ligne is None or part.statut not in (StatutCommande.RECUE, StatutCommande.PRETE):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Cette commande a déjà changé : rechargez la page"
        )
    if sum(not x.retiree for x in part.lignes) == 1:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "C'est le seul produit : annulez plutôt la commande"
        )
    ligne.retiree = True
    part.total_produits -= ligne.prix_unitaire * ligne.quantite
    part.stock_a_dire = chez_bibou(part.boutique)
    if not part.stock_a_dire:
        for produit in (await _verrouiller(session, [ligne])).values():
            if ligne.cle_choix:
                produit.choix = [
                    {**c, "stock": 0} if c["cle"] == ligne.cle_choix else c for c in produit.choix
                ]
            else:
                produit.stock = 0
    return ligne


async def noter(session: AsyncSession, part: SousCommande, note: int) -> None:
    """La note d'un client servi ; il peut la changer. La part est verrouillée par l'appelant."""
    if part.statut != StatutCommande.REMISE:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Vous pourrez noter la boutique une fois servi"
        )
    ancienne, part.note = part.note, note
    await session.execute(
        update(Boutique)
        .where(Boutique.id == part.boutique_id)
        .values(
            notes_somme=Boutique.notes_somme + note - (ancienne or 0),
            notes_nombre=Boutique.notes_nombre + (0 if ancienne else 1),
        )
        .execution_options(synchronize_session=False)
    )
