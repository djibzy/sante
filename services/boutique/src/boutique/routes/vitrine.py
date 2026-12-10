"""Vitrine de la boutique, écrite par l'équipe : les conseils (petits articles), les structures
clientes de « Ils nous font confiance », les deux photos « avant / après la broderie » et les
bannières de promotion de nos propres offres (campagnes, formations, matériel).

Conseils, bannières et photos de broderie : postes qui gèrent le catalogue. Structures clientes : le
propriétaire seul, qui confirme en les ajoutant qu'elles ont donné leur accord. Les photos
passent par ``boutique.photos`` (vérifiées, réduites, sans métadonnées). Tout est journalisé.
"""

import unicodedata
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from boutique import photos
from boutique.config import ParametresBoutique
from boutique.equipe.autorisations import Autorisation, exiger, exiger_proprietaire
from boutique.models import Banniere, Conseil, JournalAudit, ReglageBoutique, StructureCliente
from boutique.promotions.fin import aujourd_hui
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1", tags=["vitrine"])
redaction = exiger(Autorisation.CATALOGUE)
Cote = Literal["avant", "apres"]
STRUCTURES_MAX = 24


# --- Vues -------------------------------------------------------------------------------------


class ConseilResume(BaseModel):
    slug: str
    titre: str
    resume: str
    image: str | None
    publie_le: datetime | None


class ConseilDetail(ConseilResume):
    corps: str
    modifie_le: datetime


class ConseilGestion(ConseilDetail):
    id: UUID


class NouveauConseil(BaseModel):
    titre: str = Field(min_length=4, max_length=120)
    resume: str = Field(min_length=10, max_length=300)
    corps: str = Field(min_length=20, max_length=20_000)
    publie: bool = False


class ModificationConseil(BaseModel):
    titre: str | None = Field(None, min_length=4, max_length=120)
    resume: str | None = Field(None, min_length=10, max_length=300)
    corps: str | None = Field(None, min_length=20, max_length=20_000)
    publie: bool | None = None


class StructureVue(BaseModel):
    id: UUID
    nom: str
    ville: str | None
    logo: str | None


class NouvelleStructure(BaseModel):
    nom: str = Field(min_length=2, max_length=120)
    ville: str | None = Field(None, max_length=60)
    accord: Literal[True] = Field(description="La structure a accepté d'être citée")


class AvantApres(BaseModel):
    avant: str | None = None
    apres: str | None = None


Emplacement = Literal["haut", "cote"]


class BannierePublique(BaseModel):
    id: UUID
    titre: str
    lien: str
    emplacement: Emplacement
    image: str = Field(description="WebP, animé si l'image envoyée l'était")
    image_fixe: str = Field(description="Sa première image, pour qui demande moins d'animations")


class BanniereGestion(BaseModel):
    id: UUID
    titre: str
    lien: str
    emplacement: Emplacement
    image: str | None
    debut: date | None
    fin: date | None
    position: int
    est_active: bool
    visible: bool = Field(description="Montrée aujourd'hui sur le site")


class NouvelleBanniere(BaseModel):
    titre: str = Field(min_length=3, max_length=120, description="Ce que dit la bannière")
    lien: str = Field(min_length=1, max_length=300, description="« /rayons/kits » ou https://…")
    emplacement: Emplacement = "haut"
    debut: date | None = None
    fin: date | None = None
    position: int = Field(0, ge=0, le=99)


class ModificationBanniere(BaseModel):
    titre: str | None = Field(None, min_length=3, max_length=120)
    lien: str | None = Field(None, min_length=1, max_length=300)
    emplacement: Emplacement | None = None
    debut: date | None = None
    fin: date | None = None
    position: int | None = Field(None, ge=0, le=99)
    est_active: bool | None = None


class Vitrine(BaseModel):
    structures: list[StructureVue]
    avant_apres: AvantApres
    bannieres: list[BannierePublique] = []


def _resume(c: Conseil) -> ConseilResume:
    return ConseilResume(
        slug=c.slug, titre=c.titre, resume=c.resume, image=c.image, publie_le=c.publie_le
    )


def _gestion(c: Conseil) -> ConseilGestion:
    return ConseilGestion(
        **_resume(c).model_dump(), id=c.id, corps=c.corps, modifie_le=c.modifie_le
    )


def _structure(s: StructureCliente) -> StructureVue:
    return StructureVue(id=s.id, nom=s.nom, ville=s.ville, logo=s.logo)


def _slug(texte: str) -> str:
    ascii_ = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    mots = "".join(c if c.isalnum() else " " for c in ascii_).split()
    return "-".join(mots)[:120].strip("-") or "conseil"


async def _slug_libre(session: AsyncSession, titre: str) -> str:
    base = _slug(titre)
    slug, n = base, 2
    while await session.scalar(select(Conseil.id).where(Conseil.slug == slug)):
        slug, n = f"{base}-{n}", n + 1
    return slug


async def _photo(
    request: Request,
    fichier: UploadFile,
    enregistrer: Callable[[bytes, Path], str] = photos.enregistrer,
) -> str:
    parametres: ParametresBoutique = request.app.state.parametres
    contenu = await fichier.read(parametres.taille_max_photo + 1)
    if len(contenu) > parametres.taille_max_photo:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"Photo trop lourde : {parametres.taille_max_photo // (1024 * 1024)} Mo au plus",
        )
    try:
        return await run_in_threadpool(enregistrer, contenu, Path(parametres.dossier_medias))
    except photos.PhotoRefusee as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


async def _avant_apres(session: AsyncSession) -> AvantApres:
    avant = await session.get(ReglageBoutique, "broderie_avant")
    apres = await session.get(ReglageBoutique, "broderie_apres")
    return AvantApres(avant=avant.valeur if avant else None, apres=apres.valeur if apres else None)


# --- Public -----------------------------------------------------------------------------------


@routeur.get("/conseils", summary="Conseils publiés, du plus récent au plus ancien")
async def conseils(session: AsyncSession = Depends(session_db)) -> list[ConseilResume]:
    requete = (
        select(Conseil).where(Conseil.publie_le.is_not(None)).order_by(Conseil.publie_le.desc())
    )
    return [_resume(c) for c in await session.scalars(requete)]


@routeur.get("/conseils/{slug}", summary="Un conseil publié")
async def conseil(slug: str, session: AsyncSession = Depends(session_db)) -> ConseilDetail:
    trouve = await session.scalar(
        select(Conseil).where(Conseil.slug == slug, Conseil.publie_le.is_not(None))
    )
    if trouve is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conseil introuvable")
    return ConseilDetail(
        **_resume(trouve).model_dump(), corps=trouve.corps, modifie_le=trouve.modifie_le
    )


def _lien_sur(lien: str) -> str:
    """Un chemin du site (« /rayons/kits ») ou une adresse https ; rien d'autre."""
    texte = lien.strip()
    if texte.startswith("/") and not texte.startswith("//"):
        return texte
    if texte.startswith("https://") and "@" not in texte.split("/")[2]:
        return texte
    raise HTTPException(
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "Le lien commence par « / » (une page de la boutique) ou par « https:// »",
    )


def _visible(b: Banniere, jour: date) -> bool:
    return (
        b.est_active
        and b.image is not None
        and (b.debut is None or b.debut <= jour)
        and (b.fin is None or b.fin >= jour)
    )


def _banniere(b: Banniere, jour: date) -> BanniereGestion:
    return BanniereGestion(
        id=b.id,
        titre=b.titre,
        lien=b.lien,
        emplacement=b.emplacement,  # contrainte de la table
        image=b.image,
        debut=b.debut,
        fin=b.fin,
        position=b.position,
        est_active=b.est_active,
        visible=_visible(b, jour),
    )


@routeur.get(
    "/vitrine", summary="Structures clientes, « avant / après la broderie », bannières du jour"
)
async def vitrine(session: AsyncSession = Depends(session_db)) -> Vitrine:
    structures = await session.scalars(
        select(StructureCliente).order_by(StructureCliente.position, StructureCliente.nom)
    )
    jour = aujourd_hui()
    bannieres = await session.scalars(
        select(Banniere)
        .where(
            Banniere.est_active,
            Banniere.image.is_not(None),
            or_(Banniere.debut.is_(None), Banniere.debut <= jour),
            or_(Banniere.fin.is_(None), Banniere.fin >= jour),
        )
        .order_by(Banniere.position, Banniere.cree_le)
    )
    return Vitrine(
        structures=[_structure(s) for s in structures],
        avant_apres=await _avant_apres(session),
        bannieres=[
            BannierePublique(
                id=b.id,
                titre=b.titre,
                lien=b.lien,
                emplacement=b.emplacement,
                image=b.image or "",
                image_fixe=photos.adresse_fixe(b.image or ""),
            )
            for b in bannieres
        ],
    )


# --- Conseils (équipe) ------------------------------------------------------------------------


async def _conseil(session: AsyncSession, conseil_id: UUID) -> Conseil:
    trouve = await session.get(Conseil, conseil_id, with_for_update=True)
    if trouve is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conseil introuvable")
    return trouve


def _journal(
    session: AsyncSession,
    action: str,
    principal: Principal,
    objet: str,
    objet_id: UUID | None,
    **details: object,
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type=objet,
        objet_id=objet_id,
        details=details,
    )


@routeur.get("/admin/conseils", summary="Tous les conseils, brouillons compris")
async def conseils_gestion(
    _: Principal = Depends(redaction), session: AsyncSession = Depends(session_db)
) -> list[ConseilGestion]:
    requete = select(Conseil).order_by(Conseil.cree_le.desc())
    return [_gestion(c) for c in await session.scalars(requete)]


@routeur.post("/admin/conseils", status_code=status.HTTP_201_CREATED, summary="Écrire un conseil")
async def ecrire_conseil(
    donnees: NouveauConseil,
    principal: Principal = Depends(redaction),
    session: AsyncSession = Depends(session_db),
) -> ConseilGestion:
    nouveau = Conseil(
        slug=await _slug_libre(session, donnees.titre),
        titre=donnees.titre.strip(),
        resume=donnees.resume.strip(),
        corps=donnees.corps.strip(),
        publie_le=datetime.now(UTC) if donnees.publie else None,
    )
    session.add(nouveau)
    await session.flush()
    _journal(session, "conseil.cree", principal, "conseil", nouveau.id, publie=donnees.publie)
    await session.commit()
    await session.refresh(nouveau)
    return _gestion(nouveau)


@routeur.patch("/admin/conseils/{conseil_id}", summary="Modifier, publier ou dépublier")
async def modifier_conseil(
    conseil_id: UUID,
    donnees: ModificationConseil,
    principal: Principal = Depends(redaction),
    session: AsyncSession = Depends(session_db),
) -> ConseilGestion:
    trouve = await _conseil(session, conseil_id)
    changements = donnees.model_dump(exclude_unset=True, exclude_none=True)
    for champ in ("titre", "resume", "corps"):
        if champ in changements:
            setattr(trouve, champ, changements[champ].strip())
    if "publie" in changements:
        if changements["publie"] and trouve.publie_le is None:
            trouve.publie_le = datetime.now(UTC)
        elif not changements["publie"]:
            trouve.publie_le = None
    _journal(
        session, "conseil.modifie", principal, "conseil", trouve.id, champs=sorted(changements)
    )
    await session.commit()
    await session.refresh(trouve)
    return _gestion(trouve)


@routeur.post("/admin/conseils/{conseil_id}/photo", summary="Photo d'illustration du conseil")
async def photo_conseil(
    conseil_id: UUID,
    request: Request,
    fichier: UploadFile = File(...),
    principal: Principal = Depends(redaction),
    session: AsyncSession = Depends(session_db),
) -> ConseilGestion:
    trouve = await _conseil(session, conseil_id)
    trouve.image = await _photo(request, fichier)
    _journal(session, "conseil.photo", principal, "conseil", trouve.id, adresse=trouve.image)
    await session.commit()
    await session.refresh(trouve)
    return _gestion(trouve)


@routeur.delete(
    "/admin/conseils/{conseil_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un conseil",
)
async def supprimer_conseil(
    conseil_id: UUID,
    principal: Principal = Depends(redaction),
    session: AsyncSession = Depends(session_db),
) -> None:
    trouve = await _conseil(session, conseil_id)
    _journal(session, "conseil.supprime", principal, "conseil", trouve.id, titre=trouve.titre)
    await session.delete(trouve)
    await session.commit()


# --- Structures clientes (propriétaire) ------------------------------------------------------


@routeur.post(
    "/admin/structures-clientes",
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter une structure qui a accepté d'être citée",
)
async def ajouter_structure(
    donnees: NouvelleStructure,
    principal: Principal = Depends(exiger_proprietaire),
    session: AsyncSession = Depends(session_db),
) -> StructureVue:
    existantes = list(await session.scalars(select(StructureCliente.position)))
    if len(existantes) >= STRUCTURES_MAX:
        raise HTTPException(status.HTTP_409_CONFLICT, f"{STRUCTURES_MAX} structures au plus")
    structure = StructureCliente(
        nom=" ".join(donnees.nom.split()),
        ville=" ".join((donnees.ville or "").split()) or None,
        position=max(existantes, default=-1) + 1,
    )
    session.add(structure)
    await session.flush()
    _journal(
        session,
        "structure_cliente.ajoutee",
        principal,
        "structure_cliente",
        structure.id,
        nom=structure.nom,
    )
    await session.commit()
    return _structure(structure)


async def _structure_trouvee(session: AsyncSession, structure_id: UUID) -> StructureCliente:
    trouvee = await session.get(StructureCliente, structure_id, with_for_update=True)
    if trouvee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Structure introuvable")
    return trouvee


@routeur.post("/admin/structures-clientes/{structure_id}/logo", summary="Logo de la structure")
async def logo_structure(
    structure_id: UUID,
    request: Request,
    fichier: UploadFile = File(...),
    principal: Principal = Depends(exiger_proprietaire),
    session: AsyncSession = Depends(session_db),
) -> StructureVue:
    structure = await _structure_trouvee(session, structure_id)
    structure.logo = await _photo(request, fichier)
    _journal(
        session,
        "structure_cliente.logo",
        principal,
        "structure_cliente",
        structure.id,
        adresse=structure.logo,
    )
    await session.commit()
    return _structure(structure)


@routeur.delete(
    "/admin/structures-clientes/{structure_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer une structure",
)
async def retirer_structure(
    structure_id: UUID,
    principal: Principal = Depends(exiger_proprietaire),
    session: AsyncSession = Depends(session_db),
) -> None:
    structure = await _structure_trouvee(session, structure_id)
    _journal(
        session,
        "structure_cliente.retiree",
        principal,
        "structure_cliente",
        structure.id,
        nom=structure.nom,
    )
    await session.delete(structure)
    await session.commit()


# --- Avant / après la broderie (équipe) -------------------------------------------------------


@routeur.post("/admin/broderie/{cote}", summary="Photo « avant » ou « après » la broderie")
async def photo_broderie(
    cote: Cote,
    request: Request,
    fichier: UploadFile = File(...),
    principal: Principal = Depends(redaction),
    session: AsyncSession = Depends(session_db),
) -> AvantApres:
    adresse = await _photo(request, fichier)
    cle = f"broderie_{cote}"
    reglage = await session.get(ReglageBoutique, cle, with_for_update=True)
    if reglage is None:
        session.add(ReglageBoutique(cle=cle, valeur=adresse))
    else:
        reglage.valeur = adresse
    _journal(session, "broderie.photo", principal, "boutique", None, cote=cote, adresse=adresse)
    await session.commit()
    return await _avant_apres(session)


@routeur.delete("/admin/broderie", summary="Retirer les deux photos « avant / après »")
async def retirer_photos_broderie(
    principal: Principal = Depends(redaction), session: AsyncSession = Depends(session_db)
) -> AvantApres:
    for cote in ("avant", "apres"):
        reglage = await session.get(ReglageBoutique, f"broderie_{cote}", with_for_update=True)
        if reglage is not None:
            reglage.valeur = None
    _journal(session, "broderie.photos_retirees", principal, "boutique", None)
    await session.commit()
    return await _avant_apres(session)


# --- Bannières de promotion (équipe) ---------------------------------------------------------


def _verifier_periode(debut: date | None, fin: date | None) -> None:
    if debut is not None and fin is not None and fin < debut:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La fin vient avant le début")


async def _banniere_trouvee(session: AsyncSession, banniere_id: UUID) -> Banniere:
    trouvee = await session.get(Banniere, banniere_id, with_for_update=True)
    if trouvee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bannière introuvable")
    return trouvee


@routeur.get("/admin/bannieres", summary="Toutes les bannières")
async def bannieres_gestion(
    _: Principal = Depends(redaction), session: AsyncSession = Depends(session_db)
) -> list[BanniereGestion]:
    jour = aujourd_hui()
    requete = select(Banniere).order_by(Banniere.emplacement.desc(), Banniere.position)
    return [_banniere(b, jour) for b in await session.scalars(requete)]


@routeur.post("/admin/bannieres", status_code=status.HTTP_201_CREATED, summary="Nouvelle bannière")
async def creer_banniere(
    donnees: NouvelleBanniere,
    principal: Principal = Depends(redaction),
    session: AsyncSession = Depends(session_db),
) -> BanniereGestion:
    _verifier_periode(donnees.debut, donnees.fin)
    banniere = Banniere(
        titre=donnees.titre.strip(),
        lien=_lien_sur(donnees.lien),
        emplacement=donnees.emplacement,
        debut=donnees.debut,
        fin=donnees.fin,
        position=donnees.position,
    )
    session.add(banniere)
    await session.flush()
    _journal(session, "banniere.creee", principal, "banniere", banniere.id, titre=banniere.titre)
    await session.commit()
    await session.refresh(banniere)
    return _banniere(banniere, aujourd_hui())


@routeur.patch("/admin/bannieres/{banniere_id}", summary="Modifier, suspendre ou reprendre")
async def modifier_banniere(
    banniere_id: UUID,
    donnees: ModificationBanniere,
    principal: Principal = Depends(redaction),
    session: AsyncSession = Depends(session_db),
) -> BanniereGestion:
    banniere = await _banniere_trouvee(session, banniere_id)
    changements = donnees.model_dump(exclude_unset=True)
    if changements.get("lien") is not None:
        changements["lien"] = _lien_sur(changements["lien"])
    if changements.get("titre") is not None:
        changements["titre"] = changements["titre"].strip()
    for champ in ("titre", "lien", "emplacement", "position", "est_active"):
        if champ in changements and changements[champ] is None:
            del changements[champ]  # champs obligatoires : « vide » ne veut rien dire
    _verifier_periode(
        changements.get("debut", banniere.debut), changements.get("fin", banniere.fin)
    )
    for champ, valeur in changements.items():
        setattr(banniere, champ, valeur)
    _journal(
        session, "banniere.modifiee", principal, "banniere", banniere.id, champs=sorted(changements)
    )
    await session.commit()
    await session.refresh(banniere)
    return _banniere(banniere, aujourd_hui())


@routeur.post("/admin/bannieres/{banniere_id}/image", summary="Image de la bannière")
async def image_banniere(
    banniere_id: UUID,
    request: Request,
    fichier: UploadFile = File(...),
    principal: Principal = Depends(redaction),
    session: AsyncSession = Depends(session_db),
) -> BanniereGestion:
    banniere = await _banniere_trouvee(session, banniere_id)
    banniere.image = await _photo(request, fichier, photos.enregistrer_banniere)
    _journal(session, "banniere.image", principal, "banniere", banniere.id, adresse=banniere.image)
    await session.commit()
    await session.refresh(banniere)
    return _banniere(banniere, aujourd_hui())


@routeur.delete(
    "/admin/bannieres/{banniere_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une bannière",
)
async def supprimer_banniere(
    banniere_id: UUID,
    principal: Principal = Depends(redaction),
    session: AsyncSession = Depends(session_db),
) -> None:
    banniere = await _banniere_trouvee(session, banniere_id)
    _journal(
        session, "banniere.supprimee", principal, "banniere", banniere.id, titre=banniere.titre
    )
    await session.delete(banniere)
    await session.commit()
