"""Le fichier Excel à remplir, avec les rayons et les postes de la boutique du moment."""

from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from boutique.import_catalogue.colonnes import (
    CATEGORIES,
    COLONNES,
    COULEURS,
    FEUILLE,
    LIGNES_MODELE,
    OUI_NON,
    VENDU_TEL_QUEL,
)
from boutique.metiers import GENRES

VIOLET = "4B2E83"
_TITRE = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
_FIN = Side(style="thin", color="D9D6E3")
_CADRE = Border(left=_FIN, right=_FIN, top=_FIN, bottom=_FIN)
HAUTEUR_LIGNE = 60  # points : de la place pour une photo

EXEMPLES: list[dict[str, Any]] = [
    {
        "nom": "Tunique Aïcha",
        "prix": 15000,
        "cout": 9000,
        "couleur": "Bleu roi",
        "tailles": "S, M, L, XL",
        "stock": "5, 10, 8, 3",
        "photos": "(photo collée ici)",
        "resume": "Tunique col V, deux poches.",
        "fabrication": VENDU_TEL_QUEL,
        "personnalisable": "oui",
        "genre": "Femme",
        "manches": "Courtes",
        "metiers": "Infirmier, Sage-femme",
    },
    {
        "nom": "Tunique Aïcha",
        "couleur": "Bordeaux",
        "tailles": "S, M, L, XL",
        "stock": "2, 4, 4, 0",
        "photos": "tunique-bordeaux.jpg",
    },
    {
        "nom": "Tunique Aïcha",
        "prix": 17000,
        "couleur": "Bordeaux",
        "tailles": "XXL",
        "stock": "2",
    },
    {
        "nom": "Tensiomètre de bras",
        "prix": 22500,
        "stock": "12",
        "photos": "https://exemple.com/tensiometre.jpg",
        "resume": "Avec brassard adulte et housse.",
        "fabrication": VENDU_TEL_QUEL,
    },
]

CONSEILS = [
    "1. Remplissez la feuille « Articles », une ligne par article. Seuls le nom, le rayon et le "
    "prix sont obligatoires.",
    "2. Un article en plusieurs couleurs : une ligne par couleur, avec exactement le même nom. "
    "Le reste ne se remplit que sur la première ligne.",
    "3. Photos : copiez la photo et collez-la sur la ligne de l'article. Réduisez-la pour qu'elle "
    "tienne dans sa ligne. Vous pouvez en coller plusieurs côte à côte (8 par article).",
    "4. Si vos photos sont déjà sur l'ordinateur, vous pouvez écrire le nom du fichier "
    "(blouse.jpg) dans la colonne Photos. La boutique vous demandera ces photos à l'import. "
    "Un lien https:// marche aussi.",
    "5. Dans la gestion de Bibou, ouvrez Produits, puis « Importer depuis Excel ». Vous verrez "
    "tout ce qui va changer avant d'enregistrer.",
    "6. Vous pouvez importer le fichier autant de fois que vous voulez. Un article déjà en "
    "boutique est reconnu à son nom : une case vide ne change rien, et rien n'est supprimé.",
    "7. Le stock ne se remplit qu'une fois. Ensuite, il se corrige dans Gestion, Stock.",
]


def construire(rayons: list[str], postes: list[str]) -> bytes:
    classeur = Workbook()
    articles: Any = classeur.active
    articles.title = FEUILLE
    _titres(articles)
    centre = Alignment(vertical="center", wrap_text=True)
    textes = {"couleur", "tailles", "stock", "photos"}  # sinon Excel change « 36,37 » en nombre
    for n in range(2, LIGNES_MODELE + 2):
        articles.row_dimensions[n].height = HAUTEUR_LIGNE
        for r, colonne in enumerate(COLONNES, start=1):
            cellule = articles.cell(n, r)
            cellule.alignment = centre
            cellule.border = _CADRE
            if colonne.cle in textes:
                cellule.number_format = "@"
            elif colonne.cle.startswith(("prix", "cout")):
                cellule.number_format = "#,##0"
    articles.freeze_panes = "B2"

    listes: Any = classeur.create_sheet("Listes")
    choix = {
        "rayon": rayons,
        "couleur": list(COULEURS),
        "fabrication": [VENDU_TEL_QUEL, *postes],
        "genre": list(GENRES.values()),
        "manches": ["Courtes", "Longues"],
        "categorie": list(CATEGORIES.values()),
        "personnalisable": list(OUI_NON),
        "nouveaute": list(OUI_NON),
        "en_ligne": list(OUI_NON),
    }
    for r, (cle, valeurs) in enumerate(choix.items(), start=1):
        lettre = get_column_letter(r)
        listes.cell(1, r, cle)
        for n, valeur in enumerate(valeurs, start=2):
            listes.cell(n, r, valeur)
        choix_plage = f"Listes!${lettre}$2:${lettre}${len(valeurs) + 1}"
        _valider(articles, cle, choix_plage if valeurs else None)
    listes.sheet_state = "hidden"
    for colonne in COLONNES:
        if colonne.cle not in choix:
            _valider(articles, colonne.cle, None)

    exemple: Any = classeur.create_sheet("Exemple")
    _titres(exemple)
    cles = [c.cle for c in COLONNES]
    for n, valeurs_exemple in enumerate(EXEMPLES, start=2):
        for cle, valeur in valeurs_exemple.items():
            exemple.cell(n, cles.index(cle) + 1, valeur).alignment = centre
    for n, rang_rayon in ((2, 1), (5, len(rayons) - 1)):
        if rayons:
            rayon = rayons[max(min(rang_rayon, len(rayons) - 1), 0)]
            exemple.cell(n, cles.index("rayon") + 1, rayon).alignment = centre
    exemple.freeze_panes = "B2"

    _mode_d_emploi(classeur.create_sheet("Mode d'emploi"))
    sortie = BytesIO()
    classeur.save(sortie)
    return sortie.getvalue()


def _titres(feuille: Any) -> None:
    for r, colonne in enumerate(COLONNES, start=1):
        cellule = feuille.cell(1, r, colonne.titre + (" *" if colonne.obligatoire else ""))
        cellule.font = _TITRE
        cellule.fill = PatternFill("solid", fgColor=VIOLET if colonne.obligatoire else "7A6A9E")
        cellule.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        feuille.column_dimensions[get_column_letter(r)].width = colonne.largeur
    feuille.row_dimensions[1].height = 32


def _valider(feuille: Any, cle: str, plage: str | None) -> None:
    """Bulle d'aide sur la case choisie, et liste déroulante si la colonne en a une."""
    rang = next(r for r, c in enumerate(COLONNES, start=1) if c.cle == cle)
    colonne = COLONNES[rang - 1]
    regle = DataValidation(type="list" if plage else None, formula1=plage, allow_blank=True)
    # Une autre couleur que celles de la liste reste permise.
    regle.showErrorMessage = plage is not None and cle != "couleur"
    regle.errorTitle = colonne.titre
    regle.error = "Choisissez dans la liste."
    regle.showInputMessage = True
    regle.promptTitle = colonne.titre
    regle.prompt = colonne.aide[:250]
    lettre = get_column_letter(rang)
    regle.add(f"{lettre}2:{lettre}{LIGNES_MODELE + 1}")
    feuille.add_data_validation(regle)


def _mode_d_emploi(feuille: Any) -> None:
    feuille.column_dimensions["A"].width = 24
    feuille.column_dimensions["B"].width = 96
    feuille.cell(1, 1, "Remplir la boutique Bibou").font = Font(size=16, bold=True, color=VIOLET)
    n = 3
    for conseil in CONSEILS:
        feuille.merge_cells(start_row=n, start_column=1, end_row=n, end_column=2)
        feuille.cell(n, 1, conseil).alignment = Alignment(wrap_text=True, vertical="top")
        feuille.row_dimensions[n].height = 34
        n += 1
    n += 1
    for colonne in COLONNES:
        titre = colonne.titre + (" (obligatoire)" if colonne.obligatoire else "")
        feuille.cell(n, 1, titre).font = Font(bold=True)
        feuille.cell(n, 1).alignment = Alignment(vertical="top", wrap_text=True)
        feuille.cell(n, 2, colonne.aide).alignment = Alignment(wrap_text=True, vertical="top")
        feuille.row_dimensions[n].height = 34 if len(colonne.aide) > 95 else 18
        n += 1
