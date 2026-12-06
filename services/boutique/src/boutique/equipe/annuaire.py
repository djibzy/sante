"""Les droits de l'équipe sont des rôles des comptes (service Comptes) : la boutique les donne
et les retire par la route interne de Comptes (`/interne/v1/roles`, clé partagée), qui
n'accepte que les rôles de la boutique. Un produit, une base : aucun accès à celle de Comptes.
"""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

import httpx

from boutique.config import ParametresBoutique


@dataclass(frozen=True)
class CompteEquipe:
    compte_id: UUID
    nom: str
    telephone: str


class SansCompte(LookupError):
    """Personne n'a de compte à ce numéro (message prêt à afficher)."""


class AnnuaireIndisponible(RuntimeError):
    """Comptes ne répond pas, ou la boutique n'est pas reliée à Comptes."""


class Annuaire(Protocol):
    async def changer_role(
        self, telephone: str, role: str, *, retirer: bool, demande_par: UUID
    ) -> CompteEquipe: ...


class AnnuaireComptes:
    def __init__(self, parametres: ParametresBoutique) -> None:
        self.adresse = parametres.url_comptes.rstrip("/") + "/interne/v1/roles"
        self.cle = parametres.cle_services.get_secret_value()

    async def changer_role(
        self, telephone: str, role: str, *, retirer: bool, demande_par: UUID
    ) -> CompteEquipe:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                reponse = await client.post(
                    self.adresse,
                    headers={"X-Cle-Service": self.cle},
                    json={
                        "source": "boutique",
                        "telephone": telephone,
                        "role": role,
                        "retirer": retirer,
                        "demande_par": str(demande_par),
                    },
                )
        except httpx.HTTPError as exc:
            raise AnnuaireIndisponible(str(exc)) from exc
        if reponse.status_code == 404:
            raise SansCompte(reponse.json().get("detail", "Aucun compte à ce numéro"))
        if reponse.status_code != 200:
            raise AnnuaireIndisponible(f"Comptes a répondu {reponse.status_code}")
        corps = reponse.json()
        return CompteEquipe(UUID(corps["compte_id"]), corps["nom"], corps["telephone"])


def annuaire_pour(parametres: ParametresBoutique) -> Annuaire | None:
    """L'annuaire réglé, ou rien si la boutique n'est pas reliée à Comptes."""
    if parametres.url_comptes and parametres.cle_services.get_secret_value():
        return AnnuaireComptes(parametres)
    return None
