"""Ce que montrent les liens secrets : à la structure, son linge et ses factures ; au partenaire,
le linge que nous lui confions et ce que nous lui devons. Ni coût ni marge pour l'une ; ni nom de
structure ni prix facturé pour l'autre."""

from datetime import date, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from prestations import acces, calendrier, cles, factures, feries, operations, reglages, releves
from prestations.etats import (
    EN_COURS,
    LIBELLES_COLLECTE,
    LIBELLES_ISSUE,
    IssueManquant,
    StatutCollecte,
    StatutContrat,
)
from prestations.linge import Article, libelle
from prestations.models import Collecte, Contrat, Partenaire
from prestations.schemas import (
    CollectePartenaire,
    CollecteSuivi,
    EspacePartenaire,
    LignePartenaire,
    LigneSuivi,
    Suivi,
)
from prestations.vues import collecte_vue

COLLECTES_MONTREES = 20
MOIS_MONTRES = 3


async def _prochain_passage(session: AsyncSession, contrat: Contrat) -> date | None:
    if contrat.statut != StatutContrat.ACTIF:
        return None
    aujourd_hui = calendrier.aujourd_hui()
    fin = aujourd_hui + timedelta(days=21)
    notees: dict[date, set[str]] = {}
    for jour, statut in await session.execute(
        select(Collecte.prevue_le, Collecte.statut).where(
            Collecte.contrat_id == contrat.id, Collecte.prevue_le.between(aujourd_hui, fin)
        )
    ):
        notees.setdefault(jour, set()).add(statut)
    chomes = await feries.entre(session, aujourd_hui, fin)
    for n in range((fin - aujourd_hui).days + 1):
        jour = aujourd_hui + timedelta(days=n)
        if StatutCollecte.PREVUE in notees.get(jour, set()):
            return jour
        if (
            jour.isoweekday() in contrat.jours_collecte
            and jour >= contrat.debut_le
            and (contrat.fin_le is None or jour <= contrat.fin_le)
            and jour not in chomes
            and jour not in notees
        ):
            return jour
    return None


def _collecte(collecte: Collecte) -> CollecteSuivi:
    vue = collecte_vue(collecte)
    statut = StatutCollecte(collecte.statut)
    return CollecteSuivi(
        reference=vue.reference,
        # Où est lavé le linge ne regarde que nous.
        libelle_statut="Au lavage"
        if statut == StatutCollecte.CHEZ_PARTENAIRE
        else "Propre, bientôt rendue"
        if statut == StatutCollecte.PRETE
        else LIBELLES_COLLECTE[statut],
        prevue_le=vue.prevue_le,
        retour_prevu_le=vue.retour_prevu_le,
        rendue_le=vue.rendue_le.date() if vue.rendue_le else None,
        en_retard=vue.en_retard,
        pieces_enlevees=vue.pieces_enlevees,
        pieces_rendues=vue.pieces_rendues,
        pieces_a_regler=vue.pieces_a_regler,
        lignes=[
            LigneSuivi(
                libelle=libelle(Article(ligne.article), ligne.precision),
                enlevees=ligne.quantite_enlevee,
                rendues=ligne.quantite_rendue,
                a_regler=ligne.a_regler,
                reglements=[
                    f"{r.quantite} {LIBELLES_ISSUE[IssueManquant(r.issue)].lower()}"
                    + ("s" if r.quantite > 1 else "")
                    for r in ligne.reglements
                ],
            )
            for ligne in collecte.lignes
        ],
    )


async def de_la_structure(session: AsyncSession, contrat: Contrat) -> Suivi:
    collectes = list(
        await session.scalars(
            acces.requete_collectes()
            .where(
                Collecte.contrat_id == contrat.id,
                Collecte.statut.in_([*EN_COURS, StatutCollecte.RENDUE]),
            )
            .order_by(Collecte.prevue_le.desc(), Collecte.numero.desc())
            .limit(COLLECTES_MONTREES)
        )
    )
    return Suivi(
        reference=contrat.reference,
        structure=contrat.structure,
        suspendu=contrat.statut == StatutContrat.SUSPENDU,
        libelle_jours=calendrier.jours_en_toutes_lettres(list(contrat.jours_collecte)),
        prochain_passage=await _prochain_passage(session, contrat),
        pieces_dehors=await operations.en_cours(session, contrat.id),
        collectes=[_collecte(c) for c in collectes],
        factures=[factures.vue_structure(f) for f in await factures.du_contrat(session, contrat)],
        regle_pieces_perdues=reglages.suite_piece_perdue(await reglages.lire(session)),
    )


async def partenaire_du_lien(
    session: AsyncSession, identifiant: UUID, cle: str | None
) -> Partenaire:
    partenaire = await session.get(Partenaire, identifiant)
    if (
        partenaire is None
        or not partenaire.est_actif
        or not cles.reconnue(cle, partenaire.empreinte_cle)
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lien invalide")
    return partenaire


async def du_partenaire(session: AsyncSession, partenaire: Partenaire) -> EspacePartenaire:
    collectes = await session.scalars(
        acces.requete_collectes()
        .where(
            Collecte.partenaire_id == partenaire.id,
            Collecte.statut.in_([StatutCollecte.CHEZ_PARTENAIRE, StatutCollecte.PRETE]),
        )
        .order_by(Collecte.retour_prevu_le, Collecte.numero)
    )
    mois, jour = [], calendrier.aujourd_hui().replace(day=1)
    for _ in range(MOIS_MONTRES):
        mois.append(await releves.du_partenaire(session, partenaire, f"{jour:%Y-%m}"))
        jour = (jour - timedelta(days=1)).replace(day=1)
    return EspacePartenaire(
        nom=partenaire.nom,
        collectes=[
            CollectePartenaire(
                reference=c.reference,
                marque=c.contrat.reference,
                deposee_le=c.deposee_le,
                attendue_le=c.retour_prevu_le,
                prete=c.statut == StatutCollecte.PRETE,
                sacs=c.sacs,
                poids_kg=float(c.poids_kg) if c.poids_kg is not None else None,
                observations=c.observations,
                lignes=[
                    LignePartenaire(
                        libelle=libelle(Article(ligne.article), ligne.precision),
                        quantite=ligne.quantite_enlevee,
                    )
                    for ligne in c.lignes
                ],
            )
            for c in collectes
        ],
        mois=mois,
    )
