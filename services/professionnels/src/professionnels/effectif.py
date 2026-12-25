"""Qui est dans l'équipe. Les rôles vivent dans Comptes ; la table « membres_equipe » en garde une
copie, pour les noms du journal et pour savoir qui prévenir. Une personne nommée par une commande du
serveur y entre ainsi comme les autres."""

import logging
from uuid import UUID

import httpx
from sqlalchemy import delete, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from professionnels.config import ParametresProfessionnels
from professionnels.messager import annoncer
from professionnels.models import MembreEquipe, RoleMembre
from socle.ids import uuid7

journal = logging.getLogger("professionnels.effectif")


async def _lire(parametres: ParametresProfessionnels) -> list[dict[str, str]] | None:
    """Une ligne par personne et par rôle ; None si Comptes ne répond pas."""
    cle = parametres.cle_services.get_secret_value()
    if not (parametres.url_comptes and cle):
        return None
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            reponse = await client.get(
                parametres.url_comptes.rstrip("/") + "/interne/v1/roles",
                headers={"X-Cle-Service": cle},
                params={"source": "professionnels"},
            )
            reponse.raise_for_status()
    except httpx.HTTPError as exc:
        journal.warning("Équipe non relue dans Comptes : %s", type(exc).__name__)
        return None
    return [
        {
            "compte_id": c["compte_id"],
            "nom": c["nom"][:120],
            "telephone": c["telephone"],
            "role": role,
        }
        for c in reponse.json()
        for role in c["roles"]
        if role in set(RoleMembre)
    ]


async def actualiser(session: AsyncSession, parametres: ParametresProfessionnels) -> None:
    """Recopie l'équipe depuis Comptes. S'il ne répond pas, la dernière copie sert encore."""
    lignes = await _lire(parametres)
    if lignes is None:
        return
    # Toujours dans le même ordre : deux relectures simultanées ne se bloquent pas.
    lignes.sort(key=lambda ligne: (ligne["compte_id"], ligne["role"]))
    for ligne in lignes:
        valeurs = {**ligne, "compte_id": UUID(ligne["compte_id"])}
        await session.execute(
            insert(MembreEquipe)
            .values(id=uuid7(), **valeurs)
            .on_conflict_do_update(
                constraint="uq_membres_equipe_role",
                set_={"nom": valeurs["nom"], "telephone": valeurs["telephone"]},
            )
        )
    presents = [(UUID(ligne["compte_id"]), ligne["role"]) for ligne in lignes]
    await session.execute(
        delete(MembreEquipe).where(
            tuple_(MembreEquipe.compte_id, MembreEquipe.role).not_in(presents)
        )
    )
    await session.commit()


async def prevenir(
    session: AsyncSession, parametres: ParametresProfessionnels, role: RoleMembre, texte: str
) -> None:
    """Un message à toutes les personnes de ce rôle. À appeler une fois l'action enregistrée."""
    await actualiser(session, parametres)
    comptes = await session.scalars(select(MembreEquipe.compte_id).where(MembreEquipe.role == role))
    await annoncer(parametres, list(comptes), texte)
