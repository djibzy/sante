"""Planche d'étiquettes A4 pour marquer le linge d'une structure : chez le partenaire, les pièces
de deux cliniques ne se mélangent pas. La marque est la référence du contrat, écrite aussi sur
le bon."""

from fpdf import FPDF

from socle import polices

COLONNES, RANGEES = 4, 12
LARGEUR, HAUTEUR = 48.5, 22.5


def etiquettes_pdf(marque: str, structure: str) -> bytes:
    pdf = FPDF(format="A4", unit="mm")
    pdf.add_font("Liberation", "", polices.REGULIERE)
    pdf.add_font("Liberation", "B", polices.GRASSE)
    pdf.set_auto_page_break(False)
    pdf.set_title(f"Étiquettes {marque}")
    pdf.add_page()
    pdf.set_draw_color(150, 150, 150)
    pdf.set_dash_pattern(dash=1, gap=1)
    nom = structure
    pdf.set_font("Liberation", "", 8)
    while pdf.get_string_width(nom) > LARGEUR - 6:
        nom = nom.rstrip("…")[:-1] + "…"
    for rangee in range(RANGEES):
        for colonne in range(COLONNES):
            x, y = 8 + colonne * LARGEUR, 13.5 + rangee * HAUTEUR
            pdf.rect(x, y, LARGEUR, HAUTEUR)
            pdf.set_xy(x, y + 4)
            pdf.set_font("Liberation", "B", 20)
            pdf.cell(LARGEUR, 9, marque, align="C")
            pdf.set_xy(x, y + 14)
            pdf.set_font("Liberation", "", 8)
            pdf.cell(LARGEUR, 4, nom, align="C")
    return bytes(pdf.output())
