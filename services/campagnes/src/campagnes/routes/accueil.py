"""La page d'accueil, que l'équipe compose elle-même : la grande image du haut, les publications et
les publicités, lisibles par tous sans compte.

Les images d'ici sont publiques parce que l'équipe les choisit pour cela : elles se déposent à part,
sont réencodées sans métadonnée, et cessent d'être servies dès que la publication est retirée. Un
fichier déposé dans une campagne n'arrive jamais ici.
"""

from io import BytesIO
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from campagnes import acces, horloge, vues
from campagnes.acces import Contexte
from campagnes.models import Affiche
from campagnes.routes import conflit, gestion_des_acces, introuvable, invalide
from campagnes.schemas import AfficheEntree
from socle.db import session_db
from socle.limites import LimiteDebit

routeur = APIRouter(prefix="/api/v1", tags=["accueil"])
IMAGES = "/api/v1/accueil/images/"
AFFICHES_MAX = 40
IMAGE_MAX = 15 * 1024 * 1024
# Assez pour un grand écran, sans peser sur un téléphone.
COTE_MAX = 1600
PIXELS_MAX = 60_000_000
INCONNUE = "Publication inconnue"


def _affichee() -> ColumnElement[bool]:
    jour = horloge.aujourd_hui()
    return and_(
        Affiche.visible.is_(True),
        Affiche.debut_le <= jour,
        or_(Affiche.jusqu_au.is_(None), Affiche.jusqu_au >= jour),
    )


def reencoder(octets: bytes) -> bytes:
    """Une photo ou une affiche, à la bonne taille, sans date ni lieu de prise de vue."""
    try:
        with Image.open(BytesIO(octets), formats=("JPEG", "PNG", "WEBP")) as originale:
            if originale.width * originale.height > PIXELS_MAX:
                raise invalide("Image trop grande : 60 millions de points au plus.")
            image = ImageOps.exif_transpose(originale)
            image.thumbnail((COTE_MAX, COTE_MAX))
            propre = image.convert("RGBA" if image.has_transparency_data else "RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise invalide("Image illisible : choisissez un fichier JPEG, PNG ou WebP.") from exc
    sortie = BytesIO()
    propre.save(sortie, "WEBP", quality=80)
    return sortie.getvalue()


# --- Tout le monde ----------------------------------------------------------------------------


@routeur.get(
    "/accueil",
    summary="Ce que l'équipe publie sur la page d'accueil (ouvert à tous, sans compte)",
    dependencies=[Depends(LimiteDebit("accueil", nombre=240, secondes=600))],
)
async def lire_l_accueil(session: AsyncSession = Depends(session_db)) -> list[dict[str, Any]]:
    affiches = await session.scalars(
        select(Affiche).where(_affichee()).order_by(Affiche.debut_le.desc(), Affiche.id.desc())
    )
    return [vues.affiche(a) for a in affiches]


@routeur.get("/accueil/images/{affiche_id}", summary="L'image d'une publication affichée")
async def lire_une_image(affiche_id: UUID, session: AsyncSession = Depends(session_db)) -> Response:
    image = await session.scalar(select(Affiche.image).where(Affiche.id == affiche_id, _affichee()))
    if image is None:
        raise introuvable(INCONNUE)
    return Response(
        image,
        media_type="image/webp",
        headers={
            # Une heure : une image retirée ne reste pas longtemps dans les relais.
            "Cache-Control": "public, max-age=3600",
            "X-Content-Type-Options": "nosniff",
            "Cross-Origin-Resource-Policy": "cross-origin",
        },
    )


# --- L'équipe ---------------------------------------------------------------------------------


@routeur.get("/admin/affiches", summary="Toutes les publications de l'accueil")
async def lister(
    _: Contexte = Depends(gestion_des_acces), session: AsyncSession = Depends(session_db)
) -> list[dict[str, Any]]:
    affiches = await session.scalars(
        select(Affiche).order_by(Affiche.debut_le.desc(), Affiche.id.desc())
    )
    return [vues.affiche(a, equipe=True) for a in affiches]


def _remplir(affiche: Affiche, donnees: AfficheEntree) -> None:
    for champ, valeur in donnees.model_dump(exclude={"revision_attendue", "debut_le"}).items():
        setattr(affiche, champ, valeur)
    affiche.debut_le = donnees.debut_le or affiche.debut_le or horloge.aujourd_hui()
    if affiche.jusqu_au and affiche.jusqu_au < affiche.debut_le:
        raise invalide("La fin de la publication précède son début.")


@routeur.post(
    "/admin/affiches", status_code=status.HTTP_201_CREATED, summary="Publier sur l'accueil"
)
async def creer(
    donnees: AfficheEntree,
    request: Request,
    ctx: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    nombre = await session.scalar(select(func.count()).select_from(Affiche))
    if (nombre or 0) >= AFFICHES_MAX:
        raise conflit(f"{AFFICHES_MAX} publications au plus : supprimez-en une ancienne.")
    affiche = Affiche()
    _remplir(affiche, donnees)
    session.add(affiche)
    await session.flush()
    acces.tracer(
        session, ctx, request, "accueil.affiche_creee", "affiche", affiche.id,
        {"genre": affiche.genre},
    )  # fmt: skip
    await session.commit()
    return vues.affiche(affiche, equipe=True)


async def _affiche(session: AsyncSession, affiche_id: UUID) -> Affiche:
    affiche = await session.get(Affiche, affiche_id, with_for_update=True)
    if affiche is None:
        raise introuvable(INCONNUE)
    return affiche


@routeur.patch("/admin/affiches/{affiche_id}", summary="Corriger une publication de l'accueil")
async def modifier(
    affiche_id: UUID,
    donnees: AfficheEntree,
    request: Request,
    ctx: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    affiche = await _affiche(session, affiche_id)
    acces.verifier_revision(affiche, donnees.revision_attendue)
    _remplir(affiche, donnees)
    affiche.revision += 1
    acces.tracer(session, ctx, request, "accueil.affiche_modifiee", "affiche", affiche.id)
    await session.commit()
    return vues.affiche(affiche, equipe=True)


@routeur.put("/admin/affiches/{affiche_id}/image", summary="Choisir l'image d'une publication")
async def changer_l_image(
    affiche_id: UUID,
    request: Request,
    fichier: UploadFile = File(...),
    ctx: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    octets = await fichier.read(IMAGE_MAX + 1)
    if len(octets) > IMAGE_MAX:
        raise invalide("Image trop lourde : 15 Mo au plus.")
    image = await run_in_threadpool(reencoder, octets)
    affiche = await _affiche(session, affiche_id)
    affiche.image = image
    affiche.image_version += 1
    affiche.revision += 1
    acces.tracer(session, ctx, request, "accueil.affiche_image", "affiche", affiche.id)
    await session.commit()
    return vues.affiche(affiche, equipe=True)


@routeur.delete(
    "/admin/affiches/{affiche_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une publication de l'accueil et son image",
)
async def supprimer(
    affiche_id: UUID,
    request: Request,
    ctx: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> None:
    affiche = await _affiche(session, affiche_id)
    acces.tracer(session, ctx, request, "accueil.affiche_supprimee", "affiche", affiche.id)
    await session.delete(affiche)
    await session.commit()
