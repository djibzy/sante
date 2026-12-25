"""Bibou, vendeur du marché : son catalogue est relu dans son API publique, jamais dans sa base.

Entrent ici les articles que l'on peut acheter tels quels : prix affiché, vente en ligne permise,
ni en-tête à saisir, ni acompte (brodés et imprimés à la demande restent sur Bibou). Un article
sorti de la vente là-bas sort d'ici ; une panne de Bibou ne change rien ici.

Dans l'autre sens, ce qui se vend ou s'annule ici est dit à son stock, avec la clé des services.
"""

import asyncio
import logging
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from marche import mannequin
from marche.config import ParametresMarche
from marche.models import (
    Boutique,
    Commande,
    Ligne,
    Produit,
    SourceBoutique,
    SousCommande,
    StatutBoutique,
    StatutCommande,
)
from marche.schemas import BilanBibou

RAYONS = {"materiel-medical": "materiel-pro", "kits": "premiers-soins"}
UNIVERS = {"tenues": "tenues", "papeterie": "papeterie"}
A_LA_FOIS = 5
journal = logging.getLogger("marche.bibou")


class BibouInjoignable(Exception):
    pass


async def _lire(client: httpx.AsyncClient, chemin: str, **filtres: Any) -> Any:
    try:
        reponse = await client.get(chemin, params=filtres)
        reponse.raise_for_status()
        return reponse.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise BibouInjoignable(type(exc).__name__) from exc


async def _catalogue(parametres: ParametresMarche) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Toutes les fiches vendables, et l'univers de chaque rayon."""
    async with httpx.AsyncClient(
        base_url=parametres.url_bibou.rstrip("/") + "/api/v1", timeout=20
    ) as client:
        rayons = {r["slug"]: r["univers"] for r in await _lire(client, "/rayons")}
        resumes: list[dict[str, Any]] = []
        page, total = 1, 1
        while (page - 1) * 60 < total:
            lot = await _lire(client, "/produits", tri="nom", page=page, par_page=60)
            resumes += lot["elements"]
            total, page = lot["total"], page + 1
        file = asyncio.Semaphore(A_LA_FOIS)

        async def fiche(slug: str) -> dict[str, Any]:
            async with file:
                lue: dict[str, Any] = await _lire(client, f"/produits/{slug}")
                return lue

        fiches = await asyncio.gather(
            *(fiche(r["slug"]) for r in resumes if r["vendable_en_ligne"] and r["prix_public"])
        )
    return list(fiches), rayons


def _choix(fiche: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "cle": v["id"],
            "libelle": v["libelle"],
            "prix": v["prix"],
            "disponible": v.get("disponibilite") != "epuise",
        }
        for v in fiche["variantes"]
        if v["prix"]
    ]


def _categorie(rayon: str, univers: dict[str, str]) -> str:
    return RAYONS.get(rayon) or UNIVERS.get(univers.get(rayon, ""), "materiel-pro")


def _photo(fiche: dict[str, Any], site: str) -> str:
    """Sa photo dans Bibou ; sinon le mannequin qui porte ce vêtement, dans sa première couleur."""
    photo = (fiche["image"] or {}).get("url") or ""
    if not photo:
        couleurs = [c["hex"] for c in fiche.get("couleurs") or [] if c["hex"]]
        return mannequin.adresse(
            fiche["rayon_slug"], fiche["slug"], fiche.get("genre"), next(iter(couleurs), None)
        )
    return str(site + photo if photo.startswith("/") else photo)[:300]


def _repris(fiche: dict[str, Any]) -> bool:
    return not (fiche["acompte_toujours"] or fiche["en_tete"] or fiche["est_essai"])


async def synchroniser(
    session: AsyncSession, parametres: ParametresMarche, compte_id: UUID | None = None
) -> BilanBibou:
    """L'appelant enregistre. ``compte_id`` : la personne qui le demande devient, s'il n'y en a
    pas encore, celle que le bot prévient des commandes."""
    fiches, rayons = await _catalogue(parametres)
    boutique = await session.scalar(
        select(Boutique).where(Boutique.source == SourceBoutique.BIBOU).with_for_update()
    )
    if boutique is None:
        # En attente : l'équipe règle d'abord les frais de livraison et le numéro, puis l'ouvre.
        boutique = Boutique(
            slug="bibou",
            nom="Bibou",
            type="materiel",
            description="Tenues, matériel et kits pour les soignants, par Yasal Santé.",
            quartier="Bamako",
            livre=False,
            statut=StatutBoutique.EN_ATTENTE,
            est_verifiee=True,
            source=SourceBoutique.BIBOU,
            relecture=False,
        )
        session.add(boutique)
        await session.flush()
    boutique.proprietaire_id = boutique.proprietaire_id or compte_id
    connus = {
        p.reference_source: p
        for p in await session.scalars(
            select(Produit)
            .where(Produit.boutique_id == boutique.id)
            .order_by(Produit.id)
            .with_for_update()
        )
    }
    site = parametres.url_publique_bibou.rstrip("/")
    vus: set[str] = set()
    for fiche in filter(_repris, fiches):
        choix = _choix(fiche)
        valeurs = {
            "nom": fiche["nom"][:200],
            "description": fiche["description"] or fiche["resume"] or "",
            "categorie": _categorie(fiche["rayon_slug"], rayons),
            "prix": min((c["prix"] for c in choix), default=fiche["prix_public"]),
            "photo": _photo(fiche, site),
            "choix": choix,
            "stock": 0 if fiche.get("disponibilite") == "epuise" else None,
            "est_disponible": True,
            "est_relu": True,
        }
        vus.add(fiche["id"])
        produit = connus.get(fiche["id"])
        if produit is None:
            produit = Produit(boutique_id=boutique.id, reference_source=fiche["id"])
            session.add(produit)
        for champ, valeur in valeurs.items():
            setattr(produit, champ, valeur)
    for reference, produit in connus.items():
        if reference not in vus:
            produit.est_disponible = False
    return BilanBibou(en_vente=len(vus), ecartes=len(fiches) - len(vus))


async def dire_les_ventes(
    sessions: async_sessionmaker[AsyncSession], parametres: ParametresMarche
) -> int:
    """Dit à Bibou ce que chaque commande tient de son stock (rien, une fois annulée), et renvoie
    combien il en a noté. Une panne ne perd rien : la commande attend le passage suivant, et
    redire la même chose ne sort pas l'article deux fois."""
    cle = parametres.cle_services.get_secret_value()
    if not (parametres.url_bibou and cle):
        return 0
    dites = 0
    async with (
        sessions() as session,
        httpx.AsyncClient(
            base_url=parametres.url_bibou.rstrip("/"), timeout=10, headers={"X-Cle-Service": cle}
        ) as client,
    ):
        attente = await session.scalars(
            select(SousCommande.id).where(SousCommande.stock_a_dire).order_by(SousCommande.id)
        )
        for identifiant in attente.all():
            part = await session.get(
                SousCommande, identifiant, with_for_update=True, populate_existing=True
            )
            if part is None or not part.stock_a_dire:
                await session.rollback()
                continue
            reference = await session.scalar(
                select(Commande.reference).where(Commande.id == part.commande_id)
            )
            articles = []
            if part.statut != StatutCommande.ANNULEE:
                lignes = await session.execute(
                    select(Produit.reference_source, Ligne.cle_choix, Ligne.quantite)
                    .join(Produit, Produit.id == Ligne.produit_id)
                    .where(Ligne.sous_commande_id == part.id, Ligne.retiree.is_(False))
                )
                articles = [
                    {"produit_id": p, "variante_id": choix or None, "quantite": n}
                    for p, choix, n in lignes
                ]
            try:
                reponse = await client.put(
                    f"/interne/v1/ventes-marche/{reference}", json={"articles": articles}
                )
                reponse.raise_for_status()
            except httpx.HTTPError as exc:
                journal.warning("Stock de Bibou pas à jour (%s) : nouvel essai", type(exc).__name__)
                await session.rollback()
                if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 422:
                    continue  # celle-ci seule est refusée ; les autres passent
                break
            part.stock_a_dire = False
            await session.commit()
            dites += 1
    return dites
