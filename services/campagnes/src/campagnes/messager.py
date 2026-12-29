"""Messages Telegram aux personnes : annonces de la coordination, rappels des missions.

Le bot appartient au service Comptes, qui seul sait quel compte est relié à quelle conversation
(un produit, une base). Campagnes lui confie des messages par compte, sur le réseau interne
(`/interne/v1/telegram/messages`, clé partagée) ; Comptes les met dans sa boîte d'envoi et répond
combien partiront. Aucun texte d'annonce n'est gardé dans la base de Campagnes.
"""

import logging
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

import httpx

from campagnes.config import ParametresCampagnes

journal = logging.getLogger("campagnes")
PAR_ENVOI = 2000  # au plus par appel à Comptes


@dataclass
class Bilan:
    relies: int = 0
    non_relies: int = 0
    # Comptes sans Telegram qui recevront `texte_sms` par SMS (relais allumé dans Comptes).
    par_sms: int = 0


class Messager(Protocol):
    async def ecrire(
        self, messages: list[tuple[UUID, str]], texte_sms: str | None = None
    ) -> Bilan: ...


class MessagerComptes:
    def __init__(self, parametres: ParametresCampagnes) -> None:
        self.adresse = parametres.url_comptes.rstrip("/") + "/interne/v1/telegram/messages"
        self.cle = parametres.cle_services.get_secret_value()

    async def ecrire(self, messages: list[tuple[UUID, str]], texte_sms: str | None = None) -> Bilan:
        """`texte_sms` : un texte court, le même pour tous (un rappel et un lien), que Comptes
        envoie par SMS aux comptes non reliés au bot si son relais SMS est allumé."""
        bilan = Bilan()
        async with httpx.AsyncClient(timeout=30) as client:
            for debut in range(0, len(messages), PAR_ENVOI):
                lot = messages[debut : debut + PAR_ENVOI]
                reponse = await client.post(
                    self.adresse,
                    headers={"X-Cle-Service": self.cle},
                    json={
                        "source": "campagnes",
                        "messages": [{"compte_id": str(c), "texte": t} for c, t in lot],
                        **({"texte_sms": texte_sms} if texte_sms else {}),
                    },
                )
                reponse.raise_for_status()
                corps = reponse.json()
                bilan.relies += int(corps["relies"])
                bilan.non_relies += int(corps["non_relies"])
                bilan.par_sms += int(corps.get("par_sms", 0))
        return bilan


def messager_pour(
    parametres: ParametresCampagnes, remplacant: Messager | None = None
) -> Messager | None:
    """Le messager réglé, ou rien si Telegram n'est pas installé. `remplacant` : pour les essais."""
    if remplacant is not None:
        return remplacant
    if parametres.url_comptes and parametres.cle_services.get_secret_value():
        return MessagerComptes(parametres)
    return None


async def prevenir(messager: Messager, compte_id: UUID, texte: str) -> None:
    """Un mot à une personne ; Comptes en panne n'arrête pas ce qui vient d'être fait."""
    try:
        await messager.ecrire([(compte_id, texte)])
    except httpx.HTTPError as exc:
        journal.warning("Comptes ne répond pas : %s", type(exc).__name__)
