"""Gestion des commandes par l'équipe (rôle boutique:admin) : file des commandes, statuts,
encaissements, devis, zones de livraison."""

from collections import Counter
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from boutique import cartes_cadeaux, logos, papeterie
from boutique.commandes import (
    acces,
    acompte,
    cadeau,
    factures,
    operations,
    remboursements,
    whatsapp,
)
from boutique.commandes.cycle import (
    LIBELLES,
    ModeLivraison,
    Moyen,
    Statut,
    passage_autorise,
)
from boutique.commandes.epreuve import reponse_epreuve
from boutique.commandes.pdf import MOYENS, reponse_devis, reponse_facture
from boutique.commandes.schemas import (
    ArretLivraison,
    AutreCommande,
    ChangementStatut,
    ClientDeLaCommande,
    CommandeGestion,
    CreationLivreur,
    CreationZone,
    EmissionDevis,
    LigneDevis,
    LivreurVue,
    MessageWhatsapp,
    ModificationArticles,
    ModificationLivreur,
    ModificationZone,
    NouveauPaiement,
    NouveauRemboursement,
    PageCommandes,
    ValidationEpreuve,
    VerificationOrdre,
    ZoneGestion,
)
from boutique.commandes.tarifs import (
    INDISPONIBLE,
    PHARMACIEN,
    VARIANTE_INDISPONIBLE,
    VARIANTE_REQUISE,
    aujourd_hui,
    charger_produits,
    frais_de_livraison,
    libelle,
    prix_au_palier,
    prix_catalogue,
    quantites,
)
from boutique.commandes.vues import vue_gestion, vue_resume
from boutique.config import ParametresBoutique
from boutique.entretien import ANONYME
from boutique.equipe.autorisations import Autorisation, exiger
from boutique.logos import Emplacement
from boutique.messagerie import operations as fil
from boutique.messagerie.etats import Auteur
from boutique.models import (
    CodePromo,
    Commande,
    JournalAudit,
    LigneCommande,
    Livreur,
    Paiement,
    Produit,
    Remboursement,
    ZoneLivraison,
)
from boutique.notifications import boite, messages
from boutique.papeterie import EnTete
from boutique.promotions.service import montant as montant_promo
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/admin", tags=["gestion des commandes"])
voir = exiger(Autorisation.COMMANDES_VOIR)
traiter = exiger(Autorisation.COMMANDES_TRAITER)
encaissement = exiger(Autorisation.PAIEMENTS)
livraison = exiger(Autorisation.LIVRAISONS)
_409 = status.HTTP_409_CONFLICT
_422 = status.HTTP_422_UNPROCESSABLE_CONTENT
DEVIS_MODIFIABLES = frozenset({Statut.DEVIS_DEMANDE, Statut.DEVIS_ENVOYE})
# Avant la fabrication : la commande se corrige encore au téléphone.
ARTICLES_MODIFIABLES = frozenset({Statut.EN_ATTENTE, Statut.ACOMPTE_ATTENDU})
SANS_ENCAISSEMENT = frozenset(
    {Statut.DEVIS_DEMANDE, Statut.DEVIS_ENVOYE, Statut.DEVIS_REFUSE, Statut.ANNULEE}
)


def _parametres(request: Request) -> ParametresBoutique:
    parametres: ParametresBoutique = request.app.state.parametres
    return parametres


@routeur.get("/commandes", summary="File des commandes et des devis")
async def lister(
    statut: list[Statut] | None = Query(None, description="Un ou plusieurs statuts"),
    q: str | None = Query(None, max_length=100, description="Référence, nom, téléphone"),
    a_rembourser: bool = Query(False, description="Seulement les commandes où rendre de l'argent"),
    messages_a_lire: bool = Query(False, description="Seulement celles où un client a écrit"),
    page: int = Query(1, ge=1),
    par_page: int = Query(30, ge=1, le=100),
    _: Principal = Depends(voir),
    session: AsyncSession = Depends(session_db),
) -> PageCommandes:
    filtres: list[ColumnElement[bool]] = []
    if statut:
        filtres.append(Commande.statut.in_(statut))
    if a_rembourser:
        filtres.append(remboursements.montant_du_sql() > 0)
    if messages_a_lire:
        filtres.append(fil.a_lire_sql(Auteur.EQUIPE))
    if q and q.strip():
        texte = q.strip()
        chiffres = "".join(c for c in texte if c.isdigit())
        conditions: list[ColumnElement[bool]] = [
            Commande.nom_client.ilike(f"%{texte}%"),
            Commande.etablissement.ilike(f"%{texte}%"),
        ]
        if chiffres:
            conditions.append(Commande.telephone.contains(chiffres[-8:]))
            if len(chiffres) <= 9:
                conditions.append(Commande.numero == int(chiffres))
        filtres.append(or_(*conditions))
    total = await session.scalar(select(func.count(Commande.id)).where(*filtres))
    requete = (
        acces.requete_resumes()
        .where(*filtres)
        .order_by(Commande.cree_le.desc())
        .offset((page - 1) * par_page)
        .limit(par_page)
    )
    lignes = list(await session.execute(requete))
    a_lire = await fil.a_lire(session, [c.id for c, _, _ in lignes], Auteur.EQUIPE)
    return PageCommandes(
        elements=[vue_resume(c, zone, n, a_lire.get(c.id, 0)) for c, zone, n in lignes],
        total=total or 0,
        page=page,
        par_page=par_page,
    )


@routeur.get("/commandes/{reference}", summary="Détail d'une commande")
async def detail(
    reference: str,
    _: Principal = Depends(voir),
    session: AsyncSession = Depends(session_db),
) -> CommandeGestion:
    return vue_gestion(await acces.charger(session, reference))


@routeur.post("/commandes/{reference}/statut", summary="Faire avancer une commande")
async def changer_statut(
    reference: str,
    donnees: ChangementStatut,
    principal: Principal = Depends(traiter),
    session: AsyncSession = Depends(session_db),
) -> CommandeGestion:
    commande = await acces.charger(session, reference)
    depart = Statut(commande.statut)
    arrivee = donnees.statut
    if arrivee == Statut.DEVIS_ENVOYE:
        raise HTTPException(_409, "Un devis s'envoie avec ses prix et sa durée de validité")
    if not passage_autorise(depart, arrivee):
        raise HTTPException(_409, f"Passage impossible de « {depart.value} » à « {arrivee.value} »")
    if arrivee == Statut.CONFIRMEE and (obstacle := papeterie.obstacle_a_l_impression(commande)):
        raise HTTPException(_409, obstacle)
    if arrivee == Statut.EN_LIVRAISON and commande.mode_livraison != ModeLivraison.LIVRAISON:
        raise HTTPException(_409, "Cette commande est à retirer à la boutique")
    if obstacle := cadeau.obstacle_au_depart(commande, arrivee):
        raise HTTPException(_409, obstacle)
    if donnees.livreur_id is not None:
        livreur = await session.get(Livreur, donnees.livreur_id)
        if livreur is None or not livreur.est_actif:
            raise HTTPException(_422, "Livreur inconnu")
        commande.livreur = livreur
    if donnees.date_promise is not None:
        commande.date_promise = donnees.date_promise
    applique = await operations.appliquer_statut(
        session,
        commande,
        arrivee,
        principal.id,
        donnees.note.strip(),
        donnees.visible_client,
        donnees.garder_acompte,
    )
    journaliser(
        session,
        JournalAudit,
        action="commande.statut",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=commande.reference,
        details={"de": depart.value, "vers": applique.value},
    )
    await session.commit()
    return vue_gestion(await acces.charger(session, reference))


@routeur.post(
    "/commandes/{reference}/ordres-verifies",
    summary="Ordonnancier : noter le numéro d'inscription à l'Ordre comme vérifié",
)
async def verifier_ordre(
    reference: str,
    donnees: VerificationOrdre,
    principal: Principal = Depends(traiter),
    session: AsyncSession = Depends(session_db),
) -> CommandeGestion:
    commande = await acces.charger(session, reference)
    await acces.verrouiller(session, commande.id)
    commande = await acces.charger(session, reference)
    numero = papeterie.numero_normalise(donnees.numero_ordre)
    attendus = {
        papeterie.numero_normalise(r["numero_ordre"])
        for r in papeterie.a_verifier(commande.lignes, commande.ordres_verifies)
    }
    if numero not in attendus:
        raise HTTPException(_409, "Ce numéro n'est pas à vérifier sur cette commande")
    verification = {
        "numero": numero or "",
        "saisi": donnees.numero_ordre.strip(),
        "source": donnees.source.strip(),
        "par": str(principal.id),
        "nom": principal.nom or "",
        "le": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    commande.ordres_verifies = [*commande.ordres_verifies, verification]
    operations.evenement(
        commande,
        Statut(commande.statut),
        principal.id,
        f"Numéro d'Ordre {verification['saisi']} vérifié ({verification['source']})",
        visible_client=False,
    )
    journaliser(
        session,
        JournalAudit,
        action="commande.ordre_verifie",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=commande.reference,
        details={"numero": verification["numero"], "source": verification["source"]},
    )
    await operations.apres_paiement(session, commande, principal.id)  # acompte déjà couvert ?
    await session.commit()
    return vue_gestion(await acces.charger(session, reference))


@routeur.get("/commandes/{reference}/epreuve.pdf", summary="Papeterie : l'épreuve en PDF")
async def epreuve_en_pdf(
    reference: str,
    _: Principal = Depends(voir),
    session: AsyncSession = Depends(session_db),
) -> Response:
    return reponse_epreuve(await acces.charger(session, reference))


@routeur.get("/commandes/{reference}/carte.pdf", summary="Cadeau : la carte à imprimer")
async def carte_en_pdf(
    reference: str,
    _: Principal = Depends(voir),
    session: AsyncSession = Depends(session_db),
) -> Response:
    return cadeau.reponse_carte(await acces.charger(session, reference))


@routeur.post(
    "/commandes/{reference}/epreuve/validation",
    summary="Papeterie : noter l'épreuve validée par le client hors du site",
)
async def valider_epreuve(
    reference: str,
    donnees: ValidationEpreuve,
    principal: Principal = Depends(traiter),
    session: AsyncSession = Depends(session_db),
) -> CommandeGestion:
    commande = await acces.charger(session, reference)
    await acces.verrouiller(session, commande.id)
    commande = await acces.charger(session, reference)
    note = donnees.note.strip()
    await operations.valider_epreuve(
        session, commande, "equipe", principal.id, principal.nom or "", note
    )
    journaliser(
        session,
        JournalAudit,
        action="epreuve.validee",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=commande.reference,
        details={"par": "equipe", "note": note},
    )
    await session.commit()
    return vue_gestion(await acces.charger(session, reference))


@routeur.post("/commandes/{reference}/paiements", summary="Enregistrer un encaissement")
async def encaisser(
    reference: str,
    donnees: NouveauPaiement,
    principal: Principal = Depends(encaissement),
    session: AsyncSession = Depends(session_db),
) -> CommandeGestion:
    commande = await acces.charger(session, reference)
    await acces.verrouiller(session, commande.id)
    commande = await acces.charger(session, reference)  # montant payé à jour, sous verrou
    if Statut(commande.statut) in SANS_ENCAISSEMENT:
        raise HTTPException(_409, "Seule une commande confirmée peut être encaissée")
    if donnees.montant > commande.reste_a_payer:
        reste = f"{commande.reste_a_payer:,}".replace(",", " ")
        raise HTTPException(_422, f"Le montant dépasse le reste à payer ({reste} FCFA)")
    commande.paiements.append(
        Paiement(
            montant=donnees.montant,
            moyen=donnees.moyen,
            reference=(donnees.reference or "").strip() or None,
            encaisse_par=principal.id,
        )
    )
    commande.montant_paye += donnees.montant
    journaliser(
        session,
        JournalAudit,
        action="commande.encaissement",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=commande.reference,
        details={"montant": donnees.montant, "moyen": donnees.moyen.value},
    )
    # Reçu par SMS, preuve écrite pour l'argent remis en main propre ; quand l'acompte lance la
    # fabrication, le SMS de confirmation le dit déjà.
    if not await operations.apres_paiement(session, commande, principal.id):
        moyen = MOYENS.get(donnees.moyen, donnees.moyen)
        boite.deposer(session, commande, messages.paiement_recu(commande, donnees.montant, moyen))
    await session.commit()
    return vue_gestion(await acces.charger(session, reference))


@routeur.get(
    "/commandes/{reference}/client",
    summary="Le client de la commande : ses autres commandes, au même numéro",
)
async def client_de_la_commande(
    reference: str,
    principal: Principal = Depends(voir),
    session: AsyncSession = Depends(session_db),
) -> ClientDeLaCommande:
    commande = await acces.charger(session, reference)
    meme_client = (Commande.telephone == commande.telephone, Commande.id != commande.id)
    nombre, remises, annulees, depense, depuis = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(Commande.statut == Statut.LIVREE),
                func.count().filter(Commande.statut == Statut.ANNULEE),
                func.coalesce(func.sum(Commande.total).filter(Commande.statut == Statut.LIVREE), 0),
                func.min(Commande.cree_le),
            ).where(*meme_client)
        )
    ).one()
    dernieres = await session.scalars(
        select(Commande).where(*meme_client).order_by(Commande.cree_le.desc()).limit(5)
    )
    return ClientDeLaCommande(
        autres_commandes=nombre,
        remises=remises,
        annulees=annulees,
        depense=int(depense),
        client_depuis=depuis,
        dernieres=[
            AutreCommande(
                reference=c.reference,
                cree_le=c.cree_le,
                statut=Statut(c.statut),
                statut_libelle=LIBELLES[Statut(c.statut)],
                total=c.total,
            )
            for c in dernieres
        ],
    )


@routeur.post(
    "/commandes/{reference}/remboursements",
    status_code=status.HTTP_201_CREATED,
    summary="Rendre de l'argent au client (trop-perçu, annulation)",
)
async def rembourser(
    reference: str,
    donnees: NouveauRemboursement,
    principal: Principal = Depends(encaissement),
    session: AsyncSession = Depends(session_db),
) -> CommandeGestion:
    commande = await acces.charger(session, reference)
    await acces.verrouiller(session, commande.id)
    commande = await acces.charger(session, reference)  # montant payé à jour, sous verrou
    du = remboursements.du_au_client(commande)
    if du == 0:
        raise HTTPException(_409, "Rien n'est dû au client sur cette commande")
    if donnees.montant > du:
        raise HTTPException(_422, f"Le montant dépasse ce qui est dû au client ({_fcfa(du)})")
    # Une carte cadeau ne se change pas en espèces : sa part revient sur la carte.
    par_carte = sum(cartes_cadeaux.paye_par_carte(commande).values())
    if donnees.moyen == Moyen.CARTE_CADEAU:
        rendu = await cartes_cadeaux.rendre_sur_la_carte(session, commande, du, principal.id)
        if rendu == 0:
            raise HTTPException(_409, "Rien n'a été payé avec une carte cadeau")
        donnees = donnees.model_copy(update={"montant": rendu})
    elif donnees.montant > commande.montant_paye - par_carte:
        raise HTTPException(
            _422,
            f"{_fcfa(par_carte)} ont été payés avec une carte cadeau : rendez-les sur la carte",
        )
    else:
        _rendre(commande, donnees, principal.id)
    moyen = MOYENS.get(donnees.moyen, donnees.moyen)
    operations.evenement(
        commande,
        Statut(commande.statut),
        principal.id,
        f"Remboursement de {_fcfa(donnees.montant)} ({moyen})",
    )
    if donnees.prevenir_client:
        boite.deposer(session, commande, messages.remboursement(commande, donnees.montant, moyen))
    journaliser(
        session,
        JournalAudit,
        action="commande.remboursement",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=commande.reference,
        details={"montant": donnees.montant, "moyen": donnees.moyen.value},
    )
    await session.commit()
    return vue_gestion(await acces.charger(session, reference))


def _rendre(commande: Commande, donnees: NouveauRemboursement, acteur_id: UUID) -> None:
    commande.remboursements.append(
        Remboursement(
            montant=donnees.montant,
            moyen=donnees.moyen,
            reference=(donnees.reference or "").strip() or None,
            motif=donnees.motif.strip(),
            rembourse_par=acteur_id,
        )
    )
    commande.montant_paye -= donnees.montant


@routeur.post(
    "/commandes/{reference}/whatsapp",
    summary="Message prêt à envoyer au client sur WhatsApp, avec son lien de suivi",
)
async def prevenir_sur_whatsapp(
    reference: str,
    request: Request,
    principal: Principal = Depends(exiger(Autorisation.COMMANDES_TRAITER, Autorisation.CLIENTS)),
    session: AsyncSession = Depends(session_db),
) -> MessageWhatsapp:
    commande = await acces.charger(session, reference)
    if commande.telephone == ANONYME:
        raise HTTPException(_409, "Cette commande est anonymisée : plus personne à prévenir")
    await acces.verrouiller(session, commande.id)
    commande = await acces.charger(session, reference)
    lien = whatsapp.nouveau_lien(commande, _parametres(request).url_publique)
    texte = whatsapp.texte(commande, lien)
    journaliser(
        session,
        JournalAudit,
        action="commande.whatsapp",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=commande.reference,
        details={"statut": commande.statut},
    )
    await session.commit()
    return MessageWhatsapp(numero=commande.telephone.removeprefix("+"), texte=texte)


def _ligne_devis(
    position: int,
    ligne: LigneDevis,
    produits: dict[UUID, Produit],
    professionnel: bool,
    logos_du_client: set[str],
    prix_logos: dict[str, int | None],
    quantites: Counter[UUID],
    deja: dict[UUID, LigneCommande] | None = None,
    anciennes: dict[UUID, LigneCommande] | None = None,
) -> LigneCommande:
    """Ligne de commande d'après la ligne d'un devis ou d'une correction ; `deja` : les lignes
    actuelles de la commande par produit, dont l'en-tête de papeterie est repris s'il n'est pas
    redonné ; `anciennes` : ces lignes par identifiant, dont la création est gardée."""
    ancienne = (anciennes or {}).get(ligne.ligne_id) if ligne.ligne_id else None
    creation = ancienne.creation if ancienne and ancienne.produit_id == ligne.produit_id else None
    # Un logo ne passe d'une ligne à l'autre qu'au sein de la commande qui l'a reçu.
    if ligne.logo and ligne.logo not in logos_du_client:
        raise HTTPException(_422, f"Ligne {position + 1} : ce logo n'appartient pas à la commande")
    logo = ligne.logo or None
    emplacement = (ligne.emplacement_logo or Emplacement.POITRINE) if logo else None
    if ligne.produit_id is None:
        if not ligne.libelle or ligne.prix_unitaire is None:
            raise HTTPException(_422, "Une ligne libre demande un libellé et un prix")
        return LigneCommande(
            libelle=ligne.libelle.strip(),
            quantite=ligne.quantite,
            prix_unitaire=ligne.prix_unitaire,
            montant=ligne.quantite * ligne.prix_unitaire,
            personnalisation=ligne.personnalisation,
            fil=ligne.fil,
            ecriture=ligne.ecriture,
            logo=logo,
            emplacement_logo=emplacement,
            position=position,
        )
    produit = produits.get(ligne.produit_id)
    if produit is None or not produit.est_actif:
        raise HTTPException(_422, f"Ligne {position + 1} : {INDISPONIBLE}")
    if not produit.vendable_en_ligne:
        raise HTTPException(_422, f"{produit.nom} : {PHARMACIEN}")
    variante = next((v for v in produit.variantes if v.id == ligne.variante_id), None)
    if ligne.variante_id is None and any(v.est_active for v in produit.variantes):
        raise HTTPException(_422, f"{produit.nom} : {VARIANTE_REQUISE}")
    if ligne.variante_id is not None and (variante is None or not variante.est_active):
        raise HTTPException(_422, f"{produit.nom} : {VARIANTE_INDISPONIBLE}")
    en_tete, numeros = _papeterie(ligne, produit, (deja or {}).get(produit.id))
    prix = ligne.prix_unitaire
    sans_prix = prix_catalogue(produit, variante, professionnel) is None
    if not prix and (sans_prix or (ancienne is not None and ancienne.a_chiffrer)):
        raise HTTPException(_422, f"{produit.nom} : indiquez le prix, l'article n'en a pas")
    if prix is None:
        prix = prix_au_palier(produit, variante, professionnel, quantites[produit.id])[0] or 0
        if emplacement and produit.personnalisable:
            prix += prix_logos.get(emplacement) or 0  # supplément du logo, réglé par la gestion
    return LigneCommande(
        produit_id=produit.id,
        variante_id=variante.id if variante else None,
        libelle=(ligne.libelle or "").strip() or libelle(produit, variante),
        sku=variante.sku if variante else None,
        quantite=ligne.quantite,
        prix_unitaire=prix,
        montant=ligne.quantite * prix,
        cout_unitaire=produit.prix_revient,
        personnalisation=ligne.personnalisation if produit.personnalisable else None,
        fil=ligne.fil if produit.personnalisable else None,
        ecriture=ligne.ecriture if produit.personnalisable else None,
        logo=logo if produit.personnalisable else None,
        emplacement_logo=emplacement if produit.personnalisable else None,
        en_tete=en_tete,
        numero_debut=numeros[0] if numeros else None,
        numero_fin=numeros[1] if numeros else None,
        creation=creation,
        position=position,
    )


def _papeterie(
    ligne: LigneDevis, produit: Produit, ancienne: LigneCommande | None
) -> tuple[dict[str, str | None] | None, tuple[int, int] | None]:
    """En-tête et plage de numéros d'une ligne de papeterie : ceux donnés, sinon ceux que la
    commande avait déjà pour ce produit."""
    if produit.en_tete is None and not produit.feuillets_numerotes:
        return None, None
    en_tete = ligne.en_tete
    if en_tete is None and ancienne is not None and ancienne.en_tete:
        en_tete = EnTete.model_validate(ancienne.en_tete)
    refus = papeterie.motif(produit.en_tete, en_tete)
    if refus:
        raise HTTPException(_422, f"{produit.nom} : {refus}")
    debut = ligne.numero_debut or (ancienne.numero_debut if ancienne else None)
    numeros = papeterie.plage(produit.feuillets_numerotes, ligne.quantite, debut)
    if numeros and numeros[1] > papeterie.NUMERO_MAX:
        raise HTTPException(_422, f"{produit.nom} : {papeterie.PLAGE_TROP_LONGUE}")
    return papeterie.a_garder(produit.en_tete, en_tete), numeros


def _refuser_si_ordre_a_verifier(commande: Commande, lignes: list[LigneCommande]) -> None:
    restants = papeterie.a_verifier(lignes, commande.ordres_verifies)
    if restants:
        raise HTTPException(_409, papeterie.message_a_verifier(restants))


@routeur.put("/commandes/{reference}/devis", summary="Établir ou corriger un devis, et l'envoyer")
async def emettre_devis(
    reference: str,
    donnees: EmissionDevis,
    request: Request,
    principal: Principal = Depends(traiter),
    session: AsyncSession = Depends(session_db),
) -> CommandeGestion:
    commande = await acces.charger(session, reference)
    if Statut(commande.statut) not in DEVIS_MODIFIABLES:
        raise HTTPException(_409, "Ce devis ne peut plus être modifié")
    produits = await charger_produits(
        session, (ligne.produit_id for ligne in donnees.lignes if ligne.produit_id)
    )
    logos_du_client = {a.logo for a in commande.lignes if a.logo}
    deja = {a.produit_id: a for a in commande.lignes if a.produit_id}
    prix_logos = await logos.prix(session)
    total = quantites((ligne.produit_id, ligne.quantite) for ligne in donnees.lignes)
    lignes = [
        _ligne_devis(
            i,
            ligne,
            produits,
            commande.tarif_professionnel,
            logos_du_client,
            prix_logos,
            total,
            deja,
            {a.id: a for a in commande.lignes},
        )
        for i, ligne in enumerate(donnees.lignes)
    ]
    sous_total = sum(ligne.montant for ligne in lignes)
    frais = (
        donnees.frais_livraison
        if donnees.frais_livraison is not None
        else frais_de_livraison(ModeLivraison(commande.mode_livraison), commande.zone)
    )
    if donnees.remise > sous_total + frais:
        raise HTTPException(_422, "La remise dépasse le montant du devis")
    # Le client peut accepter un devis envoyé en un clic : rien ne s'imprime au nom d'un
    # prescripteur dont le numéro d'Ordre n'a pas été vérifié.
    _refuser_si_ordre_a_verifier(commande, lignes)
    validite = donnees.validite_jours or _parametres(request).validite_devis_jours
    commande.lignes = lignes
    commande.sous_total = sous_total
    commande.frais_livraison = frais
    commande.remise = donnees.remise
    commande.total = sous_total + frais - donnees.remise
    commande.acompte = acompte.pour_lignes(lignes, produits, commande.total, _parametres(request))
    commande.devis_emis_le = datetime.now(UTC)
    commande.devis_valable_jusqu_au = aujourd_hui() + timedelta(days=validite)
    await operations.appliquer_statut(
        session, commande, Statut.DEVIS_ENVOYE, principal.id, donnees.note.strip()
    )
    journaliser(
        session,
        JournalAudit,
        action="devis.emis",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=commande.reference,
        details={"total": commande.total, "lignes": len(lignes), "validite_jours": validite},
    )
    await session.commit()
    return vue_gestion(await acces.charger(session, reference))


def _prix_d_origine(
    ligne: LigneDevis, anciens: dict[tuple[UUID | None, UUID | None], int]
) -> LigneDevis:
    cle = (ligne.produit_id, ligne.variante_id)
    if ligne.produit_id is None or ligne.prix_unitaire is not None or cle not in anciens:
        return ligne
    return ligne.model_copy(update={"prix_unitaire": anciens[cle]})


def _fcfa(montant: int) -> str:
    return f"{montant:,}".replace(",", " ") + " FCFA"


@routeur.put(
    "/commandes/{reference}/articles", summary="Corriger les articles avant la fabrication"
)
async def modifier_articles(
    reference: str,
    donnees: ModificationArticles,
    request: Request,
    principal: Principal = Depends(traiter),
    session: AsyncSession = Depends(session_db),
) -> CommandeGestion:
    commande = await acces.charger(session, reference)
    # Sous verrou, comme un encaissement : un paiement en ligne simultané ne lit pas un total
    # en cours de changement.
    await acces.verrouiller(session, commande.id)
    commande = await acces.charger(session, reference)
    if Statut(commande.statut) not in ARTICLES_MODIFIABLES:
        raise HTTPException(
            _409, "La fabrication a commencé : annulez la commande et refaites-la si besoin"
        )
    produits = await charger_produits(
        session, (ligne.produit_id for ligne in donnees.lignes if ligne.produit_id)
    )
    # Une ligne déjà commandée (même article, même variante) garde son prix d'origine.
    anciens = {(a.produit_id, a.variante_id): a.prix_unitaire for a in commande.lignes}
    demandees = [_prix_d_origine(ligne, anciens) for ligne in donnees.lignes]
    logos_du_client = {a.logo for a in commande.lignes if a.logo}
    deja = {a.produit_id: a for a in commande.lignes if a.produit_id}
    prix_logos = await logos.prix(session)
    total = quantites((ligne.produit_id, ligne.quantite) for ligne in demandees)
    lignes = [
        _ligne_devis(
            i,
            ligne,
            produits,
            commande.tarif_professionnel,
            logos_du_client,
            prix_logos,
            total,
            deja,
            {a.id: a for a in commande.lignes},
        )
        for i, ligne in enumerate(demandees)
    ]
    sous_total = sum(ligne.montant for ligne in lignes)
    remise = 0
    if commande.code_promo:  # le code reste acquis ; sa réduction suit les articles
        code = await session.scalar(select(CodePromo).where(CodePromo.code == commande.code_promo))
        if code is not None and sous_total >= code.minimum:
            remise = montant_promo(code, sous_total)
    avant = commande.total
    commande.lignes = lignes
    commande.sous_total = sous_total
    commande.remise = remise
    commande.total = sous_total + commande.frais_livraison - remise
    commande.acompte = acompte.pour_lignes(lignes, produits, commande.total, _parametres(request))
    if Statut(commande.statut) == Statut.EN_ATTENTE:  # date estimée : elle suit les articles
        commande.date_promise = await operations.estimer_date(session, commande, produits)
    note = donnees.note.strip() or f"Articles modifiés : {_fcfa(avant)} → {_fcfa(commande.total)}"
    operations.evenement(commande, Statut(commande.statut), principal.id, note)
    if commande.montant_paye > commande.total:
        trop = commande.montant_paye - commande.total
        operations.evenement(
            commande,
            Statut(commande.statut),
            principal.id,
            f"Trop-perçu à rendre au client : {_fcfa(trop)}",
            visible_client=False,
        )
    journaliser(
        session,
        JournalAudit,
        action="commande.articles_modifies",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=commande.reference,
        details={"avant": avant, "apres": commande.total, "lignes": len(lignes)},
    )
    if donnees.prevenir_client:
        boite.deposer(session, commande, messages.articles_modifies(commande))
    await operations.apres_paiement(session, commande, principal.id)  # acompte couvert ?
    await session.commit()
    return vue_gestion(await acces.charger(session, reference))


@routeur.get("/commandes/{reference}/devis.pdf", summary="Devis en PDF")
async def devis_en_pdf(
    reference: str,
    request: Request,
    _: Principal = Depends(voir),
    session: AsyncSession = Depends(session_db),
) -> Response:
    return reponse_devis(await acces.charger(session, reference), _parametres(request))


@routeur.get("/zones-livraison", summary="Toutes les zones, actives ou non")
async def lister_zones(
    _: Principal = Depends(livraison), session: AsyncSession = Depends(session_db)
) -> list[ZoneGestion]:
    requete = select(ZoneLivraison).order_by(ZoneLivraison.position, ZoneLivraison.nom)
    return [ZoneGestion.model_validate(z) for z in (await session.execute(requete)).scalars()]


@routeur.post("/zones-livraison", status_code=status.HTTP_201_CREATED, summary="Ajouter une zone")
async def creer_zone(
    donnees: CreationZone,
    principal: Principal = Depends(livraison),
    session: AsyncSession = Depends(session_db),
) -> ZoneGestion:
    zone = ZoneLivraison(**donnees.model_dump())
    session.add(zone)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(_409, "Ce slug de zone est déjà utilisé") from exc
    journaliser(
        session,
        JournalAudit,
        action="zone.creee",
        acteur_id=principal.id,
        objet_type="zone_livraison",
        objet_id=zone.id,
        details={"frais": zone.frais},
    )
    await session.commit()
    return ZoneGestion.model_validate(zone)


@routeur.patch("/zones-livraison/{zone_id}", summary="Modifier une zone (frais, délai…)")
async def modifier_zone(
    zone_id: UUID,
    donnees: ModificationZone,
    principal: Principal = Depends(livraison),
    session: AsyncSession = Depends(session_db),
) -> ZoneGestion:
    zone = await session.get(ZoneLivraison, zone_id)
    if zone is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Zone introuvable")
    # Une case laissée vide ne change rien : aucun de ces champs ne peut être effacé.
    changements = donnees.model_dump(exclude_unset=True, exclude_none=True)
    for champ, valeur in changements.items():
        setattr(zone, champ, valeur)
    journaliser(
        session,
        JournalAudit,
        action="zone.modifiee",
        acteur_id=principal.id,
        objet_type="zone_livraison",
        objet_id=zone.id,
        details=changements,
    )
    await session.commit()
    await session.refresh(zone)
    return ZoneGestion.model_validate(zone)


@routeur.post("/commandes/{reference}/facture", summary="Émettre la facture sans attendre")
async def emettre_facture(
    reference: str,
    principal: Principal = Depends(encaissement),
    session: AsyncSession = Depends(session_db),
) -> CommandeGestion:
    commande = await acces.charger(session, reference)
    if Statut(commande.statut) in SANS_ENCAISSEMENT:
        raise HTTPException(_409, "Seule une commande confirmée peut être facturée")
    facture = await factures.emettre(session, commande, principal.id)
    journaliser(
        session,
        JournalAudit,
        action="facture.emise",
        acteur_id=principal.id,
        objet_type="commande",
        objet_id=commande.reference,
        details={"facture": facture.reference, "montant": facture.montant},
    )
    await session.commit()
    return vue_gestion(await acces.charger(session, reference))


@routeur.get("/commandes/{reference}/facture.pdf", summary="Facture en PDF")
async def facture_en_pdf(
    reference: str,
    request: Request,
    _: Principal = Depends(voir),
    session: AsyncSession = Depends(session_db),
) -> Response:
    return reponse_facture(await acces.charger(session, reference), _parametres(request))


@routeur.get("/livraisons", summary="Feuille de route : à livrer et en cours de livraison")
async def livraisons(
    _: Principal = Depends(livraison), session: AsyncSession = Depends(session_db)
) -> list[ArretLivraison]:
    requete = (
        acces.requete_resumes()
        .where(
            Commande.mode_livraison == ModeLivraison.LIVRAISON,
            Commande.statut.in_([Statut.PRETE, Statut.EN_LIVRAISON]),
        )
        .order_by(ZoneLivraison.position, Commande.date_promise, Commande.numero)
    )
    lignes = list(await session.execute(requete))
    livreurs = {
        livreur.id: livreur.nom
        for livreur in await session.scalars(
            select(Livreur).where(
                Livreur.id.in_({c.livreur_id for c, _, _ in lignes if c.livreur_id})
            )
        )
    }
    return [
        ArretLivraison(
            reference=c.reference,
            statut=Statut(c.statut),
            # Un cadeau se remet à la personne qui le reçoit ; sans son numéro, on appelle
            # l'acheteur.
            client=c.cadeau["destinataire"] if c.cadeau else c.etablissement or c.nom_client,
            telephone=(c.cadeau or {}).get("telephone") or c.telephone,
            offert_par=c.nom_client if c.cadeau else None,
            telephone_acheteur=c.telephone if c.cadeau else None,
            zone_nom=zone,
            adresse=c.adresse,
            reste_a_payer=c.reste_a_payer,
            nombre_articles=nombre,
            date_promise=c.date_promise,
            livreur_id=c.livreur_id,
            livreur_nom=livreurs.get(c.livreur_id) if c.livreur_id else None,
        )
        for c, zone, nombre in lignes
    ]


@routeur.get("/livreurs", summary="Livreurs")
async def lister_livreurs(
    _: Principal = Depends(livraison), session: AsyncSession = Depends(session_db)
) -> list[LivreurVue]:
    livreurs = await session.scalars(select(Livreur).order_by(Livreur.nom))
    return [LivreurVue.model_validate(livreur) for livreur in livreurs]


@routeur.post("/livreurs", status_code=status.HTTP_201_CREATED, summary="Ajouter un livreur")
async def creer_livreur(
    donnees: CreationLivreur,
    principal: Principal = Depends(livraison),
    session: AsyncSession = Depends(session_db),
) -> LivreurVue:
    telephone = operations.telephone(donnees.telephone)
    if await session.scalar(
        select(Livreur.id).where(Livreur.telephone == telephone, Livreur.est_actif)
    ):
        raise HTTPException(_409, "Un livreur actif a déjà ce numéro")
    livreur = Livreur(nom=donnees.nom.strip(), telephone=telephone)
    session.add(livreur)
    await session.flush()
    journaliser(
        session,
        JournalAudit,
        action="livreur.cree",
        acteur_id=principal.id,
        objet_type="livreur",
        objet_id=livreur.id,
    )
    await session.commit()
    return LivreurVue.model_validate(livreur)


@routeur.patch("/livreurs/{livreur_id}", summary="Modifier ou désactiver un livreur")
async def modifier_livreur(
    livreur_id: UUID,
    donnees: ModificationLivreur,
    principal: Principal = Depends(livraison),
    session: AsyncSession = Depends(session_db),
) -> LivreurVue:
    livreur = await session.get(Livreur, livreur_id)
    if livreur is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Livreur introuvable")
    changements = donnees.model_dump(exclude_unset=True)
    if "telephone" in changements:
        changements["telephone"] = operations.telephone(changements["telephone"])
    for champ, valeur in changements.items():
        setattr(livreur, champ, valeur)
    journaliser(
        session,
        JournalAudit,
        action="livreur.modifie",
        acteur_id=principal.id,
        objet_type="livreur",
        objet_id=livreur.id,
        details={"champs": sorted(changements)},
    )
    await session.commit()
    await session.refresh(livreur)
    return LivreurVue.model_validate(livreur)
