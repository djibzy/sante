"""Messages aux vendeurs et aux clients par le bot Telegram, tenu par le service Comptes, seul à
savoir quel compte est relié à quelle conversation."""

import logging
from uuid import UUID

import httpx

from marche.config import ROLE_ADMIN_MARCHE, ParametresMarche

journal = logging.getLogger("marche.messager")


async def _envoyer(parametres: ParametresMarche, chemin: str, corps: dict[str, object]) -> int:
    """Combien de personnes seront jointes, par Telegram ou par SMS ; -1 si Comptes n'a pas pu
    être appelé. Ne lève jamais d'erreur : une panne du bot n'empêche pas de vendre, tout se voit
    sur le site."""
    cle = parametres.cle_services.get_secret_value()
    if not (parametres.url_comptes and cle):
        return -1
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            reponse = await client.post(
                f"{parametres.url_comptes.rstrip('/')}/interne/v1/telegram/{chemin}",
                headers={"X-Cle-Service": cle},
                json={"source": "marche", **corps},
            )
            reponse.raise_for_status()
            bilan = reponse.json()
            return int(bilan["relies"]) + int(bilan.get("par_sms", 0))
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        journal.warning("Message Telegram non remis : %s", type(exc).__name__)
        return -1


async def ecrire(
    parametres: ParametresMarche, compte: UUID | None, texte: str, texte_sms: str | None = None
) -> int:
    """À un vendeur ou à un client. ``texte_sms`` : pour qui n'a pas Telegram, si le relais SMS est
    allumé."""
    if compte is None:
        return 0
    corps: dict[str, object] = {"messages": [{"compte_id": str(compte), "texte": texte}]}
    if texte_sms:
        corps["texte_sms"] = texte_sms[:160]
    return await _envoyer(parametres, "messages", corps)


async def ecrire_equipe(parametres: ParametresMarche, texte: str) -> int:
    """À toute l'équipe du marché. Aucune coordonnée d'un client dans ces messages."""
    return await _envoyer(parametres, "equipe", {"role": ROLE_ADMIN_MARCHE, "texte": texte})
