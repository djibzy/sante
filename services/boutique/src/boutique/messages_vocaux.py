"""Messages vocaux courts, en bambara surtout : l'accueil, choisir sa taille, commander.

L'équipe enregistre elle-même sa voix et envoie le fichier ; rien n'est lu par une machine. Le
fichier est reconnu à ses premiers octets (jamais à son nom), reçoit un nom neuf et se lit dans la
page. Sans enregistrement, le bouton n'apparaît pas.
"""

from enum import StrEnum
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from boutique.models import ReglageBoutique
from socle.ids import uuid7

SOUS_DOSSIER = "audio"
POIDS_MAX = 3 * 1024 * 1024  # environ trois minutes, bien assez pour un message court


class Place(StrEnum):
    ACCUEIL = "accueil"
    TAILLE = "taille"
    COMMANDE = "commande"


class SonRefuse(ValueError):
    """Le fichier n'est pas un enregistrement que les téléphones savent lire."""


def extension(contenu: bytes) -> str:
    if contenu[:3] == b"ID3" or (
        len(contenu) > 2 and contenu[0] == 0xFF and contenu[1] & 0xE6 == 0xE2
    ):
        return "mp3"
    if contenu[4:8] == b"ftyp":
        return "m4a"
    if contenu[:4] == b"OggS":
        return "ogg"
    raise SonRefuse("Envoyez un enregistrement MP3, M4A ou OGG (message vocal WhatsApp)")


def _cle(place: Place) -> str:
    return f"audio_{place.value}"


async def lire(session: AsyncSession) -> dict[Place, str]:
    """Adresse de chaque message enregistré."""
    adresses = {}
    for place in Place:
        reglage = await session.get(ReglageBoutique, _cle(place))
        if reglage and reglage.valeur:
            adresses[place] = f"/medias/{SOUS_DOSSIER}/{reglage.valeur}"
    return adresses


async def _remplacer(session: AsyncSession, place: Place, nom: str | None) -> str | None:
    reglage = await session.get(ReglageBoutique, _cle(place), with_for_update=True)
    avant = reglage.valeur if reglage else None
    if reglage is None:
        session.add(ReglageBoutique(cle=_cle(place), valeur=nom))
    else:
        reglage.valeur = nom
    return avant


async def enregistrer(
    session: AsyncSession, place: Place, contenu: bytes, dossier: Path
) -> str | None:
    """Écrit le fichier et le met en place ; rend l'ancien, à effacer après validation."""
    nom = f"{uuid7()}.{extension(contenu)}"
    cible = dossier / SOUS_DOSSIER
    cible.mkdir(parents=True, exist_ok=True)
    (cible / nom).write_bytes(contenu)
    return await _remplacer(session, place, nom)


async def retirer(session: AsyncSession, place: Place) -> str | None:
    return await _remplacer(session, place, None)


def effacer(dossier: Path, nom: str | None) -> None:
    if nom:
        (dossier / SOUS_DOSSIER / nom).unlink(missing_ok=True)
