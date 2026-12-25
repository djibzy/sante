"""Le linge d'une collecte, étape par étape : compté à l'enlèvement, déposé chez le partenaire,
prêt, recompté au retour. Chaque étape est datée, journalisée et, à l'enlèvement comme au
retour, confirmée à la structure par SMS (son bon de collecte).

Les prix sont relevés au moment où ils comptent : le tarif du contrat à l'enlèvement, celui du
partenaire au dépôt. Un tarif changé ensuite ne modifie pas les relevés déjà faits.

Une saisie peut arriver en retard (faite sans réseau) ou deux fois (réponse perdue) : sa clé la
reconnaît, et l'heure du geste est gardée.
"""

import base64
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from prestations import acces, calendrier, factures, feries, messages, notifications
from prestations.config import ParametresPrestations
from prestations.etats import (
    EN_COURS,
    LIBELLES_COLLECTE,
    Formule,
    IssueManquant,
    ModeTarif,
    StatutCollecte,
    StatutContrat,
    passage_autorise,
)
from prestations.linge import Article, libelle
from prestations.models import (
    Collecte,
    Contrat,
    JournalAudit,
    LigneCollecte,
    Notification,
    ReglementManquant,
    Signature,
)
from prestations.schemas import (
    Annulation,
    CorrectionRetour,
    Depot,
    Enlevement,
    EtatMessage,
    LigneComptee,
    NouveauReglement,
    Rattrapage,
    Retour,
)
from socle.audit import journaliser
from socle.security import Principal

_409 = status.HTTP_409_CONFLICT
_422 = status.HTTP_422_UNPROCESSABLE_CONTENT
DEJA_ENREGISTREE = "Une collecte est déjà enregistrée pour ce contrat ce jour-là"


SAISIE_EN_RETARD = timedelta(days=7)


def _moment(fait_le: datetime | None) -> datetime:
    """L'heure du geste ; celle de l'envoi si le téléphone est en avance."""
    maintenant = calendrier.maintenant()
    if fait_le is None or fait_le > maintenant:
        return maintenant
    if fait_le < maintenant - SAISIE_EN_RETARD:
        raise HTTPException(_422, "Saisie de plus de 7 jours : notez-la avec la gestion")
    return fait_le.astimezone(maintenant.tzinfo)


async def _signer(session: AsyncSession, collecte: Collecte, moment: str, image: str) -> None:
    """Garde la signature de ce comptage ; celle d'un comptage refait ne vaut plus."""
    await session.execute(
        delete(Signature).where(Signature.collecte_id == collecte.id, Signature.moment == moment)
    )
    if image:
        contenu = base64.b64decode(image.partition(",")[2])
        session.add(Signature(collecte_id=collecte.id, moment=moment, image=contenu))


def _passer(collecte: Collecte, vers: StatutCollecte) -> None:
    depuis = StatutCollecte(collecte.statut)
    if not passage_autorise(depuis, vers):
        raise HTTPException(
            _409,
            f"Collecte {LIBELLES_COLLECTE[depuis].lower()} : impossible de la passer à "
            f"« {LIBELLES_COLLECTE[vers].lower()} »",
        )
    collecte.statut = vers


def _journaliser(
    session: AsyncSession,
    action: str,
    collecte: Collecte,
    principal: Principal | None,
    adresse_ip: str | None,
    **details: object,
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id if principal else None,
        objet_type="collecte",
        objet_id=collecte.reference,
        details={"statut": collecte.statut, **details},
        adresse_ip=adresse_ip,
    )


def contrat_actif(contrat: Contrat) -> None:
    if contrat.statut != StatutContrat.ACTIF:
        raise HTTPException(_409, f"Contrat {contrat.reference} suspendu ou terminé")


async def _du_jour(session: AsyncSession, contrat: Contrat, jour: date) -> Collecte | None:
    """La collecte (non annulée) du contrat ce jour-là, verrouillée."""
    return await session.scalar(
        acces.requete_collectes()
        .where(
            Collecte.contrat_id == contrat.id,
            Collecte.prevue_le == jour,
            Collecte.statut != StatutCollecte.ANNULEE,
        )
        .with_for_update(of=Collecte)
    )


async def _enregistrer(session: AsyncSession) -> None:
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(_409, DEJA_ENREGISTREE) from exc


async def recharger(session: AsyncSession, collecte: Collecte) -> Collecte:
    """La collecte relue avec ses relations, après une écriture (pour la réponse)."""
    relue = await session.scalar(
        acces.requete_collectes()
        .where(Collecte.id == collecte.id)
        .execution_options(populate_existing=True)
    )
    assert relue is not None
    return relue


async def enlever(
    session: AsyncSession,
    parametres: ParametresPrestations,
    principal: Principal,
    donnees: Enlevement,
    adresse_ip: str | None,
) -> Collecte:
    contrat = await acces.contrat_par_id(session, donnees.contrat_id)
    moment = _moment(donnees.fait_le)
    jour = donnees.jour or moment.date()
    collecte = await _du_jour(session, contrat, jour)
    if collecte is not None and donnees.cle and collecte.cle_enlevement == donnees.cle:
        return collecte
    contrat_actif(contrat)
    corrigee = collecte is not None and collecte.statut == StatutCollecte.ENLEVEE
    if corrigee and collecte and collecte.enlevee_le and moment < collecte.enlevee_le:
        raise HTTPException(
            _409, f"Bon {collecte.reference} recompté depuis : relisez-le avant de le corriger"
        )
    if collecte is None:
        collecte = Collecte(
            contrat_id=contrat.id,
            prevue_le=jour,
            statut=StatutCollecte.ENLEVEE,
            lignes=[],
        )
        session.add(collecte)
    elif corrigee:
        # Recompté avant le dépôt chez le partenaire : le nouveau comptage remplace l'ancien.
        collecte.lignes.clear()
        await session.flush()
    else:
        _passer(collecte, StatutCollecte.ENLEVEE)
    collecte.partenaire_id = collecte.partenaire_id or contrat.partenaire_id
    collecte.enlevee_le = moment
    collecte.cle_enlevement = donnees.cle
    collecte.enlevee_par = principal.id
    collecte.retour_prevu_le = calendrier.date_de_retour(
        jour,
        contrat.delai_retour_jours,
        await feries.entre(session, jour, jour + feries.HORIZON),
    )
    collecte.sacs = donnees.sacs
    collecte.remis_par = donnees.remis_par.strip()
    collecte.observations = donnees.observations.strip()
    a_la_piece = contrat.formule == Formule.PIECE
    collecte.lignes.extend(
        LigneCollecte(
            position=position,
            article=ligne.article,
            precision=ligne.precision,
            quantite_enlevee=ligne.quantite,
            prix_unitaire=contrat.tarifs.get(ligne.article) if a_la_piece else None,
        )
        for position, ligne in enumerate(donnees.lignes)
        if ligne.quantite
    )
    await _enregistrer(session)
    await _signer(session, collecte, "enlevement", donnees.signature)
    _journaliser(
        session,
        "collecte.enlevee",
        collecte,
        principal,
        adresse_ip,
        contrat=contrat.reference,
        corrigee=corrigee,
        pieces={libelle(Article(ligne.article), ligne.precision): ligne.quantite_enlevee
                for ligne in collecte.lignes},
    )  # fmt: skip
    if contrat.sms_actifs:
        notifications.deposer(
            session,
            "collecte",
            collecte.id,
            contrat.telephone,
            notifications.collecte_enlevee(parametres.nom_service, collecte, corrigee),
        )
    await session.commit()
    return await recharger(session, collecte)


async def deposer(
    session: AsyncSession,
    principal: Principal,
    reference: str,
    donnees: Depot,
    adresse_ip: str | None,
) -> Collecte:
    collecte = await acces.collecte(session, reference, verrou=True)
    if donnees.cle and collecte.cle_depot == donnees.cle:
        return collecte
    moment = _moment(donnees.fait_le)
    _passer(collecte, StatutCollecte.CHEZ_PARTENAIRE)
    identifiant: UUID | None = (
        donnees.partenaire_id or collecte.partenaire_id or collecte.contrat.partenaire_id
    )
    if identifiant is None:
        raise HTTPException(_422, "Choisissez le partenaire qui lave ce linge")
    partenaire = await acces.partenaire(session, identifiant)
    if not partenaire.est_actif:
        raise HTTPException(_422, f"{partenaire.nom} ne reçoit plus de linge")
    poids = (
        Decimal(str(donnees.poids_kg)).quantize(Decimal("0.1"), ROUND_HALF_UP)
        if donnees.poids_kg is not None
        else None
    )
    if partenaire.mode_tarif == ModeTarif.KG and poids is None:
        raise HTTPException(_422, f"Pesée requise : {partenaire.nom} facture au kilo")
    collecte.partenaire_id = partenaire.id
    collecte.poids_kg = poids
    collecte.cout_kg = partenaire.tarif_kg if partenaire.mode_tarif == ModeTarif.KG else None
    for ligne in collecte.lignes:
        ligne.cout_unitaire = (
            partenaire.tarifs.get(ligne.article)
            if partenaire.mode_tarif == ModeTarif.PIECE
            else None
        )
    collecte.deposee_le = moment
    collecte.cle_depot = donnees.cle
    _journaliser(
        session,
        "collecte.deposee",
        collecte,
        principal,
        adresse_ip,
        partenaire=partenaire.nom,
        poids_kg=str(poids) if poids is not None else None,
    )
    await session.commit()
    return await recharger(session, collecte)


async def marquer_prete(
    session: AsyncSession,
    principal: Principal | None,
    reference: str,
    adresse_ip: str | None,
    *,
    partenaire_id: UUID | None = None,
) -> Collecte:
    """Dit par l'agent, ou par le partenaire depuis son écran (alors, son linge seulement)."""
    collecte = await acces.collecte(session, reference, verrou=True)
    if partenaire_id is not None and collecte.partenaire_id != partenaire_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Collecte introuvable")
    if collecte.statut == StatutCollecte.PRETE:
        return collecte  # l'autre l'a déjà dit
    _passer(collecte, StatutCollecte.PRETE)
    collecte.prete_le = calendrier.maintenant()
    par = "partenaire" if partenaire_id is not None else "equipe"
    _journaliser(session, "collecte.prete", collecte, principal, adresse_ip, par=par)
    await session.commit()
    return await recharger(session, collecte)


def _cle(article: str, precision: str) -> tuple[str, str]:
    return article, precision.lower()


def _recompter(collecte: Collecte, lignes: list[LigneComptee]) -> None:
    """Pose le compte du retour : chaque article enlevé, et aucun autre."""
    comptees = {_cle(ligne.article, ligne.precision): ligne for ligne in lignes}
    attendues = {_cle(ligne.article, ligne.precision): ligne for ligne in collecte.lignes}
    if inconnues := comptees.keys() - attendues.keys():
        article, precision = sorted(inconnues)[0]
        raise HTTPException(
            _422, f"{libelle(Article(article), precision)} : article absent de l'enlèvement"
        )
    if oubliees := attendues.keys() - comptees.keys():
        ligne = attendues[sorted(oubliees)[0]]
        raise HTTPException(
            _422, f"Recomptez chaque article : {libelle(Article(ligne.article), ligne.precision)}"
        )
    for cle, ligne in attendues.items():
        ligne.quantite_rendue = comptees[cle].quantite


def _comptes(collecte: Collecte) -> dict[str, int | None]:
    return {
        libelle(Article(ligne.article), ligne.precision): ligne.quantite_rendue
        for ligne in collecte.lignes
    }


async def _mois_facture(session: AsyncSession, collecte: Collecte, jour: date) -> bool:
    """Le mois de ce jour est-il déjà facturé ? Le contrat est verrouillé, comme à l'émission :
    un retour et une facture ne se croisent pas."""
    await session.scalar(
        select(Contrat.id).where(Contrat.id == collecte.contrat_id).with_for_update()
    )
    return await factures.en_cours(session, collecte.contrat_id, jour) is not None


async def rendre(
    session: AsyncSession,
    parametres: ParametresPrestations,
    principal: Principal,
    reference: str,
    donnees: Retour,
    adresse_ip: str | None,
) -> Collecte:
    collecte = await acces.collecte(session, reference, verrou=True)
    if donnees.cle and collecte.cle_retour == donnees.cle:
        return collecte
    moment = _moment(donnees.fait_le)
    _passer(collecte, StatutCollecte.RENDUE)
    _recompter(collecte, donnees.lignes)
    # Saisie arrivée après la facture du mois : elle compte dans le mois en cours.
    if await _mois_facture(session, collecte, moment.date()):
        moment = calendrier.maintenant()
    collecte.rendue_le = moment
    collecte.cle_retour = donnees.cle
    collecte.rendue_par = principal.id
    collecte.recu_par = donnees.recu_par.strip()
    collecte.observations_retour = donnees.observations.strip()
    await _signer(session, collecte, "retour", donnees.signature)
    manquantes = sum(
        max(0, ligne.quantite_enlevee - (ligne.quantite_rendue or 0)) for ligne in collecte.lignes
    )
    _journaliser(session, "collecte.rendue", collecte, principal, adresse_ip, manquantes=manquantes)
    if collecte.contrat.sms_actifs:
        notifications.deposer(
            session,
            "collecte",
            collecte.id,
            collecte.contrat.telephone,
            notifications.collecte_rendue(parametres.nom_service, collecte),
        )
    # Une pièce manque : la gestion le sait tout de suite, pour la chercher chez le partenaire.
    if manquantes:
        for numero in parametres.telephones_equipe:
            notifications.deposer(
                session,
                "collecte",
                collecte.id,
                numero,
                notifications.manque_pour_l_equipe(collecte),
            )
    await session.commit()
    return await recharger(session, collecte)


async def corriger_retour(
    session: AsyncSession,
    parametres: ParametresPrestations,
    principal: Principal,
    reference: str,
    donnees: CorrectionRetour,
    adresse_ip: str | None,
) -> Collecte:
    """Le retour a été mal compté : la gestion corrige, avec sa raison, tant que le mois n'est
    pas facturé. L'ancien compte reste au journal, la structure reçoit le nouveau."""
    collecte = await acces.collecte(session, reference, verrou=True)
    if collecte.statut != StatutCollecte.RENDUE or collecte.rendue_le is None:
        raise HTTPException(_409, "Ce linge n'est pas encore rendu : rien à corriger")
    if await _mois_facture(session, collecte, collecte.rendue_le.date()):
        raise HTTPException(_409, "Ce mois est déjà facturé : annulez d'abord la facture")
    avant = _comptes(collecte)
    _recompter(collecte, donnees.lignes)
    for ligne in collecte.lignes:
        reglees = sum(r.quantite for r in ligne.reglements)
        if reglees > max(0, ligne.quantite_enlevee - (ligne.quantite_rendue or 0)):
            nom = libelle(Article(ligne.article), ligne.precision)
            raise HTTPException(
                _409, f"{nom} : {reglees} déjà notée(s) réglée(s). Retirez d'abord ce règlement"
            )
    apres = _comptes(collecte)
    if apres == avant:
        raise HTTPException(_422, "Le compte est le même : rien à corriger")
    _journaliser(
        session, "collecte.retour_corrige", collecte, principal, adresse_ip,
        motif=donnees.motif.strip(), avant=avant, apres=apres,
    )  # fmt: skip
    if collecte.contrat.sms_actifs:
        notifications.deposer(
            session,
            "collecte",
            collecte.id,
            collecte.contrat.telephone,
            notifications.collecte_rendue(parametres.nom_service, collecte, corrigee=True),
        )
    await session.commit()
    return await recharger(session, collecte)


async def regler(
    session: AsyncSession,
    principal: Principal,
    reference: str,
    donnees: NouveauReglement,
    adresse_ip: str | None,
) -> Collecte:
    """Des pièces manquantes sont retrouvées, remplacées ou remboursées."""
    collecte = await acces.collecte(session, reference, verrou=True)
    ligne = next((x for x in collecte.lignes if x.id == donnees.ligne_id), None)
    if ligne is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Article introuvable sur ce bon")
    if donnees.quantite > ligne.a_regler:
        raise HTTPException(_422, f"Il reste {ligne.a_regler} pièce(s) à régler sur cet article")
    session.add(
        ReglementManquant(
            ligne_id=ligne.id,
            issue=donnees.issue,
            quantite=donnees.quantite,
            montant=donnees.montant,
            note=donnees.note.strip(),
            regle_par=principal.id,
        )
    )
    _journaliser(
        session, "collecte.manquant_regle", collecte, principal, adresse_ip,
        article=libelle(Article(ligne.article), ligne.precision), issue=donnees.issue,
        quantite=donnees.quantite, montant=donnees.montant,
    )  # fmt: skip
    await session.commit()
    return await recharger(session, collecte)


async def retirer_reglement(
    session: AsyncSession,
    principal: Principal,
    reference: str,
    reglement_id: UUID,
    adresse_ip: str | None,
) -> Collecte:
    collecte = await acces.collecte(session, reference, verrou=True)
    trouve = next(
        (r for ligne in collecte.lignes for r in ligne.reglements if r.id == reglement_id), None
    )
    if trouve is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Règlement introuvable")
    _journaliser(
        session, "collecte.reglement_retire", collecte, principal, adresse_ip,
        issue=IssueManquant(trouve.issue), quantite=trouve.quantite, montant=trouve.montant,
    )  # fmt: skip
    await session.execute(delete(ReglementManquant).where(ReglementManquant.id == trouve.id))
    await session.commit()
    return await recharger(session, collecte)


async def etat_message(
    session: AsyncSession, parametres: ParametresPrestations, collecte: Collecte
) -> EtatMessage:
    """Le dernier message de ce bon à la structure : parti, en attente, ou à envoyer soi-même."""
    contrat = collecte.contrat
    if collecte.statut == StatutCollecte.RENDUE:
        texte = notifications.collecte_rendue(parametres.nom_service, collecte)
    elif collecte.statut in EN_COURS:
        texte = notifications.collecte_enlevee(parametres.nom_service, collecte, False)
    else:
        return EtatMessage(etat="aucun")
    reponse = EtatMessage(
        etat="aucun", texte=texte, whatsapp=messages.whatsapp(contrat.telephone, texte)
    )
    if not contrat.sms_actifs:
        reponse.etat = "coupe"
    elif not parametres.sms_branches:
        reponse.etat = "non_branche"
    else:
        etat = await session.scalar(
            select(Notification.etat)
            .where(
                Notification.objet_id == collecte.id,
                Notification.destinataire == contrat.telephone,
            )
            .order_by(Notification.cree_le.desc())
            .limit(1)
        )
        if etat == "a_envoyer":
            reponse.etat = "en_attente"
        elif etat == "envoyee":
            reponse.etat = "envoye"
        elif etat == "echec":
            reponse.etat = "echec"
    return reponse


async def annuler(
    session: AsyncSession,
    principal: Principal,
    reference: str,
    donnees: Annulation,
    adresse_ip: str | None,
    *,
    gestion: bool,
) -> Collecte:
    collecte = await acces.collecte(session, reference, verrou=True)
    # Linge déjà compté : l'annulation ne sert qu'à corriger une erreur, la gestion décide.
    if collecte.statut == StatutCollecte.ENLEVEE and not gestion:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Linge déjà compté : seule la gestion peut annuler cette collecte",
        )
    _passer(collecte, StatutCollecte.ANNULEE)
    collecte.annulee_le = calendrier.maintenant()
    collecte.motif_annulation = donnees.motif.strip()
    _journaliser(session, "collecte.annulee", collecte, principal, adresse_ip, motif=donnees.motif)
    await session.commit()
    return await recharger(session, collecte)


async def annuler_passage(
    session: AsyncSession,
    principal: Principal,
    contrat_id: UUID,
    jour: date,
    motif: str,
    adresse_ip: str | None,
    *,
    gestion: bool,
) -> Collecte:
    """Rien à collecter ce jour-là (structure fermée, linge pas prêt) : le passage du calendrier
    est noté annulé, avec son motif, et sort de la tournée."""
    contrat = await acces.contrat_par_id(session, contrat_id)
    existante = await _du_jour(session, contrat, jour)
    if existante is not None:
        return await annuler(
            session,
            principal,
            existante.reference,
            Annulation(motif=motif),
            adresse_ip,
            gestion=gestion,
        )
    collecte = Collecte(
        contrat_id=contrat.id,
        prevue_le=jour,
        statut=StatutCollecte.ANNULEE,
        annulee_le=calendrier.maintenant(),
        motif_annulation=motif.strip(),
        lignes=[],
    )
    session.add(collecte)
    await session.flush()
    _journaliser(session, "collecte.annulee", collecte, principal, adresse_ip, motif=motif)
    await session.commit()
    return await recharger(session, collecte)


async def prevoir(
    session: AsyncSession,
    principal: Principal,
    contrat_id: UUID,
    jour: date,
    observations: str,
    adresse_ip: str | None,
) -> Collecte:
    """Collecte ponctuelle, hors du calendrier du contrat : la structure a appelé."""
    contrat = await acces.contrat_par_id(session, contrat_id)
    contrat_actif(contrat)
    if await _du_jour(session, contrat, jour) is not None:
        raise HTTPException(_409, DEJA_ENREGISTREE)
    collecte = Collecte(
        contrat_id=contrat.id,
        partenaire_id=contrat.partenaire_id,
        prevue_le=jour,
        statut=StatutCollecte.PREVUE,
        observations=observations.strip(),
        lignes=[],
    )
    session.add(collecte)
    await _enregistrer(session)
    _journaliser(session, "collecte.prevue", collecte, principal, adresse_ip)
    await session.commit()
    return await recharger(session, collecte)


async def rattraper(
    session: AsyncSession, principal: Principal, donnees: Rattrapage, adresse_ip: str | None
) -> Collecte:
    """Un passage oublié se fait un autre jour : l'ancien est noté, le nouveau prévu."""
    aujourd_hui = calendrier.aujourd_hui()
    nouveau = donnees.nouveau_jour or aujourd_hui
    if nouveau < aujourd_hui or donnees.jour >= nouveau:
        raise HTTPException(_422, "Choisissez aujourd'hui ou un jour à venir")
    contrat = await acces.contrat_par_id(session, donnees.contrat_id)
    contrat_actif(contrat)
    oubliee = await _du_jour(session, contrat, donnees.jour)
    if oubliee is None:
        oubliee = Collecte(
            contrat_id=contrat.id,
            prevue_le=donnees.jour,
            statut=StatutCollecte.ANNULEE,
            lignes=[],
        )
        session.add(oubliee)
    elif oubliee.statut != StatutCollecte.PREVUE:
        raise HTTPException(_409, f"Bon {oubliee.reference} : ce linge a déjà été enlevé")
    oubliee.statut = StatutCollecte.ANNULEE
    oubliee.annulee_le = calendrier.maintenant()
    oubliee.motif_annulation = f"Passage oublié, reporté au {nouveau:%d/%m/%Y}"
    await _enregistrer(session)
    _journaliser(
        session, "collecte.reportee", oubliee, principal, adresse_ip,
        contrat=contrat.reference, nouveau_jour=nouveau.isoformat(),
    )  # fmt: skip
    prevue = await _du_jour(session, contrat, nouveau)
    if prevue is None:
        prevue = Collecte(
            contrat_id=contrat.id,
            partenaire_id=contrat.partenaire_id,
            prevue_le=nouveau,
            statut=StatutCollecte.PREVUE,
            observations=oubliee.observations or f"Passage du {donnees.jour:%d/%m} à rattraper",
            lignes=[],
        )
        session.add(prevue)
        await _enregistrer(session)
    await session.commit()
    return await recharger(session, prevue)


async def en_cours(session: AsyncSession, contrat_id: UUID | None = None) -> int:
    """Pièces sorties des structures (ou d'une seule) et pas encore rendues."""
    requete = (
        select(func.coalesce(func.sum(LigneCollecte.quantite_enlevee), 0))
        .join(Collecte, Collecte.id == LigneCollecte.collecte_id)
        .where(Collecte.statut.in_(EN_COURS))
    )
    if contrat_id is not None:
        requete = requete.where(Collecte.contrat_id == contrat_id)
    return int(await session.scalar(requete) or 0)
