"""Annonces aux étudiants par le bot Telegram. Le bot appartient au service Comptes, seul à savoir
quel compte est relié à quelle conversation ; Formation lui confie des messages par compte."""

import logging
from uuid import UUID

import httpx

from formation.config import ParametresFormation

journal = logging.getLogger("formation.messager")
PAR_ENVOI = 2000


async def annoncer(parametres: ParametresFormation, comptes: list[UUID], texte: str) -> int:
    """Combien de comptes reliés recevront le message. Une panne du bot n'empêche jamais de
    publier : la série se voit de toute façon sur le site."""
    cle = parametres.cle_services.get_secret_value()
    if not (parametres.url_comptes and cle and comptes):
        return 0
    relies = 0
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            for debut in range(0, len(comptes), PAR_ENVOI):
                reponse = await client.post(
                    parametres.url_comptes.rstrip("/") + "/interne/v1/telegram/messages",
                    headers={"X-Cle-Service": cle},
                    json={
                        "source": "formation",
                        "messages": [
                            {"compte_id": str(c), "texte": texte}
                            for c in comptes[debut : debut + PAR_ENVOI]
                        ],
                    },
                )
                reponse.raise_for_status()
                relies += int(reponse.json()["relies"])
    except httpx.HTTPError as exc:
        journal.warning("Annonce Telegram non remise : %s", type(exc).__name__)
    return relies
