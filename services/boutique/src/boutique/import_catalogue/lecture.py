"""Lecture du fichier rempli par l'équipe : ses lignes en texte, et les photos collées dedans.

Une photo appartient à la ligne où se trouve son milieu : posée un peu de travers, elle déborde
souvent sur la ligne voisine. Les images « placées dans la cellule » (Excel récent), qu'openpyxl
ne lit pas, sont cherchées dans le fichier lui-même.
"""

import csv
import posixpath
import warnings
import zipfile
from dataclasses import dataclass, field
from io import BytesIO, StringIO
from typing import Any
from xml.etree import ElementTree

from openpyxl import load_workbook

from boutique.import_catalogue.colonnes import (
    FEUILLE,
    LIGNES_MAX,
    cle_du_titre,
    normaliser,
)

POIDS_DECOMPRESSE_MAX = 300 * 1024 * 1024
POIDS_XML_MAX = 60 * 1024 * 1024
PHOTOS_MAX = 400
EMU_PAR_POINT = 12700
HAUTEUR_PAR_DEFAUT = 15.0  # points
LIGNES_TITRES = 10  # la ligne des titres est cherchée dans les premières lignes


class FichierRefuse(ValueError):
    """Le fichier ne peut pas être lu ; le message s'adresse à l'équipe."""


@dataclass
class Ligne:
    numero: int  # celui que montre Excel
    valeurs: dict[str, str] = field(default_factory=dict)
    photos: list[bytes] = field(default_factory=list)


@dataclass
class Contenu:
    lignes: list[Ligne]
    alertes: list[str] = field(default_factory=list)


def lire(contenu: bytes, nom: str) -> Contenu:
    if contenu.startswith(b"PK"):
        return _lire_excel(contenu)
    if contenu.startswith(b"\xd0\xcf\x11\xe0") or nom.lower().endswith(
        (".xls", ".ods", ".numbers")
    ):
        raise FichierRefuse(
            "Ce format n'est pas lu : dans Excel, choisissez « Enregistrer sous », puis "
            "« Classeur Excel (.xlsx) »"
        )
    return _lire_csv(contenu)


def _texte(valeur: object) -> str:
    if valeur is None:
        return ""
    if isinstance(valeur, bool):
        return "oui" if valeur else "non"
    if isinstance(valeur, float) and valeur.is_integer():
        return str(int(valeur))
    return str(valeur).strip()


def _assembler(grille: dict[int, dict[int, str]]) -> tuple[int, list[Ligne]]:
    """Numéro de la ligne des titres, puis les lignes remplies en dessous."""
    for numero in sorted(grille)[:LIGNES_TITRES]:
        colonnes: dict[int, str] = {}
        for rang, texte in sorted(grille[numero].items()):
            cle = cle_du_titre(texte)
            if cle and cle not in colonnes.values():
                colonnes[rang] = cle
        if "nom" in colonnes.values() and len(colonnes) >= 2:
            break
    else:
        raise FichierRefuse(
            "La ligne des titres (Nom, Rayon, Prix…) est introuvable : partez du modèle à "
            "télécharger, sans changer ses titres"
        )
    lignes = []
    for n in sorted(grille):
        if n <= numero:
            continue
        valeurs = {colonnes[r]: t for r, t in grille[n].items() if r in colonnes and t}
        if valeurs:
            lignes.append(Ligne(n, valeurs))
    if len(lignes) > LIGNES_MAX:
        raise FichierRefuse(f"{LIGNES_MAX} lignes au plus par fichier : faites-en plusieurs")
    return numero, lignes


# --- CSV -----------------------------------------------------------------------------------------


def _lire_csv(contenu: bytes) -> Contenu:
    if b"\x00" in contenu:
        raise FichierRefuse("Ce fichier n'est ni un fichier Excel (.xlsx) ni un fichier CSV")
    try:
        texte = contenu.decode("utf-8-sig")
    except UnicodeDecodeError:
        texte = contenu.decode("cp1252", errors="replace")  # « CSV » d'un Excel français
    premiere = texte.split("\n", 1)[0]
    separateur = max(";,\t", key=premiere.count)
    try:
        rangees = list(csv.reader(StringIO(texte, newline=""), delimiter=separateur))
    except csv.Error as exc:
        raise FichierRefuse("Ce fichier CSV ne peut pas être lu") from exc
    grille = {
        n: {r: t.strip() for r, t in enumerate(rangee)} for n, rangee in enumerate(rangees, start=1)
    }
    return Contenu(_assembler(grille)[1])


# --- Excel ---------------------------------------------------------------------------------------


def _lire_excel(contenu: bytes) -> Contenu:
    try:
        with zipfile.ZipFile(BytesIO(contenu)) as archive:
            membres = archive.infolist()
            xml = sum(m.file_size for m in membres if m.filename.endswith((".xml", ".rels")))
            if sum(m.file_size for m in membres) > POIDS_DECOMPRESSE_MAX or xml > POIDS_XML_MAX:
                raise FichierRefuse("Ce fichier est trop lourd : faites-en plusieurs")
            with warnings.catch_warnings():  # listes déroulantes, formats qu'openpyxl ignore
                warnings.simplefilter("ignore")
                classeur = load_workbook(BytesIO(contenu), data_only=True)
            feuille = _choisir_feuille(classeur)
            grille: dict[int, dict[int, str]] = {}
            liens: dict[tuple[int, int], str] = {}
            for (n, r), cellule in feuille._cells.items():
                if cellule.value is not None:
                    grille.setdefault(n, {})[r] = _texte(cellule.value)
                if cellule.hyperlink is not None and cellule.hyperlink.target:
                    liens[(n, r)] = str(cellule.hyperlink.target)
            titres, lignes = _assembler(grille)
            posees = _images_posees(feuille)
            alertes = []
            try:
                posees += _images_dans_les_cellules(archive, feuille.title)
            except (LookupError, ValueError, StopIteration, ElementTree.ParseError):
                # Forme inconnue de cette partie facultative : le reste du fichier est bon.
                alertes.append(
                    "Les photos placées dans les cellules n'ont pas pu être lues : collez-les "
                    "par-dessus la feuille"
                )
    except FichierRefuse:
        raise
    except Exception as exc:  # fichier abîmé ou protégé : openpyxl lève des erreurs variées
        raise FichierRefuse(
            "Ce fichier Excel ne peut pas être ouvert : enregistrez-le de nouveau dans Excel, sans "
            "mot de passe"
        ) from exc
    if len(posees) > PHOTOS_MAX:
        raise FichierRefuse(f"{PHOTOS_MAX} photos au plus par fichier : faites-en plusieurs")
    _suivre_les_liens(lignes, liens, grille[titres])
    return Contenu(lignes, alertes + _ranger_les_photos(lignes, posees))


def _choisir_feuille(classeur: Any) -> Any:
    feuilles = classeur.worksheets
    if not feuilles:
        raise FichierRefuse("Ce fichier Excel est vide")
    voulue = normaliser(FEUILLE)
    return next((f for f in feuilles if normaliser(f.title) == voulue), feuilles[0])


def _suivre_les_liens(
    lignes: list[Ligne], liens: dict[tuple[int, int], str], titres: dict[int, str]
) -> None:
    """Un lien posé sur un texte (« photo ») dans la colonne Photos : c'est l'adresse qui sert."""
    rang = next((r for r, t in titres.items() if cle_du_titre(t) == "photos"), None)
    for ligne in lignes:
        cible = liens.get((ligne.numero, rang)) if rang is not None else None
        texte = ligne.valeurs.get("photos", "")
        if cible and cible.startswith("https://") and "http" not in texte:
            ligne.valeurs["photos"] = cible


def _ranger_les_photos(lignes: list[Ligne], posees: list[tuple[int, bytes]]) -> list[str]:
    par_numero = {ligne.numero: ligne for ligne in lignes}
    perdues: dict[int, int] = {}
    for numero, image in posees:
        if numero in par_numero:
            par_numero[numero].photos.append(image)
        else:
            perdues[numero] = perdues.get(numero, 0) + 1
    return [
        f"Ligne {n} : {'une photo est posée' if k == 1 else f'{k} photos sont posées'} sur une "
        "ligne sans article. Déplacez-la sur la ligne de son article."
        for n, k in sorted(perdues.items())
    ]


def _images_posees(feuille: Any) -> list[tuple[int, bytes]]:
    """Images collées par-dessus les cellules, de gauche à droite dans chaque ligne."""
    par_defaut = feuille.sheet_format.defaultRowHeight or HAUTEUR_PAR_DEFAUT

    def hauteur(rang: int) -> int:  # rang à partir de 0, en EMU
        dimension = feuille.row_dimensions.get(rang + 1)
        points = dimension.height if dimension is not None and dimension.height else par_defaut
        return max(int(points * EMU_PAR_POINT), 1)

    trouvees = []
    for image in feuille._images:
        ancre = image.anchor
        depart = getattr(ancre, "_from", None)
        if depart is None:
            continue
        rang, reste = depart.row, min(depart.rowOff, hauteur(depart.row))
        fin = getattr(ancre, "to", None)
        if fin is not None:
            entre = sum(hauteur(r) for r in range(rang, min(fin.row, rang + 2000)))
            haut = entre + fin.rowOff - reste
        else:
            haut = ancre.ext.height if ancre.ext is not None else 0
        reste += max(haut, 0) // 2
        while reste > hauteur(rang):
            reste -= hauteur(rang)
            rang += 1
        trouvees.append((rang + 1, depart.col, depart.colOff, image._data()))
    trouvees.sort(key=lambda t: t[:3])
    return [(ligne, donnees) for ligne, _, _, donnees in trouvees]


_NS = {
    "p": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "d": "http://schemas.microsoft.com/office/spreadsheetml/2017/richdata",
    "d1": "http://schemas.microsoft.com/office/spreadsheetml/2022/richvaluerel",
}
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _relations(archive: zipfile.ZipFile, partie: str) -> dict[str, str]:
    dossier, fichier = posixpath.split(partie)
    nom = f"{dossier}/_rels/{fichier}.rels"
    if nom not in archive.namelist():
        nom = f"/{nom}"  # certains logiciels écrivent le nom avec une barre devant
    racine = ElementTree.fromstring(archive.read(nom))
    return {  # une cible absolue (« /xl/media/… ») remplace le dossier dans posixpath.join
        r.attrib["Id"]: posixpath.normpath(posixpath.join(dossier, r.attrib["Target"])).lstrip("/")
        for r in racine
        if r.attrib.get("TargetMode") != "External"
    }


def _images_dans_les_cellules(archive: zipfile.ZipFile, titre: str) -> list[tuple[int, bytes]]:
    """Images « placées dans la cellule » : la cellule renvoie à une valeur enrichie, qui renvoie
    au fichier de l'image (metadata.xml, puis richData/)."""
    noms = set(archive.namelist())
    rel = "xl/richData/richValueRel.xml"
    if not {"xl/metadata.xml", rel, "xl/richData/rdrichvalue.xml"} <= noms:
        return []

    def lire_xml(nom: str) -> ElementTree.Element:
        return ElementTree.fromstring(archive.read(nom))

    fichiers = _relations(archive, rel)
    cibles = [
        fichiers.get(r.attrib.get(f"{_R}id", ""), "") for r in lire_xml(rel).findall("d1:rel", _NS)
    ]
    structures = [
        [k.attrib.get("n", "") for k in s.findall("d:k", _NS)]
        for s in lire_xml("xl/richData/rdrichvaluestructure.xml").findall("d:s", _NS)
    ]
    valeurs: list[str] = []  # fichier de l'image de chaque valeur enrichie, ou vide
    for rv in lire_xml("xl/richData/rdrichvalue.xml").findall("d:rv", _NS):
        cles = structures[int(rv.attrib.get("s", 0))]
        champs = dict(zip(cles, [v.text or "" for v in rv.findall("d:v", _NS)], strict=False))
        rang = champs.get("_rvRel:LocalImageIdentifier", "")
        valeurs.append(cibles[int(rang)] if rang.isdigit() and int(rang) < len(cibles) else "")

    metadonnees = lire_xml("xl/metadata.xml")
    types = [
        t.attrib.get("name") for t in metadonnees.findall("p:metadataTypes/p:metadataType", _NS)
    ]
    enrichies = [
        next((int(e.attrib["i"]) for e in bk.iter(f"{{{_NS['d']}}}rvb")), -1)
        for bk in metadonnees.findall("p:futureMetadata[@name='XLRICHVALUE']/p:bk", _NS)
    ]
    par_vm: list[str] = []
    for bk in metadonnees.findall("p:valueMetadata/p:bk", _NS):
        image = ""
        for rc in bk.findall("p:rc", _NS):
            t, v = int(rc.attrib["t"]) - 1, int(rc.attrib["v"])
            if types[t] == "XLRICHVALUE" and v < len(enrichies) and enrichies[v] >= 0:
                image = valeurs[enrichies[v]]
        par_vm.append(image)

    classeur = lire_xml("xl/workbook.xml")
    identifiant = next(
        f.attrib[f"{_R}id"]
        for f in classeur.findall("p:sheets/p:sheet", _NS)
        if f.attrib["name"] == titre
    )
    feuille = lire_xml(_relations(archive, "xl/workbook.xml")[identifiant])
    trouvees = []
    for ligne in feuille.findall("p:sheetData/p:row", _NS):
        for cellule in ligne.findall("p:c", _NS):
            vm = int(cellule.attrib.get("vm", 0))
            if 0 < vm <= len(par_vm) and par_vm[vm - 1] in noms:
                numero = int("".join(c for c in cellule.attrib["r"] if c.isdigit()))
                trouvees.append((numero, archive.read(par_vm[vm - 1])))
    return trouvees
