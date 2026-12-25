"""Les documents en PDF : devis et facture d'une école, attestation de participation."""

from datetime import date, datetime
from pathlib import Path

from fastapi import Response
from fpdf import FPDF, FontFace

from formation.models import Abonnement, Facture, Inscription, Staff
from socle import polices

LOGO = Path(__file__).resolve().parent / "ressources" / "yasal-sante.png"
VERT = (23, 122, 74)
ENCRE = (21, 36, 29)
DOUX = (86, 101, 93)


def reponse(contenu: bytes, nom: str) -> Response:
    return Response(
        contenu,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nom}"'},
    )


def fcfa(montant: int) -> str:
    return f"{montant:,}".replace(",", " ") + " FCFA"


class _Document(FPDF):
    def __init__(self, titre: str) -> None:
        super().__init__(format="A4", unit="mm")
        self.add_font("Liberation", "", polices.REGULIERE)
        self.add_font("Liberation", "B", polices.GRASSE)
        self.set_margins(18, 16, 18)
        self.set_auto_page_break(True, margin=22)
        self.set_title(titre)
        self.set_author("Yasal Santé")
        self.add_page()
        self.image(LOGO, x=18, y=15, w=46)
        self.set_xy(18, 40)

    def footer(self) -> None:
        self.set_y(-15)
        self.set_font("Liberation", "", 8)
        self.set_text_color(*DOUX)
        self.cell(0, 5, f"Yasal Santé Formation, page {self.page_no()}/{{nb}}", align="C")

    def texte(
        self,
        contenu: str,
        *,
        taille: float = 10.5,
        gras: bool = False,
        couleur: tuple[int, int, int] = ENCRE,
        apres: float = 2,
    ) -> None:
        self.set_font("Liberation", "B" if gras else "", taille)
        self.set_text_color(*couleur)
        self.multi_cell(0, taille * 0.52, contenu, new_x="LMARGIN", new_y="NEXT")
        self.ln(apres)

    def tableau(self, lignes: list[tuple[str, ...]], largeurs: tuple[int, ...]) -> None:
        self.set_font("Liberation", "", 10)
        self.set_text_color(*ENCRE)
        self.set_draw_color(*DOUX)
        with self.table(
            col_widths=largeurs,
            text_align=("LEFT", *("RIGHT" for _ in largeurs[1:])),
            headings_style=FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=VERT),
            borders_layout="HORIZONTAL_LINES",
            line_height=6,
            padding=1.6,
        ) as table:
            for ligne in lignes:
                table.row(ligne)
        self.ln(4)


def _piece(
    titre: str,
    reference: str,
    emise_le: datetime,
    emetteur: str,
    ecole: str,
    places: int,
    prix: int,
    fin: date,
    note: str,
) -> bytes:
    pdf = _Document(f"{titre} {reference}".strip())
    pdf.texte(f"{titre} {reference}".strip(), taille=20, gras=True, couleur=VERT)
    pdf.texte(f"Établi le {emise_le:%d/%m/%Y}" if titre == "Devis" else f"Le {emise_le:%d/%m/%Y}")
    pdf.texte("De", taille=9, gras=True, couleur=DOUX, apres=0)
    pdf.texte(emetteur, apres=4)
    pdf.texte("À", taille=9, gras=True, couleur=DOUX, apres=0)
    pdf.texte(ecole, gras=True, apres=6)
    pdf.tableau(
        [
            ("Désignation", "Nombre", "Prix", "Total"),
            (
                f"Accès des étudiants à Yasal Santé Formation, jusqu'au {fin:%d/%m/%Y} inclus",
                str(places),
                fcfa(prix),
                fcfa(places * prix),
            ),
        ],
        (80, 22, 34, 38),
    )
    pdf.texte(f"Total : {fcfa(places * prix)}", taille=14, gras=True, couleur=VERT, apres=6)
    pdf.texte(note, taille=9.5, couleur=DOUX)
    return bytes(pdf.output())


def devis(abonnement: Abonnement, emetteur: str, instant: datetime) -> bytes:
    return _piece(
        "Devis",
        "",
        instant,
        emetteur,
        abonnement.ecole,
        abonnement.places,
        abonnement.prix_par_etudiant_fcfa,
        abonnement.fin,
        "Chaque étudiant a son compte. L'école suit la progression de ses classes. Pour accepter "
        "ce devis, renvoyez-le daté et signé.",
    )


def facture(piece: Facture) -> bytes:
    return _piece(
        "Facture",
        piece.numero,
        piece.emise_le,
        piece.emetteur,
        piece.ecole,
        piece.places,
        piece.prix_par_etudiant_fcfa,
        piece.fin,
        "Merci de rappeler le numéro de la facture avec votre paiement.",
    )


def _seances(pdf: _Document, titre: str, staffs: list[Staff]) -> None:
    if not staffs:
        return
    pdf.texte(f"{titre} ({len(staffs)})", taille=12, gras=True, couleur=VERT)
    for staff in staffs:
        quand = f"{staff.prevu_le:%d/%m/%Y} : " if staff.prevu_le else ""
        pdf.texte(f"• {quand}{staff.sujet}", apres=0.5)
    pdf.ln(4)


def attestation(
    inscription: Inscription,
    presentes: list[Staff],
    suivis: list[Staff],
    responsable: str,
    instant: datetime,
) -> bytes:
    pdf = _Document("Attestation de participation")
    pdf.texte("Attestation de participation", taille=20, gras=True, couleur=VERT, apres=6)
    pdf.texte("Yasal Santé Formation atteste que", apres=1)
    pdf.texte(inscription.nom, taille=16, gras=True, apres=1)
    pdf.texte(f"Matricule {inscription.matricule}", couleur=DOUX, apres=5)
    pdf.texte(
        "a pris part aux staffs ci-dessous : des séances de travail entre étudiants, avec un "
        "exposé ou un exercice, dont les questions sont relues par un professionnel de santé.",
        apres=5,
    )
    _seances(pdf, "Staffs présentés", presentes)
    _seances(pdf, "Staffs suivis", suivis)
    pdf.texte(
        "Cette attestation n'est pas un diplôme. Elle ne donne ni titre, ni équivalence, ni droit "
        "d'exercer.",
        gras=True,
        apres=6,
    )
    pdf.texte(f"Fait le {instant:%d/%m/%Y}", apres=1)
    if responsable:
        pdf.texte(responsable)
    return bytes(pdf.output())
