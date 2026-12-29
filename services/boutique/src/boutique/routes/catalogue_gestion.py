"""Gestion du catalogue par l'équipe : listes complètes (inactifs compris), variantes, photos."""

from pathlib import Path
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import Select, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager, selectinload

from boutique import photos
from boutique.config import ParametresBoutique
from boutique.equipe.autorisations import Autorisation, exiger
from boutique.models import ImageProduit, JournalAudit, Produit, Rayon, Variante
from boutique.paliers import Palier
from boutique.schemas import (
    ImagesProduit,
    ModificationVariante,
    ProduitGestion,
    RayonGestion,
    VarianteGestion,
)
from boutique.vues import vue_image
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/admin", tags=["gestion du catalogue"])
equipe = exiger(Autorisation.CATALOGUE)


def _vue(produit: Produit) -> ProduitGestion:
    return ProduitGestion(
        id=produit.id,
        slug=produit.slug,
        nom=produit.nom,
        resume=produit.resume,
        description=produit.description,
        rayon_slug=produit.rayon.slug,
        rayon_nom=produit.rayon.nom,
        categorie_reglementaire=produit.categorie_reglementaire,
        personnalisable=produit.personnalisable,
        prix_public=produit.prix_public,
        prix_pro=produit.prix_pro,
        prix_revient=produit.prix_revient,
        delai_jours=produit.delai_jours,
        poste_atelier=produit.poste_atelier,
        seuil_alerte=produit.seuil_alerte,
        metiers=produit.metiers,
        genre=produit.genre,
        manches=produit.manches,
        collection=produit.collection,
        matiere=produit.matiere,
        entretien=produit.entretien,
        est_nouveau=produit.est_nouveau,
        prix_avant_promo=produit.prix_avant_promo,
        promo_jusqu_au=produit.promo_jusqu_au,
        paliers=[Palier.model_validate(p) for p in produit.paliers],
        en_tete=produit.en_tete,
        feuillets_numerotes=produit.feuillets_numerotes,
        est_actif=produit.est_actif,
        est_essai=produit.est_essai,
        a_publier=produit.a_publier and not produit.est_actif,
        a_verifier=produit.a_verifier,
        verifie_par=produit.verifie_par,
        prix_sur_demande=produit.prix_sur_demande,
        modeles_outil=produit.modeles_outil,
        variantes=[VarianteGestion.model_validate(v) for v in produit.variantes],
        images=[vue_image(i) for i in produit.images],
    )


def _requete() -> Select[Produit]:
    return (
        select(Produit)
        .join(Produit.rayon)
        .options(
            contains_eager(Produit.rayon),
            selectinload(Produit.variantes),
            selectinload(Produit.images),
        )
        .execution_options(populate_existing=True)
    )


async def _produit(session: AsyncSession, produit_id: UUID) -> Produit:
    produit = (
        await session.execute(_requete().where(Produit.id == produit_id))
    ).scalar_one_or_none()
    if produit is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produit introuvable")
    return produit


@routeur.get("/rayons", summary="Tous les rayons, actifs ou non")
async def rayons(
    _: Principal = Depends(equipe), session: AsyncSession = Depends(session_db)
) -> list[RayonGestion]:
    liste = await session.scalars(select(Rayon).order_by(Rayon.position, Rayon.nom))
    return [RayonGestion.model_validate(r) for r in liste]


@routeur.get("/produits", summary="Tous les produits, actifs ou non")
async def produits(
    q: str | None = Query(None, max_length=100),
    rayon: str | None = Query(None, max_length=80),
    _: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> list[ProduitGestion]:
    requete = _requete().order_by(Rayon.position, Produit.nom)
    if rayon:
        requete = requete.where(Rayon.slug == rayon)
    if q and q.strip():
        motif = f"%{q.strip()}%"
        requete = requete.where(or_(Produit.nom.ilike(motif), Produit.slug.ilike(motif)))
    return [_vue(p) for p in (await session.execute(requete)).scalars().unique()]


@routeur.get("/produits/{produit_id}", summary="Un produit, pour le modifier")
async def produit(
    produit_id: UUID,
    _: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> ProduitGestion:
    return _vue(await _produit(session, produit_id))


@routeur.patch("/variantes/{variante_id}", summary="Modifier ou retirer une variante")
async def modifier_variante(
    variante_id: UUID,
    donnees: ModificationVariante,
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> ProduitGestion:
    variante = await session.get(Variante, variante_id)
    if variante is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Variante introuvable")
    changements = donnees.model_dump(exclude_unset=True)
    for champ, valeur in changements.items():
        setattr(variante, champ, valeur)
    journaliser(
        session,
        JournalAudit,
        action="variante.modifiee",
        acteur_id=principal.id,
        objet_type="variante",
        objet_id=variante.id,
        details={"champs": sorted(changements)},
    )
    produit_id = variante.produit_id
    await session.commit()
    return _vue(await _produit(session, produit_id))


def _couleur_de_photo(produit: Produit, couleur: str | None) -> str | None:
    """Couleur de l'article sur la photo : une couleur de ses variantes, ou aucune."""
    if couleur is None or not couleur.strip():
        return None
    if couleur.strip() not in {v.couleur for v in produit.variantes if v.couleur}:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"{produit.nom} n'existe pas en « {couleur} »"
        )
    return couleur.strip()


@routeur.put("/produits/{produit_id}/images", summary="Photos du produit, dans l'ordre")
async def remplacer_images(
    produit_id: UUID,
    donnees: ImagesProduit,
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> ProduitGestion:
    produit = await _produit(session, produit_id)
    produit.images = [
        ImageProduit(
            url=image.url,
            texte_alternatif=image.texte_alternatif,
            couleur=_couleur_de_photo(produit, image.couleur),
            position=i,
        )
        for i, image in enumerate(donnees.images)
    ]
    journaliser(
        session,
        JournalAudit,
        action="produit.images",
        acteur_id=principal.id,
        objet_type="produit",
        objet_id=produit.id,
        details={"nombre": len(donnees.images)},
    )
    await session.commit()
    return _vue(await _produit(session, produit_id))


@routeur.post(
    "/produits/{produit_id}/photos",
    status_code=status.HTTP_201_CREATED,
    summary="Envoyer une photo (depuis un téléphone ou un ordinateur)",
)
async def envoyer_photo(
    produit_id: UUID,
    request: Request,
    fichier: UploadFile = File(...),
    texte_alternatif: str = Form(..., min_length=3, max_length=200),
    couleur: str | None = Form(None, max_length=40),
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> ProduitGestion:
    parametres: ParametresBoutique = request.app.state.parametres
    produit = await _produit(session, produit_id)
    couleur_photo = _couleur_de_photo(produit, couleur)
    if len(produit.images) >= 8:
        raise HTTPException(status.HTTP_409_CONFLICT, "Huit photos au plus par produit")
    contenu = await fichier.read(parametres.taille_max_photo + 1)
    if len(contenu) > parametres.taille_max_photo:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"Photo trop lourde : {parametres.taille_max_photo // (1024 * 1024)} Mo au plus",
        )
    try:
        adresse = await run_in_threadpool(
            photos.enregistrer, contenu, Path(parametres.dossier_medias)
        )
    except photos.PhotoRefusee as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    produit.images.append(
        ImageProduit(
            url=adresse,
            texte_alternatif=texte_alternatif.strip(),
            couleur=couleur_photo,
            position=len(produit.images),
        )
    )
    journaliser(
        session,
        JournalAudit,
        action="produit.photo",
        acteur_id=principal.id,
        objet_type="produit",
        objet_id=produit.id,
        details={"adresse": adresse},
    )
    await session.commit()
    return _vue(await _produit(session, produit_id))
