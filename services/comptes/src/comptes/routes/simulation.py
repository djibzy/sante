"""« Voir comme » : le gestionnaire prend un personnage inventé pour essayer un outil.

Le jeton donné ici n'ouvre que la simulation (socle.simulation) : son audience le fait refuser par
toutes les vraies routes, celles de Comptes comprises. Il ne contient rien du compte réel.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from comptes.jetons import Signataire
from comptes.models import JournalAudit, Utilisateur
from comptes.routes.auth import _ip
from socle.audit import journaliser
from socle.db import session_db
from socle.limites import LimiteParCompte
from socle.personnages import OUTILS, PERSONNAGES, Outil, outil, personnage
from socle.security import (
    ROLE_ADMIN,
    Principal,
    principal_requis,
    refus_second_code,
    second_code_manquant,
)

routeur = APIRouter(prefix="/api/v1/auth/simulation", tags=["simulation"])

LIMITE = Depends(LimiteParCompte("simulation", nombre=120, secondes=3600))


class PersonnagePublic(BaseModel):
    cle: str
    libelle: str
    description: str
    chemin: str


class OutilASimuler(BaseModel):
    cle: str
    libelle: str
    sous_domaine: str = Field(description="Vide : l'adresse principale")
    personnages: list[PersonnagePublic]


class DemandeSimulation(BaseModel):
    outil: str = Field(max_length=30)
    personnage: str = Field(max_length=30)


class Visage(BaseModel):
    id: UUID
    nom: str
    telephone: str
    langue: str = "fr"
    roles: list[str]
    # Ses écrans n'ont rien à lui réclamer sur la sécurité d'un compte qui n'existe pas.
    second_facteur_actif: bool = True
    telephone_verifie: bool = True


class SimulationOuverte(BaseModel):
    jeton_acces: str
    expire_dans: int
    libelle: str
    utilisateur: Visage | None = Field(description="Vide : une personne sans compte")


async def gestionnaire(
    request: Request,
    principal: Annotated[Principal, Depends(principal_requis)],
    session: Annotated[AsyncSession, Depends(session_db)],
) -> Utilisateur:
    """Relu dans la base : un rôle retiré ferme la simulation au jeton suivant."""
    compte = await session.get(Utilisateur, principal.id)
    if compte is None or not compte.est_actif or not _outils_de(compte):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Réservé aux gestionnaires")
    if second_code_manquant(request, principal):
        raise refus_second_code()
    return compte


def _outils_de(compte: Utilisateur) -> list[Outil]:
    if ROLE_ADMIN in compte.roles:
        return list(OUTILS)
    return [o for o in OUTILS if o.role_gestion and o.role_gestion in compte.roles]


Gestionnaire = Annotated[Utilisateur, Depends(gestionnaire)]


@routeur.get("", summary="Les outils que je peux simuler, et leurs personnages")
async def lister(compte: Gestionnaire) -> list[OutilASimuler]:
    return [
        OutilASimuler(
            cle=o.cle,
            libelle=o.libelle,
            sous_domaine=o.sous_domaine,
            personnages=[
                PersonnagePublic(
                    cle=p.cle, libelle=p.libelle, description=p.description, chemin=p.chemin
                )
                for p in PERSONNAGES
                if p.outil == o.cle
            ],
        )
        for o in _outils_de(compte)
    ]


@routeur.post("", summary="Prendre un personnage", dependencies=[LIMITE])
async def ouvrir(
    demande: DemandeSimulation,
    request: Request,
    compte: Gestionnaire,
    session: Annotated[AsyncSession, Depends(session_db)],
) -> SimulationOuverte:
    ou, qui = outil(demande.outil), personnage(demande.outil, demande.personnage)
    if ou is None or qui is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Personnage inconnu")
    if ou not in _outils_de(compte):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Réservé aux gestionnaires de cet outil")
    signataire: Signataire = request.app.state.signataire
    journaliser(
        session,
        JournalAudit,
        action="simulation.ouverte",
        acteur_id=compte.id,
        objet_type="personnage",
        objet_id=qui.id,
        details={"outil": ou.cle, "personnage": qui.cle},
        adresse_ip=_ip(request),
    )
    await session.commit()
    return SimulationOuverte(
        jeton_acces=signataire.emettre_simulation(qui),
        expire_dans=signataire.duree_secondes,
        libelle=qui.libelle,
        utilisateur=None
        if qui.anonyme
        else Visage(id=qui.id, nom=qui.nom, telephone=qui.telephone, roles=list(qui.roles)),
    )
