"""Papeterie imprimée à l'en-tête du client : l'en-tête, la numérotation, et la vérification du
numéro d'inscription à l'Ordre avant d'imprimer un ordonnancier.

Un produit de papeterie dit ce qu'il lui faut (Produit.en_tete) :
- « structure » : le nom, l'adresse et le téléphone de la structure (registre, carnet de reçus) ;
- « prescripteur » : en plus, le nom du prescripteur, sa qualification et son numéro
  d'inscription à l'Ordre (ordonnancier). Ce numéro est vérifié par l'équipe (tableau de
  l'Ordre, carte professionnelle) avant que la commande parte en fabrication : on n'imprime pas
  d'ordonnances au nom de quelqu'un sans savoir qu'il exerce.

Un produit numéroté (Produit.feuillets_numerotes, 50 par carnet par exemple) reçoit une plage
de numéros : du premier numéro choisi par le client au dernier, quantité × feuillets.

L'en-tête est une coordonnée professionnelle, jamais une donnée de santé : aucun champ n'est
prévu pour un patient. Il est effacé avec le reste quand la commande est anonymisée.
"""

import hashlib
import json
import re
from collections.abc import Iterable
from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, field_validator

NUMERO_MAX = 9_999_999


class TypeEnTete(StrEnum):
    STRUCTURE = "structure"
    PRESCRIPTEUR = "prescripteur"


LIBELLES_EN_TETE = {
    TypeEnTete.STRUCTURE: "En-tête de la structure",
    TypeEnTete.PRESCRIPTEUR: "En-tête du prescripteur, numéro d'Ordre vérifié",
}

EN_TETE_REQUIS = "indiquez l'en-tête à imprimer (nom de la structure)"
PRESCRIPTEUR_REQUIS = (
    "indiquez le nom du prescripteur et son numéro d'inscription à l'Ordre, vérifié avant "
    "l'impression"
)
PLAGE_TROP_LONGUE = f"la numérotation ne peut pas dépasser {NUMERO_MAX:,}".replace(",", " ")


def _propre(valeur: str | None) -> str | None:
    texte = " ".join((valeur or "").split())
    return texte or None


class EnTete(BaseModel):
    """Ce qui s'imprime en haut de chaque feuille, tel que le client l'a saisi."""

    structure: str = Field(min_length=2, max_length=160, description="Nom de la structure")
    adresse: str | None = Field(None, max_length=200)
    telephone: str | None = Field(None, max_length=40)
    email: str | None = Field(None, max_length=200)
    prescripteur: str | None = Field(None, max_length=120, description="Dr Awa Coulibaly")
    qualification: str | None = Field(None, max_length=120, description="Médecin généraliste")
    numero_ordre: str | None = Field(
        None, max_length=40, description="Numéro d'inscription à l'Ordre du prescripteur"
    )

    @field_validator("*", mode="before")
    @classmethod
    def _espaces(cls, valeur: Any) -> Any:
        return _propre(valeur) if isinstance(valeur, str) else valeur


def numero_normalise(numero: str | None) -> str | None:
    """Pour comparer deux saisies du même numéro : majuscules, sans espace ni ponctuation."""
    return re.sub(r"[^0-9A-Z]", "", (numero or "").upper()) or None


def motif(type_en_tete: str | None, en_tete: EnTete | None) -> str | None:
    """Pourquoi la ligne ne peut pas être commandée telle quelle, ou None."""
    if type_en_tete is None:
        return None
    if en_tete is None:
        return EN_TETE_REQUIS
    if type_en_tete == TypeEnTete.PRESCRIPTEUR and not (
        en_tete.prescripteur and numero_normalise(en_tete.numero_ordre)
    ):
        return PRESCRIPTEUR_REQUIS
    return None


def a_garder(type_en_tete: str | None, en_tete: EnTete | None) -> dict[str, str | None] | None:
    """L'en-tête tel qu'il est gardé sur la ligne : rien pour un produit sans en-tête, et sans
    prescripteur ni numéro d'Ordre pour un en-tête de structure."""
    if type_en_tete is None or en_tete is None:
        return None
    if type_en_tete == TypeEnTete.STRUCTURE:
        en_tete = en_tete.model_copy(
            update={"prescripteur": None, "qualification": None, "numero_ordre": None}
        )
    return en_tete.model_dump()


def plage(feuillets: int | None, quantite: int, debut: int | None) -> tuple[int, int] | None:
    """Premier et dernier numéro imprimés, ou None pour un produit non numéroté."""
    if not feuillets:
        return None
    premier = debut or 1
    return premier, premier + quantite * feuillets - 1


def a_verifier(
    lignes: Iterable[Any], deja_verifies: Iterable[dict[str, Any]]
) -> list[dict[str, str]]:
    """Prescripteurs des lignes dont le numéro d'Ordre n'est pas encore vérifié, sans doublon :
    [{"prescripteur": …, "numero_ordre": …}]. Une ligne d'ordonnancier porte un en-tête avec
    un numéro d'Ordre (LigneCommande.en_tete)."""
    verifies = {v.get("numero") for v in deja_verifies}
    restants: dict[str, dict[str, str]] = {}
    for ligne in lignes:
        en_tete = ligne.en_tete or {}
        numero = numero_normalise(en_tete.get("numero_ordre"))
        if numero and numero not in verifies and numero not in restants:
            restants[numero] = {
                "prescripteur": en_tete.get("prescripteur") or "",
                "numero_ordre": en_tete.get("numero_ordre") or "",
            }
    return list(restants.values())


def message_a_verifier(restants: list[dict[str, str]]) -> str:
    noms = ", ".join(f"{r['prescripteur']} (n° {r['numero_ordre']})" for r in restants)
    return f"Vérifiez d'abord le numéro d'inscription à l'Ordre : {noms}"


# Épreuve : ce qui sera imprimé, montré au client avant l'impression. Sa validation porte sur
# une empreinte des lignes de papeterie (article, quantité, en-tête, numéros) : si l'une change
# après coup, l'épreuve est à valider de nouveau.


def lignes_imprimees(lignes: Iterable[Any]) -> list[Any]:
    """Lignes de papeterie d'une commande : celles qui portent un en-tête ou des numéros."""
    return [ligne for ligne in lignes if ligne.en_tete or ligne.numero_debut]


def empreinte(lignes: Iterable[Any]) -> str | None:
    """Empreinte de ce qui sera imprimé ; None s'il n'y a rien à imprimer à l'en-tête."""
    imprimees = lignes_imprimees(lignes)
    if not imprimees:
        return None
    contenu = [
        {
            "produit": str(ligne.produit_id),
            "variante": str(ligne.variante_id),
            "libelle": ligne.libelle,
            "quantite": ligne.quantite,
            "en_tete": ligne.en_tete,
            "numeros": [ligne.numero_debut, ligne.numero_fin],
            # Seulement s'il y en a une : les épreuves déjà validées gardent leur empreinte.
            **({"creation": ligne.creation} if ligne.creation else {}),
        }
        for ligne in sorted(imprimees, key=lambda li: li.position)
    ]
    texte = json.dumps(contenu, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(texte.encode()).hexdigest()


def epreuve_validee(commande: Any) -> bool:
    """Rien à imprimer, ou l'épreuve validée est bien celle des lignes actuelles."""
    attendue = empreinte(commande.lignes)
    validation = commande.epreuve_validee or {}
    return attendue is None or validation.get("empreinte") == attendue


EPREUVE_A_VALIDER = "L'épreuve n'est pas encore validée : rien ne s'imprime avant son accord"


def obstacle_a_l_impression(commande: Any) -> str | None:
    """Pourquoi la papeterie de cette commande ne peut pas encore partir à l'impression."""
    restants = a_verifier(commande.lignes, commande.ordres_verifies)
    if restants:
        return message_a_verifier(restants)
    if not epreuve_validee(commande):
        return EPREUVE_A_VALIDER
    return None


# --- En-têtes gardés sur le compte -------------------------------------------------------------
# Bibou ne garde pas de fiche client à part : les en-têtes d'un compte se retrouvent dans ses
# commandes. Effacer le compte (anonymisation) efface donc aussi ses en-têtes.

EN_TETES_GARDES = 10


class EnTeteGarde(BaseModel):
    """Un en-tête déjà commandé avec ce compte, à reprendre sur une nouvelle commande."""

    en_tete: EnTete
    utilise_le: datetime
    prochains_numeros: dict[str, int] = Field(
        default_factory=dict,
        description="Par produit (identifiant) : le numéro qui suit la dernière numérotation",
    )


def _cle_en_tete(en_tete: dict[str, Any]) -> tuple[str, ...]:
    """Deux saisies du même en-tête se confondent : casse, espaces et numéro d'Ordre normalisés."""
    champs = ("structure", "adresse", "telephone", "email", "prescripteur", "qualification")
    valeurs = tuple((_propre(str(en_tete.get(c) or "")) or "").casefold() for c in champs)
    return (*valeurs, numero_normalise(en_tete.get("numero_ordre")) or "")


def en_tetes_gardes(
    lignes: Iterable[tuple[dict[str, Any] | None, Any, int | None, datetime]],
) -> list[EnTeteGarde]:
    """Les en-têtes d'un compte, du plus récent au plus ancien, sans doublon.

    `lignes` : (en-tête, produit, dernier numéro, date de la commande), les plus récentes d'abord.
    Le texte gardé est celui de la commande la plus récente ; le prochain numéro suit le plus
    grand numéro déjà commandé pour ce produit avec cet en-tête."""
    gardes: dict[tuple[str, ...], EnTeteGarde] = {}
    for en_tete, produit_id, numero_fin, le in lignes:
        if not en_tete or not en_tete.get("structure"):
            continue
        cle = _cle_en_tete(en_tete)
        garde = gardes.get(cle)
        if garde is None:
            if len(gardes) >= EN_TETES_GARDES:
                continue
            garde = EnTeteGarde(en_tete=EnTete.model_validate(en_tete), utilise_le=le)
            gardes[cle] = garde
        if produit_id is not None and numero_fin is not None:
            cle_produit = str(produit_id)
            suivant = min(numero_fin + 1, NUMERO_MAX)
            garde.prochains_numeros[cle_produit] = max(
                garde.prochains_numeros.get(cle_produit, 0), suivant
            )
    return list(gardes.values())
