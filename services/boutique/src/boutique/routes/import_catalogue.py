"""Remplir la boutique depuis un fichier Excel ou CSV : modèle, aperçu, enregistrement, photos.

L'équipe envoie son fichier une seule fois : il est gardé quelques heures, hors du dossier public,
le temps de lire l'aperçu et de confirmer."""

import logging
import re
import time
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from boutique import photos
from boutique.config import ParametresBoutique
from boutique.equipe.autorisations import Autorisation, exiger
from boutique.import_catalogue import enregistrement, lecture, liens, modele, plan
from boutique.import_catalogue.schemas import (
    ApercuImport,
    ArticleApercu,
    PhotoImportee,
    ResultatImport,
)
from boutique.models import ImageProduit, JournalAudit, Produit
from socle.audit import journaliser
from socle.db import session_db
from socle.ids import uuid7
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/admin/import", tags=["gestion du catalogue"])
equipe = exiger(Autorisation.CATALOGUE)
journal = logging.getLogger("boutique.import_catalogue")
_422 = status.HTTP_422_UNPROCESSABLE_CONTENT
SOUS_DOSSIER = "imports"
GARDE = 12 * 3600  # secondes
EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
VIGNETTES_PAR_ARTICLE = 4


def _parametres(request: Request) -> ParametresBoutique:
    parametres: ParametresBoutique = request.app.state.parametres
    return parametres


@routeur.get("/modele.xlsx", summary="Le fichier Excel à remplir")
async def telecharger_modele(
    _: Principal = Depends(equipe), session: AsyncSession = Depends(session_db)
) -> Response:
    catalogue = await plan.charger_catalogue(session)
    contenu = await run_in_threadpool(
        modele.construire,
        [r.nom for r in catalogue.rayons if r.est_actif],
        [p.nom for p in catalogue.postes],
    )
    return Response(
        contenu,
        media_type=EXCEL,
        headers={"Content-Disposition": 'attachment; filename="articles-bibou.xlsx"'},
    )


def _garder(dossier: Path, nom: str, contenu: bytes) -> None:
    """Garde le fichier le temps de l'aperçu, et efface ceux qui ont fait leur temps."""
    dossier.mkdir(parents=True, exist_ok=True)
    limite = time.time() - GARDE
    for ancien in dossier.iterdir():
        if ancien.stat().st_mtime < limite:
            ancien.unlink(missing_ok=True)
    (dossier / nom).write_bytes(contenu)


def _chemin(dossier: Path, principal: Principal, import_id: str) -> Path:
    # L'identifiant de la personne est dans le nom : chacun ne confirme que ses fichiers.
    if not re.fullmatch(r"[0-9a-f-]{36}\.(xlsx|csv)", import_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Import introuvable")
    return dossier / f"{principal.id}_{import_id}"


def _vue(article: plan.ArticlePrevu) -> ArticleApercu:
    collees = [p.donnees for p in article.photos if p.donnees is not None]
    prix = article.champs.get("prix_public")
    if prix is None and article.existant is not None:
        prix = article.existant.prix_public
    vignettes = [photos.vignette(d) for d in collees[:VIGNETTES_PAR_ARTICLE]]
    alertes = article.alertes
    if None in vignettes:
        alertes = [*alertes, "Une photo collée n'est pas lisible : elle ne sera pas prise"]
    return ArticleApercu(
        nom=article.nom,
        lignes=article.lignes,
        action=article.action,
        rayon=article.rayon.nom if article.rayon else None,
        prix=prix,
        couleurs=list(dict.fromkeys(v.couleur for v in article.variantes if v.couleur)),
        tailles=list(dict.fromkeys(v.taille for v in article.variantes if v.taille)),
        changements=article.changements,
        erreurs=article.erreurs,
        alertes=alertes,
        vignettes=[v for v in vignettes if v is not None],
        fichiers=[p.fichier for p in article.photos if p.fichier],
        liens=sum(p.lien is not None for p in article.photos),
    )


@routeur.post("/apercu", summary="Lire le fichier et montrer ce qu'il va changer")
async def apercu(
    request: Request,
    fichier: UploadFile = File(...),
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> ApercuImport:
    p = _parametres(request)
    contenu = await fichier.read(p.taille_max_import + 1)
    if len(contenu) > p.taille_max_import:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"Fichier trop lourd : {p.taille_max_import // (1024 * 1024)} Mo au plus. Écrivez le "
            "nom des photos dans la colonne Photos au lieu de les coller, ou faites deux fichiers",
        )
    try:
        lu = await run_in_threadpool(lecture.lire, contenu, fichier.filename or "")
    except lecture.FichierRefuse as exc:
        raise HTTPException(_422, str(exc)) from exc
    if not lu.lignes:
        raise HTTPException(_422, "Aucun article dans ce fichier : remplissez la feuille Articles")
    articles, erreurs = plan.preparer(lu.lignes, await plan.charger_catalogue(session))
    vues = await run_in_threadpool(lambda: [_vue(a) for a in articles])
    import_id = f"{uuid7()}.{'xlsx' if contenu.startswith(b'PK') else 'csv'}"
    dossier = Path(p.dossier_medias) / SOUS_DOSSIER
    await run_in_threadpool(_garder, dossier, _chemin(dossier, principal, import_id).name, contenu)
    return ApercuImport(import_id=import_id, articles=vues, erreurs=[*erreurs, *lu.alertes])


@routeur.post("/{import_id}/enregistrer", summary="Enregistrer les articles sans erreur")
async def enregistrer(
    import_id: str,
    request: Request,
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> ResultatImport:
    medias = Path(_parametres(request).dossier_medias)
    chemin = _chemin(medias / SOUS_DOSSIER, principal, import_id)
    try:
        contenu = await run_in_threadpool(chemin.read_bytes)
    except FileNotFoundError as exc:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Cet import a expiré : choisissez de nouveau le fichier"
        ) from exc
    lu = await run_in_threadpool(lecture.lire, contenu, chemin.name)
    catalogue = await plan.charger_catalogue(session)
    articles, _ = plan.preparer(lu.lignes, catalogue)
    try:
        resultat = await enregistrement.enregistrer(
            session, articles, catalogue, medias, principal.id
        )
        await session.commit()
    except IntegrityError as exc:  # quelqu'un a modifié le catalogue au même moment
        await session.rollback()
        journal.warning("Import refusé par la base", exc_info=exc)
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Le catalogue vient de changer : rien n'a été enregistré, recommencez",
        ) from exc
    return resultat


@routeur.post("/photos/{produit_id}", summary="Une photo citée par le fichier importé")
async def importer_photo(
    produit_id: UUID,
    request: Request,
    fichier: UploadFile | None = File(None),
    lien: str | None = Form(None, max_length=2000),
    couleur: str | None = Form(None, max_length=40),
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> PhotoImportee:
    p = _parametres(request)
    if (fichier is None) == (lien is None):
        raise HTTPException(_422, "Envoyez une photo, ou un lien")
    if fichier is not None:
        contenu = await fichier.read(p.taille_max_photo + 1)
        if len(contenu) > p.taille_max_photo:
            raise HTTPException(
                status.HTTP_413_CONTENT_TOO_LARGE,
                f"Photo trop lourde : {p.taille_max_photo // (1024 * 1024)} Mo au plus",
            )
    else:
        try:
            contenu = await liens.telecharger(lien or "", p.taille_max_photo)
        except liens.LienRefuse as exc:
            raise HTTPException(_422, str(exc)) from exc
    produit = await session.scalar(
        select(Produit)
        .options(selectinload(Produit.images), selectinload(Produit.variantes))
        .where(Produit.id == produit_id)
        .with_for_update()
    )
    if produit is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produit introuvable")
    if photos.adresse_empreinte(contenu) in {i.url for i in produit.images}:
        return PhotoImportee(ajoutee=False)
    if len(produit.images) >= plan.PHOTOS_PAR_ARTICLE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Huit photos au plus par produit")
    if couleur and couleur not in {v.couleur for v in produit.variantes}:
        raise HTTPException(_422, f"{produit.nom} n'existe pas en « {couleur} »")
    try:
        adresse = await run_in_threadpool(
            photos.enregistrer_unique, contenu, Path(p.dossier_medias)
        )
    except photos.PhotoRefusee as exc:
        raise HTTPException(_422, str(exc)) from exc
    produit.images.append(
        ImageProduit(
            url=adresse,
            texte_alternatif=enregistrement.texte_alternatif(produit.nom, couleur),
            couleur=couleur or None,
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
        details={"adresse": adresse, "import": True},
    )
    await session.commit()
    return PhotoImportee(ajoutee=True)
