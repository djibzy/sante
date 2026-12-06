"""Logos envoyés par les clients pour être brodés ou imprimés sur leurs tenues (impression à
la demande) : celui d'une clinique, d'une association, d'une équipe.

Le logo est envoyé depuis la fiche du produit, avant la commande ; il reçoit un nom secret
(le jeton), que le panier garde et que la commande reprend. Il passe par le même traitement
que les photos des produits (vraie image, redressée, réduite, réencodée en WebP sans
métadonnée), mais reste hors du dossier public : seule l'équipe le lit, par l'API. Un logo
qu'aucune commande ne reprend est effacé au bout d'une semaine ; celui d'une commande l'est
quand la commande est anonymisée.
"""

import re
import time
from enum import StrEnum
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from boutique import photos
from boutique.models import PrixLogo
from socle.ids import uuid7

SOUS_DOSSIER = "logos"
ORPHELIN_APRES = 7 * 24 * 3600  # secondes : le temps de revenir à son panier
_NOM = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\.webp")
MOTIF_JETON = r"^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\.webp$"


class Emplacement(StrEnum):
    POITRINE = "poitrine"
    DOS = "dos"
    MANCHE = "manche"


LIBELLES = {
    Emplacement.POITRINE: "poitrine, côté cœur",
    Emplacement.DOS: "dos",
    Emplacement.MANCHE: "manche gauche",
}


async def prix(session: AsyncSession) -> dict[str, int | None]:
    """Prix d'un logo par pièce, par emplacement, réglés par la gestion (None : à confirmer)."""
    regles = {p.emplacement: p.prix for p in await session.scalars(select(PrixLogo))}
    return {e.value: regles.get(e.value) for e in Emplacement}


def libelle(emplacement: str | None) -> str:
    try:
        return LIBELLES[Emplacement(emplacement or Emplacement.POITRINE)]
    except ValueError:
        return str(emplacement)


def enregistrer(contenu: bytes, dossier: Path) -> str:
    """Enregistre le logo et renvoie son nom, qui sert de jeton (lève photos.PhotoRefusee)."""
    webp = photos.convertir(contenu)
    cible = dossier / SOUS_DOSSIER
    cible.mkdir(parents=True, exist_ok=True)
    nom = f"{uuid7()}.webp"
    (cible / nom).write_bytes(webp)
    return nom


def chemin(dossier: Path, nom: str | None) -> Path | None:
    """Le fichier d'un logo, s'il existe (nom vérifié : jamais un chemin venu d'ailleurs)."""
    if not nom or not _NOM.fullmatch(nom):
        return None
    fichier = dossier / SOUS_DOSSIER / nom
    return fichier if fichier.is_file() else None


def supprimer(dossier: Path, noms: list[str]) -> None:
    for nom in noms:
        if fichier := chemin(dossier, nom):
            fichier.unlink(missing_ok=True)


def supprimer_orphelins(dossier: Path, gardes: set[str], maintenant: float | None = None) -> int:
    """Efface les logos qu'aucune commande ne reprend, envoyés il y a plus d'une semaine."""
    cible = dossier / SOUS_DOSSIER
    if not cible.is_dir():
        return 0
    limite = (maintenant or time.time()) - ORPHELIN_APRES
    effaces = 0
    for fichier in cible.iterdir():
        if (
            _NOM.fullmatch(fichier.name)
            and fichier.name not in gardes
            and fichier.stat().st_mtime < limite
        ):
            fichier.unlink(missing_ok=True)
            effaces += 1
    return effaces
