"""Annonces aux étudiants par le bot Telegram. Le bot appartient au service Comptes, seul à savoir
quel compte est relié à quelle conversation ; Formation lui confie des messages par compte."""

import logging
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import httpx

from formation.config import ParametresFormation

journal = logging.getLogger("formation.messager")
PAR_ENVOI = 2000


class Refus(Exception):
    """Telegram refuse l'action dans le groupe : droit manquant, bot ou personne sortis."""


async def _appeler(
    parametres: ParametresFormation, methode: str, chemin: str, **options: Any
) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=25) as client:
        reponse = await client.request(
            methode,
            parametres.url_comptes.rstrip("/") + "/interne/v1/telegram" + chemin,
            headers={"X-Cle-Service": parametres.cle_services.get_secret_value()},
            **options,
        )
    if reponse.status_code in (404, 409):
        raise Refus(str(reponse.json().get("detail", ""))[:300])
    reponse.raise_for_status()
    corps: dict[str, Any] = reponse.json()
    return corps


def regle(parametres: ParametresFormation) -> bool:
    return bool(parametres.url_comptes and parametres.cle_services.get_secret_value())


@dataclass
class Message:
    compte_id: UUID
    texte: str
    bouton: dict[str, str] | None = None  # {"texte": …, "donnee": …} ou {"texte": …, "url": …}


async def remettre(parametres: ParametresFormation, messages: list[Message]) -> int:
    """Combien de comptes reliés recevront leur message ; httpx.HTTPError si Comptes ne répond
    pas."""
    if not (regle(parametres) and messages):
        return 0
    relies = 0
    for debut in range(0, len(messages), PAR_ENVOI):
        corps = {
            "source": "formation",
            "messages": [
                {"compte_id": str(m.compte_id), "texte": m.texte}
                | ({"bouton": m.bouton} if m.bouton else {})
                for m in messages[debut : debut + PAR_ENVOI]
            ],
        }
        relies += int((await _appeler(parametres, "POST", "/messages", json=corps))["relies"])
    return relies


async def ecrire(parametres: ParametresFormation, comptes: list[UUID], texte: str) -> int:
    return await remettre(parametres, [Message(c, texte) for c in comptes])


async def annoncer(parametres: ParametresFormation, comptes: list[UUID], texte: str) -> int:
    """Comme `ecrire`, sans jamais échouer : une panne du bot n'empêche pas de publier, tout se
    voit de toute façon sur le site."""
    return await prevenir(parametres, [Message(c, texte) for c in comptes])


async def prevenir(parametres: ParametresFormation, messages: list[Message]) -> int:
    try:
        return await remettre(parametres, messages)
    except (httpx.HTTPError, Refus) as exc:
        journal.warning("Annonce Telegram non remise : %s", type(exc).__name__)
        return 0


async def dans_le_groupe(
    parametres: ParametresFormation, groupe_id: UUID, action: str, **donnees: Any
) -> dict[str, Any]:
    """Une action du bot dans un groupe : message, detacher, ecriture, parole, exclure, lien (voir
    comptes.groupes). Lève Refus ou httpx.HTTPError."""
    corps = {"source": "formation", "action": action, **donnees}
    return await _appeler(parametres, "POST", f"/groupes/{groupe_id}/actions", json=corps)


async def etat_du_groupe(parametres: ParametresFormation, groupe_id: UUID) -> dict[str, Any]:
    return await _appeler(
        parametres, "GET", f"/groupes/{groupe_id}", params={"source": "formation"}
    )


async def le_bot(parametres: ParametresFormation) -> dict[str, Any]:
    """Son nom et les droits à lui donner ; nom vide si le bot n'est pas réglé."""
    if not regle(parametres):
        return {"nom": "", "droits": ""}
    return await _appeler(parametres, "GET", "/bot")
