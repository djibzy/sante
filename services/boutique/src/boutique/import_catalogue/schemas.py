from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ArticleApercu(BaseModel):
    nom: str
    lignes: list[int]
    action: Literal["nouveau", "modifie", "inchange", "erreur"]
    rayon: str | None
    prix: int | None
    couleurs: list[str]
    tailles: list[str]
    changements: list[str] = Field(description="Pour un article déjà en boutique")
    erreurs: list[str]
    alertes: list[str]
    vignettes: list[str] = Field(description="Photos collées dans le fichier (data:)")
    fichiers: list[str] = Field(description="Photos citées par leur nom de fichier")
    liens: int = Field(description="Photos données par un lien")


class ApercuImport(BaseModel):
    import_id: str = Field(description="À rendre pour enregistrer ce fichier, sans le renvoyer")
    articles: list[ArticleApercu]
    erreurs: list[str] = Field(description="Lignes sans article, photos mal placées")


class PhotoAEnvoyer(BaseModel):
    produit_id: UUID
    nom: str
    couleur: str | None
    fichier: str | None
    lien: str | None


class ResultatImport(BaseModel):
    crees: int = 0
    modifies: int = 0
    laisses: int = Field(0, description="Articles en erreur ou sans changement")
    photos: int = Field(0, description="Photos collées enregistrées")
    alertes: list[str] = []
    a_envoyer: list[PhotoAEnvoyer] = Field([], description="Photos par nom de fichier ou lien")


class PhotoImportee(BaseModel):
    ajoutee: bool = Field(description="Faux : cette photo était déjà sur l'article")
