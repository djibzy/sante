"""Page « Nous contacter » : un client laisse son nom, son numéro et son message ; l'équipe
le retrouve dans la gestion, rappelle ou répond sur WhatsApp, puis le marque traité.

Le formulaire demande de n'écrire aucune information de santé ; le journal ne garde que l'objet,
jamais le message. Débit limité : un formulaire public ne doit pas remplir la base.
"""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.equipe.autorisations import Autorisation, exiger
from boutique.models import DemandeContact, JournalAudit
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteDebit
from socle.security import Principal
from socle.telephones import NumeroInvalide, normaliser_telephone

routeur = APIRouter(prefix="/api/v1", tags=["contact"])
Objet = Literal["question", "commande", "structure", "partenariat", "autre"]
LIBELLES_OBJETS: dict[str, str] = {
    "question": "Une question sur un article",
    "commande": "Ma commande",
    "structure": "Équiper une structure de santé",
    "partenariat": "Partenariat",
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
    try:
        numero = normaliser_telephone(donnees.telephone.strip())
    except NumeroInvalide as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Numéro de téléphone invalide : écrivez-le comme « 76 00 00 00 »",
        ) from exc
    demande = DemandeContact(
        nom=" ".join(donnees.nom.split()),
        telephone=numero,
        objet=donnees.objet,
        reference=(donnees.reference or "").strip().upper() or None,
        message=donnees.message.strip(),
    )
    session.add(demande)
    await session.flush()
    journaliser(
        session,
        JournalAudit,
        action="contact.recu",
        acteur_id=None,
        objet_type="demande_contact",
        objet_id=demande.id,
        details={"objet": donnees.objet},
    )
    await session.commit()
    return DemandeRecue()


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
