"""Messages aux vendeurs et aux clients par le bot Telegram, tenu par le service Comptes, seul à
savoir quel compte est relié à quelle conversation."""

import logging
from uuid import UUID

import httpx

from marche.config import ParametresMarche

journal = logging.getLogger("marche.messager")


async def ecrire(
    parametres: ParametresMarche, compte: UUID | None, texte: str, texte_sms: str | None = None
) -> None:
    """Ne lève jamais d'erreur : une panne du bot n'empêche pas de vendre, tout se voit sur le
    site. ``texte_sms`` : pour qui n'a pas Telegram, si le relais SMS est allumé."""
    cle = parametres.cle_services.get_secret_value()
    if not (parametres.url_comptes and cle and compte):
        return
    corps: dict[str, object] = {
        "source": "marche",
        "messages": [{"compte_id": str(compte), "texte": texte}],
    }
    if texte_sms:
        corps["texte_sms"] = texte_sms[:160]
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            reponse = await client.post(
                parametres.url_comptes.rstrip("/") + "/interne/v1/telegram/messages",
                headers={"X-Cle-Service": cle},
                json=corps,
            )
            reponse.raise_for_status()
    except httpx.HTTPError as exc:
        journal.warning("Message Telegram non remis : %s", type(exc).__name__)
