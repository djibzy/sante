"""Ce que l'API reçoit et ce qu'elle rend."""

from datetime import date, datetime
from typing import Annotated, Any, ClassVar, Literal, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_serializer,
    model_validator,
)

from annuaire.models import ModeVerification, RoleMembre, StatutCentre
from annuaire.referentiel import COMMUNES, EMPRISE, MOTIFS_SIGNALEMENT, SERVICES, TYPES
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
UneLigne = BeforeValidator(lambda v: " ".join(v.split()) if isinstance(v, str) else v)
Heure = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
Point = Literal["nom", "telephone", "lieu", "horaires", "services", "type"]


class Horaire(BaseModel):
    """Une fermeture avant l'ouverture est au lendemain : 20:00 à 06:00. La pause (midi) est
    facultative."""

    model_config = ConfigDict(extra="forbid")

    ouvre: Heure
    ferme: Heure
    pause_debut: Heure | None = None
    pause_fin: Heure | None = None

    @model_validator(mode="after")
    def _durer(self) -> Self:
        if self.ouvre == self.ferme:
            raise ValueError("L'ouverture et la fermeture sont à la même heure")
        if (self.pause_debut is None) != (self.pause_fin is None):
            raise ValueError("Indiquez le début et la fin de la pause")
        if (
            self.pause_debut
            and self.pause_fin
            and not (self.ouvre < self.pause_debut < self.pause_fin < self.ferme)
        ):
            raise ValueError("La pause se place entre l'ouverture et la fermeture")
        return self

    @model_serializer
    def sans_pause_vide(self) -> dict[str, str]:
        """Un jour sans pause s'écrit comme avant que la pause existe."""
        return {champ: heure for champ, heure in self if heure is not None}


class Fiche(BaseModel):
    """Ce que l'équipe écrit d'un centre."""

    model_config = ConfigDict(extra="forbid")
    complete: ClassVar[bool] = True

    nom: Annotated[str, UneLigne, Field(min_length=3, max_length=160)]
    type: TypeCentre
    commune: Commune
    quartier: Annotated[str, UneLigne, Field(min_length=2, max_length=80)]
    repere: Annotated[str, UneLigne, Field(max_length=240)] = ""
    telephone: Annotated[str, BeforeValidator(_telephone_ou_rien), Field(min_length=1)]
    telephone_2: Annotated[str, BeforeValidator(_telephone_ou_rien)] = ""
    toujours_ouvert: bool = False
    horaires: list[Horaire | None] = Field(min_length=7, max_length=7)
    ferme_les_feries: bool = False
    services: list[CodeService] = Field(max_length=len(SERVICES))
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        if self.toujours_ouvert:
            self.horaires = [None] * 7
        elif self.complete and not any(self.horaires):
            raise ValueError("Indiquez au moins un jour d'ouverture")
        if self.complete and not self.services:
            raise ValueError("Indiquez au moins un service")
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Position incomplète")
        if self.latitude is not None and self.longitude is not None:
            sud, ouest, nord, est = EMPRISE
            if not (sud <= self.latitude <= nord and ouest <= self.longitude <= est):
                raise ValueError(
                    "Cette position n'est pas à Bamako : la latitude est proche de 12.6, "
                    "la longitude de -8"
                )
        self.services = [code for code in SERVICES if code in self.services]
        return self


class FicheImportee(Fiche):
    """Une ligne d'un fichier : horaires et services peuvent manquer. L'équipe les demande au
    centre ; sans eux, la fiche ne peut pas être mise en ligne."""

    complete: ClassVar[bool] = False


class Verification(BaseModel):
    """La fiche telle que le centre l'a confirmée, point par point."""

    model_config = ConfigDict(extra="forbid")

    fiche: Fiche
    mode: ModeVerification
    confirmes: set[Point]


class Retrait(BaseModel):
    motif: Annotated[str, UneLigne, Field(min_length=3, max_length=300)]


class SaisieSignalement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    motif: MotifSignalement


# --- Ce que voit le public ------------------------------------------------------------------------


class Choix(BaseModel):
    code: str
    nom: str
    nombre: int = Field(description="Centres en ligne")
    voix: bool = Field(default=False, description="Son nom se lit à voix haute, en bambara")


class Referentiel(BaseModel):
    total: int
    ouvert: bool = Field(description="Assez de centres dans chaque commune pour en parler partout")
    nuit: int = Field(description="Centres ouverts la nuit")
    ferie: str | None = Field(description="La fête du jour, s'il est férié")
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
    ferme_les_feries: bool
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
    compris: bool = Field(description="La recherche demandait quelque chose")
    besoins: list[str] = Field(description="Les services reconnus dans la recherche")
    commune: str | None = Field(description="La commune reconnue dans la recherche")
    nuit: bool = Field(description="La recherche demande un centre ouvert la nuit")


class Affichette(BaseModel):
    adresse: str
    qr: str = Field(description="Le code à scanner, image SVG pour un attribut src")


class Passage(BaseModel):
    """Une porte ouverte, une page vue ou un besoin cherché. Que des codes connus : aucun texte."""

    model_config = ConfigDict(extra="forbid")

    quoi: Literal["porte", "page", "besoin"]
    cle: str = Field(max_length=20)
    commune: Commune | None = None
    trouve: bool = True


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
    ferme_les_feries: bool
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


class Changement(BaseModel):
    champ: str
    avant: Any
    apres: Any


class Etape(BaseModel):
    """Une ligne de l'historique d'une fiche."""

    le: datetime
    action: str
    par: str
    mode: ModeVerification | None = None
    motif: str = ""
    signalements: list[str] = []
    changements: list[Changement] = []


class Ligne(BaseModel):
    """Une ligne du fichier importé, telle qu'elle a été comprise."""

    numero: int
    nom: str
    commune: str
    etat: Literal["ajout", "deja", "erreur"]
    erreurs: list[str] = []
    a_completer: list[str] = []


class ResultatImport(BaseModel):
    enregistre: bool
    lignes: list[Ligne]


class SaisieFerie(BaseModel):
    jour: date
    nom: Annotated[str, UneLigne, Field(min_length=3, max_length=80)]


class Ferie(BaseModel):
    id: UUID | None = Field(description="Vide : fête à date fixe, connue de l'outil")
    jour: date
    nom: str


class Compte(BaseModel):
    cle: str
    nom: str
    nombre: int


class BesoinCompte(Compte):
    commune: str
    sans_reponse: int


class Frequentation(BaseModel):
    jours: int
    pages: list[Compte]
    portes: list[Compte]
    besoins: list[BesoinCompte]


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
    numero_verifie: bool | None = Field(
        default=None, description="À l'ajout : ce numéro a-t-il été confirmé par son titulaire ?"
    )


class NouveauMembre(BaseModel):
    telephone: str = Field(min_length=6, max_length=30)
    role: RoleMembre
