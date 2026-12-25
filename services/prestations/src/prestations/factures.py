"""Factures du mois et paiements reçus.

Une facture s'émet une fois le mois fini : elle fige le relevé, les coordonnées et les mentions du
jour, et prend le numéro suivant de l'année. Le compteur est verrouillé dans la transaction qui
émet : si elle échoue, le numéro n'est pas consommé. Une facture ne se modifie pas : elle s'annule
avec un motif (jamais une fois payée, même en partie), et une autre peut être émise.
"""

import re
from datetime import date, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import Select, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from prestations import calendrier, cles, messages, notifications, reglages
from prestations.config import ParametresPrestations
from prestations.etats import LIBELLES_MOYEN, MoyenPaiement
from prestations.models import CompteurFactures, Contrat, Facture, JournalAudit, Paiement
from prestations.schemas import (
    EnvoiFacture,
    EtatFacture,
    FactureStructure,
    FactureVue,
    NouveauPaiement,
    PaiementVue,
    Releve,
)
from socle.audit import journaliser

_409 = status.HTTP_409_CONFLICT
_422 = status.HTTP_422_UNPROCESSABLE_CONTENT
LIBELLES_ETAT: dict[EtatFacture, str] = {
    "a_payer": "À payer",
    "en_partie": "Payée en partie",
    "en_retard": "En retard",
    "payee": "Payée",
    "annulee": "Annulée",
}


def requete() -> Select[Facture]:
    return select(Facture).options(selectinload(Facture.contrat), selectinload(Facture.paiements))


def etat(facture: Facture, jour: date | None = None) -> EtatFacture:
    if facture.annulee_le is not None:
        return "annulee"
    if facture.paye >= facture.montant:
        return "payee"
    if facture.echeance_le < (jour or calendrier.aujourd_hui()):
        return "en_retard"
    return "en_partie" if facture.paye else "a_payer"


def vue(facture: Facture) -> FactureVue:
    situation = etat(facture)
    return FactureVue(
        reference=facture.reference,
        contrat_reference=facture.contrat.reference,
        structure=str(facture.releve["contrat"]["structure"]),
        mois=facture.mois,
        libelle_mois=calendrier.mois_en_toutes_lettres(facture.mois),
        montant=facture.montant,
        paye=facture.paye,
        reste=0 if situation == "annulee" else facture.montant - facture.paye,
        etat=situation,
        libelle_etat=LIBELLES_ETAT[situation],
        emise_le=facture.emise_le,
        echeance_le=facture.echeance_le,
        envoyee_le=facture.envoyee_le,
        motif_annulation=facture.motif_annulation,
        paiements=[
            PaiementVue(
                id=p.id,
                montant=p.montant,
                moyen=MoyenPaiement(p.moyen),
                libelle_moyen=LIBELLES_MOYEN[MoyenPaiement(p.moyen)],
                recu_le=p.recu_le,
                reference=p.reference,
                annule=p.annule_le is not None,
                motif_annulation=p.motif_annulation,
            )
            for p in facture.paiements
        ],
    )


def vue_structure(facture: Facture) -> FactureStructure:
    return FactureStructure.model_validate(vue(facture).model_dump())


async def par_reference(session: AsyncSession, reference: str, *, verrou: bool = False) -> Facture:
    trouve = re.fullmatch(r"P?(\d{4})-(\d{1,9})", reference.strip(), re.IGNORECASE | re.ASCII)
    facture = None
    if trouve:
        demande = requete().where(Facture.annee == int(trouve[1]), Facture.numero == int(trouve[2]))
        if verrou:
            demande = demande.with_for_update(of=Facture)
        facture = await session.scalar(demande.execution_options(populate_existing=True))
    if facture is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Facture introuvable")
    return facture


async def du_mois(session: AsyncSession, mois: str) -> dict[UUID, Facture]:
    """La facture en cours (non annulée) de chaque contrat pour ce mois."""
    trouvees = await session.scalars(
        requete().where(Facture.mois == mois, Facture.annulee_le.is_(None))
    )
    return {f.contrat_id: f for f in trouvees}


async def en_cours(session: AsyncSession, contrat_id: UUID, jour: date) -> Facture | None:
    """La facture qui fige déjà ce que ce contrat doit pour le mois de ce jour."""
    return await session.scalar(
        requete().where(
            Facture.contrat_id == contrat_id,
            Facture.mois == f"{jour:%Y-%m}",
            Facture.annulee_le.is_(None),
        )
    )


async def impayees(session: AsyncSession) -> list[Facture]:
    """Les factures qui attendent un paiement, la plus ancienne échéance d'abord."""
    trouvees = await session.scalars(
        requete()
        .where(Facture.annulee_le.is_(None))
        .order_by(Facture.echeance_le, Facture.annee, Facture.numero)
    )
    return [f for f in trouvees if f.paye < f.montant]


def _journaliser(
    session: AsyncSession, action: str, facture: Facture, acteur: UUID, ip: str | None, **d: object
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=acteur,
        objet_type="facture",
        objet_id=facture.reference,
        details={"mois": facture.mois, "montant": facture.montant, **d},
        adresse_ip=ip,
    )


async def emettre(
    session: AsyncSession,
    parametres: ParametresPrestations,
    contrat: Contrat,
    mois: str,
    *,
    acteur_id: UUID,
    adresse_ip: str | None,
) -> Facture:
    """Émet la facture du mois, ou renvoie celle qui existe déjà. Le contrat est verrouillé : deux
    clics, ou un retour corrigé au même instant, ne se croisent pas."""
    from prestations import releves  # le relevé montre aussi les factures

    if not calendrier.mois_fini(mois):
        raise HTTPException(_409, "Ce mois n'est pas fini : la facture s'émet à partir du 1er")
    await session.scalar(select(Contrat.id).where(Contrat.id == contrat.id).with_for_update())
    existante = (await du_mois(session, mois)).get(contrat.id)
    if existante is not None:
        return existante
    releve = await releves.releve(session, contrat, mois)
    if releve.prix_manquants:
        raise HTTPException(_409, "Des prix manquent au contrat : ajoutez-les d'abord")
    if releve.total <= 0:
        raise HTTPException(_409, "Rien à facturer ce mois-ci")
    regles = await reglages.lire(session)
    emetteur = reglages.emetteur(regles, parametres)
    aujourd_hui = calendrier.aujourd_hui()
    await session.execute(
        insert(CompteurFactures).values(annee=aujourd_hui.year, dernier=0).on_conflict_do_nothing()
    )
    compteur = (
        await session.scalars(
            select(CompteurFactures)
            .where(CompteurFactures.annee == aujourd_hui.year)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).one()
    compteur.dernier += 1
    facture = Facture(
        contrat_id=contrat.id,
        mois=mois,
        annee=aujourd_hui.year,
        numero=compteur.dernier,
        montant=releve.total,
        # Ni les coûts, ni les notes de l'équipe : la facture se montre à la structure.
        releve=releve.model_copy(
            update={
                "cout_partenaires": 0,
                "cout_incomplet": False,
                "contrat": releve.contrat.model_copy(update={"notes": "", "cout_passage": None}),
            }
        ).model_dump(mode="json"),
        coordonnees=emetteur.coordonnees,
        mentions_legales=emetteur.mentions_legales,
        emise_par=acteur_id,
        echeance_le=aujourd_hui + timedelta(days=regles.delai_paiement_jours),
    )
    session.add(facture)
    await session.flush()
    _journaliser(session, "facture.emise", facture, acteur_id, adresse_ip)
    return await par_reference(session, facture.reference)


def releve_fige(facture: Facture) -> Releve:
    return Releve.model_validate(facture.releve)


def emetteur_fige(facture: Facture, parametres: ParametresPrestations) -> reglages.Emetteur:
    return reglages.Emetteur(parametres.nom_service, facture.coordonnees, facture.mentions_legales)


async def en_pdf(
    session: AsyncSession, parametres: ParametresPrestations, facture: Facture
) -> bytes:
    from prestations.releve_pdf import releve_pdf

    return releve_pdf(
        releve_fige(facture),
        emetteur_fige(facture, parametres),
        f"{facture.emise_le:%d/%m/%Y}",
        reglages.suite_piece_perdue(await reglages.lire(session)),
        vue(facture),
    )


async def envoyer(
    session: AsyncSession,
    parametres: ParametresPrestations,
    facture: Facture,
    *,
    acteur_id: UUID,
    adresse_ip: str | None,
) -> EnvoiFacture:
    """Un nouveau lien pour cette seule facture (le précédent cesse de marcher), par SMS si le
    contrat et le serveur le permettent ; sinon le message est prêt pour WhatsApp."""
    if facture.annulee_le is not None:
        raise HTTPException(_409, "Cette facture est annulée")
    cle = cles.nouvelle()
    facture.empreinte_cle = cles.empreinte(cle)
    lien = f"{parametres.url_publique.rstrip('/')}/facture/{facture.reference}?cle={cle}"
    texte = messages.facture(parametres.nom_service, vue(facture), lien)
    contrat = facture.contrat
    sms = contrat.sms_actifs and parametres.sms_branches
    if sms:
        notifications.deposer(session, "facture", facture.id, contrat.telephone, texte)
    facture.envoyee_le = calendrier.maintenant()
    _journaliser(session, "facture.envoyee", facture, acteur_id, adresse_ip, sms=sms)
    return EnvoiFacture(
        facture=vue(facture),
        lien=lien,
        whatsapp=messages.whatsapp(contrat.telephone, texte),
        sms_envoye=sms,
    )


async def noter_paiement(
    session: AsyncSession,
    facture: Facture,
    donnees: NouveauPaiement,
    *,
    acteur_id: UUID,
    adresse_ip: str | None,
) -> None:
    if facture.annulee_le is not None:
        raise HTTPException(_409, "Cette facture est annulée")
    if donnees.recu_le > calendrier.aujourd_hui():
        raise HTTPException(_422, "La date du paiement est dans le futur")
    reste = facture.montant - facture.paye
    if donnees.montant > reste:
        raise HTTPException(_422, f"Il reste {messages.fcfa(reste)} à payer sur cette facture")
    session.add(
        Paiement(
            facture_id=facture.id,
            montant=donnees.montant,
            moyen=donnees.moyen,
            recu_le=donnees.recu_le,
            reference=donnees.reference.strip(),
            note_par=acteur_id,
        )
    )
    _journaliser(
        session, "facture.paiement", facture, acteur_id, adresse_ip,
        recu=donnees.montant, moyen=donnees.moyen,
    )  # fmt: skip


async def annuler_paiement(
    session: AsyncSession,
    facture: Facture,
    paiement_id: UUID,
    motif: str,
    *,
    acteur_id: UUID,
    adresse_ip: str | None,
) -> None:
    paiement = next((p for p in facture.paiements if p.id == paiement_id), None)
    if paiement is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paiement introuvable")
    if paiement.annule_le is not None:
        raise HTTPException(_409, "Paiement déjà annulé")
    paiement.annule_le = calendrier.maintenant()
    paiement.motif_annulation = motif.strip()
    _journaliser(
        session, "facture.paiement_annule", facture, acteur_id, adresse_ip,
        annule=paiement.montant, motif=motif,
    )  # fmt: skip


def annuler(
    session: AsyncSession, facture: Facture, motif: str, *, acteur_id: UUID, adresse_ip: str | None
) -> None:
    if facture.annulee_le is not None:
        raise HTTPException(_409, "Facture déjà annulée")
    if facture.paye:
        raise HTTPException(_409, "Des paiements y sont notés : annulez-les d'abord")
    facture.annulee_le = calendrier.maintenant()
    facture.motif_annulation = motif.strip()
    _journaliser(session, "facture.annulee", facture, acteur_id, adresse_ip, motif=motif)


async def pour_la_structure(session: AsyncSession, reference: str, cle: str | None) -> Facture:
    facture = await par_reference(session, reference)
    if not cles.reconnue(cle, facture.empreinte_cle):
        # Même réponse qu'une référence inconnue : on ne révèle pas quelles factures existent.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Facture introuvable")
    return facture


async def du_contrat(session: AsyncSession, contrat: Contrat, limite: int = 12) -> list[Facture]:
    return list(
        await session.scalars(
            requete()
            .where(Facture.contrat_id == contrat.id, Facture.annulee_le.is_(None))
            .order_by(Facture.mois.desc())
            .limit(limite)
        )
    )
