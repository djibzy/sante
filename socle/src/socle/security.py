"""Vérification des jetons d'accès signés par le service Comptes.

Chaque produit vérifie la signature avec la clé publique, sans interroger Comptes à chaque
requête. Les jetons sont des JWT signés en EdDSA (Ed25519), compatibles OpenID Connect.
"""

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

ROLE_ADMIN = "admin"
SECOND_CODE_EXIGE = (
    "Votre rôle demande un second code de connexion. Activez-le dans « Mon compte » : vos "
    "écrans se rouvriront aussitôt."
)


@dataclass(frozen=True)
class Principal:
    """La personne connectée, telle que décrite par son jeton."""

    id: UUID
    nom: str
    langue: str
    roles: frozenset[str]
    telephone: str = ""  # celui du compte, au format E.164
    # La session a été ouverte avec un second code (application d'authentification) : un produit
    # peut l'exiger pour ses rôles sensibles.
    second_facteur: bool = False
    # Ce que la direction laisse cette personne mettre en ligne sans son accord (codes de
    # `socle.publication.GENRES`). Vide : tout attend son accord.
    publie: frozenset[str] = frozenset()

    def a_role(self, role: str) -> bool:
        return role in self.roles or ROLE_ADMIN in self.roles

    def publie_seul(self, genre: str) -> bool:
        return ROLE_ADMIN in self.roles or genre in self.publie


class JetonInvalide(Exception):
    pass


class VerificateurJetons:
    def __init__(self, cle_publique_pem: str, *, emetteur: str, audience: str) -> None:
        cle = serialization.load_pem_public_key(cle_publique_pem.encode())
        if not isinstance(cle, Ed25519PublicKey):
            raise ValueError("La clé publique doit être une clé Ed25519")
        self._cle = cle
        self._emetteur = emetteur
        self._audience = audience

    def verifier(self, jeton: str) -> Principal:
        try:
            donnees = jwt.decode(
                jeton,
                self._cle,
                algorithms=["EdDSA"],
                audience=self._audience,
                issuer=self._emetteur,
                options={"require": ["exp", "iat", "sub"]},
            )
        except jwt.PyJWTError as exc:
            raise JetonInvalide(str(exc)) from exc
        return Principal(
            id=UUID(donnees["sub"]),
            nom=donnees.get("name", ""),
            langue=donnees.get("lang", "fr"),
            roles=frozenset(donnees.get("roles", [])),
            telephone=str(donnees.get("phone_number", "")),
            # « amr » (OpenID Connect) : les moyens qui ont ouvert la session.
            second_facteur="otp" in (donnees.get("amr") or []),
            publie=frozenset(donnees.get("publie") or []),
        )


_porteur = HTTPBearer(auto_error=False)


def principal_optionnel(
    request: Request, identifiants: HTTPAuthorizationCredentials | None = Depends(_porteur)
) -> Principal | None:
    if identifiants is None:
        return None
    verificateur: VerificateurJetons | None = getattr(request.app.state, "verificateur", None)
    if verificateur is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Vérification des jetons non configurée"
        )
    try:
        return verificateur.verifier(identifiants.credentials)
    except JetonInvalide as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Session expirée ou invalide",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def principal_requis(principal: Principal | None = Depends(principal_optionnel)) -> Principal:
    if principal is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Connexion requise",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return principal


def second_code_manquant(request: Request, principal: Principal) -> bool:
    """L'installation exige le second code des rôles d'équipe, et cette session n'a que le mot
    de passe (revendication « amr » du jeton)."""
    parametres = getattr(request.app.state, "parametres", None)
    exige = bool(getattr(parametres, "second_facteur_exige", False))
    return exige and not principal.second_facteur


def refus_second_code() -> HTTPException:
    """Le refus que l'interface reconnaît (code « second_facteur_exige ») : elle propose alors
    d'activer le second code au lieu de dire « accès réservé »."""
    return HTTPException(
        status.HTTP_403_FORBIDDEN,
        {"code": "second_facteur_exige", "message": SECOND_CODE_EXIGE},
    )


def exiger_role(role: str) -> Callable[..., Principal]:
    """Dépendance qui refuse l'accès aux personnes qui n'ont pas le rôle demandé, et, si
    l'installation l'exige, à celles qui se sont connectées sans second code."""

    def _verifier(request: Request, principal: Principal = Depends(principal_requis)) -> Principal:
        if not principal.a_role(role):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Accès réservé")
        if second_code_manquant(request, principal):
            raise refus_second_code()
        return principal

    return _verifier


def exiger_un_role(*roles: str) -> Callable[..., Principal]:
    """Comme exiger_role, pour un écran ouvert à plusieurs rôles (atelier et gestion)."""

    def _verifier(request: Request, principal: Principal = Depends(principal_requis)) -> Principal:
        if not any(principal.a_role(role) for role in roles):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Accès réservé")
        if second_code_manquant(request, principal):
            raise refus_second_code()
        return principal

    return _verifier
