"""Un fichier de centres (Excel ou CSV) : le modèle à remplir, et sa lecture ligne par ligne.

Une ligne devient un brouillon, jamais une fiche en ligne. Horaires et services peuvent manquer :
l'équipe les demande au centre en le vérifiant."""

import csv
import io
import re
import zipfile
from dataclasses import dataclass, field
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.worksheet.datavalidation import DataValidation
from pydantic import ValidationError

from annuaire.referentiel import COMMUNES, SERVICES, TYPES, extraire_commune, simplifier
from annuaire.schemas import FicheImportee

POIDS_MAX = 2 * 1024 * 1024
DECOMPRESSE_MAX = 40 * 1024 * 1024
LIGNES_MAX = 500
JOURS = ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche")
TITRES = (
    *("Nom", "Type", "Commune", "Quartier", "Repère", "Téléphone", "Autre téléphone"),
    *("Ouvert 24h/24", "Fermé les jours fériés", *JOURS, "Services", "Latitude", "Longitude"),
)
CLES = {simplifier(t): t for t in TITRES}
_HEURE = r"(\d{1,2}) ?[h:] ?(\d{2})?"
_PLAGE = re.compile(rf"{_HEURE} ?(?:-|–|a|/) ?{_HEURE}")


class FichierRefuse(ValueError):
    """Le fichier ne se lit pas ; le message s'adresse à l'équipe."""


@dataclass
class LigneLue:
    numero: int
    nom: str
    fiche: FicheImportee | None = None
    erreurs: list[str] = field(default_factory=list)


def modele() -> bytes:
    classeur = Workbook()
    feuille = classeur.active
    assert feuille is not None
    feuille.title = "Centres"
    feuille.append(TITRES)
    for cellule in feuille[1]:
        cellule.font = Font(bold=True)
        feuille.column_dimensions[cellule.column_letter].width = 22
    feuille.freeze_panes = "B2"
    for titre, choix in (
        ("Type", list(TYPES.values())),
        ("Commune", list(COMMUNES.values())),
        ("Ouvert 24h/24", ["oui", "non"]),
        ("Fermé les jours fériés", ["oui", "non"]),
    ):
        liste = DataValidation(type="list", formula1=f'"{",".join(choix)}"', allow_blank=True)
        colonne = feuille.cell(1, TITRES.index(titre) + 1).column_letter
        liste.add(f"{colonne}2:{colonne}{LIGNES_MAX + 1}")
        feuille.add_data_validation(liste)
    # Le téléphone reste un texte : Excel mangerait son zéro ou son « + ».
    for titre in ("Téléphone", "Autre téléphone", *JOURS):
        rang = TITRES.index(titre) + 1
        for ligne in range(2, LIGNES_MAX + 2):
            feuille.cell(ligne, rang).number_format = "@"
    aide = classeur.create_sheet("Aide")
    for texte in (
        "Une ligne par centre. Obligatoires : Nom, Type, Commune, Quartier, Téléphone.",
        "Le téléphone est celui du centre, jamais celui d'un soignant.",
        "Un jour s'écrit 08:00-16:00, ou 08:00-12:00 et 14:00-18:00 avec une pause, ou fermé.",
        "Une nuit s'écrit 20:00-06:00.",
        "Services, séparés par des virgules : " + ", ".join(s.nom for s in SERVICES.values()),
        "Rien ne paraît au public : chaque centre reste à appeler et à vérifier.",
    ):
        aide.append([texte])
    aide.column_dimensions["A"].width = 110
    tampon = io.BytesIO()
    classeur.save(tampon)
    return tampon.getvalue()


def _texte(valeur: object) -> str:
    if valeur is None:
        return ""
    if isinstance(valeur, bool):
        return "oui" if valeur else "non"
    if isinstance(valeur, float) and valeur.is_integer():
        return str(int(valeur))
    return " ".join(str(valeur).split())


def _rangees(contenu: bytes) -> list[list[str]]:
    if contenu.startswith(b"PK"):
        try:
            with zipfile.ZipFile(io.BytesIO(contenu)) as archive:
                if sum(m.file_size for m in archive.infolist()) > DECOMPRESSE_MAX:
                    raise FichierRefuse("Ce fichier est trop lourd : faites-en plusieurs")
            classeur = load_workbook(io.BytesIO(contenu), data_only=True, read_only=True)
            feuille = classeur.worksheets[0]
            return [
                [_texte(v) for v in rangee]
                for rangee in feuille.iter_rows(
                    max_row=LIGNES_MAX + 20, max_col=60, values_only=True
                )
            ]
        except FichierRefuse:
            raise
        except Exception as exc:  # fichier abîmé ou protégé : erreurs très variées
            raise FichierRefuse(
                "Ce fichier Excel ne s'ouvre pas : enregistrez-le de nouveau, sans mot de passe"
            ) from exc
    if b"\x00" in contenu:
        raise FichierRefuse("Envoyez un fichier Excel (.xlsx) ou CSV")
    try:
        texte = contenu.decode("utf-8-sig")
    except UnicodeDecodeError:
        texte = contenu.decode("cp1252", errors="replace")  # « CSV » d'un Excel français
    separateur = max(";,\t", key=texte.split("\n", 1)[0].count)
    try:
        return [
            [_texte(v) for v in rangee]
            for rangee in csv.reader(io.StringIO(texte, newline=""), delimiter=separateur)
        ]
    except csv.Error as exc:
        raise FichierRefuse("Ce fichier CSV ne se lit pas") from exc


def _oui(texte: str) -> bool:
    return simplifier(texte) in {"oui", "o", "x", "1", "vrai", "true"}


def _code(texte: str, noms: dict[str, str]) -> str | None:
    voulu = simplifier(texte)
    return next((c for c, n in noms.items() if voulu in (simplifier(n), c)), None)


def lire_jour(texte: str) -> dict[str, str] | None:
    """« 08:00-12:00 et 14:00-18:00 » : une plage, ou deux avec la pause entre elles."""
    simple = simplifier(texte)
    if simple in ("", "ferme", "non", "-"):
        return None
    plages = [
        (f"{int(a):02d}:{b or '00'}", f"{int(c):02d}:{d or '00'}")
        for a, b, c, d in _PLAGE.findall(simple)
    ]
    reste = _PLAGE.sub("", simple).replace("et", "").strip(" ,;+/")
    if reste or len(plages) not in (1, 2):
        raise ValueError(f"horaire illisible « {texte} » (écrire 08:00-16:00)")
    if len(plages) == 1:
        return {"ouvre": plages[0][0], "ferme": plages[0][1]}
    (ouvre, debut), (fin, ferme) = plages
    return {"ouvre": ouvre, "ferme": ferme, "pause_debut": debut, "pause_fin": fin}


def _nombre(texte: str, titre: str, erreurs: list[str]) -> float | None:
    if not texte:
        return None
    try:
        return float(texte.replace(",", "."))
    except ValueError:
        erreurs.append(f"{titre} : « {texte} » n'est pas un nombre")
        return None


def _lire_ligne(numero: int, v: dict[str, str]) -> LigneLue:
    ligne = LigneLue(numero, v.get("Nom", ""))
    erreurs = ligne.erreurs
    for titre in ("Nom", "Type", "Commune", "Quartier", "Téléphone"):
        if not v.get(titre):
            erreurs.append(f"{titre} manque")
    type_ = _code(v.get("Type", ""), TYPES)
    if v.get("Type") and type_ is None:
        erreurs.append(f"Type inconnu : « {v['Type']} »")
    brut = v.get("Commune", "")
    commune = _code(brut, COMMUNES) or extraire_commune(f"commune {simplifier(brut)}")[1]
    commune = commune or extraire_commune(simplifier(brut))[1]
    if brut and commune is None:
        erreurs.append(f"Commune inconnue : « {brut} »")
    services = []
    noms = {code: s.nom for code, s in SERVICES.items()}
    # « Radio, écho » porte une virgule : on la protège avant de couper.
    liste = re.sub(r"radio, ?[ée]cho", "imagerie", v.get("Services", ""), flags=re.IGNORECASE)
    for nom in filter(None, (s.strip() for s in re.split(r"[,;/]", liste))):
        code = _code(nom, noms)
        if code:
            services.append(code)
        else:
            erreurs.append(f"Service inconnu : « {nom} »")
    horaires: list[dict[str, str] | None] = []
    for jour in JOURS:
        try:
            horaires.append(lire_jour(v.get(jour, "")))
        except ValueError as exc:
            horaires.append(None)
            erreurs.append(f"{jour} : {exc}")
    donnees: dict[str, Any] = {
        "nom": v.get("Nom", ""),
        "type": type_,
        "commune": commune,
        "quartier": v.get("Quartier", ""),
        "repere": v.get("Repère", ""),
        "telephone": v.get("Téléphone", ""),
        "telephone_2": v.get("Autre téléphone", ""),
        "toujours_ouvert": _oui(v.get("Ouvert 24h/24", "")),
        "ferme_les_feries": _oui(v.get("Fermé les jours fériés", "")),
        "horaires": horaires,
        "services": services,
        "latitude": _nombre(v.get("Latitude", ""), "Latitude", erreurs),
        "longitude": _nombre(v.get("Longitude", ""), "Longitude", erreurs),
    }
    if erreurs:
        return ligne
    try:
        ligne.fiche = FicheImportee.model_validate(donnees)
    except ValidationError as exc:
        for e in exc.errors():
            champ = str(e["loc"][0]).replace("_", " ").capitalize() if e["loc"] else "Fiche"
            erreurs.append(f"{champ} : {_en_francais(e)}")
    return ligne


def _en_francais(erreur: Any) -> str:
    if erreur["type"] == "value_error":
        return str(erreur["ctx"]["error"])
    return {
        "string_too_short": "trop court",
        "too_short": "trop court",
        "too_long": "trop long",
        "string_too_long": "trop long",
        "string_pattern_mismatch": "heure impossible",
    }.get(erreur["type"], "valeur refusée")


def lire(contenu: bytes) -> list[LigneLue]:
    rangees = _rangees(contenu)
    for depart, rangee in enumerate(rangees[:10], start=1):  # noqa: B007 - lu après la boucle
        titres = {
            rang: CLES[simplifier(t)] for rang, t in enumerate(rangee) if simplifier(t) in CLES
        }
        if {"Nom", "Commune"} <= set(titres.values()):
            break
    else:
        raise FichierRefuse(
            "Les titres (Nom, Type, Commune…) sont introuvables : partez du modèle, tel quel"
        )
    lignes = []
    for numero, rangee in enumerate(rangees[depart:], start=depart + 1):
        valeurs = {titres[r]: t for r, t in enumerate(rangee) if r in titres and t}
        if valeurs:
            lignes.append(_lire_ligne(numero, valeurs))
    if len(lignes) > LIGNES_MAX:
        raise FichierRefuse(f"{LIGNES_MAX} centres au plus par fichier : faites-en plusieurs")
    if not lignes:
        raise FichierRefuse("Aucun centre sous les titres")
    return lignes
