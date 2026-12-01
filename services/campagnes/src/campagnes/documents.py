"""Les documents PDF de Campagnes : l'attestation de participation d'un bénévole et la feuille de
présence d'une activité.

fpdf2 est en Python pur : rien à installer sur le serveur. La police Liberation Sans (licence
OFL, fournie par le socle) couvre tous les caractères du français. Aucun document ne porte
d'information de santé ; la feuille de présence est nominative et le dit.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, time
from typing import Any

from fpdf import FPDF, FontFace

from socle import polices

VERT = (23, 122, 74)
ENCRE = (27, 36, 32)
DOUX = (92, 104, 98)
MOIS = (
    "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
    "octobre", "novembre", "décembre",
)  # fmt: skip
MARGE = 16


def date_longue(jour: date) -> str:
    quantieme = "1er" if jour.day == 1 else str(jour.day)
    return f"{quantieme} {MOIS[jour.month - 1]} {jour.year}"


def periode(debut: date | None, fin: date | None) -> str:
    if debut and fin:
        return f"du {date_longue(debut)} au {date_longue(fin)}"
    if debut:
        return f"à partir du {date_longue(debut)}"
    return f"jusqu'au {date_longue(fin)}" if fin else ""


def nombre(valeur: float) -> str:
    """2 → « 2 », 2,5 → « 2,5 » : un nombre écrit à la française."""
    return f"{valeur:g}".replace(".", ",")


def accorde(valeur: float, singulier: str, pluriel: str) -> str:
    return f"{nombre(valeur)} {singulier if valeur < 2 else pluriel}"


class Document(FPDF):
    """A4, police Liberation, un pied de page par document."""

    def __init__(self, emetteur: str, pied: str, paysage: bool = False) -> None:
        super().__init__(orientation="L" if paysage else "P", format="A4", unit="mm")
        self.pied = pied
        self.add_font("Liberation", "", polices.REGULIERE)
        self.add_font("Liberation", "B", polices.GRASSE)
        self.set_margins(MARGE, MARGE, MARGE)
        self.set_auto_page_break(True, margin=22)
        self.set_creator("Yasal Campagnes")
        self.set_author(emetteur)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Liberation", "", 8)
        self.set_text_color(*DOUX)
        self.cell(0, 5, f"{self.pied} – page {self.page_no()}/{{nb}}", align="C")

    def ecrire(
        self,
        texte: str,
        taille: float = 11,
        gras: bool = False,
        couleur: tuple[int, int, int] = ENCRE,
        centre: bool = False,
        interligne: float = 1.45,
    ) -> None:
        """Un paragraphe sur toute la largeur, puis retour à la marge."""
        self.set_font("Liberation", "B" if gras else "", taille)
        self.set_text_color(*couleur)
        self.multi_cell(
            0,
            taille * 0.3528 * interligne,
            texte,
            align="C" if centre else "L",
            new_x="LMARGIN",
            new_y="NEXT",
        )

    def marque(self, emetteur: str, mention: str) -> None:
        """En haut de page : le nom de l'émetteur à gauche, la mention du document à droite."""
        largeur = self.w - 2 * MARGE
        self.set_font("Liberation", "B", 13)
        self.set_text_color(*VERT)
        self.cell(largeur / 2, 7, emetteur)
        self.set_font("Liberation", "", 9)
        self.set_text_color(*DOUX)
        self.cell(largeur / 2, 7, mention, align="R", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*VERT)
        self.set_line_width(0.5)
        self.line(MARGE, self.get_y() + 1, self.w - MARGE, self.get_y() + 1)
        self.ln(6)


# --- Attestation de participation --------------------------------------------------------------


@dataclass(frozen=True)
class Attestation:
    numero: str
    emetteur: str
    benevole: str
    campagne: str
    reference: str
    debut: date | None
    fin: date | None
    commune: str
    participation: dict[str, Any]
    emise_le: date


def lignes_participation(participation: dict[str, Any]) -> list[str]:
    """Ce que la coordination a consigné, une ligne par nature d'engagement tenu."""
    lignes = []
    formation = participation["formation"]
    if formation["missions"]:
        lignes.append(
            "Formation des bénévoles : "
            + accorde(formation["missions"], "séance suivie", "séances suivies")
        )
    terrain = participation["terrain"]
    if terrain["missions"]:
        ligne = "Activités de terrain : " + accorde(
            terrain["missions"], "mission tenue", "missions tenues"
        )
        if terrain["heures"]:
            ligne += ", " + accorde(terrain["heures"], "heure déclarée", "heures déclarées")
        lignes.append(ligne)
    direct = participation["direct"]
    if direct["missions"]:
        lignes.append(
            "Directs en ligne : " + accorde(direct["missions"], "participation", "participations")
        )
    if participation["publications"]:
        lignes.append(
            "Publications de sensibilisation sur ses réseaux : "
            + accorde(participation["publications"], "publication", "publications")
        )
    return lignes


def attestation_pdf(a: Attestation) -> bytes:
    pdf = Document(a.emetteur, f"{a.emetteur} – attestation n° {a.numero}")
    pdf.set_title(f"Attestation de participation {a.numero}")
    pdf.add_page()
    pdf.marque(a.emetteur, f"Attestation n° {a.numero}")
    pdf.ln(14)
    pdf.ecrire("Attestation de participation", 22, gras=True, couleur=VERT, centre=True)
    pdf.ln(12)
    pdf.ecrire(f"{a.emetteur} atteste que", 12, centre=True)
    pdf.ln(3)
    pdf.ecrire(a.benevole, 18, gras=True, centre=True)
    pdf.ln(3)
    lieu = f", à {a.commune}" if a.commune else ""
    quand = periode(a.debut, a.fin)
    pdf.ecrire(
        "a participé comme bénévole à la campagne de sensibilisation "
        f"« {a.campagne} » ({a.reference}){', ' + quand if quand else ''}{lieu}.",
        12,
        centre=True,
    )
    pdf.ln(10)
    pdf.ecrire("Ce que la coordination de la campagne a consigné :", 11, gras=True)
    pdf.ln(1)
    for ligne in lignes_participation(a.participation):
        pdf.ecrire(f"–  {ligne}", 11)
    pdf.ln(4)
    pdf.ecrire(
        "Les présences et les heures sont déclarées par la coordination de la campagne. Cette "
        "attestation reconnaît un engagement bénévole ; elle ne vaut ni contrat ni diplôme.",
        9,
        couleur=DOUX,
    )
    pdf.ln(14)
    pdf.ecrire(f"Fait le {date_longue(a.emise_le)}.", 11)
    pdf.ln(2)
    pdf.ecrire(f"Pour {a.emetteur} (nom, signature et cachet) :", 11)
    return bytes(pdf.output())


# --- Feuille de présence -----------------------------------------------------------------------


@dataclass(frozen=True)
class LigneFeuille:
    benevole: str
    telephone: str
    equipe: str
    mission: str


@dataclass(frozen=True)
class Feuille:
    emetteur: str
    campagne: str
    reference: str
    activite: str
    nature: str
    jour: date | None
    debut: time | None
    fin: time | None
    lieu: str
    responsable: str
    lignes: Sequence[LigneFeuille]
    editee_le: date


def _heure(valeur: time) -> str:
    return f"{valeur.hour} h {valeur.minute:02d}" if valeur.minute else f"{valeur.hour} h"


def feuille_pdf(f: Feuille) -> bytes:
    pdf = Document(
        f.emetteur,
        "Document nominatif : à détruire une fois les présences saisies dans l'outil. "
        "N'y notez aucune information de santé",
    )
    pdf.set_title(f"Feuille de présence – {f.activite}")
    pdf.add_page()
    pdf.marque(f.emetteur, f"{f.campagne} ({f.reference})")
    pdf.ecrire("Feuille de présence", 18, gras=True, couleur=VERT)
    pdf.ln(1)
    pdf.ecrire(f.activite, 13, gras=True)
    quand = date_longue(f.jour) if f.jour else "Date à fixer"
    if f.debut and f.fin:
        quand += f", de {_heure(f.debut)} à {_heure(f.fin)}"
    details = [f.nature, quand, f.lieu, f"Responsable : {f.responsable}" if f.responsable else ""]
    pdf.ecrire(" · ".join(d for d in details if d), 10, couleur=DOUX)
    pdf.ln(4)
    pdf.set_font("Liberation", "", 9)
    pdf.set_text_color(*ENCRE)
    pdf.set_draw_color(*DOUX)
    pdf.set_line_width(0.2)
    # Une ligne fait au moins 8 mm : de quoi cocher et écrire à la main.
    with pdf.table(
        col_widths=(8, 46, 27, 26, 38, 18, 15),
        text_align=("RIGHT", "LEFT", "LEFT", "LEFT", "LEFT", "CENTER", "CENTER"),
        headings_style=FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=VERT),
        borders_layout="ALL",
        line_height=4.6,
        padding=(1.7, 1.3),
    ) as tableau:
        entete = tableau.row()
        for titre in ("N°", "Bénévole", "Téléphone", "Équipe", "Mission", "Présent", "Heures"):
            entete.cell(titre)
        for rang, ligne in enumerate(f.lignes, start=1):
            rangee = tableau.row()
            rangee.cell(str(rang))
            rangee.cell(ligne.benevole)
            rangee.cell(ligne.telephone)
            rangee.cell(ligne.equipe)
            rangee.cell(ligne.mission)
            rangee.cell("")
            rangee.cell("")
    pdf.ln(4)
    pdf.ecrire(
        accorde(len(f.lignes), "bénévole attendu", "bénévoles attendus")
        + f". Feuille éditée le {date_longue(f.editee_le)}. Cochez les présents, notez les "
        "heures, puis reportez-les dans l'outil (« Noter les présences »).",
        9,
        couleur=DOUX,
    )
    return bytes(pdf.output())
