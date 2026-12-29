"""Créations faites dans les outils du site (papeterie, mockups) : ce que le client a dessiné,
gardé avec la ligne de commande pour que l'équipe puisse le refaire à l'identique.

Un produit dit quels modèles des outils il vend (``Produit.modeles_outil``) : « papeterie:visite »,
« mockups:tasse », « mockups:photo:4 » pour la blouse n° 4. La gestion fait ce lien ; aucun
produit n'est deviné. Le modèle le plus précis l'emporte, même caché : un registre médical en
attente de relecture ne se vend pas sous le nom d'un autre registre.
"""

import json
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

MOTIF_MODELE = r"^(papeterie|mockups):[a-zA-Z0-9]{1,20}(:[a-zA-Z0-9]{1,20})?$"
TAILLE_MAX = 24_000  # octets : le dessin, sans aucune image
PRIX_A_DONNER = "le prix est donné avant de commencer, demandez un devis"


class Creation(BaseModel):
    """Le dessin du client. ``resume`` se lit ; ``etat`` se recharge dans l'outil."""

    outil: Literal["papeterie", "mockups"]
    modele: str = Field(pattern=MOTIF_MODELE, max_length=60)
    resume: list[str] = Field(default=[], max_length=40)
    etat: dict[str, Any] = {}

    @field_validator("resume")
    @classmethod
    def _lignes(cls, lignes: list[str]) -> list[str]:
        propres = (" ".join(ligne.replace("\x00", "").split())[:240] for ligne in lignes)
        return [ligne for ligne in propres if ligne]

    @field_validator("etat")
    @classmethod
    def _sans_image(cls, etat: dict[str, Any]) -> dict[str, Any]:
        texte = json.dumps(etat, ensure_ascii=False)
        if len(texte.encode(errors="replace")) > TAILLE_MAX or "data:" in texte:
            raise ValueError("Création trop lourde : les images s'envoient à part")
        if "\\u0000" in texte:
            raise ValueError("Création illisible")
        # Lève la mention SPÉCIMEN d'une ordonnance : l'équipe seule vérifie un numéro d'Ordre.
        style = etat.get("S")
        if isinstance(style, dict) and "verifie" in style:
            return {**etat, "S": {**style, "verifie": False}}
        return etat

    def hors_tarif(self) -> bool:
        """Plus d'un logo, ou un texte ajouté : le prix du catalogue ne le couvre pas."""
        if self.outil != "mockups":
            return False
        produits = self.etat.get("P")
        produit = self.etat.get("produit")
        dessin = produits.get(str(produit)) if isinstance(produits, dict) else None
        elements = dessin.get("el") if isinstance(dessin, dict) else None
        if not isinstance(elements, list) or not all(isinstance(e, dict) for e in elements):
            return True
        logos = [e for e in elements if e.get("type") == "logo"]
        textes = [e for e in elements if e.get("type") != "logo"]
        return len(logos) > 1 or any(e.get("lien") not in ("nom", "metier") for e in textes)


def cles(modele: str) -> list[str]:
    """« mockups:photo:4 », puis « mockups:photo » : du plus précis au plus général."""
    outil, nom, *variante = modele.split(":")
    return [modele, f"{outil}:{nom}"] if variante else [modele]
