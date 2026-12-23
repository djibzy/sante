"""Commande offerte : une personne achète pour une infirmière, un infirmier, une collègue.

La commande reste celle de l'acheteur (compte, paiement, suivi, facture). Le cadeau ajoute à qui
il est remis et la carte imprimée jointe au colis. La personne qui le reçoit n'est jamais
sollicitée pour un paiement : un cadeau à livrer part une fois la commande entièrement payée.
"""

import re
import unicodedata
from enum import StrEnum
from pathlib import Path
from typing import Any, cast

from fastapi import HTTPException, Response, status
from fpdf import FPDF
from pydantic import BaseModel, Field, field_validator, model_validator

from boutique.commandes.cycle import ModeLivraison, Statut
from boutique.models import Commande
from socle import polices

RESSOURCES = Path(__file__).resolve().parents[1] / "ressources"
MESSAGE_MAX = 300
LIGNES_MAX = 8  # au-delà, le message déborderait de la carte
HAUTEUR_VERSO = 76  # mm, entre la marge du haut et la mention du bas
ENCRE = (29, 26, 23)
DOUX = (106, 95, 85)


class Carte(StrEnum):
    """Dessins de la carte : `ressources/cartes/<valeur>.svg`, les mêmes que sur le site."""

    MERCI = "merci"
    BRAVO = "bravo"
    ANNIVERSAIRE = "anniversaire"
    FETE = "fete"


TITRES = {
    Carte.MERCI: "Merci",
    Carte.BRAVO: "Bravo",
    Carte.ANNIVERSAIRE: "Joyeux anniversaire",
    Carte.FETE: "Bonne fête",
}


def imprimable(texte: str) -> str:
    """Retire ce que la police de la carte ne sait pas imprimer (émojis, caractères de
    contrôle) et les espaces en trop ; les retours à la ligne restent."""
    garde = "".join(
        c
        for c in texte.replace("\r\n", "\n").replace("\r", "\n")
        if c == "\n"
        or (unicodedata.category(c) not in {"So", "Sk", "Cs", "Co", "Cn", "Cc", "Cf"})
        and not 0xFE00 <= ord(c) <= 0xFE0F
    )
    lignes = (re.sub(r" +([.,])", r"\1", " ".join(li.split())) for li in garde.split("\n"))
    return "\n".join(lignes).strip()


class CadeauDemande(BaseModel):
    """À qui remettre le cadeau, et la carte."""

    destinataire: str = Field(min_length=2, max_length=120, description="Prénom et nom")
    telephone: str | None = Field(
        None,
        max_length=30,
        description="Pour la livraison ; vide : la boutique appelle l'acheteur",
    )
    carte: Carte = Carte.MERCI
    message: str = Field("", max_length=MESSAGE_MAX)
    signature: str = Field("", max_length=60, description="« De la part de… »")

    @field_validator("destinataire", "message", "signature")
    @classmethod
    def _imprimable(cls, valeur: str) -> str:
        return imprimable(valeur)

    @field_validator("telephone")
    @classmethod
    def _telephone_ou_rien(cls, valeur: str | None) -> str | None:
        return (valeur or "").strip() or None

    @model_validator(mode="after")
    def _tient_sur_la_carte(self) -> "CadeauDemande":
        if len(self.destinataire) < 2:
            raise ValueError("Indiquez le nom de la personne à qui vous offrez")
        if self.message.count("\n") >= LIGNES_MAX:
            raise ValueError(f"Le message de la carte tient sur {LIGNES_MAX} lignes au plus")
        return self


class CadeauVue(BaseModel):
    destinataire: str
    telephone: str | None
    carte: Carte
    message: str
    signature: str


def vue(commande: Commande) -> CadeauVue | None:
    return CadeauVue.model_validate(commande.cadeau) if commande.cadeau else None


def obstacle_au_depart(commande: Commande, arrivee: Statut) -> str | None:
    """Ce qui empêche le colis de partir : un cadeau ne réclame rien à qui le reçoit, et un colis
    confié à une compagnie de transport (régions) est payé d'avance."""
    if not (
        arrivee in (Statut.EN_LIVRAISON, Statut.LIVREE)
        and commande.mode_livraison == ModeLivraison.LIVRAISON
        and commande.reste_a_payer > 0
    ):
        return None
    if commande.cadeau:
        return (
            "C'est un cadeau : encaissez d'abord le reste auprès de l'acheteur, pour ne rien "
            "réclamer à la personne qui le reçoit"
        )
    if commande.zone is not None and commande.zone.payee_d_avance:
        return (
            f"{commande.zone.nom} : la livraison se paie d'avance. Encaissez d'abord le reste, le "
            "colis part ensuite"
        )
    return None


def carte_pdf(cadeau: CadeauVue) -> bytes:
    """Carte A6 couchée : le dessin au recto, le message au verso, sans aucun prix."""
    pdf = FPDF(orientation="L", unit="mm", format=(105, 148))
    pdf.set_creator("Bibou")
    pdf.set_title("Carte cadeau")
    pdf.set_auto_page_break(False)
    pdf.set_margins(16, 14, 16)
    pdf.add_font("Liberation", "", polices.REGULIERE)
    pdf.add_font("Fraunces", "", RESSOURCES / "fraunces-600-latin.ttf")

    pdf.add_page()
    pdf.image(RESSOURCES / "cartes" / f"{cadeau.carte.value}.svg", x=0, y=0, w=148, h=105)
    pdf.set_text_color(*ENCRE)
    titre = TITRES[cadeau.carte]
    pdf.set_font("Fraunces", "", 24 if len(titre) > 12 else 34)
    pdf.set_xy(0, 43)
    pdf.cell(148, 18, titre, align="C")

    pdf.add_page()
    pdf.set_text_color(*ENCRE)
    blocs = [(f"Pour {cadeau.destinataire}", "L"), (cadeau.message, "L"), (cadeau.signature, "R")]
    for taille in (12, 11, 10, 9):  # un long message s'écrit plus petit : tout tient au verso
        pdf.set_font("Liberation", "", taille)
        interligne = taille / 2
        lignes = 0
        for texte, _ in blocs:
            coupe = pdf.multi_cell(116, interligne, texte, dry_run=True, output="LINES")
            lignes += len(cast(list[str], coupe))
        hauteur = lignes * interligne + 3 * len(blocs)
        if hauteur <= HAUTEUR_VERSO:
            break
    pdf.set_xy(16, 15)
    for texte, alignement in blocs:
        if texte:
            pdf.multi_cell(116, interligne, texte, align=alignement, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(3)
    pdf.set_xy(16, 93)
    pdf.set_font("Liberation", "", 8)
    pdf.set_text_color(*DOUX)
    pdf.cell(116, 4, "Préparé avec soin à Bamako par Bibou", align="C")
    return bytes(pdf.output())


def reponse_carte(commande: Commande) -> Response:
    cadeau = vue(commande)
    if cadeau is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cette commande n'est pas un cadeau")
    return Response(
        carte_pdf(cadeau),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="carte-{commande.reference}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


def enregistre(cadeau: CadeauDemande, telephone: str | None) -> dict[str, Any]:
    """Ce qui est gardé avec la commande ; le téléphone est déjà au format international."""
    return {**cadeau.model_dump(mode="json"), "telephone": telephone}
