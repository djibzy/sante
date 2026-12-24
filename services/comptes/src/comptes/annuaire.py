"""L'annuaire des centres de santé, vu de Comptes : le bot y cherche un centre, et l'annuaire
apprend qu'une personne de son équipe a supprimé son compte, ou changé de nom ou de numéro."""

import logging
import time
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from comptes.config import ParametresComptes
from comptes.models import JournalAudit, Utilisateur

journal = logging.getLogger("comptes.annuaire")
_CACHE_SECONDES = 600
_ouvert: dict[str, tuple[float, bool]] = {}


async def _appeler(
    p: ParametresComptes, methode: str, chemin: str, **options: Any
) -> httpx.Response | None:
    """Jamais l'adresse complète dans le journal : une recherche peut en dire long."""
    if not p.url_annuaire:
        return None
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            reponse = await client.request(methode, p.url_annuaire.rstrip("/") + chemin, **options)
            reponse.raise_for_status()
            return reponse
    except httpx.HTTPError as exc:
        journal.warning("L'annuaire ne répond pas : %s", type(exc).__name__)
        return None


async def ouvert(p: ParametresComptes) -> bool:
    """A-t-il assez de centres dans chaque commune pour qu'on en parle ? Demandé toutes les dix
    minutes au plus ; en panne, la dernière réponse connue vaut encore."""
    if not (p.url_annuaire and p.telegram_site_annuaire):
        return False
    quand, valeur = _ouvert.get(p.url_annuaire, (0.0, False))
    if quand and time.monotonic() - quand < _CACHE_SECONDES:
        return valeur
    reponse = await _appeler(p, "GET", "/api/v1/referentiel")
    if reponse is not None:
        valeur = bool(reponse.json().get("ouvert"))
    _ouvert[p.url_annuaire] = (time.monotonic(), valeur)
    return valeur


@dataclass
class Trouvaille:
    compris: bool  # la phrase demandait quelque chose
    sante: bool  # un soin, une commune ou la nuit y ont été reconnus
    total: int
    centres: list[dict[str, Any]]


async def chercher(p: ParametresComptes, texte: str, nombre: int = 3) -> Trouvaille | None:
    reponse = await _appeler(
        p, "GET", "/api/v1/centres", params={"q": texte[:80], "par_page": nombre}
    )
    if reponse is None:
        return None
    page = reponse.json()
    sante = bool(page["besoins"] or page["commune"] or page["nuit"])
    return Trouvaille(page["compris"], sante, page["total"], page["elements"])


async def connait(session: AsyncSession, utilisateur: Utilisateur) -> bool:
    """La personne est, ou a été, de l'équipe de l'annuaire."""
    if any(role.startswith("annuaire:") for role in utilisateur.roles):
        return True
    trace = await session.scalar(
        select(JournalAudit.id)
        .where(
            JournalAudit.objet_id == str(utilisateur.id),
            JournalAudit.action == "utilisateur.role_attribue",
            JournalAudit.details["role"].astext.startswith("annuaire:"),
        )
        .limit(1)
    )
    return trace is not None


def _entetes(p: ParametresComptes) -> dict[str, str]:
    return {"X-Cle-Service": p.cle_services.get_secret_value()}


async def oublier(p: ParametresComptes, compte_id: UUID) -> bool:
    if not p.url_annuaire:
        return True  # pas d'annuaire sur cette installation
    chemin = f"/interne/v1/comptes/{compte_id}"
    return await _appeler(p, "DELETE", chemin, headers=_entetes(p)) is not None


async def changer(p: ParametresComptes, compte_id: UUID, nom: str, telephone: str) -> None:
    await _appeler(
        p,
        "PUT",
        f"/interne/v1/comptes/{compte_id}",
        headers=_entetes(p),
        json={"nom": nom, "telephone": telephone},
    )
