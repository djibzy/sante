"""Les personnages de la simulation : qui l'on peut devenir, outil par outil (socle.simulation).

Tous sont inventés. Comptes lit cette liste pour signer un jeton de simulation ; chaque service y
prend les identifiants de ses exemples. Les numéros sont réservés à la fiction (Amérique du Nord,
555-0100 à 555-0199) : ils n'appartiennent à personne. Ceux du mode test du bot finissent par 01xx
eux aussi, mais avec un autre indicatif (comptes.essai).
"""

from dataclasses import dataclass
from uuid import UUID, uuid5

_ESPACE = UUID("5e0f1c5a-7d0b-4c57-9a53-51a0a7105a11")


@dataclass(frozen=True)
class Personnage:
    outil: str
    cle: str
    libelle: str  # « Un acheteur »
    description: str  # ce que l'on peut essayer avec lui
    chemin: str  # la page où il arrive
    nom: str = ""  # vide : une personne sans compte (visiteur)
    roles: tuple[str, ...] = ()
    rang: int = 0

    @property
    def anonyme(self) -> bool:
        return not self.nom

    @property
    def id(self) -> UUID:
        return identifiant(self.outil, self.cle)

    @property
    def telephone(self) -> str:
        return f"+130355501{self.rang:02}"


def identifiant(*parties: str) -> UUID:
    """Le même d'une remise à zéro à l'autre : un lien d'exemple reste juste."""
    return uuid5(_ESPACE, "/".join(parties))


@dataclass(frozen=True)
class Outil:
    cle: str
    libelle: str
    sous_domaine: str  # vide : l'adresse principale
    role_gestion: str  # qui, en plus de l'administrateur, peut y simuler


OUTILS = (
    Outil("accueil", "Accueil", "", ""),
    Outil("boutique", "Bibou, la boutique", "boutique", "boutique:admin"),
    Outil("campagnes", "Campagnes", "campagnes", "campagnes:proprietaire"),
    Outil("formation", "Formation et espace étudiant", "formation", "formation:admin"),
    Outil("marche", "Le marché", "marche", "marche:admin"),
    Outil("prestations", "Prestations", "prestations", "prestations:admin"),
    Outil("professionnels", "Professionnels de santé", "professionnels", "professionnels:admin"),
    Outil("annuaire", "Annuaire des centres", "annuaire", "annuaire:admin"),
)

# Les liens privés (suivi d'un contrat, écran d'un partenaire) s'ouvrent avec une clé. Celles-ci
# sont publiques et n'ouvrent que des exemples.
CLE_STRUCTURE = "simulation-structure-cliente-0000000001"
CLE_PARTENAIRE = "simulation-partenaire-de-lavage-00000001"


def _suite(
    outil: str, *lignes: tuple[str, str, str, str, str, tuple[str, ...]]
) -> list[Personnage]:
    return [
        Personnage(outil, cle, libelle, description, chemin, nom, roles, rang)
        for rang, (cle, libelle, description, chemin, nom, roles) in enumerate(lignes, 1)
    ]


PERSONNAGES: tuple[Personnage, ...] = (
    *_suite(
        "accueil",
        ("visiteur", "Un visiteur", "La page d'accueil, sans être connecté.", "/", "", ()),
    ),
    *_suite(
        "boutique",
        ("visiteur", "Un visiteur", "Personnaliser et commander sans compte.", "/", "", ()),
        ("client", "Un client", "Ses commandes, son devis, une nouvelle commande.",
         "/mes-commandes", "Fatou Exemple", ()),
        ("professionnel", "Un soignant vérifié", "Le prix professionnel, au panier.",
         "/tenues-medicales", "Dr Hawa Exemple", ("boutique:pro",)),
        ("partenaire", "Un partenaire", "Les commandes confiées à un atelier extérieur.",
         "/partenaire", "Couture Exemple", ("boutique:partenaire",)),
        ("atelier", "L'atelier", "La file de fabrication, sans les numéros des clients.",
         "/atelier", "Atelier Exemple", ("boutique:atelier",)),
        ("gestion", "La gestion", "Commandes, devis, catalogue, articles à publier.",
         "/gestion", "Gestion Exemple", ("boutique:admin",)),
    ),
    *_suite(
        "campagnes",
        ("visiteur", "Un visiteur", "Les campagnes et les événements ouverts à tous.",
         "/decouvrir", "", ()),
        ("nouveau", "Une personne qui s'inscrit", "Demander à devenir bénévole ou partenaire.",
         "/demande", "Aïssata Exemple", ()),
        ("benevole", "Un bénévole", "Prendre une mission, publier, rendre ses compteurs.",
         "/benevole/aujourdhui", "Moussa Exemple", ()),
        ("partenaire", "Un partenaire", "Suivre la campagne, proposer une publication.",
         "/partenaire", "Fondation Exemple", ()),
        ("responsable", "Un responsable des bénévoles", "Confier des missions, suivre l'équipe.",
         "/campagnes", "Fanta Exemple", ()),
        ("tresorier", "Un trésorier", "Tenir le budget, et rien d'autre.",
         "/campagnes", "Oumar Exemple", ()),
        ("direction", "La direction", "Préparer, publier et suivre une campagne.",
         "/campagnes", "Mariam Exemple", ()),
        ("proprietaire", "Le propriétaire", "Tout, y compris les accès et les accords.",
         "/campagnes", "Propriétaire Exemple", ("campagnes:proprietaire",)),
    ),
    *_suite(
        "formation",
        ("visiteur", "Un visiteur", "La page publique et les packs en vente.", "/", "", ()),
        ("nouveau", "Un étudiant qui arrive", "Rejoindre sa classe avec le code DEMO26.",
         "/rejoindre", "Kadidia Exemple", ()),
        ("etudiant", "Un étudiant inscrit", "Exercices, quiz, examen blanc, révision.",
         "/espace", "Ibrahim Exemple", ()),
        ("ecole", "Le responsable d'une école", "La progression de ses classes.",
         "/ecole", "Direction École Exemple", ()),
        ("relecteur", "Un relecteur", "Relire les questions avant leur parution.",
         "/equipe", "Dr Exemple", ("formation:relecteur",)),
        ("gestion", "La gestion", "Classes, packs, paiements, abonnements.",
         "/equipe", "Gestion Exemple", ("formation:admin",)),
    ),
    *_suite(
        "marche",
        ("visiteur", "Un visiteur", "Acheter sans créer de compte.", "/", "", ()),
        ("acheteur", "Un acheteur", "Remplir son panier, commander, suivre, noter.",
         "/", "Awa Exemple", ()),
        ("vendeur", "Un vendeur", "Ses produits et ses commandes à préparer.",
         "/vendeur", "Boubacar Exemple", ()),
        ("nouveau_vendeur", "Un vendeur qui arrive", "Demander l'ouverture de sa boutique.",
         "/vendeur", "Salif Exemple", ()),
        ("equipe", "L'équipe du marché", "Relire les produits, ouvrir les boutiques.",
         "/equipe", "Équipe Exemple", ("marche:admin",)),
    ),
    *_suite(
        "prestations",
        ("visiteur", "Une structure qui se renseigne", "Demander un devis ou un rappel.",
         "/", "", ()),
        ("structure", "Une structure cliente", "Suivre son linge et écrire à l'équipe.",
         f"/contrat/CT-101?cle={CLE_STRUCTURE}", "", ()),
        ("partenaire", "Un partenaire de lavage", "Recevoir le linge et le dire prêt.",
         f"/partenaire/{identifiant('prestations', 'pressing')}?cle={CLE_PARTENAIRE}", "", ()),
        ("agent", "Un agent de collecte", "La tournée du jour, compter et rendre le linge.",
         "/equipe/tournee", "Seydou Exemple", ("prestations:terrain",)),
        ("gestion", "La gestion", "Demandes, contrats, relevés, factures.",
         "/equipe", "Gestion Exemple", ("prestations:admin",)),
    ),
    *_suite(
        "professionnels",
        ("visiteur", "Un visiteur", "Le catalogue public des formations.", "/", "", ()),
        ("nouveau", "Un soignant qui s'inscrit", "Envoyer son diplôme à vérifier.",
         "/demande", "Rokia Exemple", ()),
        ("membre", "Un professionnel vérifié", "Le canal, les offres, sa carte.",
         "/espace", "Aminata Exemple", ()),
        ("employeur", "Un employeur", "Déposer une offre d'emploi.",
         "/employeurs", "Clinique Exemple", ()),
        ("moderateur", "Un modérateur", "Vérifier un diplôme, tenir le canal.",
         "/equipe", "Modération Exemple", ("professionnels:moderateur",)),
        ("gestion", "La gestion", "Annonces, membres, réglages, chiffres.",
         "/equipe", "Gestion Exemple", ("professionnels:admin",)),
    ),
    *_suite(
        "annuaire",
        ("visiteur", "Une personne qui cherche", "Trouver un centre, signaler une erreur.",
         "/", "", ()),
        ("verificateur", "Un vérificateur", "Appeler un centre et confirmer sa fiche.",
         "/equipe", "Vérification Exemple", ("annuaire:verificateur",)),
        ("gestion", "La gestion", "Toutes les fiches, l'équipe, les réglages.",
         "/equipe", "Gestion Exemple", ("annuaire:admin",)),
    ),
)  # fmt: skip


def personnage(outil: str, cle: str) -> Personnage | None:
    return next((p for p in PERSONNAGES if p.outil == outil and p.cle == cle), None)


def outil(cle: str) -> Outil | None:
    return next((o for o in OUTILS if o.cle == cle), None)
