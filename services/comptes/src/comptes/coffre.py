"""Chiffrement au repos de la clé du second code de connexion.

Le service doit relire la clé partagée avec l'application d'authentification pour vérifier un
code : elle ne peut pas être hachée comme un mot de passe. Elle est donc chiffrée (AES-256-GCM)
avec une clé qui vit hors de la base, dans `infra/.env` (`COMPTES_SECOND_FACTEUR_CLE`, tirée au
hasard par `infra/installer.sh`). Une copie de la base, seule, ne donne plus les clés.

Forme gardée en base : « v1: » suivi, en base64 url, du nonce (12 octets) puis du texte chiffré
et de son étiquette. L'identifiant du compte est lié au chiffrement (données associées) : une
valeur recopiée sur un autre compte ne se déchiffre pas.

La même opération est recopiée dans la migration 0004, qui chiffre les clés existantes : une
migration ne dépend pas du code de l'application, qui changera.
"""

import base64
import binascii
import hashlib
import secrets
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PREFIXE = "v1:"
TAILLE_NONCE = 12
VARIABLE = "COMPTES_SECOND_FACTEUR_CLE"
# Hors production seulement (développement, tests, essai de charge) : une clé connue de tous,
# qui ne protège rien. En production, la clé est obligatoire.
_CLE_DE_DEVELOPPEMENT = hashlib.sha256(b"sante: developpement seulement").digest()


def lire_cle(valeur: str | None, environnement: str) -> bytes:
    """La clé de chiffrement : 64 caractères hexadécimaux (32 octets)."""
    valeur = (valeur or "").strip()
    if not valeur:
        if environnement == "production":
            raise RuntimeError(f"{VARIABLE} est obligatoire en production")
        return _CLE_DE_DEVELOPPEMENT
    try:
        cle = bytes.fromhex(valeur)
    except ValueError as exc:
        raise ValueError(f"{VARIABLE} doit être écrite en hexadécimal") from exc
    if len(cle) != 32:
        raise ValueError(f"{VARIABLE} doit faire 32 octets (64 caractères hexadécimaux)")
    return cle


def nouvelle_cle() -> str:
    return secrets.token_hex(32)


class Coffre:
    def __init__(self, cle: bytes) -> None:
        self._aead = AESGCM(cle)

    def fermer(self, secret: str, compte_id: UUID) -> str:
        nonce = secrets.token_bytes(TAILLE_NONCE)
        chiffre = self._aead.encrypt(nonce, secret.encode(), compte_id.bytes)
        return PREFIXE + base64.urlsafe_b64encode(nonce + chiffre).decode()

    def ouvrir(self, garde: str | None, compte_id: UUID) -> str | None:
        """La clé en clair ; rien s'il n'y en a pas. Une valeur qui ne se déchiffre pas (autre
        clé, autre compte, valeur abîmée) ne donne rien : aucun code ne sera accepté."""
        if not garde:
            return None
        if not garde.startswith(PREFIXE):
            return None
        try:
            brut = base64.urlsafe_b64decode(garde[len(PREFIXE) :])
            clair = self._aead.decrypt(brut[:TAILLE_NONCE], brut[TAILLE_NONCE:], compte_id.bytes)
        except (binascii.Error, ValueError, InvalidTag):
            return None
        return clair.decode()
