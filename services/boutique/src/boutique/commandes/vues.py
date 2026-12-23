"""Mise en forme des commandes pour le client et pour l'équipe."""

from datetime import datetime

from boutique import papeterie
from boutique.commandes import acompte, cadeau, remboursements
from boutique.commandes.cycle import (
    ANNULABLES_PAR_CLIENT,
    EPREUVE_VALIDABLE,
    LIBELLES,
    PASSAGES,
    Statut,
)
from boutique.commandes.schemas import (
    CommandeClient,
    CommandeGestion,
    CommandeResume,
    Confiee,
    EpreuveVue,
    EvenementGestion,
    EvenementVue,
    LigneVue,
    OrdreAVerifier,
    OrdreVerifie,
    PaiementVue,
    RemboursementVue,
)
from boutique.commandes.tarifs import aujourd_hui
from boutique.equipe.etats import LIBELLES_METIER, LIBELLES_ROLE, Metier, RoleMembre
from boutique.models import Commande, MembreEquipe

DEVIS = frozenset({Statut.DEVIS_DEMANDE, Statut.DEVIS_ENVOYE, Statut.DEVIS_REFUSE})


def devis_expire(commande: Commande) -> bool:
    fin = commande.devis_valable_jusqu_au
    return fin is not None and aujourd_hui() > fin


def _champs_communs(commande: Commande) -> dict[str, object]:
    statut = Statut(commande.statut)
    return {
        "reference": commande.reference,
        "statut": statut,
        "statut_libelle": LIBELLES[statut],
        "est_devis": statut in DEVIS,
        "cree_le": commande.cree_le,
        "nom_client": commande.nom_client,
        "telephone": commande.telephone,
        "etablissement": commande.etablissement,
        "mode_livraison": commande.mode_livraison,
        "date_promise": commande.date_promise,
        "total": commande.total,
        "montant_paye": commande.montant_paye,
    }


def vue_client(commande: Commande) -> CommandeClient:
    statut = Statut(commande.statut)
    return CommandeClient(
        **_champs_communs(commande),
        zone_nom=commande.zone.nom if commande.zone else None,
        zone_payee_d_avance=commande.zone is not None and commande.zone.payee_d_avance,
        zone_precisions=commande.zone.precisions if commande.zone else "",
        adresse=commande.adresse,
        mode_paiement=commande.mode_paiement,
        lignes=[LigneVue.model_validate(ligne) for ligne in commande.lignes],
        sous_total=commande.sous_total,
        frais_livraison=commande.frais_livraison,
        remise=commande.remise,
        reste_a_payer=commande.reste_a_payer,
        acompte=commande.acompte,
        acompte_restant=acompte.restant(commande),
        acompte_garde=commande.acompte_garde,
        rembourse=sum(r.montant for r in commande.remboursements),
        du_au_client=remboursements.du_au_client(commande),
        code_promo=commande.code_promo,
        devis_valable_jusqu_au=commande.devis_valable_jusqu_au,
        devis_disponible=commande.devis_emis_le is not None,
        facture=commande.facture.reference if commande.facture else None,
        livreur_nom=commande.livreur.nom if commande.livreur else None,
        livreur_telephone=commande.livreur.telephone if commande.livreur else None,
        peut_annuler=statut in ANNULABLES_PAR_CLIENT,
        peut_accepter=statut == Statut.DEVIS_ENVOYE and not devis_expire(commande),
        epreuve=_epreuve(commande, statut),
        cadeau=cadeau.vue(commande),
        historique=[
            EvenementVue(
                statut=Statut(e.statut),
                libelle=LIBELLES[Statut(e.statut)],
                note=e.note,
                cree_le=e.cree_le,
            )
            for e in commande.evenements
            if e.visible_client
        ],
    )


def vue_gestion(commande: Commande) -> CommandeGestion:
    client = vue_client(commande)
    return CommandeGestion(
        **client.model_dump(),
        id=commande.id,
        client_id=commande.client_id,
        email=commande.email,
        note_client=commande.note_client,
        tarif_professionnel=commande.tarif_professionnel,
        devis_emis_le=commande.devis_emis_le,
        paiements=[PaiementVue.model_validate(p) for p in commande.paiements],
        remboursements=[RemboursementVue.model_validate(r) for r in commande.remboursements],
        historique_complet=[
            EvenementGestion(
                statut=Statut(e.statut),
                libelle=LIBELLES[Statut(e.statut)],
                note=e.note,
                cree_le=e.cree_le,
                visible_client=e.visible_client,
                acteur_id=e.acteur_id,
            )
            for e in commande.evenements
        ],
        passages_possibles=[s for s in Statut if s in PASSAGES[Statut(commande.statut)]],
        confiee_a=_confiee(commande.confiee_a),
        ordres_a_verifier=[
            OrdreAVerifier(**r)
            for r in papeterie.a_verifier(commande.lignes, commande.ordres_verifies)
        ],
        ordres_verifies=[OrdreVerifie.model_validate(v) for v in commande.ordres_verifies],
    )


def _confiee(membre: MembreEquipe | None) -> Confiee | None:
    if membre is None:
        return None
    libelle = (
        LIBELLES_METIER[Metier(membre.metier)]
        if membre.metier
        else LIBELLES_ROLE[RoleMembre(membre.role)]
    )
    return Confiee(id=membre.id, nom=membre.nom, libelle=libelle)


def _epreuve(commande: Commande, statut: Statut) -> EpreuveVue | None:
    if papeterie.empreinte(commande.lignes) is None:
        return None
    validee = papeterie.epreuve_validee(commande)
    validation = commande.epreuve_validee if validee else None
    return EpreuveVue(
        validee=validee,
        validee_le=datetime.fromisoformat(validation["le"]) if validation else None,
        par=validation.get("par") if validation else None,
        peut_valider=statut in EPREUVE_VALIDABLE and not validee,
    )


def vue_resume(
    commande: Commande, zone_nom: str | None, nombre_articles: int, messages_a_lire: int = 0
) -> CommandeResume:
    return CommandeResume(
        **_champs_communs(commande),
        zone_nom=zone_nom,
        du_au_client=remboursements.du_au_client(commande),
        nombre_articles=nombre_articles,
        messages_a_lire=messages_a_lire,
    )
