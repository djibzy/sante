"""Textes des SMS envoyés aux clients, courts et sans aucune donnée de santé.

Les SMS restent dans l'alphabet GSM (voir socle.sms.gsm), sans quoi chaque SMS coûterait deux
à trois fois plus.
"""

from datetime import date

from boutique.commandes import acompte
from boutique.commandes.cycle import ModeLivraison, Statut
from boutique.models import Commande
from socle.sms import gsm
from socle.telephones import afficher_telephone


def _fcfa(montant: int) -> str:
    return f"{montant:,}".replace(",", " ") + " FCFA"


def creation(commande: Commande, lien: str | None) -> str:
    suivi = f" Suivi : {lien}" if lien else ""
    if commande.statut == Statut.DEVIS_DEMANDE:
        texte = f"Bibou : demande de devis {commande.reference} reçue. Nous vous appelons.{suivi}"
    else:
        texte = (
            f"Bibou : {_objet(commande)} {commande.reference} reçue ({_fcfa(commande.total)}). "
            f"Nous vous appelons pour la confirmer.{suivi}"
        )
    return gsm(texte)


def changement(commande: Commande, statut: Statut) -> str | None:
    """Texte du SMS pour un changement de statut, ou rien quand le client n'a pas à être
    dérangé (préparation, étapes internes)."""
    ref, reste = commande.reference, _fcfa(commande.reste_a_payer)
    date = commande.date_promise.strftime("%d/%m") if commande.date_promise else None
    retrait = commande.mode_livraison == ModeLivraison.RETRAIT
    textes: dict[Statut, str | None] = {
        Statut.DEVIS_ENVOYE: (
            f"Bibou : votre devis {ref} est prêt ({_fcfa(commande.total)}). Ouvrez le lien "
            "reçu lors de votre demande pour le consulter et l'accepter."
        ),
        Statut.ACOMPTE_ATTENDU: f"Bibou : commande {ref} confirmée. Acompte à régler pour lancer "
        f"la fabrication : {_fcfa(acompte.restant(commande))} (non remboursable), en ligne ou à "
        "la boutique.",
        Statut.CONFIRMEE: (
            f"Bibou : acompte reçu, la fabrication de la commande {ref} commence"
            if commande.acompte and commande.montant_paye >= commande.acompte
            else f"Bibou : commande {ref} confirmée"
        )
        + (f", prête vers le {date}." if date else ".")
        + (
            f" {'Cadeau' if commande.cadeau else 'Transport'} : {reste} à régler avant la "
            "livraison."
            if _paye_avant_le_depart(commande) and commande.reste_a_payer
            else ""
        ),
        Statut.PRETE: f"Bibou : commande {ref} prête. Venez la retirer à la boutique. "
        f"A payer : {reste}."
        if retrait
        else None,
        Statut.EN_LIVRAISON: f"Bibou : {_objet(commande)} {ref} en route"
        + (
            f" avec {commande.livreur.nom} ({afficher_telephone(commande.livreur.telephone)})"
            if commande.livreur
            else ""
        )
        # Un cadeau, ou un colis pour une région, part entièrement payé : rien à réclamer.
        + ("." if _paye_avant_le_depart(commande) else f". A payer : {reste}."),
        Statut.LIVREE: f"Bibou : {_objet(commande)} {ref} remise. Merci de votre confiance ! "
        "Donnez votre avis depuis votre lien de suivi.",
        Statut.ANNULEE: _annulation(commande),
    }
    texte = textes.get(statut)
    return gsm(texte) if texte else None


def _paye_avant_le_depart(commande: Commande) -> bool:
    """Cadeau à livrer, ou zone payée d'avance (la zone est chargée avec la commande)."""
    if commande.mode_livraison == ModeLivraison.RETRAIT:
        return False
    return bool(commande.cadeau) or (commande.zone is not None and commande.zone.payee_d_avance)


def _objet(commande: Commande) -> str:
    return "commande cadeau" if commande.cadeau else "commande"


def _annulation(commande: Commande) -> str:
    texte = f"Bibou : commande {commande.reference} annulée."
    if commande.acompte_garde:
        texte += (
            f" L'acompte de {_fcfa(commande.acompte_garde)} reste acquis (article fait à la "
            "demande)."
        )
    rendre = acompte.a_rendre(commande)
    return texte + (
        f" Nous vous rendons {_fcfa(rendre)}." if rendre else " Une question ? Appelez-nous."
    )


def rappel_acompte(commande: Commande, du: int) -> str:
    return gsm(
        f"Bibou : rappel, l'acompte de {_fcfa(du)} de la commande {commande.reference} est "
        "attendu pour lancer la fabrication. En ligne depuis votre lien de suivi, ou à la boutique."
    )


def rappel_devis(commande: Commande) -> str:
    fin = (
        commande.devis_valable_jusqu_au.strftime("%d/%m") if commande.devis_valable_jusqu_au else ""
    )
    return gsm(
        f"Bibou : votre devis {commande.reference} ({_fcfa(commande.total)}) est valable jusqu'au "
        f"{fin}. Acceptez-le depuis le lien reçu, ou appelez-nous."
    )


def rappel_retrait(commande: Commande) -> str:
    reste = commande.reste_a_payer
    return gsm(
        f"Bibou : votre commande {commande.reference} vous attend à la boutique depuis le "
        f"{commande.statut_le:%d/%m}."
        + (f" Reste à payer : {_fcfa(reste)}." if reste else " Elle est payée.")
        + " Un empêchement ? Appelez-nous."
    )


def articles_modifies(commande: Commande) -> str:
    """Articles corrigés par l'équipe : le nouveau total et l'acompte, ou ce qui sera rendu,
    confirmés par écrit."""
    texte = (
        f"Bibou : commande {commande.reference} modifiée. Nouveau total : {_fcfa(commande.total)}"
    )
    if commande.montant_paye > commande.total:
        texte += f". Nous vous rendrons {_fcfa(commande.montant_paye - commande.total)} déjà payés"
    elif commande.acompte:
        texte += f", dont acompte {_fcfa(commande.acompte)} (non remboursable)"
    return gsm(f"{texte}. Détail sur votre lien de suivi.")


def remboursement(commande: Commande, montant: int, moyen: str) -> str:
    return gsm(
        f"Bibou : {_fcfa(montant)} vous ont été rendus ({moyen}) pour la commande "
        f"{commande.reference}."
    )


def parrainage(code: str, pourcent: int, fin: date) -> str:
    """À la marraine, sans dire qui a commandé."""
    return gsm(
        f"Bibou : une collègue a commandé avec votre code, merci ! {pourcent} % pour vous avec le "
        f"code {code}, jusqu'au {fin:%d/%m/%Y}."
    )


def paiement_recu(commande: Commande, montant: int, moyen: str | None = None) -> str:
    """Reçu écrit : en ligne, ou remis en main propre (espèces, transfert) à l'équipe."""
    reste = commande.reste_a_payer
    suite = (
        "Commande entièrement payée, merci !" if reste == 0 else f"Reste à payer : {_fcfa(reste)}."
    )
    par = f" ({moyen})" if moyen else ""
    return gsm(
        f"Bibou : paiement de {_fcfa(montant)}{par} reçu pour la commande {commande.reference}. "
        f"{suite}"
    )


def pour_l_equipe(commande: Commande, zone: str | None) -> str:
    """Alerte à l'équipe : de quoi juger l'urgence sans ouvrir l'écran (aucun nom ni numéro)."""
    if commande.statut == Statut.DEVIS_DEMANDE:
        pour = f" ({commande.etablissement})" if commande.etablissement else ""
        texte = f"Bibou : demande de devis {commande.reference}{pour}. A traiter dans Gestion."
    else:
        remise = f"livraison {zone}" if zone else "retrait en boutique"
        texte = (
            f"Bibou : nouvelle commande {commande.reference}, {_fcfa(commande.total)}, {remise}"
            f"{', cadeau' if commande.cadeau else ''}. "
            "A confirmer dans Gestion."
        )
    return gsm(texte)


def _affaire(commande: Commande, article: bool = True) -> str:
    """« la commande BB-1001 », « le devis BB-1002 » ; sans article : « commande BB-1001 »."""
    devis = commande.statut in (Statut.DEVIS_DEMANDE, Statut.DEVIS_ENVOYE, Statut.DEVIS_REFUSE)
    nom = f"{'devis' if devis else 'commande'} {commande.reference}"
    return f"{'le' if devis else 'la'} {nom}" if article else nom


def nouveau_message(commande: Commande) -> str:
    """Jamais le texte du message : il se lit dans le fil, derrière le lien de suivi."""
    return gsm(
        f"Bibou : un message vous attend pour {_affaire(commande)}. Lisez-le et répondez "
        "depuis votre lien de suivi."
    )


def proposition(commande: Commande) -> str:
    return gsm(
        f"Bibou : une proposition attend votre accord pour {_affaire(commande)}. Acceptez-la "
        "ou refusez-la depuis votre lien de suivi."
    )


def message_pour_l_equipe(commande: Commande) -> str:
    return gsm(f"Bibou : message d'un client sur {_affaire(commande)}. À lire dans Gestion.")


def reponse_pour_l_equipe(commande: Commande, acceptee: bool) -> str:
    verdict = "acceptée" if acceptee else "refusée"
    return gsm(f"Bibou : proposition {verdict} par le client, {_affaire(commande, False)}.")
