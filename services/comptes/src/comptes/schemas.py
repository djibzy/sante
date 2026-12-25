from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Langue = Literal["fr", "bm"]
# Le code à 6 chiffres d'une application d'authentification ; les espaces sont admis (« 123 456 »).
CodeSecondFacteur = Annotated[str, Field(min_length=6, max_length=12, pattern=r"^[0-9 ]+$")]
TypeOrganisation = Literal[
    "cscom",
    "csref",
    "hopital",
    "clinique",
    "cabinet",
    "pharmacie",
    "ecole",
    "ong",
    "entreprise",
    "administration",
    "autre",
]
RoleOrganisation = Literal["membre", "acheteur", "valideur", "gestionnaire"]


class Inscription(BaseModel):
    telephone: str = Field(min_length=6, max_length=30, examples=["76 12 34 56"])
    nom: str = Field(min_length=2, max_length=120)
    mot_de_passe: str = Field(min_length=8, max_length=128)
    langue: Langue = "fr"
    accepte_conditions: bool = Field(
        description="Acceptation des conditions d'utilisation et de la politique de données"
    )


class Connexion(BaseModel):
    telephone: str = Field(min_length=6, max_length=30)
    mot_de_passe: str = Field(min_length=1, max_length=128)
    appareil: str | None = Field(default=None, max_length=120)
    second_facteur: CodeSecondFacteur | None = Field(
        default=None, description="Demandé si le compte a activé le second code de connexion"
    )


class DemandeRafraichissement(BaseModel):
    jeton_rafraichissement: str | None = None


class UtilisateurPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    telephone: str
    nom: str
    langue: str
    roles: list[str]
    second_facteur_actif: bool = False
    telephone_verifie: bool = False
    cree_le: datetime


class Jetons(BaseModel):
    jeton_acces: str
    type_jeton: str = "bearer"
    expire_dans: int = Field(description="Durée de validité du jeton d'accès, en secondes")
    jeton_rafraichissement: str | None = Field(
        default=None,
        description="Absent pour les navigateurs : il est alors dans un cookie httpOnly",
    )
    utilisateur: UtilisateurPublic


class CreationOrganisation(BaseModel):
    nom: str = Field(min_length=2, max_length=200)
    type: TypeOrganisation
    telephone: str | None = Field(default=None, max_length=30)
    adresse: str | None = Field(default=None, max_length=300)
    commune: str | None = Field(default=None, max_length=120)


class OrganisationPublique(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nom: str
    type: str
    telephone: str | None
    adresse: str | None
    commune: str | None
    cree_le: datetime


class MonOrganisation(OrganisationPublique):
    mon_role: str


class AjoutMembre(BaseModel):
    telephone: str = Field(min_length=6, max_length=30)
    role: RoleOrganisation = "membre"


class Membre(BaseModel):
    utilisateur_id: UUID
    nom: str
    telephone: str
    role: str


class DemandeCode(BaseModel):
    telephone: str = Field(min_length=6, max_length=30)


class Reinitialisation(BaseModel):
    telephone: str = Field(min_length=6, max_length=30)
    code: str = Field(pattern=r"^\d{6}$", description="Code à 6 chiffres reçu par SMS")
    mot_de_passe: str = Field(min_length=8, max_length=128)
    second_facteur: CodeSecondFacteur | None = Field(
        default=None, description="Demandé si le compte a activé le second code de connexion"
    )


class ChangementMotDePasse(BaseModel):
    actuel: str = Field(min_length=1, max_length=128)
    nouveau: str = Field(min_length=8, max_length=128)


class Message(BaseModel):
    message: str


class MotDePasseActuel(BaseModel):
    mot_de_passe: str = Field(min_length=1, max_length=128)


class CleSecondFacteur(BaseModel):
    """Ce qu'il faut pour régler l'application d'authentification. Donné une seule fois."""

    cle: str = Field(description="La clé à recopier dans l'application, par groupes de quatre")
    lien: str = Field(description="Adresse otpauth:// : sur le téléphone, elle ouvre l'application")
    qr: str = Field(description="Le code QR de cette adresse (image SVG pour un attribut src)")


class ActivationSecondFacteur(BaseModel):
    code: CodeSecondFacteur


class RetraitSecondFacteur(BaseModel):
    mot_de_passe: str = Field(min_length=1, max_length=128)
    code: CodeSecondFacteur


class EtatSecondFacteur(BaseModel):
    actif: bool
    actif_le: datetime | None
