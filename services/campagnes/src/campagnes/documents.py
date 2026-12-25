"""Les documents PDF de Campagnes : l'attestation de participation d'un bénévole et la feuille de
présence d'une activité.

fpdf2 est en Python pur : rien à installer sur le serveur. La police Liberation Sans (licence
OFL, fournie par le socle) couvre tous les caractères du français. Aucun document ne porte
d'information de santé ; la feuille de présence est nominative et le dit.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, time
from io import BytesIO
from typing import Any

import segno
from fpdf import FPDF, FontFace
from PIL import Image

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
        if not self.pied:
            return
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
class Logo:
    """Un logo de plus sur l'attestation, avec le nom de sa structure."""

    nom: str
    image: bytes


@dataclass(frozen=True)
class Identite:
    """L'identité de la campagne sur ses documents : son logo, et ceux de la structure qui la
    porte, du thème et des partenaires."""

    couleur: tuple[int, int, int] = VERT
    slogan: str = ""
    logo: bytes | None = None
    porteur: Logo | None = None
    theme: bytes | None = None
    partenaires: tuple[Logo, ...] = ()


def preparer_logo(image: bytes) -> tuple[bytes, float, bool] | None:
    """Le logo sans ses marges transparentes, sa largeur sur sa hauteur, et s'il est clair (un
    logo blanc se pose sur une plaque sombre pour se voir sur le papier) ; rien s'il ne se lit
    pas."""
    try:
        with Image.open(BytesIO(image)) as ouverte:
            rgba = ouverte.convert("RGBA")
        cadre = rgba.getchannel("A").getbbox()
        if cadre is None:
            return None
        if cadre != (0, 0, *rgba.size):
            rgba = rgba.crop(cadre)
            sortie = BytesIO()
            rgba.save(sortie, format="PNG")
            image = sortie.getvalue()
    except Exception:
        return None
    largeur, hauteur = rgba.size
    return image, largeur / hauteur, est_clair(rgba)


def est_clair(rgba: Image.Image) -> bool:
    """Un logo presque blanc (moyenne de ses pixels visibles) : il disparaîtrait sur le papier."""
    petite = rgba.convert("RGBA")
    petite.thumbnail((64, 64))
    octets = petite.tobytes()
    pixels = [octets[i : i + 4] for i in range(0, len(octets), 4) if octets[i + 3] > 128]
    if not pixels:
        return False
    lumiere = sum(0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2] for p in pixels) / len(pixels)
    return lumiere > 215


def poser_logo(
    pdf: FPDF,
    image: bytes,
    x: float,
    y: float,
    hauteur: float,
    largeur_max: float,
    *,
    droite: bool = False,
) -> float:
    """Pose un logo dans une case (hauteur fixe, largeur au plus `largeur_max`) et rend la
    largeur prise ; 0 s'il ne se lit pas. Un logo clair se pose sur une plaque encre."""
    prepare = preparer_logo(image)
    if prepare is None:
        return 0
    image, rapport, clair = prepare
    largeur = min(hauteur * rapport, largeur_max)
    h = largeur / rapport
    gauche = x + (largeur_max - largeur if droite else 0)
    haut = y + (hauteur - h) / 2
    if clair:
        pdf.set_fill_color(20, 20, 20)
        pdf.rect(gauche - 1.5, haut - 1.5, largeur + 3, h + 3, style="F", round_corners=True)
    try:
        pdf.image(BytesIO(image), x=gauche, y=haut, w=largeur, h=h)
    except Exception:  # un logo illisible ne doit pas empêcher de remettre l'attestation
        return 0
    return largeur


def couleur_rgb(valeur: str) -> tuple[int, int, int]:
    """« #1b6b45 » → (27, 107, 69) ; vide : le vert de l'organisation."""
    if len(valeur) != 7:
        return VERT
    return int(valeur[1:3], 16), int(valeur[3:5], 16), int(valeur[5:7], 16)


def teinte(couleur: tuple[int, int, int], part: float) -> tuple[int, int, int]:
    """La couleur éclaircie vers le blanc : `part` de blanc (0,9 : un fond très pâle)."""
    r, g, b = (round(c + (255 - c) * part) for c in couleur)
    return r, g, b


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
    identite: Identite = Identite()
    signataire_nom: str = ""
    signataire_fonction: str = ""
    relecteur: str = ""  # le professionnel qui a relu les messages, si son accord est consigné
    verification: str = ""  # l'adresse où vérifier ce numéro ; vide : pas de QR code
    exemple: bool = False


def lignes_participation(participation: dict[str, Any]) -> list[str]:
    """Ce que la coordination a consigné, une ligne par nature d'engagement tenu."""
    lignes = []
    if participation.get("jours"):
        lignes.append(
            "Participation : " + accorde(participation["jours"], "jour", "jours") + " de campagne"
        )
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
    creation = participation.get("creation")
    if creation and creation["missions"]:
        lignes.append(
            "Création de contenus : " + accorde(creation["missions"], "mission", "missions")
        )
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


def qr_png(adresse: str) -> bytes:
    """Le QR code d'une adresse, en PNG noir sur blanc, sans marge (le document en met une)."""
    sortie = BytesIO()
    segno.make(adresse, error="m").save(sortie, kind="png", scale=8, border=0)
    return sortie.getvalue()


def _page_attestation(pdf: Document, a: Attestation) -> None:
    couleur = a.identite.couleur
    pale = teinte(couleur, 0.92)
    pdf.add_page()
    largeur, hauteur = pdf.w, pdf.h

    # Le cadre : un trait épais à la couleur de la campagne, un trait fin à l'intérieur.
    pdf.set_draw_color(*couleur)
    pdf.set_line_width(1.6)
    pdf.rect(8, 8, largeur - 16, hauteur - 16)
    pdf.set_line_width(0.3)
    pdf.rect(11, 11, largeur - 22, hauteur - 22)
    # Un bandeau en haut, où se posent le logo et le nom de l'émetteur.
    pdf.set_fill_color(*pale)
    pdf.rect(11.15, 11.15, largeur - 22.3, 30, style="F")

    gauche = 22
    # À gauche, le logo de la campagne puis le symbole du thème.
    x_logo: float = gauche
    for image in (a.identite.logo, a.identite.theme):
        if image:
            pris = poser_logo(pdf, image, x_logo, 15, 22, 70)
            x_logo += pris + (6 if pris else 0)
    # À droite, la structure qui porte la campagne : son logo, sinon son nom.
    porteur = a.identite.porteur
    pose = porteur is not None and poser_logo(
        pdf, porteur.image, largeur / 2, 14, 13, largeur / 2 - gauche, droite=True
    )
    if not pose:
        pdf.set_xy(largeur / 2, 17)
        pdf.set_font("Liberation", "B", 15)
        pdf.set_text_color(*couleur)
        nom = porteur.nom if porteur and porteur.nom else a.emetteur
        pdf.cell(largeur / 2 - gauche, 8, nom, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_xy(largeur / 2, 29 if porteur else 26)
    pdf.set_font("Liberation", "", 9.5)
    pdf.set_text_color(*DOUX)
    pdf.cell(
        largeur / 2 - gauche, 5, f"Attestation n° {a.numero}", align="R",
        new_x="LMARGIN", new_y="NEXT",
    )  # fmt: skip

    if a.exemple:
        pdf.set_xy(gauche, 44)
        pdf.set_font("Liberation", "B", 10)
        pdf.set_text_color(176, 48, 32)
        pdf.cell(
            largeur - 2 * gauche, 6,
            "EXEMPLE – aperçu de la présentation, sans valeur", align="C",
        )  # fmt: skip

    pdf.set_left_margin(gauche + 8)
    pdf.set_right_margin(gauche + 8)
    pdf.set_y(47)
    pdf.ecrire("ATTESTATION DE PARTICIPATION", 22, gras=True, couleur=couleur, centre=True)
    pdf.ecrire("Bénévolat – campagne de sensibilisation", 10.5, couleur=DOUX, centre=True)
    pdf.ln(3)
    pdf.ecrire(f"{a.emetteur} atteste que", 11.5, centre=True)
    pdf.ecrire(a.benevole, 20, gras=True, couleur=ENCRE, centre=True)
    # Un trait court sous le nom, à la couleur de la campagne.
    y = pdf.get_y() + 1
    pdf.set_draw_color(*couleur)
    pdf.set_line_width(0.6)
    pdf.line(largeur / 2 - 30, y, largeur / 2 + 30, y)
    pdf.ln(3.5)
    lieu = f", à {a.commune}" if a.commune else ""
    quand = periode(a.debut, a.fin)
    pdf.ecrire(
        "a participé comme bénévole à la campagne de sensibilisation "
        f"« {a.campagne} » ({a.reference}){', ' + quand if quand else ''}{lieu}.",
        11.5,
        centre=True,
        interligne=1.35,
    )
    if a.identite.slogan:
        pdf.ecrire(f"« {a.identite.slogan} »", 10.5, gras=True, couleur=couleur, centre=True)

    # Ce que la coordination a consigné, dans un encadré pâle.
    lignes = lignes_participation(a.participation)
    if lignes:
        pdf.ln(3)
        haut = pdf.get_y()
        boite = 5 + 5.3 * (len(lignes) + 1)
        pdf.set_fill_color(*pale)
        pdf.rect(gauche + 30, haut, largeur - 2 * gauche - 60, boite, style="F", round_corners=True)
        pdf.set_y(haut + 2.5)
        pdf.set_left_margin(gauche + 36)
        pdf.ecrire("Engagement consigné par la coordination de la campagne", 9.5, gras=True,
                   couleur=couleur)  # fmt: skip
        for ligne in lignes:
            pdf.ecrire(f"•  {ligne}", 10, interligne=1.5)
        pdf.set_left_margin(gauche + 8)
        pdf.set_y(haut + boite)

    # En bas : la signature à gauche, la vérification à droite.
    bas = hauteur - 56
    pdf.set_left_margin(gauche + 4)
    pdf.set_y(bas)
    fait = f"Fait à {a.commune}, le" if a.commune else "Fait le"
    pdf.ecrire(f"{fait} {date_longue(a.emise_le)}.", 10.5)
    pdf.ln(1)
    pdf.ecrire(f"Pour {a.emetteur},", 10.5)
    if a.signataire_fonction:
        pdf.ecrire(a.signataire_fonction, 10.5, gras=True)
    if a.signataire_nom:
        pdf.ecrire(a.signataire_nom, 10.5)
    pdf.ln(1)
    pdf.ecrire("Signature et cachet :", 9, couleur=DOUX)

    cote = 27
    x_qr = largeur - gauche - 4 - cote
    if a.verification:
        pdf.image(BytesIO(qr_png(a.verification)), x=x_qr, y=bas, w=cote, h=cote)
        texte = 62
        pdf.set_xy(x_qr - texte - 3, bas + 6)
        pdf.set_font("Liberation", "B", 8.5)
        pdf.set_text_color(*couleur)
        pdf.cell(texte, 4.5, "Attestation vérifiable", align="R", new_x="LEFT", new_y="NEXT")
        pdf.set_font("Liberation", "", 7.5)
        pdf.set_text_color(*DOUX)
        pdf.multi_cell(
            texte, 3.4,
            f"Scannez le code, ou ouvrez l'adresse ci-dessous et tapez le numéro {a.numero}.",
            align="R", new_x="LEFT", new_y="NEXT",
        )  # fmt: skip
        pdf.set_x(x_qr - texte - 3)
        pdf.multi_cell(texte, 3.4, a.verification.rsplit("/", 1)[0], align="R")

    # Au milieu, les partenaires qui ont donné leur accord écrit : deux par ligne, deux lignes.
    partenaires = a.identite.partenaires[:4]
    if partenaires:
        colonne, case, ecart = 106.0, 33.0, 4.0
        pdf.set_xy(colonne, bas)
        pdf.set_font("Liberation", "B", 8.5)
        pdf.set_text_color(*DOUX)
        pdf.cell(2 * case + ecart, 4.5, "En partenariat avec", align="C")
        for rang, logo_ in enumerate(partenaires):
            rangee, place = divmod(rang, 2)
            seul = rang == len(partenaires) - 1 and place == 0
            x = colonne + (case + ecart) / 2 * seul + place * (case + ecart)
            y = bas + 7 + rangee * 14
            if not poser_logo(pdf, logo_.image, x, y, 11, case) and logo_.nom:
                pdf.set_xy(x, y + 3)
                pdf.set_font("Liberation", "B", 8.5)
                pdf.set_text_color(*ENCRE)
                pdf.cell(case, 5, logo_.nom, align="C")

    pdf.set_left_margin(gauche + 4)
    pdf.set_y(hauteur - 23)
    mentions = [
        "Les présences et les heures sont déclarées par la coordination de la campagne. Cette "
        "attestation reconnaît un engagement bénévole ; elle ne vaut ni contrat ni diplôme."
    ]
    if a.relecteur:
        mentions.append(f"Messages de la campagne relus et validés par : {a.relecteur}.")
    pdf.ecrire(" ".join(mentions), 7.5, couleur=DOUX, centre=True, interligne=1.3)
    pdf.set_margins(MARGE, MARGE, MARGE)


def attestations_pdf(attestations: Sequence[Attestation], titre: str) -> bytes:
    """Une ou plusieurs attestations, une page chacune (pour les imprimer en lot)."""
    premiere = attestations[0]
    pdf = Document(premiere.emetteur, "", paysage=True)
    pdf.set_title(titre)
    pdf.set_auto_page_break(False)
    for a in attestations:
        _page_attestation(pdf, a)
    return bytes(pdf.output())


def attestation_pdf(a: Attestation) -> bytes:
    return attestations_pdf([a], f"Attestation de participation {a.numero}")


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


# --- Rapport de campagne -----------------------------------------------------------------------


@dataclass(frozen=True)
class Rapport:
    """Tout ce que le rapport reprend, déjà projeté (campagnes.vues, campagnes.bilans…) : des
    textes, des nombres, des libellés. Aucune fiche de bénévole."""

    emetteur: str
    campagne: dict[str, Any]
    bilan: dict[str, Any]
    actions: Sequence[dict[str, Any]]
    risques: Sequence[dict[str, Any]]
    indicateurs: dict[str, Any]
    editee_le: date
    # Rubriques ajoutées par les moyens de la campagne (budget, partenariats), si elles existent.
    annexes: Sequence[tuple[str, Sequence[str], Sequence[Sequence[str]], Sequence[float]]] = ()


def _jour(valeur: date | str | None) -> str:
    if not valeur:
        return ""
    return date_longue(valeur if isinstance(valeur, date) else date.fromisoformat(valeur[:10]))


def _milliers(valeur: int | float | None) -> str:
    if valeur is None:
        return "–"
    return f"{valeur:,.0f}".replace(",", " ")


def _somme(cumul: dict[str, Any]) -> str:
    """Un total du bilan tel qu'il peut se dire : exact, « au moins N », ou non mesuré."""
    if cumul["exact"] and cumul["valeur"] is not None:
        return _milliers(cumul["valeur"])
    if cumul["parts"] == 0 or cumul["parts"] == cumul["non_mesures"]:
        return "Non mesuré"
    if cumul["minimum_connu"] > 0:
        return f"au moins {_milliers(cumul['minimum_connu'])}"
    return f"moins de {5 * max(cumul['petits'], 1)}"


def _section(pdf: Document, titre: str) -> None:
    # Un titre ne reste pas seul en bas de page : il passe à la suivante avec son tableau.
    if pdf.get_y() > pdf.h - 62:
        pdf.add_page()
    else:
        pdf.ln(5)
    pdf.ecrire(titre, 13, gras=True, couleur=VERT)
    pdf.ln(1)


def _cellule(cellule: dict[str, Any] | None) -> str:
    """Une valeur d'indicateur : le nombre écrit à la française, ou ce qui peut s'en dire."""
    if not cellule:
        return ""
    return _milliers(cellule["valeur"]) if cellule["valeur"] is not None else cellule["affichage"]


def _lignes(
    pdf: Document,
    entetes: Sequence[str],
    lignes: Sequence[Sequence[str]],
    largeurs: Sequence[float],
    droite: Sequence[int] = (),
) -> None:
    """Un tableau sur toute la largeur ; `droite` : les colonnes de nombres."""
    pdf.set_font("Liberation", "", 9)
    pdf.set_text_color(*ENCRE)
    pdf.set_draw_color(205, 212, 208)
    pdf.set_line_width(0.2)
    with pdf.table(
        col_widths=tuple(largeurs),
        text_align=tuple("RIGHT" if i in droite else "LEFT" for i in range(len(entetes))),
        headings_style=FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=VERT),
        borders_layout="HORIZONTAL_LINES",
        line_height=4.6,
        padding=(1.3, 1.2),
    ) as tableau:
        entete = tableau.row()
        for titre in entetes:
            entete.cell(titre)
        for ligne in lignes:
            rangee = tableau.row()
            for cellule in ligne:
                rangee.cell(cellule)


def _definitions(pdf: Document, paires: Sequence[tuple[str, str]]) -> None:
    """« Libellé : valeur », une ligne par élément renseigné."""
    for libelle, valeur in paires:
        if not valeur:
            continue
        pdf.set_font("Liberation", "B", 10)
        pdf.set_text_color(*DOUX)
        pdf.cell(46, 5.4, libelle)
        pdf.set_font("Liberation", "", 10)
        pdf.set_text_color(*ENCRE)
        pdf.multi_cell(0, 5.4, valeur, new_x="LMARGIN", new_y="NEXT")


def _fait(bilan: dict[str, Any]) -> list[tuple[str, str]]:
    """Ce qui a été fait, en une ligne par mesure."""
    missions = {
        genre: {m["statut"]: m["nombre"] for m in etats}
        for genre, etats in bilan["missions"].items()
    }
    terrain = bilan["activites"]
    lignes = [
        ("Séances de terrain tenues", f"{terrain['realisees']} sur {terrain['nombre']}"),
        ("Participations prévues", _milliers(terrain["participations_prevues"])),
        ("Participations observées", _somme(terrain["participations_observees"])),
    ]
    if bilan.get("formations"):
        formations = bilan["formations"]
        lignes += [
            ("Formations tenues", f"{formations['realisees']} sur {formations['nombre']}"),
            ("Bénévoles formés", _milliers(formations["benevoles_formes"])),
        ]
    if (bilan.get("creations") or {}).get("nombre"):
        creations = bilan["creations"]
        lignes.append(
            ("Créations de contenu", f"{creations['realisees']} sur {creations['nombre']}")
        )
    if bilan.get("directs"):
        directs = bilan["directs"]
        lignes.append(("Directs en ligne tenus", f"{directs['realisees']} sur {directs['nombre']}"))
        if directs["nombre"]:
            lignes.append(
                ("Vues ou participations aux directs", _somme(directs["participations_observees"]))
            )
    if bilan.get("contenus"):
        contenus = bilan["contenus"]
        lignes.append(("Contenus publiés", f"{contenus['publies']} sur {contenus['nombre']}"))
    physiques, digitales = missions.get("physique", {}), missions.get("digitale", {})
    lignes += [
        ("Bénévoles avec au moins une mission", _milliers(bilan["benevoles_mobilises"])),
        ("Missions réalisées (terrain, formations)", _milliers(physiques.get("realisee", 0))),
        ("Heures déclarées par la coordination", nombre(bilan["heures_declarees"])),
        (
            "Missions digitales choisies",
            _milliers(sum(n for s, n in digitales.items() if s != "annulee")),
        ),
    ]
    return lignes


def annexes_moyens(
    argent: dict[str, Any],
) -> list[tuple[str, Sequence[str], Sequence[Sequence[str]], Sequence[float]]]:
    """Le budget et les partenariats du rapport, s'il y en a (campagnes.moyens.tableau)."""
    annexes: list[tuple[str, Sequence[str], Sequence[Sequence[str]], Sequence[float]]] = []
    postes = argent["budget"]["lignes"]
    if postes:
        totaux = argent["budget"]["totaux"]
        annexes.append(
            (
                "Budget (FCFA)",
                ("Poste", "Catégorie", "Prévu", "Engagé", "Payé"),
                [
                    *(
                        (
                            ligne["poste"],
                            ligne["libelle_categorie"],
                            _milliers(ligne["prevu"]),
                            _milliers(ligne["engage"]),
                            _milliers(ligne["paye"]),
                        )
                        for ligne in postes
                    ),
                    (
                        "Total",
                        "",
                        _milliers(totaux["prevu"]),
                        _milliers(totaux["engage"]),
                        _milliers(totaux["paye"]),
                    ),
                ],
                (62, 44, 24, 24, 24),
            )
        )
        cout = argent["financement"]["cout_par_participation"]
        if cout["valeur"] is not None:
            annexes.append(
                (
                    "Coût (FCFA)",
                    ("Ce qui est mesuré", "Montant"),
                    [
                        (
                            "Payé par participation relevée sur le terrain",
                            ("" if cout["exact"] else "au plus ") + _milliers(cout["valeur"]),
                        )
                    ],
                    (134, 44),
                )
            )
    soutiens = argent["partenariats"]["lignes"]
    if soutiens:
        annexes.append(
            (
                "Partenariats (FCFA)",
                ("Structure", "Soutien", "Promis", "Reçu", "Suivi", "Contrepartie"),
                [
                    (
                        p["structure"],
                        f"{p['libelle_nature']} : {p['objet']}",
                        _milliers(p["montant_promis"]),
                        _milliers(p["montant_recu"]),
                        p["libelle_statut"],
                        (p["contrepartie"] + (" (rendue)" if p["contrepartie_rendue"] else ""))
                        if p["contrepartie"]
                        else "",
                    )
                    for p in soutiens
                ],
                (34, 52, 20, 20, 18, 34),
            )
        )
    return annexes


def rapport_pdf(r: Rapport) -> bytes:
    c = r.campagne
    pdf = Document(
        r.emetteur,
        f"{r.emetteur} – {c['nom']} ({c['reference']}) – rapport édité le "
        f"{date_longue(r.editee_le)}",
    )
    pdf.set_title(f"Rapport de campagne – {c['nom']}")
    pdf.add_page()
    pdf.marque(r.emetteur, f"{c['reference']} · {c['libelle_cycle']}")
    pdf.ecrire("Rapport de campagne", 11, couleur=DOUX)
    pdf.ecrire(c["nom"], 20, gras=True, couleur=VERT)
    quand = periode(
        date.fromisoformat(str(c["debut_le"])) if c["debut_le"] else None,
        date.fromisoformat(str(c["fin_le"])) if c["fin_le"] else None,
    )
    pdf.ecrire(" · ".join(x for x in (c["theme"], quand, c["commune"]) if x), 10, couleur=DOUX)

    _section(pdf, "Cadrage")
    _definitions(
        pdf,
        [
            ("Public visé", c["public"]),
            ("Objectif", c["objectif"]),
            ("Changement attendu", c["changement"]),
            ("Lieux", c["lieux"]),
            ("Canaux", ", ".join(c["canaux"])),
            ("Langues", c["langues"]),
            ("Situation de départ", c["constat"]),
            ("Sources", c["sources_constat"]),
            (
                "Validations",
                " ; ".join(
                    x
                    for x in (
                        "direction" if c.get("validation_direction") else "",
                        f"relecture par {c['relecteur_clinique']}"
                        if c.get("validation_medicale") and c.get("relecteur_clinique")
                        else "",
                        "structure" if c.get("validation_structure") else "",
                        c.get("reference_validations", ""),
                    )
                    if x
                ),
            ),
        ],
    )

    _section(pdf, "Ce qui a été fait")
    if r.bilan.get("fige_le"):
        pdf.ecrire(
            f"Bilan figé le {_jour(str(r.bilan['fige_le']))}, avant l'effacement des données "
            "nominatives.",
            9,
            couleur=DOUX,
        )
    _lignes(pdf, ("Mesure", "Valeur"), _fait(r.bilan), (120, 58), droite=(1,))
    digital = [
        (
            f"{ligne['nom_reseau']} – {ligne['nom_format']}",
            ligne["libelle"],
            _milliers(ligne["cible"]) if ligne["cible"] is not None else "–",
            _somme(ligne["declare"]),
            _somme(ligne["relu"]),
        )
        for ligne in r.bilan["digital"]["lignes"]
        if ligne["declare"]["parts"] or ligne["cible"] is not None
    ]
    if digital:
        pdf.ln(3)
        _lignes(
            pdf,
            ("Réseau et format", "Compteur", "Cible", "Déclaré", "Relu"),
            digital,
            (50, 48, 24, 28, 28),
            droite=(2, 3, 4),
        )
    pdf.ln(2)
    pdf.ecrire(r.bilan["lecture"], 8.5, couleur=DOUX)

    if r.indicateurs["indicateurs"]:
        _section(pdf, "Indicateurs")
        _lignes(
            pdf,
            ("Code", "Indicateur", "Cible", "Total", "Atteint"),
            [
                (
                    i["code"],
                    i["libelle"],
                    _milliers(i["cible"]) if i["cible"] is not None else "–",
                    _cellule(i["total"]),
                    f"{i['atteint']} %" if i["atteint"] is not None else "–",
                )
                for i in r.indicateurs["indicateurs"]
            ],
            (14, 92, 24, 28, 20),
            droite=(2, 3, 4),
        )
        # Les semaines où quelque chose a été compté, dix par tableau.
        remplies = sorted({int(n) for i in r.indicateurs["indicateurs"] for n in i["valeurs"]})
        for debut in range(0, len(remplies), 10):
            lot = remplies[debut : debut + 10]
            pdf.ln(3)
            _lignes(
                pdf,
                ("Code", *("Avant" if n == 0 else f"S{n}" for n in lot)),
                [
                    (i["code"], *(_cellule(i["valeurs"].get(str(n))) for n in lot))
                    for i in r.indicateurs["indicateurs"]
                ],
                (16, *(162 / len(lot) for _ in lot)),
                droite=tuple(range(1, len(lot) + 1)),
            )
        pdf.ln(2)
        pdf.ecrire(r.indicateurs["regle"], 8.5, couleur=DOUX)

    if r.actions:
        _section(pdf, "Plan d'action")
        faites = sum(1 for a in r.actions if a["statut"] == "faite")
        pdf.ecrire(
            f"{accorde(faites, 'action faite', 'actions faites')} sur {len(r.actions)}.",
            9,
            couleur=DOUX,
        )
        _lignes(
            pdf,
            ("Étape", "Action", "Responsable", "Échéance", "État", "Preuve ou blocage"),
            [
                (
                    a["libelle_phase"],
                    a["titre"],
                    a["responsable"],
                    a["echeance"].strftime("%d/%m/%Y") if a["echeance"] else "",
                    a["libelle_statut"],
                    a["preuve"] or a["blocage"],
                )
                for a in r.actions
            ],
            (26, 56, 24, 19, 17, 36),
        )

    if r.risques:
        _section(pdf, "Risques")
        _lignes(
            pdf,
            ("Risque", "Probabilité", "Gravité", "Parade", "Suivi"),
            [
                (
                    x["titre"],
                    x["libelle_probabilite"],
                    x["libelle_gravite"],
                    x["parade"],
                    x["libelle_statut"],
                )
                for x in r.risques
            ],
            (52, 20, 18, 60, 28),
        )

    for titre, entetes, lignes, largeurs in r.annexes:
        _section(pdf, titre)
        _lignes(pdf, entetes, lignes, largeurs)

    avis = r.bilan.get("avis")
    if avis and avis["reponses"]:
        _section(pdf, "Avis des bénévoles")
        pdf.ecrire(
            f"{avis['reponses']} avis reçus, comptés sans nom. Part des réponses « Plutôt oui » "
            "et « Tout à fait » :",
            10,
        )
        for question in avis["questions"]:
            pdf.ecrire(f"–  {question['favorables']} % : {question['libelle']}", 10)

    if c["lecons"] or c["suites"]:
        _section(pdf, "Évaluation")
        _definitions(pdf, [("Ce que l'on retient", c["lecons"]), ("Suites à donner", c["suites"])])

    pdf.ln(6)
    pdf.ecrire(
        "Ce rapport ne contient aucune fiche de bénévole ni aucune information de santé. Les "
        "personnes touchées n'y sont que des nombres ; un nombre de 0 à 4 s'écrit « moins de 5 ».",
        8.5,
        couleur=DOUX,
    )
    return bytes(pdf.output())
