"""Émission des jetons d'accès (JWT signés) et des jetons de rafraîchissement."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from comptes.cles import identifiant_cle
from comptes.models import Utilisateur
from socle.personnages import Personnage
from socle.simulation import revendications


class Signataire:
    def __init__(
        self, cle: Ed25519PrivateKey, *, emetteur: str, audience: str, duree_minutes: int
    ) -> None:
        self._cle = cle
        self._kid = identifiant_cle(cle.public_key())
        self._emetteur = emetteur
        self._audience = audience
        self._duree = timedelta(minutes=duree_minutes)

    @property
    def duree_secondes(self) -> int:
        return int(self._duree.total_seconds())

    def emettre(self, utilisateur: Utilisateur, *, second_facteur: bool = False) -> str:
        maintenant = datetime.now(UTC)
        contenu = {
            "iss": self._emetteur,
            "aud": self._audience,
            "sub": str(utilisateur.id),
            "iat": maintenant,
            "exp": maintenant + self._duree,
            "name": utilisateur.nom,
            # Le numéro du compte : un produit peut le montrer à qui examine une demande, sans
            # lire la base de Comptes ni le faire saisir une seconde fois.
            "phone_number": utilisateur.telephone,
            "lang": utilisateur.langue,
            "roles": list(utilisateur.roles),
            # Ce que cette personne met en ligne sans l'accord de la direction.
            "publie": list(utilisateur.publications),
            # Les moyens qui ont ouvert la session (« amr », OpenID Connect) : le mot de passe,
            # et le code d'une application d'authentification s'il a été demandé et vérifié.
            "amr": ["pwd", "otp"] if second_facteur else ["pwd"],
        }
        return self._signer(contenu)

    def emettre_simulation(self, personnage: Personnage) -> str:
        """Un jeton pour la seule simulation : son audience le fait refuser partout ailleurs."""
        return self._signer(revendications(personnage, emetteur=self._emetteur, duree=self._duree))

    def _signer(self, contenu: dict[str, Any]) -> str:
        return jwt.encode(contenu, self._cle, algorithm="EdDSA", headers={"kid": self._kid})


def empreinte(jeton: str) -> str:
    return hashlib.sha256(jeton.encode()).hexdigest()


def nouveau_jeton_rafraichissement() -> tuple[str, str]:
    """Renvoie le jeton à remettre au client et l'empreinte à stocker."""
    brut = secrets.token_urlsafe(32)
    return brut, empreinte(brut)
