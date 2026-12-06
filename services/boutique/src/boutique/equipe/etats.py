"""L'équipe de la boutique et ses partenaires : rôles et métiers."""

from enum import StrEnum


class RoleMembre(StrEnum):
    GESTION = "gestion"  # gère la boutique : commandes, catalogue, équipe
    ATELIER = "atelier"  # file de fabrication de l'atelier de la boutique
    PARTENAIRE = "partenaire"  # atelier extérieur : ne voit que les commandes qu'on lui confie


class Metier(StrEnum):
    COUTURE = "couture"
    IMPRESSION = "impression"
    BRODERIE = "broderie"
    AUTRE = "autre"


# Rôle donné au compte de la personne (service Comptes), lu dans son jeton à chaque appel.
ROLES_COMPTE = {
    RoleMembre.GESTION: "boutique:admin",
    RoleMembre.ATELIER: "boutique:atelier",
    RoleMembre.PARTENAIRE: "boutique:partenaire",
}
LIBELLES_ROLE = {
    RoleMembre.GESTION: "Gestion de la boutique",
    RoleMembre.ATELIER: "Atelier Bibou",
    RoleMembre.PARTENAIRE: "Partenaire",
}
LIBELLES_METIER = {
    Metier.COUTURE: "Atelier de couture",
    Metier.IMPRESSION: "Impression",
    Metier.BRODERIE: "Broderie",
    Metier.AUTRE: "Autre",
}


class SensAvis(StrEnum):
    """L'avis d'une personne de l'équipe sur une commande ou un devis."""

    FAVORABLE = "favorable"
    A_REVOIR = "a_revoir"
    DEFAVORABLE = "defavorable"


LIBELLES_AVIS = {
    SensAvis.FAVORABLE: "Favorable",
    SensAvis.A_REVOIR: "À revoir",
    SensAvis.DEFAVORABLE: "Défavorable",
}
