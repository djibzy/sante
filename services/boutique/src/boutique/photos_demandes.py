"""Photos jointes à une demande de tenue (« je voudrais cette tenue ») : on y voit souvent une
personne. Elles passent par le même traitement que les photos des produits (vraie image,
redressée, réduite, réencodée sans métadonnée ni position), restent hors du dossier public et ne
se lisent que par l'équipe, avec l'API. Elles sont effacées un mois après le traitement de la
demande, et au plus tard six mois après leur envoi (boutique.entretien).
"""

import re
from pathlib import Path

from boutique import photos
from socle.ids import uuid7

SOUS_DOSSIER = "demandes"
_NOM = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\.webp")


def enregistrer(contenu: bytes, dossier: Path) -> str:
    """Enregistre la photo et renvoie le nom de son fichier (lève photos.PhotoRefusee)."""
    webp = photos.convertir(contenu)
    cible = dossier / SOUS_DOSSIER
    cible.mkdir(parents=True, exist_ok=True)
    nom = f"{uuid7()}.webp"
    (cible / nom).write_bytes(webp)
    return nom


def chemin(dossier: Path, nom: str | None) -> Path | None:
    """Le fichier d'une photo, s'il existe (nom vérifié, même s'il vient de la base)."""
    if not nom or not _NOM.fullmatch(nom):
        return None
    fichier = dossier / SOUS_DOSSIER / nom
    return fichier if fichier.is_file() else None


def supprimer(dossier: Path, noms: list[str]) -> None:
    for nom in noms:
        if fichier := chemin(dossier, nom):
            fichier.unlink(missing_ok=True)
