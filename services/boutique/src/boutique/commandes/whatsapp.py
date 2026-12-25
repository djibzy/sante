"""« Prévenir sur WhatsApp » : le message prêt à envoyer au client, avec son lien de suivi.

L'équipe le relit et l'envoie elle-même depuis son téléphone : rien ne part tout seul. La clé du
lien reçu à la commande n'est jamais gardée, donc chaque message porte une clé neuve ; celle du
client et les dernières envoyées continuent d'ouvrir le suivi.
"""

from boutique.commandes import acces, acompte, remboursements
from boutique.commandes.cycle import LIBELLES, ModeLivraison, Statut
from boutique.models import Commande

LIENS_GARDES = 10


def _fcfa(montant: int) -> str:
    return f"{montant:,}".replace(",", " ") + " FCFA"


def nouveau_lien(commande: Commande, url_publique: str) -> str | None:
    base = url_publique.rstrip("/")
    if not base:
        return None
    cle = acces.nouvelle_cle()
    commande.empreintes_partage = [*commande.empreintes_partage, acces.empreinte(cle)][
        -LIENS_GARDES:
    ]
    return f"{base}/suivi/{commande.reference}?cle={cle}"


def _nouvelle(commande: Commande) -> str:
    ref, statut = commande.reference, Statut(commande.statut)
    date = (
        f" Elle sera prête vers le {commande.date_promise:%d/%m}." if commande.date_promise else ""
    )
    reste = commande.reste_a_payer
    a_payer = f" Reste à payer : {_fcfa(reste)}." if reste else " Elle est entièrement payée."
    du = remboursements.du_au_client(commande)
    retrait = commande.mode_livraison == ModeLivraison.RETRAIT
    textes = {
        Statut.DEVIS_DEMANDE: f"Nous avons bien reçu votre demande de devis {ref}.",
        Statut.DEVIS_ENVOYE: f"Votre devis {ref} est prêt : {_fcfa(commande.total)}.",
        Statut.EN_ATTENTE: f"Nous avons bien reçu votre commande {ref} ({_fcfa(commande.total)}).",
        Statut.ACOMPTE_ATTENDU: f"Votre commande {ref} est confirmée. Il reste l'acompte à régler "
        f"pour lancer la fabrication : {_fcfa(acompte.restant(commande))}.",
        Statut.CONFIRMEE: f"Votre commande {ref} est confirmée.{date}",
        Statut.EN_PREPARATION: f"Votre commande {ref} est en préparation dans notre atelier.{date}",
        Statut.PRETE: f"Votre commande {ref} est prête ! "
        + ("Vous pouvez venir la retirer à la boutique." if retrait else "Nous la livrons bientôt.")
        + a_payer,
        Statut.EN_LIVRAISON: f"Votre commande {ref} est en route.{a_payer}",
        Statut.LIVREE: f"Votre commande {ref} vous a été remise. Merci de votre confiance ! "
        "Votre avis nous aide beaucoup.",
        Statut.ANNULEE: f"Votre commande {ref} est annulée."
        + (f" Nous vous devons {_fcfa(du)}." if du else ""),
    }
    return textes.get(statut, f"Votre commande {ref} : {LIBELLES[statut].lower()}.")


def texte(commande: Commande, lien: str | None) -> str:
    prenom = commande.nom_client.split()[0] if commande.nom_client.split() else ""
    bonjour = (
        f"Bonjour {commande.nom_client if prenom.endswith('.') or len(prenom) < 3 else prenom}"
    )
    suivi = f"\n\nSuivre votre commande : {lien}" if lien else ""
    return f"{bonjour}, c'est Bibou. {_nouvelle(commande)}{suivi}"
