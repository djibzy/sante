"""Le prix professionnel de Bibou, pour un diplôme vérifié. La personne le demande elle-même : c'est
alors seulement que son compte commun porte ce droit. Le service Comptes le garde et le trace ;
une suspension ou l'effacement de la fiche le retire."""

import logging
from uuid import UUID

import httpx

from professionnels.config import ParametresProfessionnels

journal = logging.getLogger("professionnels.prix_bibou")
PAR_ENVOI = 2000


async def changer(
    parametres: ParametresProfessionnels,
    comptes: list[UUID],
    *,
    accorder: bool,
    demande_par: UUID | None = None,
) -> int:
    """Combien de comptes ont changé ; httpx.HTTPError si Comptes ne répond pas."""
    cle = parametres.cle_services.get_secret_value()
    if not (parametres.url_comptes and cle):
        raise httpx.ConnectError("Service Comptes non réglé")
    changes = 0
    async with httpx.AsyncClient(timeout=15) as client:
        for debut in range(0, len(comptes), PAR_ENVOI):
            reponse = await client.post(
                parametres.url_comptes.rstrip("/") + "/interne/v1/prix-professionnel",
                headers={"X-Cle-Service": cle},
                json={
                    "source": "professionnels",
                    "comptes": [str(c) for c in comptes[debut : debut + PAR_ENVOI]],
                    "accorder": accorder,
                    "demande_par": str(demande_par) if demande_par else None,
                },
            )
            reponse.raise_for_status()
            changes += int(reponse.json()["changes"])
    return changes


async def retirer(
    parametres: ParametresProfessionnels, comptes: list[UUID], demande_par: UUID | None = None
) -> int:
    """Sans jamais échouer : une panne n'empêche ni de suspendre ni d'effacer. L'entretien de la
    nuit rejoue le retrait pour les fiches suspendues."""
    if not comptes:
        return 0
    try:
        return await changer(parametres, comptes, accorder=False, demande_par=demande_par)
    except httpx.HTTPError as exc:
        journal.warning("Prix professionnel non retiré : %s", type(exc).__name__)
        return 0
