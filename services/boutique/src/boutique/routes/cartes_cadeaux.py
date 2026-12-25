"""Cartes cadeaux : vendues et suivies par l'équipe, consultées par la personne qui a le code."""

from datetime import date, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from boutique import cartes_cadeaux
from boutique.commandes import acces, operations
from boutique.commandes.cycle import Moyen, Statut
from boutique.commandes.schemas import CommandeGestion
from boutique.commandes.tarifs import aujourd_hui
from boutique.commandes.vues import vue_gestion
from boutique.equipe.autorisations import Autorisation, exiger
from boutique.models import CarteCadeau, JournalAudit
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteDebit
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1", tags=["cartes cadeaux"])
encaissement = exiger(Autorisation.PAIEMENTS)
_409 = status.HTTP_409_CONFLICT
_422 = status.HTTP_422_UNPROCESSABLE_CONTENT


class CodeSaisi(BaseModel):
    code: str = Field(min_length=4, max_length=30)


class Solde(BaseModel):
    solde: int
    expire_le: date | None


class VenteCarte(BaseModel):
    montant: int = Field(ge=cartes_cadeaux.MONTANT_MIN, le=cartes_cadeaux.MONTANT_MAX)
    acheteur: str = Field(min_length=2, max_length=120)
    beneficiaire: str = Field("", max_length=120)
    moyen: Moyen = Field(description="Comment la carte a été payée")
    reference: str | None = Field(None, max_length=80)
    expire_le: date | None = Field(None, description="Dernier jour ; vide : sans limite")

    @field_validator("moyen")
    @classmethod
    def _argent_recu(cls, moyen: Moyen) -> Moyen:
        if moyen in (Moyen.MOBILE_MONEY, Moyen.CARTE_CADEAU):
            raise ValueError("Précisez comment la carte a été payée")
        return moyen


class ModificationCarte(BaseModel):
    est_active: bool


class CarteVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    montant: int
    solde: int
    acheteur: str
    beneficiaire: str
    moyen: Moyen
    expire_le: date | None
    est_active: bool
    cree_le: datetime


@routeur.post(
    "/cartes-cadeaux/solde",
    summary="Ce qui reste sur une carte cadeau",
    dependencies=[Depends(LimiteDebit("solde-carte", nombre=30, secondes=3600))],
)
async def solde(donnees: CodeSaisi, session: AsyncSession = Depends(session_db)) -> Solde:
    try:
        carte = await cartes_cadeaux.trouver(session, donnees.code, aujourd_hui())
    except cartes_cadeaux.CarteRefusee as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return Solde(solde=carte.solde, expire_le=carte.expire_le)


@routeur.get("/admin/cartes-cadeaux", summary="Cartes cadeaux vendues, la dernière d'abord")
async def lister(
    _: Principal = Depends(encaissement), session: AsyncSession = Depends(session_db)
) -> list[CarteVue]:
    cartes = await session.scalars(
        select(CarteCadeau).order_by(CarteCadeau.cree_le.desc()).limit(500)
    )
    return [CarteVue.model_validate(c) for c in cartes]


@routeur.post(
    "/admin/cartes-cadeaux",
    status_code=status.HTTP_201_CREATED,
    summary="Vendre une carte cadeau, une fois l'argent reçu",
)
async def vendre(
    donnees: VenteCarte,
    principal: Principal = Depends(encaissement),
    session: AsyncSession = Depends(session_db),
) -> CarteVue:
    if donnees.expire_le is not None and donnees.expire_le <= aujourd_hui():
        raise HTTPException(_422, "La date de fin doit être dans le futur")
    carte = CarteCadeau(
        code=cartes_cadeaux.nouveau_code(),
        montant=donnees.montant,
        solde=donnees.montant,
        acheteur=donnees.acheteur.strip(),
        beneficiaire=donnees.beneficiaire.strip(),
        moyen=donnees.moyen,
        reference=(donnees.reference or "").strip() or None,
        expire_le=donnees.expire_le,
        vendue_par=principal.id,
    )
    session.add(carte)
    try:
        await session.flush()
    except IntegrityError as exc:  # code déjà tiré : une chance sur mille milliards
        await session.rollback()
        raise HTTPException(_409, "Réessayez : la carte n'a pas été créée") from exc
    journaliser(
        session,
        JournalAudit,
        action="carte_cadeau.vendue",
        acteur_id=principal.id,
        objet_type="carte_cadeau",
        objet_id=carte.id,  # jamais le code : il vaut de l'argent
        details={"montant": carte.montant, "moyen": carte.moyen},
    )
    await session.commit()
    await session.refresh(carte)
    return CarteVue.model_validate(carte)


@routeur.patch("/admin/cartes-cadeaux/{carte_id}", summary="Bloquer ou rouvrir une carte")
async def modifier(
    carte_id: UUID,
    donnees: ModificationCarte,
    principal: Principal = Depends(encaissement),
    session: AsyncSession = Depends(session_db),
) -> CarteVue:
    carte = await session.get(CarteCadeau, carte_id, with_for_update=True)
    if carte is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Carte cadeau introuvable")
    carte.est_active = donnees.est_active
    journaliser(
        session,
        JournalAudit,
        action="carte_cadeau.rouverte" if donnees.est_active else "carte_cadeau.bloquee",
        acteur_id=principal.id,
        objet_type="carte_cadeau",
        objet_id=carte.id,
    )
    await session.commit()
    await session.refresh(carte)
    return CarteVue.model_validate(carte)


@routeur.post(
    "/admin/commandes/{reference}/carte-cadeau",
    summary="Encaisser avec la carte cadeau présentée par le client",
)
async def encaisser(
    reference: str,
    donnees: CodeSaisi,
    principal: Principal = Depends(encaissement),
    session: AsyncSession = Depends(session_db),
) -> CommandeGestion:
    commande = await acces.charger(session, reference)
    await acces.verrouiller(session, commande.id)
    commande = await acces.charger(session, reference)
    if Statut(commande.statut) in (
        Statut.DEVIS_DEMANDE,
        Statut.DEVIS_ENVOYE,
        Statut.DEVIS_REFUSE,
        Statut.ANNULEE,
    ):
        raise HTTPException(_409, "Seule une commande confirmée peut être encaissée")
    if commande.reste_a_payer == 0:
        raise HTTPException(_409, "Cette commande est déjà payée")
    try:
        carte = await cartes_cadeaux.trouver(session, donnees.code, aujourd_hui(), verrouiller=True)
    except cartes_cadeaux.CarteRefusee as exc:
        raise HTTPException(_422, str(exc)) from exc
    paiement = cartes_cadeaux.payer(commande, carte, commande.reste_a_payer, principal.id)
    commande.paiements.append(paiement)
    journaliser(
        session,
        JournalAudit,
        action="commande.encaissement",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=commande.reference,
        details={"montant": paiement.montant, "moyen": paiement.moyen},
    )
    await operations.apres_paiement(session, commande, principal.id)
    await session.commit()
    return vue_gestion(await acces.charger(session, reference))
