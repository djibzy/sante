"""L'équipe : donner ou retirer un rôle à l'écran. Le droit vit dans le service
Comptes, qui n'accepte de ce service que ses deux rôles et trace chaque changement."""

from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from professionnels import acces, effectif
from professionnels.models import MembreEquipe
from professionnels.routes import GESTION, parametres, tracer
from professionnels.schemas import MembreVue, NouveauMembre
from socle.db import session_db
from socle.security import Principal
from socle.telephones import NumeroInvalide, normaliser_telephone

routeur = APIRouter(prefix="/api/v1/equipe/membres", tags=["équipe"])


async def _changer_role(
    request: Request, telephone: str, role: str, principal: Principal, *, retirer: bool
) -> dict[str, str]:
    """Le compte à ce numéro (identifiant, nom, téléphone), une fois son rôle changé."""
    reglages = parametres(request)
    cle = reglages.cle_services.get_secret_value()
    indisponible = HTTPException(
        status.HTTP_503_SERVICE_UNAVAILABLE, "Le service des comptes ne répond pas : réessayez"
    )
    if not (reglages.url_comptes and cle):
        raise indisponible
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            reponse = await client.post(
                reglages.url_comptes.rstrip("/") + "/interne/v1/roles",
                headers={"X-Cle-Service": cle},
                json={
                    "source": "professionnels",
                    "telephone": telephone,
                    "role": role,
                    "retirer": retirer,
                    "demande_par": str(principal.id),
                },
            )
    except httpx.HTTPError as exc:
        raise indisponible from exc
    if reponse.status_code == status.HTTP_404_NOT_FOUND:
        raise HTTPException(status.HTTP_404_NOT_FOUND, reponse.json()["detail"])
    if reponse.status_code != status.HTTP_200_OK:
        raise indisponible
    corps: dict[str, str] = reponse.json()
    return corps


def _refuser_soi_meme(telephone: str, principal: Principal) -> None:
    """Personne ne se nomme modérateur soi-même, ni ne se retire la gestion par erreur."""
    if telephone == principal.telephone:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Vous ne pouvez pas changer vos propres rôles"
        )


@routeur.get("", summary="Les personnes de l'équipe")
async def lister(
    request: Request,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> list[MembreVue]:
    """Y compris celles nommées par une commande du serveur : la liste se relit dans Comptes."""
    await effectif.actualiser(session, parametres(request))
    lignes = await session.scalars(
        select(MembreEquipe).order_by(MembreEquipe.role, MembreEquipe.nom, MembreEquipe.id)
    )
    return [MembreVue.model_validate(m) for m in lignes]


@routeur.post("", status_code=status.HTTP_201_CREATED, summary="Donner un rôle")
async def ajouter(
    demande: NouveauMembre,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> MembreVue:
    try:
        telephone = normaliser_telephone(demande.telephone)
    except NumeroInvalide as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Numéro de téléphone invalide"
        ) from exc
    _refuser_soi_meme(telephone, principal)
    compte = await _changer_role(request, telephone, demande.role, principal, retirer=False)
    compte_id = UUID(compte["compte_id"])
    membre = await session.scalar(
        select(MembreEquipe).where(
            MembreEquipe.compte_id == compte_id, MembreEquipe.role == demande.role
        )
    )
    if membre is None:
        membre = MembreEquipe(compte_id=compte_id, role=demande.role, nom="", telephone="")
        session.add(membre)
    membre.nom, membre.telephone = compte["nom"][:120], compte["telephone"]
    await session.flush()
    tracer(
        session, request, principal, "membre.ajoute", "compte", membre.compte_id, role=membre.role
    )
    await session.commit()
    return MembreVue.model_validate(membre)


@routeur.delete("/{membre_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Retirer un rôle")
async def retirer(
    membre_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> None:
    membre = await session.get(MembreEquipe, membre_id)
    if membre is None:
        raise acces.introuvable("Personne")
    _refuser_soi_meme(membre.telephone, principal)
    await _changer_role(request, membre.telephone, membre.role, principal, retirer=True)
    tracer(
        session, request, principal, "membre.retire", "compte", membre.compte_id, role=membre.role
    )
    await session.delete(membre)
    await session.commit()
