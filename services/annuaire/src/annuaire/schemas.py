"""Ce que l'API reçoit et ce qu'elle rend."""

from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from annuaire.models import ModeVerification, RoleMembre, StatutCentre
from annuaire.referentiel import COMMUNES, MOTIFS_SIGNALEMENT, SERVICES, TYPES
from socle.telephones import normaliser_telephone


def _parmi(codes: object, quoi: str) -> AfterValidator:
    def verifier(valeur: str) -> str:
        if valeur not in codes:  # type: ignore[operator]
            raise ValueError(f"{quoi} inconnu")
        return valeur

    return AfterValidator(verifier)


def _telephone_ou_rien(valeur: object) -> object:
    texte = str(valeur or "").strip()
    return normaliser_telephone(texte) if texte else ""


TypeCentre = Annotated[str, _parmi(TYPES, "Type")]
Commune = Annotated[str, _parmi(COMMUNES, "Commune")]
CodeService = Annotated[str, _parmi(SERVICES, "Service")]
MotifSignalement = Annotated[str, _parmi(MOTIFS_SIGNALEMENT, "Motif")]
# Une seule ligne : les espaces en trop et les retours à la ligne disparaissent.
Ligne = BeforeValidator(lambda v: " ".join(v.split()) if isinstance(v, str) else v)
Heure = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
Point = Literal["nom", "telephone", "lieu", "horaires", "services", "type"]


class Horaire(BaseModel):
    """Une fermeture avant l'ouverture est au lendemain : 20:00 à 06:00."""

    model_config = ConfigDict(extra="forbid")

    ouvre: Heure
    ferme: Heure

    @model_validator(mode="after")
    def _durer(self) -> Self:
        if self.ouvre == self.ferme:
            raise ValueError("L'ouverture et la fermeture sont à la même heure")
        return self


class Fiche(BaseModel):
    """Ce que l'équipe écrit d'un centre."""

    model_config = ConfigDict(extra="forbid")

    nom: Annotated[str, Ligne, Field(min_length=3, max_length=160)]
    type: TypeCentre
    commune: Commune
    quartier: Annotated[str, Ligne, Field(min_length=2, max_length=80)]
    repere: Annotated[str, Ligne, Field(max_length=240)] = ""
    telephone: Annotated[str, BeforeValidator(_telephone_ou_rien), Field(min_length=1)]
    telephone_2: Annotated[str, BeforeValidator(_telephone_ou_rien)] = ""
    toujours_ouvert: bool = False
    horaires: list[Horaire | None] = Field(min_length=7, max_length=7)
    services: list[CodeService] = Field(min_length=1, max_length=len(SERVICES))
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        if self.toujours_ouvert:
            self.horaires = [None] * 7
        elif not any(self.horaires):
            raise ValueError("Indiquez au moins un jour d'ouverture")
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Position incomplète")
        self.services = [code for code in SERVICES if code in self.services]
        return self


class Verification(BaseModel):
    """La fiche telle que le centre l'a confirmée, point par point."""

    model_config = ConfigDict(extra="forbid")

    fiche: Fiche
    mode: ModeVerification
    confirmes: set[Point]


class Retrait(BaseModel):
    motif: Annotated[str, Ligne, Field(min_length=3, max_length=300)]


class SaisieSignalement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    motif: MotifSignalement


# --- Ce que voit le public ------------------------------------------------------------------------


class Choix(BaseModel):
    code: str
    nom: str
    nombre: int = Field(description="Centres en ligne")


class Referentiel(BaseModel):
    total: int
    types: list[Choix]
    communes: list[Choix]
    services: list[Choix]


class CentreVue(BaseModel):
    id: UUID
    nom: str
    type: str
    commune: str
    quartier: str
    repere: str
    telephone: str
    telephone_2: str
    toujours_ouvert: bool
    horaires: list[Horaire | None]
    services: list[str]
    latitude: float | None
    longitude: float | None
    ouvert_maintenant: bool
    verifie_le: datetime
    verifie_mode: ModeVerification
    a_confirmer: bool = Field(description="Vérifié il y a trop longtemps : appeler d'abord")


class PageCentres(BaseModel):
    elements: list[CentreVue]
    total: int
    page: int
    par_page: int


# --- Ce que voit l'équipe -------------------------------------------------------------------------


class CentreEquipe(BaseModel):
    id: UUID
    nom: str
    type: str
    commune: str
    quartier: str
    repere: str
    telephone: str
    telephone_2: str
    toujours_ouvert: bool
    horaires: list[Horaire | None]
    services: list[str]
    latitude: float | None
    longitude: float | None
    statut: StatutCentre
    motif_retrait: str
    verifie_le: datetime | None
    verifie_mode: ModeVerification | None
    a_confirmer: bool
    essais: int
    dernier_essai_le: datetime | None
    signalements: list[str]


class Bilan(BaseModel):
    en_ligne: int
    a_verifier: int
    verifies_recemment: int = Field(description="En ligne et vérifiés dans le délai de validité")


class MembreVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nom: str
    telephone: str
    role: RoleMembre


class NouveauMembre(BaseModel):
    telephone: str = Field(min_length=6, max_length=30)
    role: RoleMembre
