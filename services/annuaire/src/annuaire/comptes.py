"""Ce que l'annuaire demande au service Comptes, par le réseau interne : prévenir l'équipe par le
bot Telegram, et le nom des personnes citées dans un historique."""

import logging
from collections.abc import Iterable
from typing import Any
from uuid import UUID

import httpx

from annuaire.config import ROLE_ADMIN_ANNUAIRE, ROLE_VERIFICATEUR, ParametresAnnuaire

journal = logging.getLogger("annuaire.comptes")


async def _demander(p: ParametresAnnuaire, chemin: str, corps: dict[str, Any]) -> Any:
    """La réponse, ou rien si Comptes n'est pas réglé ou ne répond pas : ni l'alerte ni un nom ne
    valent d'arrêter ce que la personne est en train de faire."""
    cle = p.cle_services.get_secret_value()
    if not (p.url_comptes and cle):
        return None
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            reponse = await client.post(
                p.url_comptes.rstrip("/") + chemin, headers={"X-Cle-Service": cle}, json=corps
            )
            reponse.raise_for_status()
            return reponse.json()
    except (httpx.HTTPError, ValueError) as exc:
        journal.warning("Comptes ne répond pas (%s) : %s", chemin, type(exc).__name__)
        return None


async def prevenir_equipe(p: ParametresAnnuaire, texte: str, chemin: str) -> None:
    await _demander(
        p,
        "/interne/v1/equipe/messages",
        {
            "source": "annuaire",
            "roles": [ROLE_ADMIN_ANNUAIRE, ROLE_VERIFICATEUR],
            "texte": texte,
            "bouton": {"texte": "Ouvrir la fiche", "url": p.url_publique.rstrip("/") + chemin},
        },
    )


async def noms(p: ParametresAnnuaire, comptes: Iterable[UUID]) -> dict[UUID, str]:
    identifiants = [str(c) for c in comptes]
    if not identifiants:
        return {}
    reponse = await _demander(p, "/interne/v1/comptes/noms", {"comptes": identifiants})
    return {UUID(cle): nom for cle, nom in (reponse or {}).items()}
