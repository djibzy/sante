"""Studio de communication santé : gestion des pages, création de contenus, sites et identité
visuelle des structures de santé.

Les demandes passent par le même parcours que l'entretien du linge (demande, rappel, offre).
Un contenu ne montre jamais un patient ni une donnée de santé : la règle est rappelée sur le
formulaire et dans l'offre.
"""

from dataclasses import dataclass
from enum import StrEnum

from prestations.linge import Service


class Forme(StrEnum):
    """Comment se paie le service : chaque mois, ou un projet sur devis."""

    MENSUEL = "mensuel"
    PROJET = "projet"


FORMES: dict[Forme, str] = {Forme.MENSUEL: "Forfait mensuel", Forme.PROJET: "Projet sur devis"}


@dataclass(frozen=True)
class FicheStudio:
    forme: Forme
    accroche: str
    inclus: tuple[str, ...]


STUDIO: dict[Service, FicheStudio] = {
    Service.GESTION_PAGES: FicheStudio(
        Forme.MENSUEL,
        "Vos pages tenues à jour chaque semaine, et vos messages suivis.",
        (
            "Un calendrier de publications validé avec vous chaque mois",
            "Réponses aux messages et aux commentaires, aux heures convenues",
            "Un bilan mensuel : publications, abonnés, messages reçus",
        ),
    ),
    Service.CREATION_CONTENUS: FicheStudio(
        Forme.MENSUEL,
        "Affiches, visuels et courtes vidéos pour informer vos patients.",
        (
            "Journées de dépistage, horaires, nouveaux services, conseils de prévention",
            "Chaque contenu de santé relu avant publication",
            "Au forfait mensuel ou à l'unité",
        ),
    ),
    Service.SITE_WEB: FicheStudio(
        Forme.PROJET,
        "Un site simple et rapide, lisible sur téléphone, avec vos services et vos horaires.",
        (
            "Maquette validée avec vous avant la réalisation",
            "Votre fiche sur les cartes (adresse, horaires, téléphone)",
            "Mise en ligne, puis mises à jour au forfait si vous le souhaitez",
        ),
    ),
    Service.IDENTITE_VISUELLE: FicheStudio(
        Forme.PROJET,
        "Un logo et des couleurs à vous, sur vos pages, vos tenues et vos ordonnanciers.",
        (
            "Logo, couleurs et règles d'usage",
            "Repris par Bibou pour vos tenues brodées et votre papeterie",
            "Fichiers remis pour l'impression et le web",
        ),
    ),
}


class Canal(StrEnum):
    FACEBOOK = "facebook"
    WHATSAPP = "whatsapp"
    INSTAGRAM = "instagram"
    TIKTOK = "tiktok"
    SITE = "site"
    CARTES = "cartes"


CANAUX: dict[Canal, str] = {
    Canal.FACEBOOK: "Facebook",
    Canal.WHATSAPP: "WhatsApp Business",
    Canal.INSTAGRAM: "Instagram",
    Canal.TIKTOK: "TikTok",
    Canal.SITE: "Site web",
    Canal.CARTES: "Fiche sur les cartes (Google Maps)",
}

AUCUN_PATIENT = (
    "Aucun patient ni aucune information médicale sur une personne dans vos contenus : ni photo, "
    "ni nom, ni dossier. Le studio parle de votre structure, de vos services et de prévention."
)


def est_du_studio(service: Service) -> bool:
    return service in STUDIO
