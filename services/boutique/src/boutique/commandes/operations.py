"""Opérations sur les commandes, partagées par l'espace client et la gestion."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from boutique import cartes_cadeaux, logos, papeterie, reglages_vente
from boutique.atelier import delais, fabrication, stock
from boutique.atelier.etats import EtatOrdre
from boutique.commandes import acces, acompte, factures
from boutique.commandes.cadeau import CadeauDemande, enregistre
from boutique.commandes.cycle import (
    EN_ATTENTE_DE_L_EQUIPE,
    EPREUVE_VALIDABLE,
    ModeLivraison,
    ModePaiement,
    Statut,
)
from boutique.commandes.schemas import Coordonnees, LigneDemandee, Livraison
from boutique.commandes.tarifs import (
    Demande,
    LigneTarifee,
    aujourd_hui,
    charger_produits,
    frais_de_livraison,
    jours_de_transport,
    tarifer,
)
from boutique.config import ROLE_PRO, ParametresBoutique
from boutique.creations import PRIX_A_DONNER
from boutique.models import (
    Commande,
    EvenementCommande,
    JournalAudit,
    LigneCommande,
    OrdreFabrication,
    Produit,
    ZoneLivraison,
)
from boutique.notifications import boite
from boutique.promotions import parrainage
from boutique.promotions import service as promotions
from socle.audit import journaliser
from socle.security import Principal
from socle.telephones import NumeroInvalide, normaliser_telephone

_422 = status.HTTP_422_UNPROCESSABLE_CONTENT
_409 = status.HTTP_409_CONFLICT
_404 = status.HTTP_404_NOT_FOUND


@dataclass
class Nouvelle:
    commande: Commande
    cle: str
    creee: bool  # faux quand la même demande arrive une seconde fois (réseau instable)


def telephone(brut: str, de_qui: str = "Numéro de téléphone") -> str:
    try:
        return normaliser_telephone(brut)
    except NumeroInvalide as exc:
        raise HTTPException(_422, f"{de_qui} invalide") from exc


async def zone_de(session: AsyncSession, livraison: Livraison) -> ZoneLivraison | None:
    if livraison.mode == ModeLivraison.RETRAIT:
        return None
    if livraison.zone_id is None:
        raise HTTPException(_422, "Choisissez une zone de livraison")
    zone = await session.get(ZoneLivraison, livraison.zone_id)
    if zone is None or not zone.est_active:
        raise HTTPException(_422, "Nous ne livrons pas encore dans cette zone")
    if len(livraison.adresse.strip()) < 5:
        raise HTTPException(_422, "Indiquez l'adresse de livraison : quartier, rue, repère")
    return zone


def demandes(lignes: Sequence[LigneDemandee]) -> list[Demande]:
    return [
        Demande(
            ligne.produit_id,
            ligne.variante_id,
            ligne.quantite,
            ligne.personnalisation,
            ligne.logo,
            ligne.emplacement_logo,
            ligne.en_tete,
            ligne.numero_debut,
            ligne.fil,
            ligne.ecriture,
            ligne.creation,
            ligne.sur_devis,
        )
        for ligne in lignes
    ]


def refuser_si_non_commandable(lignes: Sequence[LigneTarifee]) -> None:
    refus = next((ligne for ligne in lignes if not ligne.commandable), None)
    if refus is not None:
        raise HTTPException(_422, f"{refus.libelle} : {refus.motif}")


def evenement(
    commande: Commande,
    statut: Statut,
    acteur_id: UUID | None,
    note: str = "",
    visible_client: bool = True,
) -> None:
    if commande.statut != statut:
        commande.statut_le = datetime.now(UTC)
        commande.relances = 0
    commande.statut = statut
    commande.evenements.append(
        EvenementCommande(
            statut=statut, note=note, visible_client=visible_client, acteur_id=acteur_id
        )
    )


async def produits_de(session: AsyncSession, commande: Commande) -> dict[UUID, Produit]:
    return await charger_produits(
        session, (ligne.produit_id for ligne in commande.lignes if ligne.produit_id)
    )


async def estimer_date(
    session: AsyncSession, commande: Commande, produits: dict[UUID, Produit] | None = None
) -> date:
    """Date promise selon la charge de l'atelier, le stock et le délai de livraison."""
    produits = produits if produits is not None else await produits_de(session, commande)
    articles = [
        delais.Article(
            produit.id,
            ligne.variante_id,
            produit.poste_atelier,
            produit.delai_jours,
            ligne.quantite,
        )
        for ligne in commande.lignes
        if ligne.produit_id and (produit := produits.get(ligne.produit_id)) is not None
    ]
    transport = commande.zone.delai_jours if commande.zone is not None else 0
    return await delais.estimer(session, articles, transport)


async def appliquer_statut(
    session: AsyncSession,
    commande: Commande,
    statut: Statut,
    acteur_id: UUID | None,
    note: str = "",
    visible_client: bool = True,
    garder_acompte: bool = True,
) -> Statut:
    """Change le statut et ses effets, et renvoie le statut appliqué : ordres de fabrication à
    la confirmation (ou d'abord l'attente de l'acompte, s'il en faut un), stock prélevé quand
    la commande est prête, facture à la livraison, ordres annulés, stock rendu et acompte gardé
    à l'annulation (sauf annulation de la boutique : `garder_acompte` faux, tout est rendu)."""
    depart = Statut(commande.statut)
    if (
        statut == Statut.CONFIRMEE
        and depart in (Statut.EN_ATTENTE, Statut.DEVIS_ENVOYE)
        and acompte.restant(commande) > 0
    ):
        statut = Statut.ACOMPTE_ATTENDU
    produits = await produits_de(session, commande)
    if statut == Statut.ACOMPTE_ATTENDU:
        commande.date_promise = None  # la fabrication démarre à l'acompte : date fixée alors
    elif statut == Statut.CONFIRMEE:
        if commande.date_promise is None:  # en attente de l'acompte, la date était effacée
            commande.date_promise = await estimer_date(session, commande, produits)
        await fabrication.creer_ordres(session, commande, produits)
    elif statut == Statut.PRETE:
        await stock.prelever(session, commande, produits, acteur_id)
    elif statut == Statut.ANNULEE:
        await fabrication.annuler_ordres(session, commande.id)
        await stock.restituer(session, commande, acteur_id)
        garde = acompte.a_garder(commande) if garder_acompte else 0
        if depart == Statut.EN_ATTENTE:
            # Rien n'était confirmé : ce qu'une carte cadeau avait payé d'avance lui revient.
            par_carte = sum(cartes_cadeaux.paye_par_carte(commande).values())
            garde = min(garde, commande.montant_paye - par_carte)
        commande.acompte_garde = garde
        remis = await cartes_cadeaux.rendre_sur_la_carte(
            session, commande, acompte.a_rendre(commande), acteur_id
        )
        if remis:
            texte = f"{_fcfa(remis)} remis sur la carte cadeau"
            note = f"{note}. {texte}" if note else texte
    elif statut == Statut.LIVREE:
        await factures.emettre(session, commande, acteur_id)
        await parrainage.recompenser(session, commande)
    if statut == Statut.CONFIRMEE and depart == Statut.ACOMPTE_ATTENDU and not note:
        note = "Fabrication lancée sans attendre l'acompte"
    evenement(commande, statut, acteur_id, note, visible_client)
    if statut == Statut.ANNULEE and commande.montant_paye > 0:
        rendre = _fcfa(acompte.a_rendre(commande))
        evenement(
            commande,
            statut,
            acteur_id,
            f"Acompte gardé (non remboursable) : {_fcfa(commande.acompte_garde)}. "
            f"À rendre au client : {rendre}."
            if commande.acompte_garde
            else f"À rendre au client : {rendre}.",
            visible_client=False,
        )
    if visible_client:
        boite.apres_changement(session, commande, statut)
    return statut


async def apres_paiement(session: AsyncSession, commande: Commande, acteur_id: UUID | None) -> bool:
    """Un paiement vient d'être enregistré : si l'acompte est couvert, la fabrication démarre.
    Renvoie vrai quand la commande vient d'être confirmée (le SMS de confirmation part)."""
    if commande.statut != Statut.ACOMPTE_ATTENDU or acompte.restant(commande) > 0:
        return False
    # Papeterie : l'impression attend aussi la vérification du numéro d'Ordre et l'épreuve
    # validée ; elle démarre quand la dernière des deux est faite.
    if papeterie.obstacle_a_l_impression(commande):
        return False
    await appliquer_statut(
        session, commande, Statut.CONFIRMEE, acteur_id, "Acompte reçu : fabrication lancée"
    )
    return True


def _fcfa(montant: int) -> str:
    return f"{montant:,}".replace(",", " ") + " FCFA"


async def apres_changement_ordre(
    session: AsyncSession, ordre: OrdreFabrication, acteur_id: UUID | None
) -> None:
    """La commande suit son atelier : en préparation dès la première pièce commencée, prête
    quand tout est fabriqué (sauf s'il reste des articles en stock à préparer)."""
    commande = await acces.charger_par_id(session, ordre.commande_id)
    statut = Statut(commande.statut)
    if ordre.etat == EtatOrdre.EN_COURS and statut == Statut.CONFIRMEE:
        await appliquer_statut(
            session, commande, Statut.EN_PREPARATION, acteur_id, "Fabrication commencée"
        )
        statut = Statut.EN_PREPARATION
    etats = await fabrication.etats_des_ordres(session, commande.id)
    if statut not in (Statut.CONFIRMEE, Statut.EN_PREPARATION) or not etats:
        return
    if all(etat == EtatOrdre.TERMINE for etat in etats):
        produits = await produits_de(session, commande)
        reste_en_stock = any(
            stock.est_en_stock(produits.get(ligne.produit_id)) if ligne.produit_id else False
            for ligne in commande.lignes
        )
        if reste_en_stock:
            evenement(
                commande,
                statut,
                acteur_id,
                "Fabrication terminée : articles en stock à préparer",
                visible_client=False,
            )
        else:
            await appliquer_statut(
                session, commande, Statut.PRETE, acteur_id, "Fabrication terminée"
            )


async def creer(
    session: AsyncSession,
    parametres: ParametresBoutique,
    *,
    statut: Statut,
    coordonnees: Coordonnees,
    livraison: Livraison,
    lignes: Sequence[LigneDemandee],
    note: str,
    cle: str | None,
    principal: Principal | None,
    adresse_ip: str | None,
    etablissement: str | None = None,
    email: str | None = None,
    code_promo: str | None = None,
    carte_cadeau: str | None = None,
    cadeau: CadeauDemande | None = None,
) -> Nouvelle:
    cle = cle or acces.nouvelle_cle()
    deja = await acces.charger_par_cle(session, cle)
    if deja is not None:
        return Nouvelle(deja, cle, creee=False)

    numero = telephone(coordonnees.telephone)
    offert = None
    if cadeau is not None:
        offert = enregistre(
            cadeau,
            telephone(cadeau.telephone, "Numéro de la personne qui reçoit le cadeau")
            if cadeau.telephone
            else None,
        )
    zone = await zone_de(session, livraison)
    recentes = await session.scalar(
        select(func.count(Commande.id)).where(
            Commande.telephone == numero,
            Commande.statut.in_(EN_ATTENTE_DE_L_EQUIPE),
            Commande.cree_le >= datetime.now(UTC) - timedelta(hours=24),
        )
    )
    if (recentes or 0) >= parametres.demandes_max_par_telephone:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Plusieurs demandes de ce numéro attendent déjà notre appel. Nous vous rappelons "
            "très vite pour les confirmer.",
        )

    professionnel = principal is not None and principal.a_role(ROLE_PRO)
    tarifees = await tarifer(session, demandes(lignes), professionnel)
    refuser_si_non_commandable(tarifees)
    sans_prix = next((ligne for ligne in tarifees if ligne.a_chiffrer), None)
    if sans_prix is not None and statut != Statut.DEVIS_DEMANDE:
        raise HTTPException(_422, f"{sans_prix.libelle} : {PRIX_A_DONNER}")
    dossier = Path(parametres.dossier_medias)
    if any(ligne.logo and logos.chemin(dossier, ligne.logo) is None for ligne in tarifees):
        raise HTTPException(_422, "Votre logo n'a pas été retrouvé : envoyez-le de nouveau")
    sous_total = sum(ligne.montant for ligne in tarifees)
    frais = frais_de_livraison(livraison.mode, zone)
    acteur = principal.id if principal else None
    reduction = None
    if code_promo and code_promo.strip():
        try:
            reduction = await promotions.evaluer(
                session, code_promo, sous_total, aujourd_hui(), numero, verrouiller=True
            )
        except promotions.CodeRefuse as exc:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"Code « {promotions.normaliser(code_promo)} » : {exc}",
            ) from exc
    remise = reduction.montant if reduction else 0
    seuil = (await reglages_vente.lire(session)).livraison_offerte_des
    frais = reglages_vente.frais_offerts(frais, sous_total - remise, seuil)
    commande = Commande(
        statut=statut,
        client_id=acteur,
        nom_client=coordonnees.nom.strip(),
        telephone=numero,
        email=email,
        etablissement=etablissement.strip() if etablissement else None,
        mode_livraison=livraison.mode,
        zone_id=zone.id if zone else None,
        adresse=livraison.adresse.strip(),
        note_client=note.strip(),
        mode_paiement=ModePaiement.A_LA_LIVRAISON,
        sous_total=sous_total,
        frais_livraison=frais,
        remise=remise,
        code_promo=reduction.code if reduction else None,
        tarif_professionnel=professionnel,
        total=sous_total + frais - remise,
        acompte=acompte.pour_panier(tarifees, sous_total + frais - remise, parametres),
        date_promise=await delais.estimer(
            session,
            [delais.article(ligne) for ligne in tarifees],
            jours_de_transport(livraison.mode, zone),
        )
        if statut == Statut.EN_ATTENTE
        else None,
        empreinte_cle_suivi=acces.empreinte(cle),
        cadeau=offert,
    )
    commande.lignes = [
        LigneCommande(
            produit_id=ligne.produit_id,
            variante_id=ligne.variante_id,
            libelle=ligne.libelle,
            sku=ligne.sku,
            quantite=ligne.quantite,
            prix_unitaire=ligne.prix_unitaire or 0,
            montant=ligne.montant,
            cout_unitaire=ligne.cout_unitaire,
            personnalisation=ligne.personnalisation,
            fil=ligne.fil,
            ecriture=ligne.ecriture,
            logo=ligne.logo,
            emplacement_logo=ligne.emplacement_logo,
            en_tete=ligne.en_tete,
            numero_debut=ligne.numero_debut,
            numero_fin=ligne.numero_fin,
            creation=ligne.creation,
            a_chiffrer=ligne.a_chiffrer,
            position=position,
        )
        for position, ligne in enumerate(tarifees)
    ]
    commande.evenements = [EvenementCommande(statut=statut, acteur_id=acteur)]
    if carte_cadeau and carte_cadeau.strip():
        try:
            carte = await cartes_cadeaux.trouver(
                session, carte_cadeau, aujourd_hui(), verrouiller=True
            )
        except cartes_cadeaux.CarteRefusee as exc:
            raise HTTPException(_422, str(exc)) from exc
        if commande.total:
            commande.paiements = [cartes_cadeaux.payer(commande, carte, commande.total, None)]
    session.add(commande)
    try:
        await session.flush()
    except IntegrityError:
        # Deux envois simultanés de la même demande : le premier l'a enregistrée.
        await session.rollback()
        deja = await acces.charger_par_cle(session, cle)
        if deja is None:
            raise
        return Nouvelle(deja, cle, creee=False)
    reference = commande.reference
    base = parametres.url_publique.rstrip("/")
    boite.apres_creation(session, commande, f"{base}/suivi/{reference}?cle={cle}" if base else None)
    boite.prevenir_equipe(
        session, commande, parametres.telephones_equipe, zone.nom if zone else None
    )
    journaliser(
        session,
        JournalAudit,
        action="devis.demande" if statut == Statut.DEVIS_DEMANDE else "commande.creee",
        acteur_id=acteur,
        objet_type="commande",
        objet_id=reference,
        details={"total": commande.total, "lignes": len(tarifees)}
        | ({"code_promo": commande.code_promo} if commande.code_promo else {}),
        adresse_ip=adresse_ip,
    )
    await session.commit()
    return Nouvelle(await acces.charger(session, reference), cle, creee=True)


async def valider_epreuve(
    session: AsyncSession,
    commande: Commande,
    par: str,
    acteur_id: UUID | None,
    nom: str = "",
    note: str = "",
) -> None:
    """Valide l'épreuve des lignes actuelles (par « client » ou « equipe ») ; l'impression
    démarre si plus rien ne l'attend (acompte payé, numéro d'Ordre vérifié)."""
    attendue = papeterie.empreinte(commande.lignes)
    if attendue is None:
        raise HTTPException(_404, "Cette commande n'a pas d'article imprimé à votre en-tête")
    if Statut(commande.statut) not in EPREUVE_VALIDABLE:
        raise HTTPException(_409, "L'impression est lancée : l'épreuve ne se valide plus ici")
    if papeterie.epreuve_validee(commande):
        raise HTTPException(_409, "L'épreuve est déjà validée")
    commande.epreuve_validee = {
        "empreinte": attendue,
        "le": datetime.now(UTC).isoformat(timespec="seconds"),
        "par": par,
        "nom": nom,
        "note": note,
    }
    texte = "Épreuve validée par le client" if par == "client" else f"Épreuve validée ({note})"
    evenement(commande, Statut(commande.statut), acteur_id, texte)
    await apres_paiement(session, commande, acteur_id)
