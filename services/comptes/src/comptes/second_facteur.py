"""Second facteur de connexion : un code à 6 chiffres donné par une application
d'authentification (TOTP, RFC 6238 : HMAC-SHA-1, un code par pas de 30 secondes).

L'application et le service partagent un secret, remis une seule fois (code QR ou clé à
recopier). Le code se calcule sur le téléphone, sans réseau ni SMS. Le service accepte le pas
courant, le précédent et le suivant (l'horloge d'un téléphone n'est jamais exacte) et refuse un
code qui a déjà servi.

Le secret doit pouvoir être relu pour vérifier un code : il ne se hache pas. Il est gardé chiffré
dans la base de Comptes, avec une clé qui vit hors de la base (voir comptes.coffre). Il n'est
jamais renvoyé après l'activation, ni écrit dans un journal.
"""

import base64
import binascii
import hashlib
import hmac
import secrets
import struct
from datetime import UTC, datetime
from urllib.parse import quote

import segno

PAS = 30  # secondes
CHIFFRES = 6
TOLERANCE = 1  # pas acceptés avant et après le pas courant


def maintenant() -> datetime:
    return datetime.now(UTC)


def nouveau_secret() -> str:
    """160 bits tirés au hasard, en base 32 (ce que lisent les applications)."""
    return base64.b32encode(secrets.token_bytes(20)).decode()


def pas_de(instant: datetime) -> int:
    return int(instant.timestamp()) // PAS


def code(secret: str, pas: int) -> str:
    """Le code attendu pour ce pas de temps (RFC 4226, troncature dynamique)."""
    cle = base64.b32decode(secret, casefold=True)
    empreinte = hmac.new(cle, struct.pack(">Q", pas), hashlib.sha1).digest()
    debut = empreinte[-1] & 0x0F
    nombre = struct.unpack(">I", empreinte[debut : debut + 4])[0] & 0x7FFFFFFF
    return f"{nombre % 10**CHIFFRES:0{CHIFFRES}d}"


def verifier(secret: str | None, saisi: str, *, dernier_pas: int | None) -> int | None:
    """Le pas de temps du code saisi s'il est bon et n'a pas déjà servi ; sinon rien.

    L'appelant garde ce pas (`dernier_pas`) : le même code, ou un code plus ancien, sera refusé."""
    saisi = "".join(saisi.split())
    if not secret or len(saisi) != CHIFFRES or not saisi.isdigit():
        return None
    courant = pas_de(maintenant())
    trouve: int | None = None
    try:
        for pas in range(courant - TOLERANCE, courant + TOLERANCE + 1):
            bon = hmac.compare_digest(code(secret, pas), saisi)
            if bon and (dernier_pas is None or pas > dernier_pas):
                trouve = pas
    except binascii.Error:  # secret illisible : aucun code ne peut être bon
        return None
    return trouve


def lien(secret: str, compte: str, emetteur: str) -> str:
    """L'adresse « otpauth:// » qu'ouvre une application d'authentification."""
    return (
        f"otpauth://totp/{quote(f'{emetteur}:{compte}')}?secret={secret}"
        f"&issuer={quote(emetteur)}&algorithm=SHA1&digits={CHIFFRES}&period={PAS}"
    )


def cle_lisible(secret: str) -> str:
    """La clé à recopier à la main, par groupes de quatre."""
    return " ".join(secret[i : i + 4] for i in range(0, len(secret), 4))


def qr(adresse: str) -> str:
    """Le code QR de l'adresse, en image SVG prête pour un attribut `src`."""
    image: str = segno.make(adresse, error="m").svg_data_uri(
        scale=4, border=4, dark="#000", light="#fff"
    )
    return image
