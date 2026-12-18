"""Lire le fichier des légendes d'un dossier du jour et en tirer les publications, réseau par
réseau et format par format (D53).

Le dossier arrive tel que l'équipe le prépare : les fichiers, nommés « Réseaux_TYPE_sujet »
(« Instagram-Facebook_CARROUSEL_…_1-sur-6.png », « WhatsApp_STATUT_2-Reponse_….png »), et un
texte « LEGENDES » rangé par réseau (« 1. TIKTOK », « 2. INSTAGRAM »…). Dans chaque réseau, une
publication commence par un titre reconnaissable : « A) REEL », « B) CARROUSEL », « Story 1, le
matin : fichier », « Statut 2 — … », « La vidéo en Reel, … », « Les 6 images du carrousel, en
album… ». Elle garde les fichiers qu'elle nomme (ou qu'elle désigne : « la vidéo », « les images
du carrousel », « les mêmes images que la story Instagram »), le texte qui suit « Légende à
copier : » ou « Texte : », et ses consignes (le commentaire à épingler, ce qu'il faut cocher).

Ce n'est qu'une lecture : la coordination la voit avant l'envoi et ce que l'outil n'a pas su
ranger lui est montré. Un fichier « À FAIRE VALIDER » ne va jamais aux bénévoles.
"""

import re
import unicodedata
from dataclasses import dataclass, field

from campagnes.referentiel import cibles_admises

_CIBLES = cibles_admises()

# Le titre d'une section de réseau : « 1. TIKTOK », entre deux lignes de tirets.
_SECTION = re.compile(r"^\s*\d+\s*[.)]\s+(.+?)\s*$")
_RESEAUX = {
    "tiktok": "tiktok", "instagram": "instagram", "facebook": "facebook",
    "linkedin": "linkedin", "whatsapp": "whatsapp", "youtube": "youtube",
    "snapchat": "snapchat", "x": "x", "twitter": "x",
}  # fmt: skip
# Le format par défaut d'un réseau qui n'en nomme pas (TikTok : la vidéo).
_FORMAT_PAR_DEFAUT = {"tiktok": "video", "whatsapp": "statut"}
# Les mots d'un titre de publication qui disent son format.
_MOTS_FORMAT = [
    ("carrousel", "publication"), ("carousel", "publication"), ("album", "publication"),
    ("reel", "reel"), ("reels", "reel"), ("story", "story"), ("stories", "story"),
    ("statut", "statut"), ("statuts", "statut"), ("short", "short"), ("shorts", "short"),
    ("spotlight", "spotlight"), ("publication", "publication"), ("post", "publication"),
    ("video", "video"),
]  # fmt: skip
# Ce qui ouvre une publication, une consigne ou un passage hors publication.
_TITRE = re.compile(
    r"^(?:[A-Z]\)\s+\S|(?:story|statut|stories|statuts)\b|cha[iî]ne\b|"
    r"(?:la|les)\s.*\b(?:vid[ée]o|images|carrousel|album|reel)\b)",
    re.IGNORECASE,
)
_HORS_PUBLICATION = re.compile(r"^(?:quand\s|ce soir)", re.IGNORECASE)
_A_COPIER = re.compile(r"^(?:l[ée]gende|texte)\b[^:]*\bà copier\b[^:]*:\s*$", re.IGNORECASE)
_A_COPIER_EN_FIN = re.compile(r"\btexte à copier\b[^:]*:\s*$", re.IGNORECASE)
_TEXTE_EN_LIGNE = re.compile(r"^texte\s*:\s*(.+)$", re.IGNORECASE)
_COMMENTAIRE = re.compile(r"^commentaire\b[^:]*:\s*$", re.IGNORECASE)
_CONSIGNE = re.compile(r"^(?:à cocher|a cocher|à faire|attention)\b", re.IGNORECASE)
_TIRETS = re.compile(r"^\s*[-=_]{5,}\s*$")
_SERIE = re.compile(r"^(.*)_(\d+)-sur-(\d+)$")
_A_VALIDER = re.compile(r"a[-_ ]?faire[-_ ]?valider", re.IGNORECASE)


@dataclass
class Publication:
    """Une publication à faire sur un réseau, dans un format : ses fichiers dans l'ordre, son
    texte à copier, ses consignes."""

    reseau: str
    format: str
    titre: str
    fichiers: list[str] = field(default_factory=list)
    texte: str = ""
    notes: list[str] = field(default_factory=list)
    # « Avec la légende du Reel Instagram » : (format, réseau) de la publication dont reprendre
    # le texte.
    renvoi: tuple[str | None, str | None] | None = field(default=None, repr=False)

    @property
    def cible(self) -> str:
        return f"{self.reseau}:{self.format}"


@dataclass
class Lecture:
    titre: str = ""
    publications: list[Publication] = field(default_factory=list)
    # Ce qui vaut pour tout un réseau : « Quand quelqu'un répond à votre statut… ».
    consignes: dict[str, str] = field(default_factory=dict)
    # Ce que l'outil n'a pas su ranger : la coordination le lit avant d'envoyer.
    non_classes: list[str] = field(default_factory=list)
    # Les fichiers réservés à la coordination (« À FAIRE VALIDER »).
    reserves: list[str] = field(default_factory=list)
    # « Ce soir, à noter » : ce que les bénévoles relèvent le soir.
    a_noter: str = ""


def _simple(texte: str) -> str:
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in decompose if not unicodedata.combining(c)).lower()


def _mots(texte: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", _simple(texte))


def _format_du_titre(titre: str) -> str | None:
    mots = set(_mots(titre))
    return next((f for mot, f in _MOTS_FORMAT if mot in mots), None)


def _souche(nom: str) -> str:
    return nom.rsplit(".", 1)[0]


def _type_du_nom(nom: str) -> str:
    """« Instagram-Facebook_CARROUSEL_… » → « carrousel » ; « …_COUVERTURE-REEL_… » →
    « couverture »."""
    morceaux = _souche(nom).split("_")
    return _simple(morceaux[1]).split("-")[0] if len(morceaux) > 1 else ""


def _rang(nom: str) -> tuple[int, str]:
    serie = _SERIE.match(_souche(nom))
    if serie:
        return int(serie.group(2)), nom
    nombre = re.search(r"_(\d+)(?:-|_|$)", _souche(nom))
    return (int(nombre.group(1)) if nombre else 0), nom


def _cite(bloc: str, noms: list[str]) -> list[str]:
    """Les fichiers que le bloc nomme ; « …_1-sur-6 à 6-sur-6 » nomme toute la série."""
    trouves: list[str] = []
    for nom in noms:
        if nom in bloc or _souche(nom) in bloc:
            trouves.append(nom)
            serie = _SERIE.match(_souche(nom))
            if serie and re.search(rf"\b{serie.group(3)}-sur-{serie.group(3)}\b", bloc):
                prefixe = serie.group(1)
                trouves += [n for n in noms if _souche(n).startswith(f"{prefixe}_")]
    return sorted(dict.fromkeys(trouves), key=_rang)


def _designes(bloc: str, format_: str, reseau: str, noms: list[str]) -> list[str]:
    """Les fichiers que le bloc désigne sans les nommer : « la vidéo », « les images du
    carrousel », « les images de la story »."""
    mots = set(_mots(bloc))
    voulu: str | None = None
    if "carrousel" in mots or "album" in mots or ("images" in mots and format_ == "publication"):
        voulu = "carrousel"
    elif "story" in mots and "images" in mots:
        voulu = "story"
    elif "video" in mots:
        voulu = "video"
    if voulu is None:
        return []
    pour_le_reseau = [
        n for n in noms if _type_du_nom(n) == voulu and reseau in _reseaux_du_nom(n)
    ] or [n for n in noms if _type_du_nom(n) == voulu]
    return sorted(pour_le_reseau, key=_rang)


def _reseaux_du_nom(nom: str) -> set[str]:
    tete = _mots(_souche(nom).split("_")[0])
    trouves = {_RESEAUX[m] for m in tete if m in _RESEAUX}
    if "reels" in tete or "reel" in tete:
        trouves |= {"instagram", "facebook"}
    return trouves


@dataclass
class _Bloc:
    reseau: str
    titre: str
    lignes: list[str] = field(default_factory=list)
    texte: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _nettoyer_titre(ligne: str) -> str:
    groupe = re.match(r"^[A-Z]\)\s+", ligne.strip())
    titre = ligne.strip()[groupe.end() :] if groupe else ligne.strip()
    titre = titre.split(" : ")[0]
    # « A) REEL — la vidéo… » : le format, puis sa description ; « Statut 1 — le matin » : le
    # moment compte.
    titre = titre.split(" — ")[0] if groupe else titre.replace(" — ", ", ")
    titre = titre.strip(" :.—-")
    return titre[:1].upper() + titre[1:].lower() if titre.isupper() else titre


def _titre(ligne: str, format_: str, fichiers: list[str]) -> str:
    """« Story 1, le matin », « Carrousel » ; une phrase (« La vidéo en Reel, avec… ») laisse la
    place au nom du format."""
    titre = _nettoyer_titre(ligne) if ligne else ""
    if titre and len(titre) <= 40:
        return titre
    images = sum(1 for f in fichiers if not f.lower().endswith((".mp4", ".mov", ".pdf")))
    if format_ == "publication" and images > 1:
        return "Carrousel"
    return ""


def _renvoi(bloc: str) -> tuple[str | None, str | None] | None:
    trouve = re.search(r"l[ée]gende d[ue]\s+(?:la\s+)?(\w+)\s+(\w+)", bloc, re.IGNORECASE)
    if trouve is None:
        return None
    return _format_du_titre(trouve.group(1)), _RESEAUX.get(_simple(trouve.group(2)))


def _paragraphe(lignes: list[str]) -> str:
    return "\n".join(lignes).strip("\n")


def lire(texte: str, noms: list[str]) -> Lecture:
    """Le fichier des légendes et les noms des fichiers du dossier → les publications."""
    lecture = Lecture(reserves=[n for n in noms if _A_VALIDER.search(n)])
    noms = [n for n in noms if not _A_VALIDER.search(n) and not n.lower().endswith(".txt")]
    lignes = texte.replace("\r\n", "\n").split("\n")
    theme = next((ln for ln in lignes if _simple(ln).startswith("theme")), "")
    lecture.titre = theme.split(":", 1)[-1].split("(")[0].strip() if theme else ""

    blocs: list[_Bloc] = []
    reseau: str | None = None
    hors: list[str] | None = None  # un passage hors publication, gardé pour la coordination
    bloc: _Bloc | None = None
    cible_texte: list[str] | None = None  # où vont les lignes lues : texte, commentaire…
    a_noter = False
    for brute in lignes:
        ligne = brute.strip()
        if _TIRETS.match(brute):
            continue
        section = _SECTION.match(brute)
        if section and not brute.startswith(" "):
            nom_section = _mots(section.group(1))
            reseau = next((_RESEAUX[m] for m in nom_section if m in _RESEAUX), None)
            bloc, cible_texte, hors, a_noter = None, None, None, False
            if reseau is None:
                hors = [section.group(1).strip()]
                lecture.non_classes.append("")
                continue
            if reseau not in {c.split(":")[0] for c in _CIBLES}:
                reseau = None
            continue
        if reseau is None:
            if a_noter and ligne:
                lecture.a_noter = (lecture.a_noter + "\n" + ligne).strip()
                continue
            if hors is not None and ligne:
                hors.append(ligne)
                lecture.non_classes[-1] = "\n".join(hors)
            continue
        if _HORS_PUBLICATION.match(ligne):
            bloc = None
            if _simple(ligne).startswith("ce soir"):
                # « Ce soir, à noter » : la fin des réseaux.
                reseau = None
                hors = None
                lecture.a_noter = ""
                a_noter = True
                continue
            # « Quand quelqu'un répond à votre statut » : une consigne pour tout le réseau.
            cible_texte = []
            deja = lecture.consignes.get(reseau, "")
            lecture.consignes[reseau] = (deja + "\n\n" if deja else "") + ligne.rstrip(
                " :"
            ).capitalize()
            continue
        if bloc is None and cible_texte is not None and reseau in lecture.consignes:
            if ligne:
                lecture.consignes[reseau] += "\n" + ligne
            continue
        titre = bool(_TITRE.match(ligne)) and not brute.startswith("   ")
        if titre:
            bloc = _Bloc(reseau, ligne)
            blocs.append(bloc)
            cible_texte = None
            if _A_COPIER_EN_FIN.search(ligne):
                cible_texte = bloc.texte
            continue
        if bloc is None:
            if not ligne or ligne.lower().startswith("pas de publication"):
                continue
            # Un réseau sans titre de publication (TikTok) : une seule, au format du réseau.
            bloc = _Bloc(reseau, "")
            blocs.append(bloc)
        if _A_COPIER.match(ligne):
            cible_texte = bloc.texte
            continue
        if _COMMENTAIRE.match(ligne):
            bloc.notes.append(ligne)
            cible_texte = bloc.notes
            continue
        en_ligne = _TEXTE_EN_LIGNE.match(ligne)
        if en_ligne:
            bloc.texte.append(en_ligne.group(1))
            cible_texte = None
            continue
        if _CONSIGNE.match(ligne):
            bloc.notes.append(ligne)
            cible_texte = None
            continue
        bloc.lignes.append(ligne)
        if cible_texte is not None:
            if cible_texte is bloc.notes:
                if ligne:
                    cible_texte[-1] += (" " if cible_texte[-1].endswith(":") else "\n") + ligne
            else:
                cible_texte.append(ligne)
        elif ligne and brute.startswith("   "):
            bloc.notes.append(ligne)

    lecture.non_classes = [n for n in lecture.non_classes if n]
    publications: list[Publication] = []
    for b in blocs:
        tout = "\n".join([b.titre, *b.lignes])
        cites = _cite(tout, noms)
        # Le format se lit dans le titre, sans les noms de fichiers (« TikTok-Reels-… »).
        titre_seul = b.titre
        for nom in cites:
            titre_seul = titre_seul.replace(nom, "")
        format_ = _format_du_titre(titre_seul) if b.titre else None
        format_ = format_ or _FORMAT_PAR_DEFAUT.get(b.reseau)
        if b.titre and re.match(r"^cha[iî]ne\b", b.titre, re.IGNORECASE):
            lecture.non_classes.append(
                f"{_nettoyer_titre(b.titre)} ({b.reseau}) : l'outil n'a pas de format pour les "
                f"chaînes. Texte : {' '.join(b.texte)}".strip()
            )
            continue
        if format_ is None or f"{b.reseau}:{format_}" not in _CIBLES:
            lecture.non_classes.append(f"{b.reseau} : « {b.titre or tout[:80]} »")
            continue
        # Les fichiers nommés, et ceux que le titre désigne (« A) REEL — la vidéo, avec la
        # couverture : … ») ; la vidéo d'abord.
        designes = _designes(titre_seul, format_, b.reseau, noms) if b.titre else []
        if not cites and not designes:
            designes = _designes(tout, format_, b.reseau, noms)
        fichiers = sorted(
            dict.fromkeys([*cites, *designes]), key=lambda n: (_type_du_nom(n) != "video", _rang(n))
        )
        texte_pub = _paragraphe(b.texte)
        if not fichiers and not texte_pub and not b.notes:
            continue  # un titre de groupe (« C) STORY — 2 stories ») : ses publications suivent
        publications.append(
            Publication(
                reseau=b.reseau,
                format=format_,
                titre=_titre(b.titre, format_, fichiers),
                fichiers=fichiers,
                texte=texte_pub,
                notes=[n.strip() for n in b.notes if n.strip()],
                renvoi=_renvoi(tout),
            )
        )
    # « Avec la légende du Reel Instagram » : le texte d'une autre publication.
    for p in publications:
        if p.texte or p.renvoi is None:
            continue
        source = next(
            (q for q in publications if (q.format, q.reseau) == p.renvoi and q.texte), None
        )
        if source:
            p.texte = source.texte
    for p in publications:
        if not p.titre:
            p.titre = _CIBLES[p.cible]
    lecture.publications = publications
    return lecture
