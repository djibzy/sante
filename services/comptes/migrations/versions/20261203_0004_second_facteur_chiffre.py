"""Clé du second code chiffrée au repos (AES-256-GCM, clé COMPTES_SECOND_FACTEUR_CLE) : la
colonne s'élargit et les clés déjà gardées en clair sont chiffrées.

Le chiffrement est recopié ici (voir comptes.coffre) : une migration ne dépend pas du code de
l'application. La clé se lit dans l'environnement du service ; hors production, sans elle, la
clé de développement de comptes.coffre est prise.

Révision : 0004
Précédente : 0003
Créée le : 2026-12-03 13:30:00
"""

import base64
import hashlib
import os
import secrets
from collections.abc import Sequence
from uuid import UUID

import sqlalchemy as sa
from alembic import op
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREFIXE = "v1:"
TAILLE_NONCE = 12


def _cle() -> bytes:
    valeur = os.environ.get("COMPTES_SECOND_FACTEUR_CLE", "").strip()
    if valeur:
        cle = bytes.fromhex(valeur)
        if len(cle) != 32:
            raise ValueError(
                "COMPTES_SECOND_FACTEUR_CLE doit faire 32 octets (64 caractères hexadécimaux)"
            )
        return cle
    if os.environ.get("COMPTES_ENVIRONNEMENT") == "production":
        raise RuntimeError("COMPTES_SECOND_FACTEUR_CLE est obligatoire en production")
    return hashlib.sha256(b"sante: developpement seulement").digest()


def _secrets(connexion: sa.Connection, chiffres: bool) -> list[tuple[UUID, str]]:
    condition = "LIKE" if chiffres else "NOT LIKE"
    lignes = connexion.execute(
        sa.text(
            "SELECT id, second_facteur_secret FROM utilisateurs "
            f"WHERE second_facteur_secret IS NOT NULL AND second_facteur_secret {condition} 'v1:%'"
        )
    )
    return [(ligne[0], ligne[1]) for ligne in lignes]


def _ecrire(connexion: sa.Connection, identifiant: UUID, valeur: str) -> None:
    connexion.execute(
        sa.text("UPDATE utilisateurs SET second_facteur_secret = :v WHERE id = :id"),
        {"v": valeur, "id": identifiant},
    )


def upgrade() -> None:
    op.alter_column(
        "utilisateurs",
        "second_facteur_secret",
        existing_type=sa.String(length=64),
        type_=sa.String(length=160),
        existing_nullable=True,
    )
    connexion = op.get_bind()
    en_clair = _secrets(connexion, chiffres=False)
    if not en_clair:
        return
    aead = AESGCM(_cle())
    for identifiant, secret in en_clair:
        nonce = secrets.token_bytes(TAILLE_NONCE)
        chiffre = aead.encrypt(nonce, secret.encode(), identifiant.bytes)
        _ecrire(
            connexion, identifiant, PREFIXE + base64.urlsafe_b64encode(nonce + chiffre).decode()
        )


def downgrade() -> None:
    connexion = op.get_bind()
    chiffres = _secrets(connexion, chiffres=True)
    if chiffres:
        aead = AESGCM(_cle())
        for identifiant, garde in chiffres:
            brut = base64.urlsafe_b64decode(garde[len(PREFIXE) :])
            clair = aead.decrypt(brut[:TAILLE_NONCE], brut[TAILLE_NONCE:], identifiant.bytes)
            _ecrire(connexion, identifiant, clair.decode())
    op.alter_column(
        "utilisateurs",
        "second_facteur_secret",
        existing_type=sa.String(length=160),
        type_=sa.String(length=64),
        existing_nullable=True,
    )
