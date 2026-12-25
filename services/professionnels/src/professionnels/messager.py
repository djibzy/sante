"""Messages aux professionnels par le bot Telegram. Le bot appartient au service Comptes, seul à
savoir quel compte est relié à quelle conversation ; ce service lui confie ses
messages, par compte."""

import logging
from uuid import UUID

import httpx

from professionnels.config import ParametresProfessionnels

journal = logging.getLogger("professionnels.messager")
PAR_ENVOI = 2000


async def ecrire(
    parametres: ParametresProfessionnels, comptes: list[UUID], texte: str, sms: str | None = None
) -> int:
    """Combien de comptes reliés recevront le message ; httpx.HTTPError si Comptes ne répond pas.
    `sms` : un texte court pour ceux qui n'ont pas relié Telegram. Il ne part que si le relais SMS
    est allumé dans Comptes (`COMPTES_SMS_RELAIS_ACTIF`), car chaque SMS se paie."""
    cle = parametres.cle_services.get_secret_value()
    if not (parametres.url_comptes and cle and comptes):
        return 0
    relies = 0
    async with httpx.AsyncClient(timeout=15) as client:
        for debut in range(0, len(comptes), PAR_ENVOI):
            reponse = await client.post(
                parametres.url_comptes.rstrip("/") + "/interne/v1/telegram/messages",
                headers={"X-Cle-Service": cle},
                json={
                    "source": "professionnels",
                    "texte_sms": sms,
                    "messages": [
                        {"compte_id": str(c), "texte": texte}
                        for c in comptes[debut : debut + PAR_ENVOI]
                    ],
                },
            )
            reponse.raise_for_status()
            relies += int(reponse.json()["relies"])
    return relies


async def annoncer(
    parametres: ParametresProfessionnels, comptes: list[UUID], texte: str, sms: str | None = None
) -> int:
    """Comme `ecrire`, sans jamais échouer : une panne du bot n'empêche pas d'agir, tout se
    voit de toute façon sur le site."""
    try:
        return await ecrire(parametres, comptes, texte, sms)
    except httpx.HTTPError as exc:
        journal.warning("Annonce Telegram non remise : %s", type(exc).__name__)
        return 0
