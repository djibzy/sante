"""Clés des liens secrets (structure, partenaire, facture, projet) : tirées au hasard, données une
fois dans le lien ; la base n'en garde que l'empreinte."""

import hashlib
import hmac
import secrets


def nouvelle() -> str:
    return secrets.token_urlsafe(24)


def empreinte(cle: str) -> str:
    return hashlib.sha256(cle.encode()).hexdigest()


def reconnue(cle: str | None, attendue: str | None) -> bool:
    return bool(cle and attendue and hmac.compare_digest(attendue, empreinte(cle)))
