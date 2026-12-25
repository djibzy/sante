"""Textes à la structure qui portent un lien, envoyés par SMS ou copiés dans WhatsApp."""

from urllib.parse import quote

from prestations.schemas import FactureVue


def fcfa(montant: int) -> str:
    return f"{montant:,}".replace(",", " ") + " FCFA"


def whatsapp(telephone: str, texte: str) -> str:
    """Lien qui ouvre WhatsApp avec le message déjà écrit : l'équipe relit, puis envoie."""
    return f"https://wa.me/{telephone.lstrip('+')}?text={quote(texte)}"


def facture(nom: str, vue: FactureVue, lien: str) -> str:
    return (
        f"{nom} : votre facture {vue.reference} de {vue.libelle_mois}, {fcfa(vue.montant)}, "
        f"à régler avant le {vue.echeance_le:%d/%m/%Y} : {lien}"
    )


def espace_partenaire(nom: str, lien: str) -> str:
    return f"{nom} : votre écran pour le linge que nous vous confions (à garder pour vous) : {lien}"


def offre_studio(nom: str, reference: str, lien: str) -> str:
    return f"{nom} : votre offre {reference} du studio est prête. À lire et à accepter ici : {lien}"


def publications_a_valider(nom: str, reference: str, nombre: int) -> str:
    quoi = "une publication attend" if nombre == 1 else f"{nombre} publications attendent"
    return f"{nom} : {quoi} votre accord ({reference}). Ouvrez le lien de votre projet."


def reponse_studio(structure: str, reference: str, quoi: str) -> str:
    return f"{structure[:50]} ({reference}) : {quoi}. À lire dans la gestion."


def projet_studio(nom: str, reference: str, lien: str) -> str:
    return f"{nom} : votre projet {reference} (publications à valider, bilans) : {lien}"
