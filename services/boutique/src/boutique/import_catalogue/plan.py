"""Ce que le fichier va changer dans la boutique : articles créés, modifiés, et ce qui bloque.

Le plan est calculé deux fois, pour l'aperçu puis à l'enregistrement, avec les mêmes règles :
- les lignes de même nom forment un article, avec une couleur par ligne ;
- un article déjà en boutique (même nom) est complété : une case vide ne change rien, et rien
  n'est jamais retiré ;
- un article qui a une erreur est laissé de côté, les autres passent ;
- le stock ne se remplit que s'il n'est pas encore suivi : importer deux fois le même fichier ne
  remet jamais un ancien stock par-dessus les ventes.
"""

import re
import zlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import partial
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from boutique import photos
from boutique.import_catalogue.colonnes import (
    CATEGORIES,
    COULEURS,
    METIERS_COURTS,
    PAR_CLE,
    VENDU_TEL_QUEL,
    normaliser,
    slug,
)
from boutique.import_catalogue.lecture import Ligne
from boutique.metiers import METIERS
from boutique.models import (
    CATEGORIE_LIBRE,
    CATEGORIE_PHARMACEUTIQUE,
    MouvementStock,
    PosteAtelier,
    Produit,
    Rayon,
    Variante,
)

PHOTOS_PAR_ARTICLE = 8
PRIX_MAX = 100_000_000
PRIX_SUSPECT = 100  # en dessous : sans doute « 15.000 » lu comme 15 par Excel
TAILLES_LETTRES = ("XXS", "XS", "S", "M", "L", "XL", "XXL", "3XL", "4XL", "5XL")
LIBELLES = {
    "prix_public": "Prix",
    "prix_pro": "Prix professionnel",
    "prix_revient": "Coût",
    "prix_avant_promo": "Prix barré",
    "resume": "Résumé",
    "description": "Description",
    "poste_atelier": "Fabrication",
    "personnalisable": "Personnalisable",
    "genre": "Genre",
    "manches": "Manches",
    "metiers": "Métiers",
    "collection": "Collection",
    "matiere": "Matière",
    "entretien": "Entretien",
    "delai_jours": "Délai",
    "est_nouveau": "Nouveauté",
    "est_actif": "En ligne",
}
MONTANTS = {"prix_public", "prix_pro", "prix_revient", "prix_avant_promo"}


@dataclass
class Catalogue:
    """Ce que la boutique contient déjà."""

    rayons: list[Rayon]
    postes: list[PosteAtelier]
    produits: list[Produit]
    skus: set[str]
    stock_suivi: set[UUID]  # produits qui ont au moins un mouvement de stock


@dataclass
class PhotoPrevue:
    couleur: str | None
    donnees: bytes | None = None  # collée dans le fichier
    fichier: str | None = None  # nom d'un fichier que l'équipe enverra
    lien: str | None = None


@dataclass
class VariantePrevue:
    couleur: str | None
    hex: str | None
    taille: str | None
    prix_donne: bool  # la case Prix de la ligne est remplie
    prix: int | None  # prix propre, s'il n'est pas celui de l'article
    stock: int | None
    existante: Variante | None = None


@dataclass
class ArticlePrevu:
    nom: str
    lignes: list[int]
    rayon: Rayon | None = None
    existant: Produit | None = None
    champs: dict[str, Any] = field(default_factory=dict)  # à écrire sur le produit
    variantes: list[VariantePrevue] = field(default_factory=list)
    stock: int | None = None  # article sans couleur ni taille
    photos: list[PhotoPrevue] = field(default_factory=list)
    changements: list[str] = field(default_factory=list)
    erreurs: list[str] = field(default_factory=list)
    alertes: list[str] = field(default_factory=list)

    @property
    def action(self) -> str:
        if self.erreurs:
            return "erreur"
        if self.existant is None:
            return "nouveau"
        return "modifie" if self.changements or self.photos else "inchange"


async def charger_catalogue(session: AsyncSession) -> Catalogue:
    produits = await session.scalars(
        select(Produit)
        .options(
            selectinload(Produit.variantes),
            selectinload(Produit.images),
            selectinload(Produit.rayon),
        )
        .execution_options(populate_existing=True)
    )
    return Catalogue(
        rayons=list(await session.scalars(select(Rayon).order_by(Rayon.position, Rayon.nom))),
        postes=list(
            await session.scalars(
                select(PosteAtelier).where(PosteAtelier.est_actif).order_by(PosteAtelier.nom)
            )
        ),
        produits=list(produits),
        skus=set(await session.scalars(select(Variante.sku))),
        stock_suivi=set(await session.scalars(select(MouvementStock.produit_id).distinct())),
    )


def fcfa(montant: int) -> str:
    return f"{montant:,}".replace(",", " ") + " FCFA"


# --- Lecture d'une case ---------------------------------------------------------------------------


class _Case(ValueError):
    """Valeur d'une case refusée ; le message suit « Ligne 4, Prix : »."""


def _montant(texte: str) -> int:
    brut = re.sub(r"(f\s*\.?\s*cfa|cfa|xof|f)\.?$", "", texte.strip().casefold())
    brut = re.sub(r"\s", "", brut)
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", brut):  # 15.000 ou 15,000
        brut = re.sub(r"[.,]", "", brut)
    if not re.fullmatch(r"\d{1,12}", brut):
        raise _Case(f"« {texte} » n'est pas un montant en FCFA")
    if int(brut) > PRIX_MAX:
        raise _Case(f"« {texte} » est trop élevé")
    return int(brut)


def _entier(texte: str, maximum: int) -> int:
    if not re.fullmatch(r"\d{1,9}", texte.strip()) or int(texte) > maximum:
        raise _Case(f"« {texte} » n'est pas un nombre entre 0 et {maximum}")
    return int(texte)


def _oui_non(texte: str) -> bool:
    valeur = normaliser(texte)
    if valeur in ("oui", "o", "x", "vrai", "1"):
        return True
    if valeur in ("non", "n", "faux", "0"):
        return False
    raise _Case(f"écrivez oui ou non, pas « {texte} »")


def _choix(texte: str, choix: Mapping[str, Any]) -> Any:
    """`choix` : valeur par libellé. Un « s » final en trop ou en moins est accepté."""

    def cle(t: str) -> str:
        return normaliser(t).replace("-", " ").rstrip("s")

    trouves = {cle(libelle): valeur for libelle, valeur in choix.items()}
    if cle(texte) not in trouves:
        raise _Case(f"« {texte} » n'existe pas. Choix : {', '.join(choix)}")
    return trouves[cle(texte)]


def _morceaux(texte: str) -> list[str]:
    return [m.strip() for m in re.split(r"[,;\n]", texte) if m.strip()]


def _metiers(texte: str) -> list[str]:
    choix = {nom: code for code, nom in METIERS.items()}
    choix |= {nom: code for code, nom in METIERS_COURTS.items()}
    for morceau in _morceaux(texte):
        try:
            _choix(morceau, choix)
        except _Case:
            courts = ", ".join(METIERS_COURTS.values())
            raise _Case(f"« {morceau} » n'existe pas. Choix : {courts}") from None
    return list(dict.fromkeys(_choix(m, choix) for m in _morceaux(texte)))


def _tailles(texte: str) -> list[str]:
    if re.fullmatch(r"\d+\.\d+", texte):
        raise _Case(
            f"« {texte} » a été changé en nombre par Excel : écrivez les tailles avec un espace "
            "après chaque virgule (36, 37)"
        )
    tailles: list[str] = []
    for morceau in re.split(r"[,;/\n]", texte):
        taille = " ".join(morceau.split())
        if not taille:
            continue
        intervalle = re.fullmatch(r"(\w+) (?:à|a|au) (\w+)", taille, re.IGNORECASE)
        if intervalle:
            debut, fin = intervalle[1].upper(), intervalle[2].upper()
            if debut.isdigit() and fin.isdigit() and 0 <= int(fin) - int(debut) <= 40:
                tailles += [str(t) for t in range(int(debut), int(fin) + 1)]
                continue
            if debut in TAILLES_LETTRES and fin in TAILLES_LETTRES:
                i, j = TAILLES_LETTRES.index(debut), TAILLES_LETTRES.index(fin)
                if i <= j:
                    tailles += TAILLES_LETTRES[i : j + 1]
                    continue
            raise _Case(f"« {taille} » n'est pas une suite de tailles")
        if len(taille) > 20:
            raise _Case(f"« {taille} » est trop long pour une taille")
        tailles.append(taille.upper() if taille.upper() in TAILLES_LETTRES else taille)
    if len({normaliser(t) for t in tailles}) != len(tailles):
        raise _Case("une taille est écrite deux fois")
    return tailles


def _stock(nombre: int, texte: str) -> list[int]:
    quantites = [q for q in re.split(r"[,;/\n\s]+", texte) if q]
    if nombre > 1 and len(quantites) != nombre:
        raise _Case(
            f"{nombre} tailles mais {len(quantites)} "
            f"nombre{'s' if len(quantites) > 1 else ''} : écrivez une quantité par taille, dans "
            "le même ordre, avec un espace après chaque virgule (5, 10, 8)"
        )
    if nombre == 1 and len(quantites) != 1:
        raise _Case(f"« {texte} » : écrivez un seul nombre")
    return [_entier(q, 100_000) for q in quantites]


def _couleur(texte: str) -> tuple[str, str | None]:
    code = re.search(r"#([0-9a-fA-F]{6})\b", texte)
    nom = " ".join(re.sub(r"#[0-9a-fA-F]{6}\b", " ", texte).replace("()", " ").split())
    if not nom:
        raise _Case("écrivez le nom de la couleur, pas seulement son code")
    if len(nom) > (PAR_CLE["couleur"].longueur or 40):
        raise _Case("40 caractères au plus")
    if len(_morceaux(nom)) > 1:
        raise _Case(
            f"« {nom} » : une seule couleur par ligne. Remettez le nom de l'article sur la ligne "
            "suivante pour l'autre couleur"
        )
    if code:
        return nom, f"#{code[1].lower()}"
    connues = {normaliser(n): h for n, h in COULEURS.items()}
    return nom, connues.get(normaliser(nom))


def _photos(couleur: str | None, texte: str) -> list[PhotoPrevue]:
    if texte.startswith(("=", "#")):  # image d'un autre tableur, ou formule en erreur
        raise _Case(
            "cette image n'est pas lisible : collez la photo par-dessus la feuille, ou écrivez "
            "le nom de son fichier"
        )
    prevues = []
    # Un lien peut contenir des virgules : il s'arrête au premier espace.
    for lien in re.findall(r"https?://[^\s;]+", texte):
        if lien.startswith("http://"):
            raise _Case(f"« {lien} » : le lien doit commencer par https://")
        prevues.append(PhotoPrevue(couleur, lien=lien.rstrip(",")))
    for nom in _morceaux(re.sub(r"https?://[^\s;]+", ",", texte)):
        prevues.append(PhotoPrevue(couleur, fichier=nom))
    return prevues


# --- Le plan --------------------------------------------------------------------------------------


def preparer(lignes: list[Ligne], catalogue: Catalogue) -> tuple[list[ArticlePrevu], list[str]]:
    """Les articles du fichier, dans l'ordre, et les erreurs des lignes sans nom."""
    groupes: dict[str, list[Ligne]] = {}
    erreurs = []
    for ligne in lignes:
        nom = ligne.valeurs.get("nom", "")
        if nom:
            groupes.setdefault(normaliser(nom), []).append(ligne)
        else:
            erreurs.append(f"Ligne {ligne.numero} : il manque le nom de l'article")
    return [_Article(groupe, catalogue).prevoir() for groupe in groupes.values()], erreurs


class _Article:
    """Construit le plan d'un article à partir de ses lignes."""

    def __init__(self, lignes: list[Ligne], catalogue: Catalogue) -> None:
        self.lignes = lignes
        self.catalogue = catalogue
        nom = " ".join(lignes[0].valeurs["nom"].split())
        self.prevu = ArticlePrevu(nom=nom, lignes=[ligne.numero for ligne in lignes])

    def prevoir(self) -> ArticlePrevu:
        prevu = self.prevu
        if not 2 <= len(prevu.nom) <= 200:
            prevu.erreurs.append(f"Ligne {prevu.lignes[0]}, Nom : de 2 à 200 caractères")
            return prevu
        cle = normaliser(prevu.nom)
        prevu.existant = next(
            (p for p in self.catalogue.produits if not p.est_essai and normaliser(p.nom) == cle),
            None,
        )
        self._champs()
        prix = self._prix()
        self._variantes(prix)
        self._photos()
        if not prevu.erreurs:
            self._comparer()
        return prevu

    def _lire(self, ligne: Ligne, cle: str, lire: Callable[[str], Any]) -> Any:
        """Valeur d'une case, ou None si elle est vide ou refusée (l'erreur est notée)."""
        texte = ligne.valeurs.get(cle, "")
        if not texte:
            return None
        try:
            return lire(texte)
        except _Case as exc:
            self.prevu.erreurs.append(f"Ligne {ligne.numero}, {PAR_CLE[cle].titre} : {exc}")
            return None

    def _commun(self, cle: str, lire: Callable[[str], Any]) -> Any:
        """Valeur commune à l'article : celle de la première ligne remplie."""
        garde: tuple[int, str] | None = None
        valeur = None
        for ligne in self.lignes:
            texte = ligne.valeurs.get(cle, "")
            if not texte:
                continue
            if garde is None:
                garde, valeur = (ligne.numero, texte), self._lire(ligne, cle, lire)
            elif normaliser(texte) != normaliser(garde[1]):
                self.prevu.alertes.append(
                    f"Ligne {ligne.numero}, {PAR_CLE[cle].titre} : la valeur de la ligne "
                    f"{garde[0]} est gardée pour tout l'article"
                )
        return valeur

    def _champs(self) -> None:
        prevu, catalogue = self.prevu, self.catalogue

        def texte(cle: str) -> Callable[[str], str]:
            def lire(t: str) -> str:
                maximum = PAR_CLE[cle].longueur
                if maximum and len(t) > maximum:
                    raise _Case(f"{maximum} caractères au plus ({len(t)} écrits)")
                return t

            return lire

        rayons = {r.nom: r for r in catalogue.rayons}
        rayon = self._commun("rayon", lambda t: _choix(t, rayons))
        if prevu.existant is not None:
            if rayon is not None and rayon.id != prevu.existant.rayon_id:
                prevu.alertes.append(
                    f"Cet article reste dans le rayon « {prevu.existant.rayon.nom} »"
                )
            prevu.rayon = prevu.existant.rayon
        else:
            prevu.rayon = rayon
            if not any(ligne.valeurs.get("rayon") for ligne in self.lignes):
                prevu.erreurs.append(f"Ligne {prevu.lignes[0]} : il manque le rayon")

        postes: dict[str, str | None] = {VENDU_TEL_QUEL: None}
        postes |= {p.nom: p.code for p in catalogue.postes}
        lectures: list[tuple[str, str, Callable[[str], Any]]] = [
            ("resume", "resume", texte("resume")),
            ("description", "description", texte("description")),
            ("collection", "collection", texte("collection")),
            ("matiere", "matiere", texte("matiere")),
            ("entretien", "entretien", texte("entretien")),
            ("personnalisable", "personnalisable", _oui_non),
            ("nouveaute", "est_nouveau", _oui_non),
            ("en_ligne", "est_actif", _oui_non),
            ("delai", "delai_jours", lambda t: _entier(t, 120)),
            ("metiers", "metiers", _metiers),
            ("prix_pro", "prix_pro", _montant),
            ("prix_barre", "prix_avant_promo", _montant),
            ("cout", "prix_revient", _montant),
            (
                "genre",
                "genre",
                lambda t: _choix(t, {"Femme": "femme", "Homme": "homme", "Mixte": "mixte"}),
            ),
            (
                "manches",
                "manches",
                lambda t: _choix(
                    re.sub(r"(?i)^manches? ", "", t), {"Courtes": "courtes", "Longues": "longues"}
                ),
            ),
        ]
        for cle, champ, lire in lectures:
            valeur = self._commun(cle, lire)
            if valeur is not None:
                prevu.champs[champ] = valeur
        # « Vendu tel quel » s'écrit None en base : la case remplie compte, pas la valeur.
        poste = self._commun("fabrication", lambda t: (_choix(t, postes),))
        if poste is not None:
            prevu.champs["poste_atelier"] = poste[0]
        self._categorie()

    def _categorie(self) -> None:
        prevu = self.prevu
        categorie = self._commun(
            "categorie", lambda t: _choix(t, {nom: code for code, nom in CATEGORIES.items()})
        )
        if prevu.existant is not None:
            self.categorie = prevu.existant.categorie_reglementaire
            if categorie is not None and categorie != self.categorie:
                prevu.erreurs.append(
                    "La catégorie d'un article déjà en boutique ne se change pas : "
                    f"il est en « {CATEGORIES[self.categorie]} »"
                )
        else:
            self.categorie = categorie or CATEGORIE_LIBRE
            prevu.champs["categorie_reglementaire"] = self.categorie

    def _prix(self) -> int | None:
        """Prix de l'article : celui de sa première ligne remplie, sinon celui de la boutique."""
        prevu = self.prevu
        self.prix_lignes = {
            ligne.numero: self._lire(ligne, "prix", _montant) for ligne in self.lignes
        }
        if self.categorie == CATEGORIE_PHARMACEUTIQUE:
            if any(p is not None for p in self.prix_lignes.values()) or (
                prevu.champs.keys() & {"prix_pro", "prix_avant_promo"}
            ):
                prevu.alertes.append(
                    "Article pharmaceutique : il passe par le pharmacien partenaire, son prix "
                    "n'est pas enregistré"
                )
            self.prix_lignes = dict.fromkeys(self.prix_lignes)
            for champ in ("prix_pro", "prix_avant_promo"):
                prevu.champs.pop(champ, None)
            return None
        for numero, montant in self.prix_lignes.items():
            if montant is not None and montant < PRIX_SUSPECT:
                prevu.alertes.append(f"Ligne {numero} : prix de {fcfa(montant)}, à vérifier")
        donne = next((p for p in self.prix_lignes.values() if p is not None), None)
        if donne is not None:
            prevu.champs["prix_public"] = donne
        prix: int | None = donne
        if prix is None and prevu.existant is not None:
            prix = prevu.existant.prix_public
        sur_demande = prevu.existant is not None and prevu.existant.prix_sur_demande
        if (
            prix is None
            and not sur_demande
            and not any(ligne.valeurs.get("prix") for ligne in self.lignes)
        ):
            prevu.erreurs.append(f"Ligne {prevu.lignes[0]} : il manque le prix")
        cout = prevu.champs.get("prix_revient")
        if cout is not None and prix is not None and cout >= prix:
            prevu.alertes.append(
                f"Le coût ({fcfa(cout)}) n'est pas plus bas que le prix ({fcfa(prix)}), à vérifier"
            )
        barre = prevu.champs.get("prix_avant_promo")
        if barre is None and prevu.existant is not None:
            barre = prevu.existant.prix_avant_promo
        if barre is not None and prix is not None and barre <= prix:
            prevu.erreurs.append(
                f"Le prix barré ({fcfa(barre)}) doit être plus haut que le prix ({fcfa(prix)})"
            )
        return prix

    def _variantes(self, prix: int | None) -> None:
        prevu = self.prevu
        existantes = {
            (normaliser(v.couleur or ""), normaliser(v.taille or "")): v
            for v in (prevu.existant.variantes if prevu.existant else [])
        }
        connues = {
            normaliser(v.couleur): (v.couleur, v.couleur_hex)
            for v in (prevu.existant.variantes if prevu.existant else [])
            if v.couleur
        }
        self.couleurs: dict[int, str | None] = {}
        vues: set[tuple[str, str]] = set()
        for ligne in self.lignes:
            couleur, teinte = self._lire(ligne, "couleur", _couleur) or (None, None)
            if couleur and normaliser(couleur) in connues:  # même orthographe partout
                couleur, deja = connues[normaliser(couleur)]
                teinte = deja or teinte
            elif couleur:
                connues[normaliser(couleur)] = (couleur, teinte)
                if teinte is None:
                    prevu.alertes.append(
                        f"Ligne {ligne.numero} : couleur « {couleur} » sans pastille. Ajoutez son "
                        f"code pour la montrer, par exemple {couleur} #1f4fa8"
                    )
            self.couleurs[ligne.numero] = couleur
            tailles = self._lire(ligne, "tailles", _tailles) or []
            stock = self._lire(ligne, "stock", partial(_stock, max(len(tailles), 1)))
            if not couleur and not tailles:
                if stock:
                    if len(self.lignes) > 1 or existantes:
                        prevu.erreurs.append(
                            f"Ligne {ligne.numero}, Stock : précisez la couleur ou la taille"
                        )
                    prevu.stock = stock[0]
                continue
            prix_ligne = self.prix_lignes[ligne.numero]
            for i, taille in enumerate(tailles or [None]):
                cle = (normaliser(couleur or ""), normaliser(taille or ""))
                if cle in vues:
                    prevu.erreurs.append(
                        f"Ligne {ligne.numero} : {_nom_variante(couleur, taille)} est déjà sur une "
                        "autre ligne de cet article"
                    )
                    continue
                vues.add(cle)
                prevu.variantes.append(
                    VariantePrevue(
                        couleur=couleur,
                        hex=teinte,
                        taille=taille,
                        prix_donne=prix_ligne is not None,
                        prix=prix_ligne if prix_ligne != prix else None,
                        stock=stock[i] if stock else None,
                        existante=existantes.get(cle),
                    )
                )
        self._verifier_stock()

    def _verifier_stock(self) -> None:
        prevu = self.prevu
        if prevu.stock is None and all(v.stock is None for v in prevu.variantes):
            return
        poste = prevu.champs.get(
            "poste_atelier", prevu.existant.poste_atelier if prevu.existant else None
        )
        raison = None
        if self.categorie == CATEGORIE_PHARMACEUTIQUE or poste is not None:
            raison = "Stock ignoré : seul un article vendu tel quel a un stock"
        elif prevu.existant is not None and prevu.existant.id in self.catalogue.stock_suivi:
            raison = "Stock ignoré : il est déjà suivi. Corrigez-le dans Gestion, Stock"
        if raison:
            prevu.alertes.append(raison)
            prevu.stock = None
            for variante in prevu.variantes:
                variante.stock = None

    def _photos(self) -> None:
        prevu = self.prevu
        deja = {i.url for i in prevu.existant.images} if prevu.existant else set()
        for ligne in self.lignes:
            couleur = self.couleurs[ligne.numero]
            for donnees in ligne.photos:
                adresse = photos.adresse_empreinte(donnees)
                if adresse not in deja:  # déjà importée : rien à refaire
                    deja.add(adresse)
                    prevu.photos.append(PhotoPrevue(couleur, donnees=donnees))
            texte = ligne.valeurs.get("photos", "")
            if ligne.photos and texte.startswith(("=", "#")):
                continue  # la case d'une image « placée dans la cellule » contient une erreur
            prevu.photos += self._lire(ligne, "photos", partial(_photos, couleur)) or []
        presentes = len(prevu.existant.images) if prevu.existant else 0
        place = max(PHOTOS_PAR_ARTICLE - presentes, 0)
        if len(prevu.photos) > place:
            prevu.alertes.append(
                f"{PHOTOS_PAR_ARTICLE} photos au plus par article : "
                f"{len(prevu.photos) - place} ne seront pas prises"
            )
            prevu.photos = prevu.photos[:place]

    def _comparer(self) -> None:
        """Ce qui change sur un article déjà en boutique ; `champs` ne garde que cela."""
        prevu, produit = self.prevu, self.prevu.existant
        if produit is None:
            prevu.champs.setdefault("est_actif", True)
            return
        prevu.champs = {c: v for c, v in prevu.champs.items() if getattr(produit, c) != v}
        for champ, valeur in prevu.champs.items():
            libelle = LIBELLES[champ]
            avant = getattr(produit, champ)
            if champ in MONTANTS:
                ancien = fcfa(avant) if avant is not None else "aucun"
                prevu.changements.append(f"{libelle} : {ancien} → {fcfa(valeur)}")
            elif isinstance(valeur, bool):
                prevu.changements.append(f"{libelle} : {'oui' if valeur else 'non'}")
            else:
                prevu.changements.append(f"{libelle} modifié")
        nouvelles = [v for v in prevu.variantes if v.existante is None]
        if nouvelles:
            noms = [_nom_variante(v.couleur, v.taille) for v in nouvelles]
            suite = f" et {len(noms) - 6} autres" if len(noms) > 6 else ""
            prevu.changements.append(f"Ajout : {', '.join(noms[:6])}{suite}")
        for v in prevu.variantes:
            if v.existante is not None and v.prix_donne and v.existante.prix != v.prix:
                nom = _nom_variante(v.couleur, v.taille)
                nouveau = fcfa(v.prix) if v.prix is not None else "celui de l'article"
                prevu.changements.append(f"Prix de {nom} : {nouveau}")
        if prevu.stock or any(v.stock for v in prevu.variantes):
            prevu.changements.append("Stock de départ")
        if produit.a_verifier and prevu.champs.get("est_actif"):
            prevu.erreurs.append(
                f"Ligne {prevu.lignes[0]} : avant de le mettre en ligne, {produit.a_verifier}"
            )
        if not produit.est_actif and "est_actif" not in prevu.champs:
            prevu.alertes.append("Cet article est retiré de la vente : écrivez oui dans En ligne")


def _nom_variante(couleur: str | None, taille: str | None) -> str:
    return " ".join(m for m in (couleur, taille) if m)


# --- Ce qui s'écrit en base -----------------------------------------------------------------------


def slug_libre(nom: str, pris: set[str]) -> str:
    base = slug(nom, 110) or "article"
    candidat, n = base, 1
    while candidat in pris:
        n += 1
        candidat = f"{base}-{n}"
    pris.add(candidat)
    return candidat


def sku_libre(slug_produit: str, couleur: str | None, taille: str | None, pris: set[str]) -> str:
    """Même forme que dans la fiche de gestion : BLOUSE-CINTREE-BLEU-ROI-M, 60 caractères."""
    suffixe = "-".join(slug(m, 25) for m in (couleur, taille) if m and slug(m))
    entier = f"{slug_produit}-{suffixe}".strip("-").upper()
    candidat = entier
    if len(entier) > 60:
        empreinte = f"{zlib.crc32(entier.encode()):08X}"
        tete = slug_produit[: 60 - len(suffixe) - len(empreinte) - 2].strip("-")
        candidat = "-".join(m for m in (tete, empreinte, suffixe) if m).upper()[:60]
    base, n = candidat, 1
    while candidat in pris:
        n += 1
        candidat = f"{base[:55]}-{n}"
    pris.add(candidat)
    return candidat


def libelle_variante(rayon: Rayon, couleur: str | None, taille: str | None) -> str:
    mot = "Pointure" if rayon.slug == "chaussures" else "Taille"
    return " · ".join(m for m in (taille and f"{mot} {taille}", couleur) if m)
