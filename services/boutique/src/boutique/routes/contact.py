"""Page « Nous contacter » : un client laisse son nom, son numéro et son message ; l'équipe
le retrouve dans la gestion, rappelle ou répond sur WhatsApp, puis le marque traité.

Le formulaire demande de n'écrire aucune information de santé ; le journal ne garde que l'objet,
jamais le message. Débit limité : un formulaire public ne doit pas remplir la base.

« Je voudrais cette tenue » : la même demande, avec la photo d'une tenue absente de la boutique.
La photo est privée : seule l'équipe la lit, et chaque ouverture est journalisée.
"""

from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal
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
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from boutique import photos, photos_demandes
from boutique.config import ParametresBoutique
from boutique.equipe.autorisations import Autorisation, exiger
from boutique.models import DemandeContact, JournalAudit
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteDebit
from socle.security import Principal
from socle.telephones import NumeroInvalide, normaliser_telephone

routeur = APIRouter(prefix="/api/v1", tags=["contact"])
Objet = Literal["question", "commande", "structure", "partenariat", "tenue", "autre"]
LIBELLES_OBJETS: dict[str, str] = {
    "question": "Une question sur un article",
    "commande": "Ma commande",
    "structure": "Équiper une structure de santé",
    "partenariat": "Partenariat",
    "tenue": "Une tenue vue en photo",
    "autre": "Autre chose",
}
lire_demandes = exiger(Autorisation.CLIENTS, Autorisation.COMMANDES_VOIR)
traiter_demandes = exiger(Autorisation.CLIENTS, Autorisation.COMMANDES_TRAITER)


class NouvelleDemande(BaseModel):
    nom: str = Field(min_length=2, max_length=120)
    telephone: str = Field(min_length=6, max_length=30)
    objet: Objet = "question"
    reference: str | None = Field(None, max_length=20, description="Commande concernée")
    message: str = Field(min_length=5, max_length=1000)


class DemandeRecue(BaseModel):
    recu: bool = True


class DemandeVue(BaseModel):
    id: UUID
    nom: str
    telephone: str
    objet: Objet
    libelle_objet: str
    reference: str | None
    message: str
    a_photo: bool
    cree_le: datetime
    traitee_le: datetime | None


class PageDemandes(BaseModel):
    elements: list[DemandeVue]
    a_traiter: int = Field(description="Demandes pas encore traitées, en tout")


def _vue(d: DemandeContact) -> DemandeVue:
    return DemandeVue(
        id=d.id,
        nom=d.nom,
        telephone=d.telephone,
        objet=d.objet,  # contrainte de la table
        libelle_objet=LIBELLES_OBJETS.get(d.objet, d.objet),
        reference=d.reference,
        message=d.message,
        a_photo=d.photo is not None,
        cree_le=d.cree_le,
        traitee_le=d.traitee_le,
    )


@routeur.post(
    "/contact",
    status_code=status.HTTP_201_CREATED,
    summary="Laisser un message à l'équipe (page « Nous contacter »)",
    dependencies=[Depends(LimiteDebit("contact", nombre=8, secondes=600))],
)
async def contacter(
    donnees: NouvelleDemande, session: AsyncSession = Depends(session_db)
) -> DemandeRecue:
    demande = DemandeContact(
        nom=" ".join(donnees.nom.split()),
        telephone=_numero(donnees.telephone),
        objet=donnees.objet,
        reference=(donnees.reference or "").strip().upper() or None,
        message=donnees.message.strip(),
    )
    await _enregistrer(session, demande)
    return DemandeRecue()


@routeur.post(
    "/contact/tenue",
    status_code=status.HTTP_201_CREATED,
    summary="Demander une tenue vue en photo, absente de la boutique",
    dependencies=[Depends(LimiteDebit("contact-tenue", nombre=8, secondes=3600))],
)
async def demander_une_tenue(
    request: Request,
    nom: Annotated[str, Form(min_length=2, max_length=120)],
    telephone: Annotated[str, Form(min_length=6, max_length=30)],
    message: Annotated[str, Form(min_length=5, max_length=1000)],
    fichier: Annotated[UploadFile | None, File(description="Photo de la tenue")] = None,
    session: AsyncSession = Depends(session_db),
) -> DemandeRecue:
    numero = _numero(telephone)
    dossier = _dossier(request)
    photo = await _recevoir_photo(request, fichier) if fichier else None
    demande = DemandeContact(
        nom=" ".join(nom.split()),
        telephone=numero,
        objet="tenue",
        message=message.strip(),
        photo=photo,
    )
    try:
        await _enregistrer(session, demande)
    except Exception:
        # Jamais de photo sans demande : personne ne penserait à l'effacer.
        photos_demandes.supprimer(dossier, [photo] if photo else [])
        raise
    return DemandeRecue()


def _dossier(request: Request) -> Path:
    parametres: ParametresBoutique = request.app.state.parametres
    return Path(parametres.dossier_medias)


async def _recevoir_photo(request: Request, fichier: UploadFile) -> str:
    parametres: ParametresBoutique = request.app.state.parametres
    contenu = await fichier.read(parametres.taille_max_photo + 1)
    if len(contenu) > parametres.taille_max_photo:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"Photo trop lourde : {parametres.taille_max_photo // (1024 * 1024)} Mo au plus",
        )
    try:
        return photos_demandes.enregistrer(contenu, _dossier(request))
    except photos.PhotoRefusee as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


def _numero(telephone: str) -> str:
    try:
        return normaliser_telephone(telephone.strip())
    except NumeroInvalide as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Numéro de téléphone invalide : écrivez-le comme « 76 00 00 00 »",
        ) from exc


async def _enregistrer(session: AsyncSession, demande: DemandeContact) -> None:
    session.add(demande)
    await session.flush()
    journaliser(
        session,
        JournalAudit,
        action="contact.recu",
        acteur_id=None,
        objet_type="demande_contact",
        objet_id=demande.id,
        details={"objet": demande.objet, "photo": demande.photo is not None},
    )
    await session.commit()


@routeur.get("/admin/contact", summary="Messages laissés sur la page « Nous contacter »")
async def demandes(
    toutes: bool = Query(False, description="Aussi les demandes déjà traitées"),
    _: Principal = Depends(lire_demandes),
    session: AsyncSession = Depends(session_db),
) -> PageDemandes:
    requete = select(DemandeContact).order_by(DemandeContact.cree_le.desc()).limit(100)
    if not toutes:
        requete = requete.where(DemandeContact.traitee_le.is_(None))
    a_traiter = await session.scalar(
        select(func.count()).select_from(DemandeContact).where(DemandeContact.traitee_le.is_(None))
    )
    return PageDemandes(
        elements=[_vue(d) for d in await session.scalars(requete)], a_traiter=a_traiter or 0
    )


@routeur.post("/admin/contact/{demande_id}/traitee", summary="Marquer une demande comme traitée")
async def marquer_traitee(
    demande_id: UUID,
    principal: Principal = Depends(traiter_demandes),
    session: AsyncSession = Depends(session_db),
) -> DemandeVue:
    demande = await session.get(DemandeContact, demande_id, with_for_update=True)
    if demande is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Demande introuvable")
    if demande.traitee_le is None:
        demande.traitee_le = datetime.now(UTC)
        demande.traitee_par = principal.id
        journaliser(
            session,
            JournalAudit,
            action="contact.traitee",
            acteur_id=principal.id,
            objet_type="demande_contact",
            objet_id=demande.id,
            details={},
        )
        await session.commit()
    return _vue(demande)


@routeur.get(
    "/admin/contact/{demande_id}/photo",
    summary="Photo jointe à une demande de tenue",
    response_class=FileResponse,
)
async def photo_de_la_demande(
    demande_id: UUID,
    request: Request,
    principal: Principal = Depends(lire_demandes),
    session: AsyncSession = Depends(session_db),
) -> FileResponse:
    demande = await session.get(DemandeContact, demande_id)
    fichier = photos_demandes.chemin(_dossier(request), demande.photo if demande else None)
    if demande is None or fichier is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pas de photo pour cette demande")
    journaliser(
        session,
        JournalAudit,
        action="contact.photo_ouverte",
        acteur_id=principal.id,
        objet_type="demande_contact",
        objet_id=demande.id,
        details={},
    )
    await session.commit()
    return FileResponse(
        fichier,
        media_type="image/webp",
        headers={"Cache-Control": "private, no-store", "X-Robots-Tag": "noindex"},
    )
