"""Listes fermées du produit : rôles, états, disponibilités, catalogue digital.

Tout ce qu'une personne peut choisir vient d'ici ; rien d'autre n'est accepté par l'API.
"""

from enum import StrEnum


class Role(StrEnum):
    PROPRIETAIRE = "proprietaire"
    DIRECTION = "direction"
    RESPONSABLE = "responsable_benevoles"
    BENEVOLE = "benevole"
    PARTENAIRE = "partenaire"


LIBELLES_ROLE = {
    Role.PROPRIETAIRE: "Propriétaire",
    Role.DIRECTION: "Direction",
    Role.RESPONSABLE: "Responsable bénévoles",
    Role.BENEVOLE: "Bénévole",
    Role.PARTENAIRE: "Partenaire",
}
# Rôles qu'une habilitation locale peut porter (le propriétaire vient du service Comptes).
ROLES_LOCAUX = (Role.DIRECTION, Role.RESPONSABLE, Role.BENEVOLE, Role.PARTENAIRE)
PILOTAGE = (Role.PROPRIETAIRE, Role.DIRECTION)
COORDINATION = (Role.PROPRIETAIRE, Role.DIRECTION, Role.RESPONSABLE)
# Rôles d'équipe qui peuvent aussi agir comme bénévoles, une fois liés à leur propre fiche de
# l'annuaire (« double casquette ») : ils publient et rendent leurs missions comme les autres.
DOUBLE_CASQUETTE = (Role.DIRECTION, Role.RESPONSABLE)


class Espace(StrEnum):
    """Les espaces de travail d'une campagne. Un membre de la direction les a tous, ou seulement
    ceux qu'on lui a donnés (un trésorier : le budget)."""

    CADRAGE = "cadrage"
    PUBLICATIONS = "publications"
    BENEVOLES = "benevoles"
    BUDGET = "budget"
    RESULTATS = "resultats"


LIBELLES_ESPACE = {
    Espace.CADRAGE: "Cadrage",
    Espace.PUBLICATIONS: "Publications",
    Espace.BENEVOLES: "Bénévoles",
    Espace.BUDGET: "Budget",
    Espace.RESULTATS: "Résultats",
}


class Mode(StrEnum):
    PHYSIQUE = "physique"
    DIGITALE = "digitale"
    MIXTE = "mixte"


class Cycle(StrEnum):
    BROUILLON = "brouillon"
    PRET = "pret"
    EN_COURS = "en_cours"
    EN_PAUSE = "en_pause"
    CLOTUREE = "cloturee"
    ARCHIVEE = "archivee"


LIBELLES_CYCLE = {
    Cycle.BROUILLON: "Brouillon",
    Cycle.PRET: "Prêt",
    Cycle.EN_COURS: "En cours",
    Cycle.EN_PAUSE: "En pause",
    Cycle.CLOTUREE: "Clôturée",
    Cycle.ARCHIVEE: "Archivée",
}
FERMEES = (Cycle.CLOTUREE, Cycle.ARCHIVEE)
# Lancée : prête, en cours ou en pause. Ses prérequis de lancement ne se retirent plus.
LANCEES = (Cycle.PRET, Cycle.EN_COURS, Cycle.EN_PAUSE)


class OuvertureAttestation(StrEnum):
    """Quand un bénévole qui a atteint le seuil peut télécharger son attestation."""

    AUTOMATIQUE = "automatique"  # dès le seuil atteint
    FIN = "fin"  # à la fin de la campagne
    MANUELLE = "manuelle"  # quand la coordination ouvre les téléchargements


LIBELLES_OUVERTURE = {
    OuvertureAttestation.AUTOMATIQUE: "Dès que le bénévole atteint le seuil",
    OuvertureAttestation.FIN: "À la fin de la campagne, pour ceux qui ont atteint le seuil",
    OuvertureAttestation.MANUELLE: "Quand j'ouvre les téléchargements",
}
# En pause : la coordination prépare toujours, mais aucun bénévole ne prend de nouvelle mission
# et aucun rappel ne part.


class StatutActivite(StrEnum):
    A_PREPARER = "a_preparer"
    CONFIRMEE = "confirmee"
    REALISEE = "realisee"
    REPORTEE = "reportee"
    ANNULEE = "annulee"


LIBELLES_ACTIVITE = {
    StatutActivite.A_PREPARER: "À préparer",
    StatutActivite.CONFIRMEE: "Confirmée",
    StatutActivite.REALISEE: "Réalisée",
    StatutActivite.REPORTEE: "Reportée",
    StatutActivite.ANNULEE: "Annulée",
}


class NatureActivite(StrEnum):
    """Ce qu'est une activité : une séance avec le public, une formation des bénévoles, la création
    d'un contenu (affiche, vidéo, texte), ou un direct en ligne. Le bilan les compte séparément."""

    TERRAIN = "terrain"
    FORMATION = "formation"
    CREATION = "creation"
    DIRECT = "direct"


LIBELLES_NATURE = {
    NatureActivite.TERRAIN: "Activité de terrain",
    NatureActivite.FORMATION: "Formation des bénévoles",
    NatureActivite.CREATION: "Création de contenu",
    NatureActivite.DIRECT: "Direct en ligne",
}


class Famille(StrEnum):
    """Où se passe une mission : la première question que l'on se pose devant le catalogue."""

    TERRAIN = "terrain"
    EN_LIGNE = "en_ligne"


LIBELLES_FAMILLE = {Famille.TERRAIN: "Sur le terrain", Famille.EN_LIGNE: "En ligne"}


class TypeMission(StrEnum):
    """Ce que l'on fait dans une mission. Une activité donne son type par sa nature ; une
    publication vient d'un plan digital."""

    TERRAIN = "terrain"
    FORMATION = "formation"
    CREATION = "creation"
    PUBLICATION = "publication"
    DIRECT = "direct"


# Le classement du catalogue, dans l'ordre de l'écran : le type, sa famille, son nom.
CLASSEMENT_MISSIONS = {
    TypeMission.TERRAIN: (Famille.TERRAIN, "Action de terrain"),
    TypeMission.FORMATION: (Famille.TERRAIN, "Formation"),
    TypeMission.CREATION: (Famille.EN_LIGNE, "Création de contenu"),
    TypeMission.PUBLICATION: (Famille.EN_LIGNE, "Publication"),
    TypeMission.DIRECT: (Famille.EN_LIGNE, "Direct en ligne"),
}


class StatutContenu(StrEnum):
    IDEE = "idee"
    SCRIPT = "script"
    A_VALIDER = "a_valider"
    PRET = "pret"
    PUBLIE = "publie"


LIBELLES_CONTENU = {
    StatutContenu.IDEE: "Idée",
    StatutContenu.SCRIPT: "Script",
    StatutContenu.A_VALIDER: "À valider",
    StatutContenu.PRET: "Prêt",
    StatutContenu.PUBLIE: "Publié",
}


class Disponibilite(StrEnum):
    MATIN = "matin"
    APRES_MIDI = "apres_midi"
    SOIR = "soir"
    WEEK_END = "week_end"
    INDISPONIBLE = "indisponible"


LIBELLES_DISPONIBILITE = {
    Disponibilite.MATIN: "Matin",
    Disponibilite.APRES_MIDI: "Après-midi",
    Disponibilite.SOIR: "Soir",
    Disponibilite.WEEK_END: "Week-end",
    Disponibilite.INDISPONIBLE: "Indisponible",
}


class StatutDemande(StrEnum):
    EN_ATTENTE = "en_attente"
    APPROUVEE = "approuvee"
    REFUSEE = "refusee"


LIBELLES_DEMANDE = {
    StatutDemande.EN_ATTENTE: "En attente",
    StatutDemande.APPROUVEE: "Approuvée",
    StatutDemande.REFUSEE: "Refusée",
}


class TypeDemande(StrEnum):
    EQUIPE = "equipe"
    BENEVOLE = "benevole"
    PARTENAIRE = "partenaire"


LIBELLES_TYPE_DEMANDE = {
    TypeDemande.EQUIPE: "Équipe",
    TypeDemande.BENEVOLE: "Bénévolat",
    TypeDemande.PARTENAIRE: "Partenariat",
}


class StatutMembre(StrEnum):
    ACTIF = "actif"
    RETIRE = "retire"


class Genre(StrEnum):
    PHYSIQUE = "physique"
    DIGITALE = "digitale"


class StatutMission(StrEnum):
    PROPOSEE = "proposee"
    ACCEPTEE = "acceptee"
    BRIEFEE = "briefee"
    REALISEE = "realisee"
    ANNULEE = "annulee"


LIBELLES_MISSION = {
    StatutMission.PROPOSEE: "Proposée",
    StatutMission.ACCEPTEE: "Acceptée",
    StatutMission.BRIEFEE: "Briefée",
    StatutMission.REALISEE: "Réalisée",
    StatutMission.ANNULEE: "Annulée",
}


class Presence(StrEnum):
    A_CONFIRMER = "a_confirmer"
    PRESENT = "present"
    ABSENT = "absent"


LIBELLES_PRESENCE = {
    Presence.A_CONFIRMER: "À confirmer",
    Presence.PRESENT: "Présent",
    Presence.ABSENT: "Absent",
}


class Reponse(StrEnum):
    AUCUNE = ""
    ACCEPTEE = "acceptee"
    REFUSEE = "refusee"


class ModeChoix(StrEnum):
    UNIQUE = "unique"
    MULTIPLE = "multiple"


class StatutPlan(StrEnum):
    BROUILLON = "brouillon"
    # Publiée par une direction dont l'organisation demande l'accord du propriétaire : elle
    # attend cet accord avant d'être montrée aux bénévoles.
    A_VALIDER = "a_valider"
    PUBLIE = "publie"
    FERME = "ferme"


LIBELLES_PLAN = {
    StatutPlan.BROUILLON: "Brouillon",
    StatutPlan.A_VALIDER: "À valider",
    StatutPlan.PUBLIE: "Publié",
    StatutPlan.FERME: "Fermé",
}


class StatutReleve(StrEnum):
    SOUMIS = "soumis"
    RELU = "relu"
    REJETE = "rejete"


LIBELLES_RELEVE = {
    StatutReleve.SOUMIS: "Déclaré, à relire",
    StatutReleve.RELU: "Relu",
    StatutReleve.REJETE: "Non retenu",
}


class MotifRevue(StrEnum):
    A_VERIFIER = "a_verifier"
    DECLARATION_CONFIRMEE = "declaration_confirmee"
    INCOMPLET = "incomplet"
    DOUBLON = "doublon"
    INCOHERENT = "incoherent"


LIBELLES_MOTIF = {
    MotifRevue.A_VERIFIER: "À vérifier",
    MotifRevue.DECLARATION_CONFIRMEE: "Déclaration confirmée",
    MotifRevue.INCOMPLET: "Relevé incomplet",
    MotifRevue.DOUBLON: "Doublon",
    MotifRevue.INCOHERENT: "Chiffres incohérents",
}


class SourceObjectif(StrEnum):
    HYPOTHESE = "hypothese"
    APPROUVE = "approuve"


# --- Catalogue digital ------------------------------------------------------------------------
# Par réseau et par format, les seuls compteurs qu'un bénévole peut déclarer. Une vue n'est pas
# une personne ; les abonnés ne sont pas des personnes atteintes.

FORMATS = {
    "publication": "Publication",
    "story": "Story",
    "reel": "Reel",
    "video": "Vidéo",
    "statut": "Statut",
    "spotlight": "Spotlight",
    "short": "Short",
}
MESURES = {
    "vues": "Vues",
    "impressions": "Impressions",
    "portee": "Comptes ou visiteurs touchés",
    "reactions": "Réactions / mentions J'aime",
    "partages": "Partages",
    "commentaires": "Commentaires (nombre)",
    "clics": "Clics",
    "vues_engagees": "Vues engagées",
    "republications": "Republications",
}
_INTERACTIONS = ["reactions", "partages", "commentaires"]
RESEAUX: dict[str, dict[str, object]] = {
    "facebook": {
        "nom": "Facebook",
        "hotes": ("facebook.com", "fb.watch"),
        "formats": {
            "publication": ["vues", "portee", *_INTERACTIONS, "clics"],
            "story": ["vues", "portee", "reactions", "partages", "clics"],
            "reel": ["vues", "portee", *_INTERACTIONS, "clics"],
            "video": ["vues", "portee", *_INTERACTIONS, "clics"],
        },
    },
    "instagram": {
        "nom": "Instagram",
        "hotes": ("instagram.com",),
        "formats": {
            "publication": ["vues", "portee", *_INTERACTIONS, "clics"],
            "story": ["vues", "portee", "reactions", "partages", "clics"],
            "reel": ["vues", "portee", *_INTERACTIONS, "clics"],
        },
    },
    "whatsapp": {
        "nom": "WhatsApp",
        "hotes": ("whatsapp.com", "wa.me"),
        "formats": {"statut": ["vues"]},
    },
    "snapchat": {
        "nom": "Snapchat",
        "hotes": ("snapchat.com",),
        "formats": {
            "story": ["vues", "portee", "partages", "clics"],
            "spotlight": ["vues", "portee", "reactions", "partages"],
        },
    },
    "tiktok": {
        "nom": "TikTok",
        "hotes": ("tiktok.com",),
        "formats": {"video": ["vues", "portee", *_INTERACTIONS]},
    },
    "youtube": {
        "nom": "YouTube",
        "hotes": ("youtube.com", "youtu.be"),
        "formats": {
            "video": ["vues", "portee", *_INTERACTIONS, "clics"],
            "short": ["vues", "vues_engagees", "portee", *_INTERACTIONS],
        },
    },
    "linkedin": {
        "nom": "LinkedIn",
        "hotes": ("linkedin.com", "lnkd.in"),
        "formats": {
            "publication": ["impressions", "reactions", "commentaires", "republications", "clics"],
            "video": ["vues", "impressions", "reactions", "commentaires", "republications"],
        },
    },
    "x": {
        "nom": "X",
        "hotes": ("x.com", "twitter.com"),
        "formats": {
            "publication": ["impressions", "reactions", "republications", "commentaires", "clics"],
            "video": [
                "vues",
                "impressions",
                "reactions",
                "republications",
                "commentaires",
                "clics",
            ],
        },
    },
}
# Sans lien de publication possible : la mesure reste une déclaration visible du seul auteur.
SANS_LIEN = {("whatsapp", "statut"), ("snapchat", "story")}


def mesures_admises(reseau: str, format_: str) -> list[str]:
    formats = RESEAUX.get(reseau, {}).get("formats", {})
    assert isinstance(formats, dict)
    valeur = formats.get(format_, [])
    return list(valeur)


def cibles_admises() -> dict[str, str]:
    """Les déclinaisons possibles d'un support : « tiktok:video » → « TikTok · Vidéo »."""
    cibles: dict[str, str] = {}
    for reseau, fiche in RESEAUX.items():
        formats = fiche["formats"]
        assert isinstance(formats, dict)
        for format_ in formats:
            cibles[f"{reseau}:{format_}"] = f"{nom_reseau(reseau)} · {FORMATS[format_]}"
    return cibles


def nom_reseau(reseau: str) -> str:
    return str(RESEAUX.get(reseau, {}).get("nom", reseau))


def hotes(reseau: str) -> tuple[str, ...]:
    valeur = RESEAUX.get(reseau, {}).get("hotes", ())
    assert isinstance(valeur, tuple)
    return valeur


class NatureSignalement(StrEnum):
    SECURITE = "securite"
    COMPORTEMENT = "comportement"
    MATERIEL = "materiel"
    ORGANISATION = "organisation"
    AUTRE = "autre"


LIBELLES_SIGNALEMENT = {
    NatureSignalement.SECURITE: "Sécurité d'une personne",
    NatureSignalement.COMPORTEMENT: "Comportement déplacé",
    NatureSignalement.MATERIEL: "Matériel ou lieu",
    NatureSignalement.ORGANISATION: "Organisation",
    NatureSignalement.AUTRE: "Autre",
}


class StatutSignalement(StrEnum):
    OUVERT = "ouvert"
    EN_COURS = "en_cours"
    CLOS = "clos"


LIBELLES_SUIVI = {
    StatutSignalement.OUVERT: "Reçu",
    StatutSignalement.EN_COURS: "Pris en charge",
    StatutSignalement.CLOS: "Clos",
}


# --- L'avis des bénévoles en fin de campagne --------------------------------------------------
# Quatre questions fermées, quatre réponses : aucun texte libre. Seuls des totaux sont gardés,
# et ils ne se lisent qu'à partir de cinq réponses.


class QuestionAvis(StrEnum):
    CLARTE = "clarte"
    SOUTIEN = "soutien"
    OUTIL = "outil"
    SUITE = "suite"


LIBELLES_AVIS = {
    QuestionAvis.CLARTE: "J'ai su ce que j'avais à faire",
    QuestionAvis.SOUTIEN: "J'ai trouvé de l'aide quand j'en avais besoin",
    QuestionAvis.OUTIL: "L'outil a été facile à utiliser sur mon téléphone",
    QuestionAvis.SUITE: "Je participerais à une prochaine campagne",
}
NOTES_AVIS = {1: "Pas du tout", 2: "Plutôt non", 3: "Plutôt oui", 4: "Tout à fait"}


# --- Pilotage -------------------------------------------------------------------------------------
# Les étapes d'une campagne de communication pour la santé (P-Process) : chaque action du plan
# appartient à l'une d'elles.


class Phase(StrEnum):
    ANALYSE = "analyse"
    STRATEGIE = "strategie"
    CREATION = "creation"
    MISE_EN_OEUVRE = "mise_en_oeuvre"
    EVALUATION = "evaluation"


LIBELLES_PHASE = {
    Phase.ANALYSE: "Analyse de la situation",
    Phase.STRATEGIE: "Stratégie",
    Phase.CREATION: "Création et pré-test",
    Phase.MISE_EN_OEUVRE: "Mise en œuvre et suivi",
    Phase.EVALUATION: "Évaluation et suite",
}


class StatutAction(StrEnum):
    A_FAIRE = "a_faire"
    EN_COURS = "en_cours"
    FAITE = "faite"
    BLOQUEE = "bloquee"
    ABANDONNEE = "abandonnee"


LIBELLES_ACTION = {
    StatutAction.A_FAIRE: "À faire",
    StatutAction.EN_COURS: "En cours",
    StatutAction.FAITE: "Faite",
    StatutAction.BLOQUEE: "Bloquée",
    StatutAction.ABANDONNEE: "Abandonnée",
}
ACTIONS_OUVERTES = (StatutAction.A_FAIRE, StatutAction.EN_COURS, StatutAction.BLOQUEE)


class Niveau(StrEnum):
    """La place d'un indicateur dans le modèle logique : ce qu'on engage, ce qu'on fait, ce
    qui est produit, ce qui change."""

    MOYENS = "moyens"
    ACTIVITES = "activites"
    REALISATIONS = "realisations"
    EFFETS = "effets"


LIBELLES_NIVEAU = {
    Niveau.MOYENS: "Moyens",
    Niveau.ACTIVITES: "Activités",
    Niveau.REALISATIONS: "Réalisations",
    Niveau.EFFETS: "Effets",
}


class Calcul(StrEnum):
    """Un indicateur se saisit chaque semaine, ou se calcule sur ce que l'outil sait déjà."""

    SAISIE = ""
    CONTENUS_PUBLIES = "contenus_publies"
    DIRECTS_TENUS = "directs_tenus"
    SEANCES_TENUES = "seances_tenues"
    PARTICIPATIONS = "participations"
    BENEVOLES_FORMES = "benevoles_formes"
    MISSIONS_REALISEES = "missions_realisees"
    PUBLICATIONS_DECLAREES = "publications_declarees"


LIBELLES_CALCUL = {
    Calcul.SAISIE: "Saisi chaque semaine",
    Calcul.CONTENUS_PUBLIES: "Contenus publiés (calendrier des publications)",
    Calcul.DIRECTS_TENUS: "Directs en ligne tenus",
    Calcul.SEANCES_TENUES: "Séances de terrain tenues",
    Calcul.PARTICIPATIONS: "Participations observées aux séances de terrain",
    Calcul.BENEVOLES_FORMES: "Bénévoles présents à une formation",
    Calcul.MISSIONS_REALISEES: "Missions de terrain réalisées",
    Calcul.PUBLICATIONS_DECLAREES: "Publications déclarées par les bénévoles",
}


class ModeCumul(StrEnum):
    """Le total d'un indicateur saisi : la somme des semaines, ou la dernière valeur relevée
    (un compteur qui ne redescend pas, comme un nombre d'abonnés)."""

    SOMME = "somme"
    DERNIER = "dernier"


class Gravite(StrEnum):
    FAIBLE = "faible"
    MOYENNE = "moyenne"
    FORTE = "forte"


LIBELLES_GRAVITE = {Gravite.FAIBLE: "Faible", Gravite.MOYENNE: "Moyenne", Gravite.FORTE: "Forte"}


class StatutRisque(StrEnum):
    OUVERT = "ouvert"
    SURVEILLE = "surveille"
    CLOS = "clos"


LIBELLES_RISQUE = {
    StatutRisque.OUVERT: "À traiter",
    StatutRisque.SURVEILLE: "Sous surveillance",
    StatutRisque.CLOS: "Clos",
}


class Autorisation(StrEnum):
    """L'accord du lieu qui accueille une activité."""

    SANS_OBJET = "sans_objet"
    A_DEMANDER = "a_demander"
    DEMANDEE = "demandee"
    OBTENUE = "obtenue"


LIBELLES_AUTORISATION = {
    Autorisation.SANS_OBJET: "Pas d'autorisation nécessaire",
    Autorisation.A_DEMANDER: "Autorisation à demander",
    Autorisation.DEMANDEE: "Autorisation demandée",
    Autorisation.OBTENUE: "Autorisation obtenue",
}


# --- Moyens : fichiers, budget, partenariats -----------------------------------------------------


class CategorieFichier(StrEnum):
    SUPPORT = "support"
    SCRIPT = "script"
    QUIZ = "quiz"
    QUESTIONNAIRE = "questionnaire"
    IDENTITE = "identite"
    ANALYSE = "analyse"
    PREUVE = "preuve"
    RAPPORT = "rapport"
    AUTRE = "autre"


class RoleLogo(StrEnum):
    """La place d'un logo sur l'attestation, en plus de celui de la campagne."""

    PORTEUR = "porteur"  # la structure qui porte la campagne (« Une campagne … »)
    THEME = "theme"  # le symbole du thème : le ruban rouge, par exemple
    PARTENAIRE = "partenaire"  # une structure partenaire, après son accord écrit


LIBELLES_ROLE_LOGO = {
    RoleLogo.PORTEUR: "Structure qui porte la campagne",
    RoleLogo.THEME: "Symbole du thème",
    RoleLogo.PARTENAIRE: "Structure partenaire",
}
# Combien de logos de chaque sorte tiennent sur la page sans la charger.
LOGOS_MAX = {RoleLogo.PORTEUR: 1, RoleLogo.THEME: 1, RoleLogo.PARTENAIRE: 4}


LIBELLES_FICHIER = {
    CategorieFichier.SUPPORT: "Support à diffuser (visuel, audio, vidéo)",
    CategorieFichier.SCRIPT: "Script ou fiche d'animation",
    CategorieFichier.QUIZ: "Quiz et son corrigé",
    CategorieFichier.QUESTIONNAIRE: "Questionnaire anonyme",
    CategorieFichier.IDENTITE: "Identité visuelle (logo, charte)",
    CategorieFichier.ANALYSE: "Analyse de départ, étude",
    CategorieFichier.PREUVE: "Preuve en totaux (statistiques, compte rendu)",
    CategorieFichier.RAPPORT: "Rapport",
    CategorieFichier.AUTRE: "Autre document de la campagne",
}


class PosteBudget(StrEnum):
    COMMUNICATION = "communication"
    IMPRESSION = "impression"
    DEPLACEMENTS = "deplacements"
    MATERIEL = "materiel"
    RESTAURATION = "restauration"
    LOCATION = "location"
    PRESTATIONS = "prestations"
    DEFRAIEMENTS = "defraiements"
    IMPREVUS = "imprevus"
    AUTRE = "autre"


LIBELLES_POSTE = {
    PosteBudget.COMMUNICATION: "Communication et diffusion",
    PosteBudget.IMPRESSION: "Impression",
    PosteBudget.DEPLACEMENTS: "Déplacements",
    PosteBudget.MATERIEL: "Matériel",
    PosteBudget.RESTAURATION: "Restauration",
    PosteBudget.LOCATION: "Location de lieux",
    PosteBudget.PRESTATIONS: "Prestations",
    PosteBudget.DEFRAIEMENTS: "Défraiement des bénévoles",
    PosteBudget.IMPREVUS: "Imprévus",
    PosteBudget.AUTRE: "Autre",
}


class NaturePartenariat(StrEnum):
    FINANCIER = "financier"
    MATERIEL = "materiel"
    TECHNIQUE = "technique"
    COMMUNICATION = "communication"
    LIEU = "lieu"
    AUTRE = "autre"


class GenreAffiche(StrEnum):
    """Ce que l'équipe pose sur la page d'accueil, lisible par tous."""

    BANNIERE = "banniere"  # la grande image du haut
    PUBLICATION = "publication"
    PUBLICITE = "publicite"


LIBELLES_AFFICHE = {
    GenreAffiche.BANNIERE: "Grande image",
    GenreAffiche.PUBLICATION: "Publication",
    GenreAffiche.PUBLICITE: "Publicité",
}


class EspaceEvenement(StrEnum):
    """Les deux espaces du programme : parler à tous, ou apprendre."""

    SENSIBILISATION = "sensibilisation"
    FORMATION = "formation"


class GenreEvenement(StrEnum):
    """Un rendez-vous ouvert au public, à ne pas confondre avec une mission de bénévole."""

    WEBINAIRE = "webinaire"
    EXPOSE = "expose"
    LIVE = "live"  # sur un réseau social : son lien est public


class StatutEvenement(StrEnum):
    BROUILLON = "brouillon"
    ANNONCE = "annonce"
    TENU = "tenu"
    ANNULE = "annule"


LIBELLES_ESPACE_EVENEMENT = {
    EspaceEvenement.SENSIBILISATION: "Sensibilisation",
    EspaceEvenement.FORMATION: "Formation",
}
LIBELLES_GENRE_EVENEMENT = {
    GenreEvenement.WEBINAIRE: "Webinaire",
    GenreEvenement.EXPOSE: "Exposé",
    GenreEvenement.LIVE: "Live",
}
LIBELLES_EVENEMENT = {
    StatutEvenement.BROUILLON: "Brouillon",
    StatutEvenement.ANNONCE: "Annoncé",
    StatutEvenement.TENU: "Tenu",
    StatutEvenement.ANNULE: "Annulé",
}


class GenreProposition(StrEnum):
    """Ce qu'un partenaire propose depuis son espace."""

    PARTICIPATION = "participation"  # prendre part à une mission du catalogue
    CAMPAGNE = "campagne"  # sa propre campagne de sensibilisation


class StatutProposition(StrEnum):
    EN_ATTENTE = "en_attente"
    ACCEPTEE = "acceptee"
    DECLINEE = "declinee"
    RETIREE = "retiree"


LIBELLES_PROPOSITION = {
    StatutProposition.EN_ATTENTE: "En attente de réponse",
    StatutProposition.ACCEPTEE: "Acceptée",
    StatutProposition.DECLINEE: "Pas cette fois",
    StatutProposition.RETIREE: "Retirée",
}

LIBELLES_PARTENARIAT = {
    NaturePartenariat.FINANCIER: "Financement",
    NaturePartenariat.MATERIEL: "Don de matériel",
    NaturePartenariat.TECHNIQUE: "Appui technique",
    NaturePartenariat.COMMUNICATION: "Relais de communication",
    NaturePartenariat.LIEU: "Mise à disposition d'un lieu",
    NaturePartenariat.AUTRE: "Autre soutien",
}


class StatutPartenariat(StrEnum):
    A_CONTACTER = "a_contacter"
    DEMANDE = "demande"
    PROMIS = "promis"
    RECU = "recu"
    REFUSE = "refuse"
    CLOS = "clos"


LIBELLES_SUIVI_PARTENARIAT = {
    StatutPartenariat.A_CONTACTER: "À contacter",
    StatutPartenariat.DEMANDE: "Demandé",
    StatutPartenariat.PROMIS: "Promis",
    StatutPartenariat.RECU: "Reçu",
    StatutPartenariat.REFUSE: "Refusé",
    StatutPartenariat.CLOS: "Clos",
}
PARTENARIATS_OUVERTS = (
    StatutPartenariat.A_CONTACTER,
    StatutPartenariat.DEMANDE,
    StatutPartenariat.PROMIS,
)


class Salon(StrEnum):
    """Les salons de discussion d'une campagne : chacun réunit la coordination et un public."""

    EQUIPE = "equipe"  # propriétaire, direction, responsable des bénévoles
    BENEVOLES = "benevoles"  # la coordination et les bénévoles de la campagne
    PARTENAIRES = "partenaires"  # la coordination et les partenaires de la campagne


LIBELLES_SALON = {
    Salon.EQUIPE: "Équipe de coordination",
    Salon.BENEVOLES: "Bénévoles",
    Salon.PARTENAIRES: "Partenaires",
}
# Qui, en plus de la coordination, prend part à chaque salon.
PUBLIC_SALON: dict[Salon, tuple[Role, ...]] = {
    Salon.EQUIPE: (),
    Salon.BENEVOLES: (Role.BENEVOLE,),
    Salon.PARTENAIRES: (Role.PARTENAIRE,),
}


class Ecriture(StrEnum):
    """Qui écrit dans un salon : tout le monde, ou la coordination seule (salon d'annonces)."""

    TOUS = "tous"
    COORDINATION = "coordination"


# Le journal d'audit en clair, pour l'écran du propriétaire. Une action sans libellé s'afficherait
# avec son code : un test relit le code du service et refuse toute action oubliée ici.
LIBELLES_JOURNAL = {
    "annonce.envoyee": "Annonce envoyée par Telegram",
    "rappels.envoyes": "Rappels des missions envoyés par Telegram",
    "rappels.matin_envoyes": "Publications du jour annoncées par Telegram",
    "rappels.preuves_envoyes": "Preuves manquantes rappelées par Telegram",
    "accueil.affiche_creee": "Publication ajoutée à l'accueil",
    "accueil.affiche_modifiee": "Publication de l'accueil modifiée",
    "accueil.affiche_image": "Image de l'accueil changée",
    "accueil.affiche_supprimee": "Publication de l'accueil supprimée",
    "evenement.cree": "Événement créé",
    "evenement.modifie": "Événement modifié",
    "evenement.supprime": "Événement supprimé",
    "evenement.inscription": "Inscription à un événement",
    "evenement.desinscription": "Inscription à un événement retirée",
    "rapport.enregistre": "Rapport public enregistré",
    "rapport.publie": "Rapport publié",
    "rapport.depublie": "Rapport retiré du site",
    "action.creee": "Action du plan créée",
    "action.modifiee": "Action du plan modifiée",
    "action.plan_type": "Plan type proposé",
    "action.supprimee": "Action du plan supprimée",
    "activite.creee": "Activité créée",
    "activite.modifiee": "Activité modifiée",
    "activite.supprimee": "Activité supprimée",
    "affectation.annulee": "Mission annulée",
    "affectation.inscription": "Inscription d'un bénévole à une activité",
    "affectation.creee": "Mission confiée",
    "affectation.lot": "Missions confiées à une équipe",
    "affectation.modifiee": "Mission modifiée",
    "affectation.presences": "Présences enregistrées",
    "affectation.reponse": "Réponse d'un bénévole à une mission",
    "annuaire.editeur": "Responsable de l'annuaire nommé",
    "annuaire.fiche_equipe": "Fiche de bénévole liée à un membre de l'équipe (missions)",
    "attestation.emise": "Attestation de bénévolat émise",
    "attestation.lot": "Attestations de la campagne émises en lot",
    "campagne.identite": "Identité de la campagne réglée (logo, couleur, slogan, signataire)",
    "campagne.regle_attestation": "Règle de l'attestation réglée (seuil, ouverture, rémunération)",
    "campagne.logos": "Logos de l'attestation réglés (structure, thème, partenaires)",
    "bilan.exporte": "Bilan exporté",
    "budget.cree": "Ligne de budget créée",
    "budget.modifie": "Ligne de budget modifiée",
    "budget.supprime": "Ligne de budget supprimée",
    "campagne.creee": "Campagne créée",
    "campagne.rejointe": "Campagne rejointe par un bénévole",
    "campagne.copiee": "Campagne copiée",
    "journee.retenue": "Journée mondiale retenue pour l'équipe",
    "journee.ecartee": "Journée mondiale écartée",
    "campagne.cycle": "Étape de la campagne changée",
    "campagne.evaluee": "Évaluation enregistrée",
    "campagne.exportee": "Campagne exportée (archive ZIP)",
    "campagne.modifiee": "Cadrage modifié",
    "campagne.recrutement": "Recrutement ouvert ou fermé",
    "campagne.nominatif_efface": "Données nominatives effacées (fin de conservation)",
    "campagne.supprimee": "Campagne supprimée",
    "campagne.supprimee_definitivement": "Campagne supprimée définitivement (bénévoles gardés)",
    "campagne.validations": "Validations consignées",
    "compte.oublie": "Effacement demandé par la personne elle-même",
    "contenu.cree": "Contenu créé",
    "contenu.modifie": "Contenu modifié",
    "contenu.rouvert": "Validation d'un contenu retirée",
    "contenu.supprime": "Contenu supprimé",
    "contenu.valide": "Contenu validé",
    "demande.approuvee": "Demande d'espace acceptée",
    "demande.envoyee": "Demande d'espace envoyée",
    "demande.refusee": "Demande d'espace refusée",
    "demande.retiree": "Demande d'espace retirée par la personne",
    "demandes.effacees": "Demandes sans suite effacées (conservation)",
    "digital.choix": "Missions digitales choisies",
    "digital.objectifs": "Objectifs digitaux fixés",
    "digital.plan_cree": "Plan du jour créé",
    "digital.plan_modifie": "Plan du jour modifié",
    "digital.plan_supprime": "Plan du jour supprimé",
    "digital.mission_publiee": "Mission publiée",
    "contenu.retire": "Contenu retiré de la Bibliothèque",
    "contenu.remis": "Contenu remis dans la Bibliothèque",
    "digital.mission_a_valider": "Mission envoyée pour validation",
    "digital.mission_validee": "Mission validée et publiée",
    "digital.mission_refusee": "Mission renvoyée à son auteur",
    "structure.reglee": "Règle de publication d'une organisation changée",
    "digital.rejete": "Relevé non retenu",
    "digital.releve": "Relevé déclaré",
    "digital.capture": "Capture jointe à un relevé",
    "digital.relu": "Relevé relu",
    "feuille.exportee": "Feuille de présence exportée",
    "fichier.depose": "Fichier déposé",
    "fichier.regle": "Remise d'un fichier réglée",
    "fichier.supprime": "Fichier supprimé",
    "fichier.miniature": "Miniature d'une vidéo déposée",
    "fichier.videos_effacees": "Vidéos effacées après la clôture",
    "indicateur.cree": "Indicateur créé",
    "indicateur.jeu_type": "Jeu d'indicateurs proposé",
    "indicateur.modifie": "Indicateur modifié",
    "indicateur.supprime": "Indicateur supprimé",
    "indicateur.valeurs": "Valeurs d'un indicateur saisies",
    "membre.modifie": "Accès modifié",
    "membre.retire": "Accès retiré",
    "notice.coordonnees": "Responsable et contact de la notice réglés",
    "partenariat.cree": "Partenariat créé",
    "partenariat.modifie": "Partenariat modifié",
    "partenariat.reponse": "Réponse d'un partenaire",
    "partenariat.supprime": "Partenariat supprimé",
    "proposition.envoyee": "Proposition d'un partenaire envoyée",
    "proposition.retiree": "Proposition retirée par le partenaire",
    "proposition.acceptee": "Proposition d'un partenaire acceptée",
    "proposition.declinee": "Proposition d'un partenaire déclinée",
    "profil.cree": "Fiche de bénévole créée",
    "profil.efface": "Fiche de bénévole effacée",
    "profil.import": "Fiches importées d'une liste",
    "profil.modifie": "Fiche de bénévole modifiée",
    "rapport.exporte": "Rapport de campagne exporté",
    "risque.cree": "Risque créé",
    "risque.modifie": "Risque modifié",
    "risque.supprime": "Risque supprimé",
    "message.epingle": "Message épinglé ou détaché",
    "message.retire": "Message retiré",
    "messagerie.reglee": "Salon de discussion réglé",
    "signalement.recu": "Signalement reçu",
    "signalement.suivi": "Signalement suivi",
    "structure.creee": "Structure créée",
    "structure.modifiee": "Structure modifiée",
    "structure.supprimee": "Structure supprimée",
}

# La famille d'une action est ce qui précède son point : elle sert de filtre à l'écran.
FAMILLES_JOURNAL = {
    "action": "Plan d'action",
    "activite": "Activités",
    "annonce": "Annonces par Telegram",
    "affectation": "Missions de terrain",
    "annuaire": "Responsable de l'annuaire",
    "attestation": "Attestations",
    "bilan": "Bilan",
    "budget": "Budget",
    "campagne": "Campagnes",
    "compte": "Effacements demandés",
    "contenu": "Contenus",
    "demande": "Demandes d'espace",
    "demandes": "Demandes effacées (conservation)",
    "digital": "Missions digitales",
    "evenement": "Événements",
    "feuille": "Feuilles de présence",
    "fichier": "Fichiers",
    "indicateur": "Indicateurs",
    "journee": "Journées mondiales",
    "membre": "Accès",
    "message": "Messages",
    "messagerie": "Salons de discussion",
    "notice": "Notice",
    "partenariat": "Partenariats",
    "proposition": "Propositions des partenaires",
    "accueil": "Page d'accueil",
    "profil": "Fiches de bénévoles",
    "rapport": "Rapports",
    "rappels": "Rappels par Telegram",
    "risque": "Risques",
    "signalement": "Signalements",
    "structure": "Structures",
}
