"""Logos des clients, pour l'impression et la broderie à la demande.

Le client envoie son logo depuis la fiche d'un article personnalisable et reçoit un jeton,
que la commande reprend. L'image n'a jamais d'adresse publique : seule l'équipe la lit, depuis
la gestion de la commande ou depuis la file de l'atelier.
"""

from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from boutique import logos, photos
from boutique.commandes import acces
from boutique.config import ROLE_ADMIN_BOUTIQUE, ROLE_ATELIER, ParametresBoutique
from boutique.models import OrdreFabrication
from socle.db import session_db
from socle.limites import LimiteDebit
from socle.security import Principal, exiger_role, exiger_un_role

routeur = APIRouter(prefix="/api/v1", tags=["logos"])
equipe = exiger_role(ROLE_ADMIN_BOUTIQUE)
atelier = exiger_un_role(ROLE_ATELIER, ROLE_ADMIN_BOUTIQUE)
# Par adresse IP : de quoi essayer plusieurs logos, pas de quoi remplir le disque.
LIMITE_ENVOIS = Depends(LimiteDebit("logos", nombre=20, secondes=3600))
INTROUVABLE = "Pas de logo pour cet article"


class LogoRecu(BaseModel):
    logo: str = Field(description="Jeton à joindre à la ligne du panier")


def _dossier(request: Request) -> Path:
    parametres: ParametresBoutique = request.app.state.parametres
    return Path(parametres.dossier_medias)


def _image(fichier: Path | None) -> FileResponse:
    if fichier is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, INTROUVABLE)
    return FileResponse(
        fichier,
        media_type="image/webp",
        headers={"Cache-Control": "private, max-age=3600", "X-Robots-Tag": "noindex"},
    )


@routeur.post(
    "/logos",
    summary="Envoyer le logo à broder ou imprimer sur un article",
    status_code=status.HTTP_201_CREATED,
    dependencies=[LIMITE_ENVOIS],
)
async def envoyer(request: Request, fichier: UploadFile = File(...)) -> LogoRecu:
    parametres: ParametresBoutique = request.app.state.parametres
    contenu = await fichier.read(parametres.taille_max_photo + 1)
    if len(contenu) > parametres.taille_max_photo:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"Logo trop lourd : {parametres.taille_max_photo // (1024 * 1024)} Mo au plus",
        )
    try:
        nom = logos.enregistrer(contenu, _dossier(request))
    except photos.PhotoRefusee as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Ce fichier n'est pas une image lisible : envoyez une photo ou un PNG du logo",
        ) from exc
    return LogoRecu(logo=nom)


@routeur.get(
    "/admin/commandes/{reference}/lignes/{ligne_id}/logo",
    summary="Logo du client pour un article de la commande",
    response_class=FileResponse,
)
async def logo_de_la_ligne(
    reference: str,
    ligne_id: UUID,
    request: Request,
    _: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> FileResponse:
    commande = await acces.charger(session, reference)
    ligne = next((ligne for ligne in commande.lignes if ligne.id == ligne_id), None)
    return _image(logos.chemin(_dossier(request), ligne.logo if ligne else None))


@routeur.get(
    "/atelier/ordres/{ordre_id}/logo",
    summary="Logo du client à broder ou imprimer",
    response_class=FileResponse,
)
async def logo_de_l_ordre(
    ordre_id: UUID,
    request: Request,
    _: Principal = Depends(atelier),
    session: AsyncSession = Depends(session_db),
) -> FileResponse:
    nom = await session.scalar(select(OrdreFabrication.logo).where(OrdreFabrication.id == ordre_id))
    return _image(logos.chemin(_dossier(request), nom))
