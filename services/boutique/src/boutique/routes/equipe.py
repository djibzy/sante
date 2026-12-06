"""Équipe et partenaires, depuis la gestion : ajouter une personne par son numéro (gestion,
atelier, atelier de couture ou imprimeur partenaire), changer son rôle, la retirer, et lui
confier une commande.

La personne crée d'abord son compte ; la gestion lui donne ensuite son rôle (service Comptes),
qui prend effet à son prochain renouvellement de session (15 minutes au plus).
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.commandes import acces, operations
from boutique.commandes.cycle import FINIES, Statut
from boutique.commandes.schemas import CommandeGestion
from boutique.commandes.vues import vue_gestion
from boutique.config import ROLE_ADMIN_BOUTIQUE
from boutique.equipe.annuaire import Annuaire, AnnuaireIndisponible, SansCompte
from boutique.equipe.etats import (
    LIBELLES_METIER,
    LIBELLES_ROLE,
    ROLES_COMPTE,
    Metier,
    RoleMembre,
)
from boutique.models import Commande, JournalAudit, MembreEquipe
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal, exiger_role

routeur = APIRouter(prefix="/api/v1/admin", tags=["équipe"])
equipe = exiger_role(ROLE_ADMIN_BOUTIQUE)
NON_RELIEE = (
    "La boutique n'est pas encore reliée au service des comptes : les rôles se donnent en "
    "ligne de commande en attendant (voir docs/securite.md)"
)
INDISPONIBLE = "Le service des comptes ne répond pas : réessayez dans un instant"


class NouveauMembre(BaseModel):
    telephone: str = Field(min_length=6, max_length=30)
    role: RoleMembre
    metier: Metier | None = Field(None, description="Pour un partenaire : son métier")


class ModificationMembre(BaseModel):
    role: RoleMembre | None = None
    metier: Metier | None = None
    est_actif: bool | None = None


class MembreVue(BaseModel):
    id: UUID
    nom: str
    telephone: str
    role: RoleMembre
    role_libelle: str
    metier: Metier | None
    metier_libelle: str | None
    est_actif: bool
    commandes_confiees: int = Field(description="Commandes en cours qui lui sont confiées")


class Equipe(BaseModel):
    reliee: bool = Field(description="Faux : la boutique n'est pas reliée au service des comptes")
    membres: list[MembreVue]


class Confier(BaseModel):
    membre_id: UUID | None = Field(None, description="Vide : la commande n'est plus confiée")


def _annuaire(request: Request) -> Annuaire:
    annuaire: Annuaire | None = request.app.state.annuaire
    if annuaire is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, NON_RELIEE)
    return annuaire


def _vue(membre: MembreEquipe, confiees: int = 0) -> MembreVue:
    role = RoleMembre(membre.role)
    metier = Metier(membre.metier) if membre.metier else None
    return MembreVue(
        id=membre.id,
        nom=membre.nom,
        telephone=membre.telephone,
        role=role,
        role_libelle=LIBELLES_ROLE[role],
        metier=metier,
        metier_libelle=LIBELLES_METIER[metier] if metier else None,
        est_actif=membre.est_actif,
        commandes_confiees=confiees,
    )


async def _changer(
    annuaire: Annuaire, telephone: str, role: RoleMembre, retirer: bool, principal: Principal
) -> None:
    try:
        await annuaire.changer_role(
            telephone, ROLES_COMPTE[role], retirer=retirer, demande_par=principal.id
        )
    except SansCompte as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except AnnuaireIndisponible as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, INDISPONIBLE) from exc


@routeur.get("/equipe", summary="L'équipe et les partenaires")
async def lister(
    request: Request,
    _: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> Equipe:
    requete = (
        select(Commande.confiee_a_id, func.count(Commande.id))
        .where(Commande.confiee_a_id.is_not(None), Commande.statut.not_in(FINIES))
        .group_by(Commande.confiee_a_id)
    )
    confiees: dict[UUID, int] = {}
    for membre_id, nombre in await session.execute(requete):
        if membre_id is not None:
            confiees[membre_id] = nombre
    membres = await session.scalars(
        select(MembreEquipe).order_by(MembreEquipe.est_actif.desc(), MembreEquipe.nom)
    )
    return Equipe(
        reliee=request.app.state.annuaire is not None,
        membres=[_vue(m, confiees.get(m.id, 0)) for m in membres],
    )


@routeur.post(
    "/equipe", status_code=status.HTTP_201_CREATED, summary="Ajouter une personne par son numéro"
)
async def ajouter(
    donnees: NouveauMembre,
    request: Request,
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> MembreVue:
    annuaire = _annuaire(request)
    try:
        compte = await annuaire.changer_role(
            donnees.telephone,
            ROLES_COMPTE[donnees.role],
            retirer=False,
            demande_par=principal.id,
        )
    except SansCompte as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except AnnuaireIndisponible as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, INDISPONIBLE) from exc
    metier = donnees.metier if donnees.role == RoleMembre.PARTENAIRE else None
    membre = await session.scalar(
        select(MembreEquipe).where(MembreEquipe.compte_id == compte.compte_id)
    )
    if membre is not None and membre.est_actif and membre.role != donnees.role:
        # Déjà là avec un autre rôle : le nouveau remplace l'ancien.
        await _changer(annuaire, compte.telephone, RoleMembre(membre.role), True, principal)
    if membre is None:
        membre = MembreEquipe(compte_id=compte.compte_id)
        session.add(membre)
    membre.nom = compte.nom
    membre.telephone = compte.telephone
    membre.role = donnees.role
    membre.metier = metier
    membre.est_actif = True
    await session.flush()
    journaliser(
        session,
        JournalAudit,
        action="equipe.ajout",
        acteur_id=principal.id,
        objet_type="membre_equipe",
        objet_id=membre.id,
        details={"role": donnees.role.value, "metier": metier.value if metier else None},
    )
    await session.commit()
    return _vue(membre)


@routeur.patch("/equipe/{membre_id}", summary="Changer le rôle d'une personne, ou la retirer")
async def modifier(
    membre_id: UUID,
    donnees: ModificationMembre,
    request: Request,
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> MembreVue:
    membre = await session.get(MembreEquipe, membre_id, with_for_update=True)
    if membre is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Personne introuvable")
    if membre.compte_id == principal.id and (
        donnees.est_actif is False or (donnees.role and donnees.role != RoleMembre.GESTION)
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Vous ne pouvez pas retirer vos propres droits : demandez à une autre personne de "
            "la gestion",
        )
    annuaire = _annuaire(request)
    ancien = RoleMembre(membre.role)
    role = donnees.role or ancien
    actif = membre.est_actif if donnees.est_actif is None else donnees.est_actif
    if membre.est_actif and (not actif or role != ancien):
        await _changer(annuaire, membre.telephone, ancien, True, principal)
    if actif and (not membre.est_actif or role != ancien):
        await _changer(annuaire, membre.telephone, role, False, principal)
    membre.role = role
    if donnees.metier is not None or role != RoleMembre.PARTENAIRE:
        membre.metier = donnees.metier if role == RoleMembre.PARTENAIRE else None
    membre.est_actif = actif
    journaliser(
        session,
        JournalAudit,
        action="equipe.modification",
        acteur_id=principal.id,
        objet_type="membre_equipe",
        objet_id=membre.id,
        details=donnees.model_dump(mode="json", exclude_none=True),
    )
    await session.commit()
    return _vue(membre)


@routeur.put(
    "/commandes/{reference}/confiee",
    summary="Confier la commande à un partenaire ou à un membre de l'équipe",
)
async def confier(
    reference: str,
    donnees: Confier,
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> CommandeGestion:
    commande = await acces.charger(session, reference)
    if Statut(commande.statut) in FINIES:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette commande est terminée")
    membre = None
    if donnees.membre_id is not None:
        membre = await session.get(MembreEquipe, donnees.membre_id)
        if membre is None or not membre.est_actif:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "Cette personne ne fait plus partie de l'équipe",
            )
    if commande.confiee_a_id == (membre.id if membre else None):
        return vue_gestion(commande)
    commande.confiee_a_id = membre.id if membre else None
    note = f"Confiée à {membre.nom}" if membre else "N'est plus confiée"
    if membre and membre.metier:
        note += f" ({LIBELLES_METIER[Metier(membre.metier)].lower()})"
    operations.evenement(
        commande, Statut(commande.statut), principal.id, note, visible_client=False
    )
    journaliser(
        session,
        JournalAudit,
        action="commande.confiee",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=commande.reference,
        details={"membre_id": str(membre.id) if membre else None},
    )
    await session.commit()
    return vue_gestion(await acces.charger(session, reference))
