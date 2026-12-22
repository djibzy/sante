"""Ce que l'API reçoit et rend. Une réponse est une projection écrite à la main : le numéro
d'Ordre et les photos ne sortent que par `DemandeEquipe`, lue par les modérateurs."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from professionnels.models import (
    EtatFormation,
    Metier,
    RoleMembre,
    StatutProfil,
    Theme,
    TypeAnnonce,
)

NOTICE_VERSION = "2026-12"


def _texte(minimum: int, maximum: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)


LienTelegram = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^(https://t\.me/[A-Za-z0-9_+/-]{3,150})?$"),
]


LienSite = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=300, pattern=r"^(https://[^\s<>\"]{4,})?$"),
]


class Vue(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Le professionnel ---------------------------------------------------------------------------


class SaisieLieu(BaseModel):
    lieu_travail: Annotated[str, _texte(2, 160)]
    service: Annotated[str, _texte(0, 120)] = ""
    ville: Annotated[str, _texte(2, 80)]
    alertes_emploi: bool = False
    alertes_formation: bool = False


class SaisieDemande(SaisieLieu):
    metier: Metier
    specialite: Annotated[str, _texte(0, 120)] = ""
    numero_ordre: Annotated[str, _texte(0, 40)] = ""


class ProfilVue(Vue):
    identifiant: str | None
    nom: str
    metier: str
    specialite: str
    lieu_travail: str
    service: str
    ville: str
    numero_ordre: str
    statut: str
    motif: str
    demande_le: datetime
    alertes_emploi: bool
    alertes_formation: bool


class MonEspace(BaseModel):
    profil: ProfilVue | None
    depots_ouverts: bool
    lien_telegram: str = ""


class Notice(BaseModel):
    responsable: str
    contact: str
    depots_ouverts: bool
    photos_jours: int
    refus_jours: int


# --- Annonces -----------------------------------------------------------------------------------


class SaisieAnnonce(BaseModel):
    type: TypeAnnonce
    titre: Annotated[str, _texte(3, 160)]
    structure: Annotated[str, _texte(2, 160)]
    lieu: Annotated[str, _texte(2, 120)]
    description: Annotated[str, _texte(10, 4000)]
    contact: Annotated[str, _texte(4, 200)]
    contrat: Annotated[str, _texte(0, 60)] = ""
    cout_fcfa: int | None = Field(default=None, ge=0, le=100_000_000)
    debut_le: date | None = None
    date_limite: date | None = None
    metiers: list[Metier] = Field(default=[], max_length=len(Metier))
    # Formation seulement (professionnels.routes.annonces les vide pour un emploi).
    publique: bool = False
    theme: Theme | Literal[""] = ""
    ville: Annotated[str, _texte(0, 80)] = ""
    en_ligne: bool = False
    fin_le: date | None = None
    lien: LienSite = ""
    inscriptions_ouvertes: bool = True

    @field_validator("metiers")
    @classmethod
    def _sans_doublon(cls, valeur: list[Metier]) -> list[Metier]:
        return [m for m in Metier if m in valeur]


class AnnonceVue(Vue):
    id: UUID
    type: str
    statut: str
    titre: str
    structure: str
    lieu: str
    description: str
    contact: str
    contrat: str
    cout_fcfa: int | None
    debut_le: date | None
    date_limite: date | None
    metiers: list[str]
    publique: bool
    theme: str
    ville: str
    en_ligne: bool
    fin_le: date | None
    lien: str
    inscriptions_ouvertes: bool
    motif: str
    publiee_le: datetime | None


class AnnonceEquipe(AnnonceVue):
    auteur: str  # nom du professionnel qui l'a proposée ; vide : l'équipe


class FormationPublique(BaseModel):
    """Ce que tout le monde lit dans le catalogue : jamais qui l'a proposée, ni la relecture."""

    id: UUID
    etat: EtatFormation
    titre: str
    structure: str
    theme: str
    ville: str
    en_ligne: bool
    lieu: str
    description: str
    contact: str
    lien: str
    cout_fcfa: int | None
    debut_le: date | None
    fin_le: date | None
    date_limite: date | None
    metiers: list[str]


class Refus(BaseModel):
    motif: Annotated[str, _texte(3, 300)]


# --- Canal --------------------------------------------------------------------------------------


class SaisieMessage(BaseModel):
    texte: Annotated[str, _texte(1, 2000)]


class MessageVue(BaseModel):
    id: UUID
    auteur: str
    metier: str
    equipe: bool
    texte: str  # vide une fois retiré
    retire: bool
    le_mien: bool
    signale: bool  # vu par les modérateurs seuls
    cree_le: datetime


# --- Équipe -------------------------------------------------------------------------------------


class DemandeResume(Vue):
    id: UUID
    nom: str
    metier: str
    ville: str
    lieu_travail: str
    statut: str
    identifiant: str | None
    demande_le: datetime


class Antecedent(BaseModel):
    statut: str
    le: datetime


class DemandeEquipe(DemandeResume):
    specialite: str
    service: str
    numero_ordre: str
    motif: str
    decide_le: datetime | None
    photos: list[UUID]
    antecedents: list[Antecedent]


class Decision(BaseModel):
    statut: StatutProfil
    motif: Annotated[str, _texte(0, 300)] = ""


class ReglagesVue(Vue):
    depots_ouverts: bool = False
    lien_telegram: LienTelegram = ""
    responsable: Annotated[str, _texte(0, 160)] = ""
    contact: Annotated[str, _texte(0, 160)] = ""


class LigneJournal(BaseModel):
    le: datetime
    action: str
    acteur: str
    concerne: str


class NouveauMembre(BaseModel):
    telephone: Annotated[str, _texte(6, 30)]
    role: RoleMembre


class MembreVue(Vue):
    id: UUID
    nom: str
    telephone: str
    role: str
    cree_le: datetime
