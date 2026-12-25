"""Données personnelles : les donner, les oublier à la demande ou quand leur temps est passé."""

from collections.abc import Sequence
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import CursorResult, delete, exists, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from marche.commandes import PARTS, maintenant
from marche.models import (
    EN_COURS,
    Boutique,
    Commande,
    JournalAudit,
    Produit,
    SourceBoutique,
    SousCommande,
    StatutBoutique,
)
from marche.schemas import BoutiqueVendeur, ProduitVendeur
from marche.vues import vue_commande

ANONYME = {
    "nom": "Client anonymisé",
    "telephone": "",
    "adresse": "",
    "compte_id": None,
    "est_anonyme": True,
}


async def _boutiques(session: AsyncSession, compte_id: UUID) -> Sequence[Boutique]:
    return (
        await session.scalars(
            select(Boutique).where(
                Boutique.proprietaire_id == compte_id, Boutique.source == SourceBoutique.VENDEUR
            )
        )
    ).all()


async def empechement(session: AsyncSession, compte_id: UUID) -> str:
    """Pourquoi ce compte ne peut pas être oublié maintenant ; vide : rien ne l'empêche."""
    en_cours = (
        select(SousCommande.id)
        .join(SousCommande.commande)
        .join(SousCommande.boutique)
        .where(SousCommande.statut.in_(EN_COURS))
    )
    if await session.scalar(en_cours.where(Commande.compte_id == compte_id).limit(1)):
        return "une de vos commandes est en cours. Attendez sa remise, ou annulez-la."
    if await session.scalar(
        en_cours.where(
            Boutique.proprietaire_id == compte_id, Boutique.source == SourceBoutique.VENDEUR
        ).limit(1)
    ):
        return "votre boutique a des commandes en cours. Remettez-les, ou annulez-les."
    return ""


async def exporter(session: AsyncSession, compte_id: UUID) -> dict[str, Any]:
    commandes = await session.scalars(
        select(Commande)
        .options(*PARTS)
        .where(Commande.compte_id == compte_id)
        .order_by(Commande.cree_le)
    )
    boutiques = []
    for boutique in await _boutiques(session, compte_id):
        produits = await session.scalars(
            select(Produit).where(Produit.boutique_id == boutique.id).order_by(Produit.nom)
        )
        boutiques.append(
            {
                **BoutiqueVendeur.model_validate(boutique).model_dump(mode="json"),
                "controle": {
                    "rccm": boutique.rccm,
                    "visitee_le": boutique.visitee_le,
                    "note": boutique.note_controle,
                },
                "produits": [
                    ProduitVendeur.model_validate(p).model_dump(mode="json") for p in produits
                ],
            }
        )
    return {
        "commandes": [
            {**vue_commande(c).model_dump(mode="json"), "telephone": c.telephone} for c in commandes
        ],
        "boutiques": boutiques,
    }


async def oublier(session: AsyncSession, compte_id: UUID) -> list[str]:
    """Les commandes perdent nom, numéro et adresse ; les boutiques ferment. Renvoie les photos à
    effacer du disque, une fois la transaction enregistrée."""
    await session.execute(update(Commande).where(Commande.compte_id == compte_id).values(**ANONYME))
    a_effacer: list[str] = []
    for boutique in await _boutiques(session, compte_id):
        photos = await session.scalars(
            delete(Produit).where(Produit.boutique_id == boutique.id).returning(Produit.photo)
        )
        a_effacer += [boutique.photo, *photos]
        boutique.statut = StatutBoutique.FERMEE
        boutique.proprietaire_id = None
        boutique.telephone = boutique.adresse = boutique.description = boutique.photo = ""
        boutique.rccm = boutique.controlee_par = boutique.note_controle = ""
        boutique.latitude = boutique.longitude = None
    # Bibou reste ouverte : ce compte n'est simplement plus celui que l'on prévient.
    await session.execute(
        update(Boutique).where(Boutique.proprietaire_id == compte_id).values(proprietaire_id=None)
    )
    return [p for p in a_effacer if p]


async def entretenir(session: AsyncSession, conservation_mois: int) -> int:
    """Chaque jour : anonymise les commandes finies depuis longtemps, efface les vieilles adresses
    IP du journal. Renvoie le nombre de commandes anonymisées."""
    limite = maintenant() - timedelta(days=conservation_mois * 30.44)
    recente = exists().where(
        SousCommande.commande_id == Commande.id,
        or_(SousCommande.statut.in_(EN_COURS), SousCommande.close_le > limite),
    )
    resultat = await session.execute(
        update(Commande)
        .where(Commande.est_anonyme.is_(False), Commande.cree_le < limite, ~recente)
        .values(**ANONYME)
        .execution_options(synchronize_session=False)
    )
    await session.execute(
        update(JournalAudit)
        .where(
            JournalAudit.adresse_ip.is_not(None),
            JournalAudit.cree_le < maintenant() - timedelta(days=365),
        )
        .values(adresse_ip=None)
    )
    return resultat.rowcount if isinstance(resultat, CursorResult) else 0
