"""Ce que l'API accepte : des schémas fermés. Un champ inconnu est refusé, les textes sont
courts, les choix viennent de listes. Les réponses sont des projections écrites à la main
(campagnes.vues), par rôle : rien ne sort qui n'y soit nommé.
"""

import re
from datetime import date, datetime, time
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from campagnes import liens
from campagnes.comptages import Comptage
from campagnes.referentiel import (
    RESEAUX,
    Autorisation,
    Calcul,
    CategorieFichier,
    Cycle,
    Disponibilite,
    Espace,
    EspaceEvenement,
    GenreAffiche,
    GenreEvenement,
    Gravite,
    Mode,
    ModeChoix,
    ModeCumul,
    MotifRevue,
    NatureActivite,
    NaturePartenariat,
    NatureSignalement,
    Niveau,
    OuvertureAttestation,
    Phase,
    PosteBudget,
    Presence,
    Role,
    RoleLogo,
    SourceObjectif,
    StatutAction,
    StatutActivite,
    StatutContenu,
    StatutDemande,
    StatutEvenement,
    StatutMission,
    StatutPartenariat,
    StatutPlan,
    StatutRisque,
    StatutSignalement,
    TypeDemande,
    cibles_admises,
    nom_reseau,
)

AVERTISSEMENT = "N'écrivez jamais d'information de santé, ni sur vous, ni sur une autre personne."


def _propre(valeur: str) -> str:
    if any(ord(c) < 32 for c in valeur):
        raise ValueError("Caractère non autorisé")
    return valeur


Court = Annotated[str, StringConstraints(max_length=200), AfterValidator(_propre)]


def _propre_sur_lignes(valeur: str) -> str:
    if any(ord(c) < 32 and c != "\n" for c in valeur):
        raise ValueError("Caractère non autorisé")
    return valeur


# Une légende telle qu'on la colle dans l'appli : sur plusieurs lignes, 2 200 signes au plus
# (la limite d'Instagram).
TexteACopier = Annotated[
    str, StringConstraints(max_length=2200), AfterValidator(_propre_sur_lignes)
]
Titre = Annotated[str, StringConstraints(min_length=2, max_length=200), AfterValidator(_propre)]
Nom = Annotated[str, StringConstraints(max_length=120), AfterValidator(_propre)]
Mot = Annotated[str, StringConstraints(max_length=100), AfterValidator(_propre)]
Description = Annotated[str, StringConstraints(max_length=600), AfterValidator(_propre)]
Lien = Annotated[str, StringConstraints(max_length=1500)]
Revision = Annotated[int, Field(ge=0, le=2_000_000_000)]


# Le kit d'une publication : une légende par réseau, et les comptes publics à identifier.
TOUS_LES_RESEAUX = "tous"
_COMPTE = re.compile(r"^@?[\w.\-' ]{1,60}$")


def _compte(valeur: str) -> str:
    """Un compte à identifier, écrit comme dans l'appli : « @MinSanteMali ». Ni adresse, ni
    numéro de téléphone : un nom de compte public."""
    valeur = " ".join(valeur.split())
    if not _COMPTE.match(valeur) or valeur.lstrip("@").replace(" ", "").isdigit():
        raise ValueError("Écrivez le nom du compte, comme « @MinSanteMali ».")
    return valeur if valeur.startswith("@") else f"@{valeur}"


def _reseaux_connus(valeur: dict[str, object]) -> dict[str, object]:
    inconnus = [r for r in valeur if r != TOUS_LES_RESEAUX and r not in RESEAUX]
    if inconnus:
        raise ValueError(f"Réseau inconnu : {inconnus[0]}")
    return valeur


def _legendes(valeur: dict[str, str]) -> dict[str, str]:
    _reseaux_connus(valeur)  # type: ignore[arg-type]
    if TOUS_LES_RESEAUX in valeur:
        raise ValueError("La légende commune est le texte à publier.")
    return {r: t for r, t in valeur.items() if t}


def _comptes(valeur: dict[str, list[str]]) -> dict[str, list[str]]:
    _reseaux_connus(valeur)  # type: ignore[arg-type]
    return {r: list(dict.fromkeys(c)) for r, c in valeur.items() if c}


def _liens_comptes(valeur: dict[str, str]) -> dict[str, str]:
    """Le lien du compte de la structure sur chaque réseau : public, et de ce réseau-là (une page
    Facebook pour Facebook), pour qu'un bénévole TikTok ne reçoive jamais le lien d'une autre
    appli."""
    _reseaux_connus(valeur)  # type: ignore[arg-type]
    if TOUS_LES_RESEAUX in valeur:
        raise ValueError("Donnez le lien de votre compte réseau par réseau.")
    propres: dict[str, str] = {}
    for reseau, lien in valeur.items():
        if not lien:
            continue
        try:
            propres[reseau] = liens.lien_public(lien, reseau)
        except liens.LienInvalide as exc:
            raise ValueError(f"Lien de votre compte {nom_reseau(reseau)} : {exc}") from exc
    return propres


CompteIdentifie = Annotated[str, StringConstraints(max_length=61), AfterValidator(_compte)]
Legendes = Annotated[
    dict[Annotated[str, StringConstraints(max_length=20)], Court],
    Field(max_length=8),
    AfterValidator(_legendes),
]
LiensComptes = Annotated[
    dict[Annotated[str, StringConstraints(max_length=20)], Lien],
    Field(max_length=8),
    AfterValidator(_liens_comptes),
]
Comptes = Annotated[
    dict[
        Annotated[str, StringConstraints(max_length=20)],
        Annotated[list[CompteIdentifie], Field(max_length=10)],
    ],
    Field(max_length=9),
    AfterValidator(_comptes),
]


class Entree(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class JourneeRetenue(Entree):
    retenue: bool


# --- Accès ------------------------------------------------------------------------------------


Prenom = Annotated[str, StringConstraints(min_length=1, max_length=80), AfterValidator(_propre)]
Reference = Annotated[str, StringConstraints(max_length=20)]
Empreinte = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]


class FicheProposee(Entree):
    """Ce qu'un bénévole propose pour sa fiche. Le numéro n'y est pas : c'est celui de son
    compte. L'équipe et le rôle sont décidés par le responsable de l'annuaire."""

    prenom: Prenom
    nom: Prenom
    zone: Mot = ""
    disponibilites: list[Disponibilite] = Field(default_factory=list, max_length=5)


class DemandeEntree(Entree):
    nom: Annotated[str, StringConstraints(min_length=2, max_length=120), AfterValidator(_propre)]
    type: TypeDemande
    localite: Mot = ""
    accord: Literal[True] = Field(description="Case d'accord, décochée au départ")
    notice_version: Annotated[str, StringConstraints(max_length=40)]
    notice_empreinte: Empreinte
    campagne: Reference | None = Field(None, description="Campagne dont le recrutement est ouvert")
    # Pour un bénévole : sa fiche proposée, sa majorité déclarée, la charte lue.
    fiche: FicheProposee | None = None
    majeur: bool = False
    charte_version: Annotated[str, StringConstraints(max_length=40)] = ""
    charte_empreinte: Empreinte | Literal[""] = ""
    revision_attendue: Revision | None = None


class Habilitation(Entree):
    role: Role
    toutes_campagnes: bool = False
    campagnes: list[Annotated[str, StringConstraints(max_length=20)]] = Field(
        default_factory=list, max_length=200
    )
    structure_id: UUID | None = None
    profil_id: UUID | None = None
    expire_le: datetime | None = None
    # Direction seulement : ses espaces. Vide : tous.
    espaces: list[Espace] = Field(default_factory=list, max_length=len(Espace))


class DecisionEntree(Entree):
    action: Literal["approuver", "refuser"]
    revision_attendue: Revision
    note: Court = ""
    habilitation: Habilitation | None = None
    creer_fiche: bool = Field(
        False,
        description="Bénévole sans fiche : la créer à partir de sa demande (responsable de "
        "l'annuaire seulement)",
    )


class DemandeChoisie(Entree):
    id: UUID
    revision_attendue: Revision


class DecisionsEntree(Entree):
    """Accepter d'un coup plusieurs demandes de bénévoles."""

    demandes: list[DemandeChoisie] = Field(min_length=1, max_length=50)
    campagnes: list[Reference] = Field(
        default_factory=list,
        max_length=20,
        description="Vide : chaque bénévole reçoit la campagne nommée par sa demande",
    )


class MembreModif(Habilitation):
    pass


class EditeurEntree(Entree):
    membre_id: UUID | None = Field(None, description="Vide : le propriétaire lui-même")


class NoticeEntree(Entree):
    responsable: Court = Field("", description="Responsable du traitement (structure ou personne)")
    contact: Court = Field("", description="Où consulter, corriger ou retirer ses données")


class StructureEntree(Entree):
    nom: Titre
    type: Annotated[str, StringConstraints(max_length=80), AfterValidator(_propre)] = ""
    region: Mot = ""
    commune: Mot = ""
    contact_nom: Nom = ""
    contact_canal: Court = ""
    revision_attendue: Revision | None = None


# --- Campagnes --------------------------------------------------------------------------------


class CampagneEntree(Entree):
    nom: Titre
    theme: Court = ""
    mode: Mode = Mode.MIXTE
    structure_id: UUID | None = None
    region: Mot = ""
    commune: Mot = ""
    lieux: Court = ""
    public: Court = ""
    taille_audience: Annotated[int, Field(ge=0, le=30_000_000)] | None = None
    langues: Court = ""
    debut_le: date | None = None
    fin_le: date | None = None
    objectif: Court = ""
    changement: Court = ""
    canaux: list[Annotated[str, StringConstraints(min_length=1, max_length=60)]] = Field(
        default_factory=list, max_length=20
    )
    constat: Court = ""
    sources_constat: Court = ""
    relecture_clinique_requise: bool = True
    portail_partenaire: bool = False
    objectif_partenaire: Court = ""
    recrutement_ouvert: bool = False
    conservation_jusqu_au: date | None = None
    revision_attendue: Revision | None = None


class ValidationsEntree(Entree):
    validation_medicale: bool
    validation_direction: bool
    validation_structure: bool
    relecteur_clinique: Nom = ""
    reference_validations: Court = ""
    revision_attendue: Revision


def _couleur(valeur: str) -> str:
    """« #1B6B45 » → « #1b6b45 » ; vide : la couleur de l'organisation. Le blanc doit rester
    lisible dessus (contraste d'au moins 4,5 contre 1, la règle WCAG d'un texte courant)."""
    if not valeur:
        return ""
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", valeur):
        raise ValueError("Couleur attendue sous la forme #1b6b45.")
    if contraste_blanc(valeur) < 4.5:
        raise ValueError(
            "Cette couleur est trop claire : un texte blanc posé dessus ne se lirait pas. "
            "Choisissez une teinte plus foncée."
        )
    return valeur.lower()


def contraste_blanc(couleur: str) -> float:
    """Le contraste entre le blanc et cette couleur (de 1 à 21)."""

    def canal(hexa: str) -> float:
        v = int(hexa, 16) / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (canal(couleur[i : i + 2]) for i in (1, 3, 5))
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return 1.05 / (luminance + 0.05)


def _mot_diese(valeur: str) -> str:
    """« parlons vih » → « #ParlonsVih » ; un mot déjà d'un seul tenant garde ses majuscules."""
    mots = [m for m in re.split(r"[^\w]+", valeur) if m]
    if len(mots) < 2:
        return f"#{mots[0]}" if mots else ""
    return "#" + "".join(m[:1].upper() + m[1:] for m in mots)


class IdentiteEntree(Entree):
    """Ce qui fait reconnaître la campagne, et qui signe les attestations de ses bénévoles."""

    slogan: Annotated[str, StringConstraints(max_length=120), AfterValidator(_propre)] = ""
    mot_diese: Annotated[str, StringConstraints(max_length=50), AfterValidator(_mot_diese)] = ""
    couleur: Annotated[str, StringConstraints(max_length=7), AfterValidator(_couleur)] = ""
    logo_id: UUID | None = None
    signataire_nom: Nom = ""
    signataire_fonction: Mot = ""
    revision_attendue: Revision


class RegleAttestationEntree(Entree):
    """Quand l'attestation se débloque et s'ouvre, et si la campagne est rémunérée."""

    jours_requis: int = Field(ge=1, le=366, description="Jours de participation qui la débloquent")
    ouverture: OuvertureAttestation = OuvertureAttestation.AUTOMATIQUE
    ouverte: bool = Field(
        default=False, description="En ouverture manuelle : les téléchargements sont ouverts"
    )
    remuneree: bool = False
    revision_attendue: Revision


class LogoEntree(Entree):
    """Un logo de plus sur l'attestation : une image des fichiers de la campagne."""

    fichier_id: UUID
    role: RoleLogo
    nom: Nom = ""
    accord: Court = ""  # pour un partenaire : son accord écrit (courrier, date)


class LogosEntree(Entree):
    logos: Annotated[list[LogoEntree], Field(max_length=6)]
    revision_attendue: Revision


class CycleEntree(Entree):
    cycle: Cycle
    revision_attendue: Revision


class ActiviteEntree(Entree):
    titre: Titre
    nature: NatureActivite = NatureActivite.TERRAIN
    jour: date | None = None
    heure_debut: time | None = None
    heure_fin: time | None = None
    lieu: Court = ""
    description: Description = ""
    responsable: Nom = ""
    prevu: Annotated[int, Field(ge=0, le=1_000_000)] | None = None
    places: Annotated[int, Field(ge=1, le=500)] | None = None
    observe: Comptage = None
    preuve: Court = ""
    statut: StatutActivite = StatutActivite.A_PREPARER
    partage_partenaire: bool = False
    autorisation: Autorisation = Autorisation.SANS_OBJET
    materiel: Court = ""
    secours: Court = ""
    revision_attendue: Revision | None = None


class ContenuEntree(Entree):
    titre: Titre
    format: Annotated[str, StringConstraints(max_length=40), AfterValidator(_propre)] = ""
    canal: Mot = ""
    statut: StatutContenu = StatutContenu.IDEE
    texte_publication: Court = ""
    mots_cles: Court = ""
    legendes: Legendes = Field(default_factory=dict)
    comptes: Comptes = Field(default_factory=dict)
    # Le lien du compte de la structure, réseau par réseau : seuls les bénévoles de ce réseau le
    # reçoivent.
    liens_comptes: LiensComptes = Field(default_factory=dict)
    lien: Lien = ""
    prevu_le: date | None = None
    publie_le: date | None = None
    pretest: Court = ""
    revision_attendue: Revision | None = None


class ValidationContenu(Entree):
    valide_direction: bool
    valide_medical: bool = False
    relecteur: Nom = ""
    reference: Court = ""
    revision_attendue: Revision


# --- Annuaire et missions -----------------------------------------------------------------------


class ProfilEntree(Entree):
    prenom: Annotated[str, StringConstraints(min_length=1, max_length=80), AfterValidator(_propre)]
    nom: Annotated[str, StringConstraints(min_length=1, max_length=80), AfterValidator(_propre)]
    telephone: Annotated[str, StringConstraints(max_length=40)] = ""
    zone: Mot = ""
    equipe: Mot = ""
    disponibilites: list[Disponibilite] = Field(default_factory=list, max_length=5)
    role: Annotated[str, StringConstraints(max_length=80), AfterValidator(_propre)] = ""
    statut_demande: StatutDemande = StatutDemande.EN_ATTENTE
    revision_attendue: Revision | None = None


Cellule = Annotated[str, StringConstraints(max_length=200)]


class LigneImport(Entree):
    """Une ligne d'une liste importée : du texte brut, contrôlé ligne par ligne, pour qu'une
    erreur dans une ligne ne rejette pas toute la liste."""

    prenom: Cellule = ""
    nom: Cellule = ""
    telephone: Cellule = ""
    zone: Cellule = ""
    equipe: Cellule = ""
    disponibilites: Cellule = ""
    role: Cellule = ""


class ImportProfils(Entree):
    lignes: list[LigneImport] = Field(min_length=1, max_length=500)
    statut_demande: StatutDemande = StatutDemande.APPROUVEE


class AffectationEntree(Entree):
    profil_id: UUID
    activite_id: UUID
    titre: Titre
    jour: date | None = None
    heure_debut: time | None = None
    heure_fin: time | None = None
    referent: Annotated[
        str, StringConstraints(min_length=2, max_length=120), AfterValidator(_propre)
    ]
    statut: StatutMission = StatutMission.PROPOSEE
    presence: Presence = Presence.A_CONFIRMER
    heures: Annotated[float, Field(ge=0, le=24)] | None = None
    revision_attendue: Revision | None = None


class AnnulationEntree(Entree):
    revision_attendue: Revision


class RecrutementEntree(Entree):
    ouvert: bool
    revision_attendue: Revision


class ReponseEntree(Entree):
    reponse: Literal["accepter", "decliner"]
    revision_attendue: Revision


# --- Digital ------------------------------------------------------------------------------------


class OffreEntree(Entree):
    id: UUID | None = None
    titre: Titre
    reseau: Annotated[str, StringConstraints(max_length=20)]
    format: Annotated[str, StringConstraints(max_length=20)]
    consignes: Court = ""
    contenu_id: UUID
    contenu_version: Annotated[int, Field(ge=1)]
    lien_ressource: Lien = ""


class PlanEntree(Entree):
    jour: date
    # Le dernier jour d'une mission de longue durée ; vide : un seul jour.
    fin: date | None = None
    mode_choix: ModeChoix = ModeChoix.UNIQUE
    max_choix: Annotated[int, Field(ge=1, le=7)] = 1
    statut: StatutPlan = StatutPlan.BROUILLON
    ouvre_le: datetime | None = None
    ferme_le: datetime | None = None
    # Jusqu'à quand les bénévoles envoient leurs preuves ; vide : le lendemain à 10 h.
    rapports_jusquau: datetime | None = None
    offres: list[OffreEntree] = Field(min_length=1, max_length=14)
    revision_attendue: Revision | None = None


class ReseauFormat(Entree):
    reseau: Annotated[str, StringConstraints(max_length=20)]
    format: Annotated[str, StringConstraints(max_length=20)]


CIBLES_ADMISES = cibles_admises()


def _cible_connue(valeur: str) -> str:
    if valeur not in CIBLES_ADMISES:
        raise ValueError(f"Réseau ou format inconnu : {valeur}")
    return valeur


class PublicationDuDossier(Entree):
    """Une publication lue dans le fichier des légendes (D53), relue par la coordination : ses
    fichiers sont nommés comme dans le dossier, le serveur les retrouve parmi ceux du kit."""

    cible: Annotated[str, StringConstraints(max_length=41), AfterValidator(_cible_connue)]
    titre: Nom = ""
    fichiers: list[Annotated[str, StringConstraints(max_length=255)]] = Field(
        default_factory=list, max_length=30
    )
    texte: TexteACopier = ""
    notes: list[
        Annotated[str, StringConstraints(max_length=1000), AfterValidator(_propre_sur_lignes)]
    ] = Field(default_factory=list, max_length=12)


class LectureDuDossier(Entree):
    texte: Annotated[str, StringConstraints(max_length=60_000)]
    noms: list[Annotated[str, StringConstraints(max_length=255)]] = Field(max_length=80)


class PublicationEntree(Entree):
    """« Publier une mission » en un envoi : le texte (nouveau, ou un contenu déjà écrit), les
    réseaux, puis quand. Le reste prend des valeurs par défaut."""

    contenu_id: UUID | None = None
    titre: Titre
    texte_publication: Court = ""
    mots_cles: Court = ""
    # Une légende adaptée à un réseau (plus courte pour TikTok…), et les comptes publics à
    # identifier, pour tous les réseaux (« tous ») ou pour un seul.
    legendes: Legendes = Field(default_factory=dict)
    comptes: Comptes = Field(default_factory=dict)
    # Le lien du compte de la structure, réseau par réseau : seuls les bénévoles de ce réseau le
    # reçoivent.
    liens_comptes: LiensComptes = Field(default_factory=dict)
    lien: Lien = ""
    consignes: Court = ""
    # Un réseau et un format par offre : un dossier du jour en compte souvent huit ou plus
    # (TikTok, Reel, carrousel et story Instagram et Facebook, statut WhatsApp…).
    reseaux: list[ReseauFormat] = Field(min_length=1, max_length=24)
    # Lu dans le fichier des légendes du dossier (D53) : chaque bénévole ne voit que les
    # publications du réseau et du format qu'il prend.
    publications: list[PublicationDuDossier] = Field(default_factory=list, max_length=40)
    consignes_reseaux: dict[Annotated[str, StringConstraints(max_length=20)], TexteACopier] = Field(
        default_factory=dict, max_length=9
    )
    jour: date
    fin: date | None = None
    ouvre_le: datetime | None = None
    # L'heure où la mission ne prend plus de choix, son dernier jour ; vide : 22 h.
    ferme_le: datetime | None = None
    rapports_jusquau: datetime | None = None
    # La relecture d'un professionnel, quand la campagne l'exige : cochée par l'auteur.
    relu_par_professionnel: bool = False
    relecteur: Nom = ""
    # Le kit : les vidéos, affiches, visuels ou sons déjà déposés (sans contenu) à joindre au
    # texte.
    fichiers: list[UUID] = Field(default_factory=list, max_length=30)
    brouillon: bool = False


class AccordMission(Entree):
    accepte: bool
    revision_attendue: Revision


class RegleDePublication(Entree):
    validation_proprietaire: bool


class ObjectifEntree(Entree):
    reseau: Annotated[str, StringConstraints(max_length=20)]
    format: Annotated[str, StringConstraints(max_length=20)]
    mesure: Annotated[str, StringConstraints(max_length=20)]
    cible: Annotated[int, Field(ge=0, le=10**12)] | None = None
    source: SourceObjectif = SourceObjectif.HYPOTHESE


class ObjectifsEntree(Entree):
    objectifs: list[ObjectifEntree] = Field(max_length=120)


class ChoixEntree(Entree):
    plan_id: UUID
    offres: list[UUID] = Field(min_length=1, max_length=7)


class ReleveEntree(Entree):
    affectation_id: UUID
    publie_le: datetime
    observe_le: datetime
    lien_publication: Lien = ""
    mesures: dict[Annotated[str, StringConstraints(max_length=20)], Comptage] = Field(max_length=12)
    compte_rendu: Court = Field(
        "", description="Quelques mots sur la publication ; ni nom, ni information de santé"
    )
    revision_attendue: Revision = Field(description="0 pour un premier relevé")


class RevueEntree(Entree):
    decision: Literal["relu", "rejete"]
    motif: MotifRevue
    revision_attendue: Revision


# --- Signalements -------------------------------------------------------------------------------


class SignalementEntree(Entree):
    campagne: Reference
    nature: NatureSignalement
    message: Annotated[
        str, StringConstraints(min_length=5, max_length=200), AfterValidator(_propre)
    ]
    mission_id: UUID | None = Field(
        None,
        description="Une de mes missions de terrain, si le "
        "problème s'est produit pendant son activité",
    )


class SuiviSignalement(Entree):
    statut: StatutSignalement
    reponse: Court = ""
    revision_attendue: Revision


# --- Travail en équipe, avis ----------------------------------------------------------------------


class MissionsEquipe(Entree):
    """La même mission confiée d'un coup à une équipe, à une zone, ou aux bénévoles habilités
    sur la campagne. Au moins un critère."""

    activite_id: UUID
    titre: Titre
    referent: Annotated[
        str, StringConstraints(min_length=2, max_length=120), AfterValidator(_propre)
    ]
    equipe: Mot = ""
    zone: Mot = ""
    habilites: bool = Field(False, description="Les bénévoles dont l'accès nomme cette campagne")


class PresenceNotee(Entree):
    id: UUID
    revision_attendue: Revision
    presence: Literal["present", "absent"]
    heures: Annotated[float, Field(ge=0, le=24)] | None = None


class PresencesEntree(Entree):
    presences: list[PresenceNotee] = Field(min_length=1, max_length=200)


Note = Annotated[int, Field(ge=1, le=4)]


class AvisEntree(Entree):
    campagne: Reference
    clarte: Note
    soutien: Note
    outil: Note
    suite: Note


# --- Pilotage -------------------------------------------------------------------------------------


class EvaluationEntree(Entree):
    lecons: Court = ""
    suites: Court = ""
    revision_attendue: Revision


class ActionEntree(Entree):
    titre: Titre
    phase: Phase = Phase.MISE_EN_OEUVRE
    responsable: Nom = ""
    echeance: date | None = None
    statut: StatutAction = StatutAction.A_FAIRE
    depend_de: UUID | None = None
    preuve: Court = ""
    blocage: Court = ""
    revision_attendue: Revision | None = None


class RisqueEntree(Entree):
    titre: Titre
    probabilite: Gravite = Gravite.MOYENNE
    gravite: Gravite = Gravite.MOYENNE
    parade: Court = ""
    responsable: Nom = ""
    statut: StatutRisque = StatutRisque.OUVERT
    revision_attendue: Revision | None = None


class IndicateurEntree(Entree):
    code: Annotated[str, StringConstraints(max_length=8), AfterValidator(_propre)] = ""
    libelle: Titre
    definition: Court = ""
    source: Court = ""
    niveau: Niveau = Niveau.REALISATIONS
    calcul: Calcul = Calcul.SAISIE
    cumul: ModeCumul = ModeCumul.SOMME
    personnes: bool = False
    cible: Annotated[int, Field(ge=0, le=10**12)] | None = None
    partage_partenaire: bool = False
    revision_attendue: Revision | None = None


class ValeurSemaine(Entree):
    semaine: Annotated[int, Field(ge=0, le=104)]
    # Un nombre, « moins de 5 » pour un indicateur qui compte des personnes, ou rien (efface).
    valeur: Annotated[int, Field(ge=0, le=10**12)] | Literal["moins de 5"] | None = None


class ValeursEntree(Entree):
    valeurs: list[ValeurSemaine] = Field(min_length=1, max_length=105)
    revision_attendue: Revision


# --- Moyens : fichiers, budget, partenariats ------------------------------------------------------

Montant = Annotated[int, Field(ge=0, le=10**12, description="En FCFA, sans décimale")]


class FichierReglages(Entree):
    """Le fichier lui-même ne se remplace pas : on en dépose un autre. Ceci règle son nom, son
    rangement et à qui il est remis."""

    nom: Annotated[str, StringConstraints(min_length=1, max_length=150), AfterValidator(_propre)]
    categorie: CategorieFichier
    pour_benevoles: bool = False
    pour_partenaires: bool = False
    # Réseaux et formats visés (« tiktok:video ») ; vide : pour tous.
    cibles: list[str] = Field(default_factory=list, max_length=40)
    # Le jour de publication prévu ; vide : aucun.
    jour: date | None = None
    revision_attendue: Revision


class FichierAAnalyser(Entree):
    """Ce que le navigateur sait d'un fichier avant de l'envoyer : son chemin dans le dossier
    choisi, son type et ses dimensions (aucune pour un PDF ou un son)."""

    chemin: Annotated[str, StringConstraints(min_length=1, max_length=500)]
    type: Annotated[str, StringConstraints(max_length=80)] = ""
    largeur: Annotated[int, Field(ge=1, le=100_000)] | None = None
    hauteur: Annotated[int, Field(ge=1, le=100_000)] | None = None


class AnalyseEntree(Entree):
    fichiers: list[FichierAAnalyser] = Field(min_length=1, max_length=500)


class ReglageGroupe(Entree):
    id: UUID
    cibles: list[str] = Field(default_factory=list, max_length=40)
    jour: date | None = None
    revision_attendue: Revision


class ReglagesGroupes(Entree):
    """Le rattrapage : les réseaux et le jour de plusieurs fichiers, vérifiés dans un tableau."""

    fichiers: list[ReglageGroupe] = Field(min_length=1, max_length=250)


class LigneBudgetEntree(Entree):
    poste: Titre
    categorie: PosteBudget = PosteBudget.AUTRE
    prevu: Montant = 0
    engage: Montant = 0
    paye: Montant = 0
    note: Court = ""
    revision_attendue: Revision | None = None


class PartenariatEntree(Entree):
    structure_id: UUID
    nature: NaturePartenariat = NaturePartenariat.FINANCIER
    objet: Titre
    montant_demande: Montant | None = None
    montant_promis: Montant | None = None
    montant_recu: Montant | None = None
    statut: StatutPartenariat = StatutPartenariat.A_CONTACTER
    prochaine_action: Court = ""
    echeance: date | None = None
    contrepartie: Court = ""
    contrepartie_rendue: bool = False
    revision_attendue: Revision | None = None


class SuppressionDefinitive(Entree):
    """La référence de la campagne, retapée : c'est ce qui confirme une suppression sans retour."""

    confirmation: str = Field(max_length=40)


def _lien_affiche(valeur: str) -> str:
    """Une page de l'outil (« /missions ») ou une adresse https ; rien d'autre."""
    if not valeur or re.fullmatch(r"/(?!/)[^\s\\]*", valeur):
        return valeur
    try:
        return liens.lien_public(valeur)
    except liens.LienInvalide as exc:
        raise ValueError(str(exc)) from exc


class AfficheEntree(Entree):
    genre: GenreAffiche
    titre: Titre
    texte: Description = ""
    lien: Annotated[Lien, AfterValidator(_lien_affiche)] = ""
    libelle_lien: Annotated[str, StringConstraints(max_length=40), AfterValidator(_propre)] = ""
    visible: bool = True
    debut_le: date | None = None
    jusqu_au: date | None = None
    revision_attendue: Revision | None = None


def _lien_public(valeur: str) -> str:
    """Une adresse https, pour rejoindre ou revoir un événement."""
    if not valeur:
        return valeur
    try:
        return liens.lien_public(valeur)
    except liens.LienInvalide as exc:
        raise ValueError(str(exc)) from exc


class EvenementEntree(Entree):
    espace: EspaceEvenement
    genre: GenreEvenement
    titre: Titre
    description: Description = ""
    intervenant: Court = ""
    partenaires: Court = ""
    jour: date
    heure_debut: time | None = None
    heure_fin: time | None = None
    lieu: Court = ""
    lien: Annotated[Lien, AfterValidator(_lien_public)] = ""
    places: Annotated[int, Field(ge=1, le=10_000)] | None = None
    statut: StatutEvenement = StatutEvenement.BROUILLON
    participants: Comptage = None
    compte_rendu: Description = ""
    rediffusion: Annotated[Lien, AfterValidator(_lien_public)] = ""
    revision_attendue: Revision | None = None


Recit = Annotated[str, StringConstraints(max_length=3000), AfterValidator(_propre_sur_lignes)]


class RapportEntree(Entree):
    titre: Titre
    recit: Recit = ""
    appris: Recit = ""
    reutiliser: Recit = ""
    publier: bool = False
    revision_attendue: Revision | None = None


class ParticipationEntree(Entree):
    """« Nous voulons y prendre part » : ce que la structure apporte à une mission."""

    activite_id: UUID
    nature: NaturePartenariat
    apport: Court = ""


class CampagneProposee(Entree):
    """La campagne de sensibilisation qu'un partenaire voudrait mener."""

    nom: Titre
    theme: Court = ""
    objectif: Titre
    public: Court = ""
    commune: Mot = ""
    debut_le: date | None = None
    fin_le: date | None = None
    nature: NaturePartenariat = NaturePartenariat.AUTRE
    apport: Court = ""


class ReponseProposition(Entree):
    reponse: Literal["accepter", "decliner"]
    note: Court = ""
    revision_attendue: Revision
