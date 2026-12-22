"""Chiffrement des photos de diplômes (AES-256-GCM). La clé vit hors de la base, dans
`infra/.env` (`PROFESSIONNELS_CLE_DIPLOMES`) : une copie de la base, ou une sauvegarde, ne montre
aucun diplôme. L'identifiant de la photo est lié au chiffrement : une photo recopiée sur une
autre fiche ne se déchiffre pas."""

import hashlib
import secrets
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

VARIABLE = "PROFESSIONNELS_CLE_DIPLOMES"
TAILLE_NONCE = 12
# Hors production seulement : une clé connue de tous, qui ne protège rien.
_CLE_DE_DEVELOPPEMENT = hashlib.sha256(b"professionnels: developpement seulement").digest()


class PhotoIllisible(Exception):
    """Autre clé, ou contenu abîmé."""


def lire_cle(valeur: str, environnement: str) -> bytes:
    valeur = valeur.strip()
    if not valeur:
        if environnement == "production":
            raise RuntimeError(f"{VARIABLE} est obligatoire en production")
        return _CLE_DE_DEVELOPPEMENT
    try:
        cle = bytes.fromhex(valeur)
    except ValueError:
        cle = b""
    if len(cle) != 32:
        raise ValueError(f"{VARIABLE} doit faire 64 caractères hexadécimaux")
    return cle


class Coffre:
    def __init__(self, cle: bytes) -> None:
        self._aead = AESGCM(cle)

    def fermer(self, contenu: bytes, photo_id: UUID) -> bytes:
        nonce = secrets.token_bytes(TAILLE_NONCE)
        return nonce + self._aead.encrypt(nonce, contenu, photo_id.bytes)

    def ouvrir(self, garde: bytes, photo_id: UUID) -> bytes:
        try:
            return self._aead.decrypt(garde[:TAILLE_NONCE], garde[TAILLE_NONCE:], photo_id.bytes)
        except (ValueError, InvalidTag) as exc:
            raise PhotoIllisible from exc
