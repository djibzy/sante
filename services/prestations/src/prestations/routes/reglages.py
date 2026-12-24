"""Réglages de la gestion, jours fériés, second code exigé ; et ce qui attend l'équipe."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from prestations import acces, calendrier, factures, feries, messagerie, reglages
from prestations.models import (
    Contrat,
    JourFerie,
    JournalAudit,
    Partenaire,
    Reglages,
)
from prestations.routes import GESTION, adresse_ip, parametres
from prestations.schemas import (
    ATraiter,
    ExigenceSecondCode,
    JourFerieVue,
    MessagesALire,
    ModificationReglages,
    NouveauJourFerie,
    PointOuverture,
    ReglagesVue,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/admin", tags=["réglages"])
VISITES_ATTENDUES = 2


def _vue(regles: Reglages, request: Request) -> ReglagesVue:
    config = parametres(request)
    emetteur = reglages.emetteur(regles, config)
    return ReglagesVue(
        coordonnees=emetteur.coordonnees,
        mentions_legales=emetteur.mentions_legales,
        delai_paiement_jours=regles.delai_paiement_jours,
        cout_passage=regles.cout_passage,
        regle_pieces_perdues=regles.regle_pieces_perdues,
        delai_piece_perdue_jours=regles.delai_piece_perdue_jours,
        second_code_exige=regles.second_code_exige,
        second_code_exige_par_le_serveur=config.second_facteur_exige,
        sms_branches=config.sms_branches,
        telephones_equipe=len(config.telephones_equipe),
    )


def _tracer(
    session: AsyncSession, request: Request, principal: Principal, action: str, **details: object
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type="reglages",
        objet_id="1",
        details=details,
        adresse_ip=adresse_ip(request),
    )


@routeur.get("/reglages", summary="Réglages de la gestion")
async def lire(
    request: Request,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ReglagesVue:
    return _vue(await reglages.lire(session), request)


@routeur.put("/reglages", summary="Enregistrer les réglages")
async def enregistrer(
    donnees: ModificationReglages,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ReglagesVue:
    regles = await reglages.a_modifier(session)
    changes = []
    for champ, valeur in donnees.model_dump().items():
        nouvelle = valeur.strip() if isinstance(valeur, str) else valeur
        if nouvelle != getattr(regles, champ):
            setattr(regles, champ, nouvelle)
            changes.append(champ)
    if changes:
        _tracer(session, request, principal, "reglages.modifies", champs=changes)
    vue = _vue(regles, request)
    await session.commit()
    return vue


@routeur.put("/reglages/second-code", summary="Exiger, ou non, le second code de toute l'équipe")
async def exiger_second_code(
    donnees: ExigenceSecondCode,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ReglagesVue:
    if donnees.exige and not principal.second_facteur:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Activez d'abord votre propre second code (« Mon compte »), puis reconnectez-vous : "
            "sinon cet écran se fermerait pour vous",
        )
    regles = await reglages.a_modifier(session)
    if regles.second_code_exige != donnees.exige:
        regles.second_code_exige = donnees.exige
        _tracer(session, request, principal, "reglages.second_code", exige=donnees.exige)
    vue = _vue(regles, request)
    await session.commit()
    return vue


@routeur.get("/jours-feries", summary="Les jours fériés d'une année")
async def lister_feries(
    annee: int | None = Query(None, ge=2024, le=2100),
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> list[JourFerieVue]:
    annee = annee or calendrier.aujourd_hui().year
    debut, fin = date(annee, 1, 1), date(annee, 12, 31)
    saisis = set(
        await session.scalars(select(JourFerie.jour).where(JourFerie.jour.between(debut, fin)))
    )
    return [
        JourFerieVue(jour=jour, nom=nom, saisi=jour in saisis)
        for jour, nom in (await feries.entre(session, debut, fin)).items()
    ]


@routeur.post(
    "/jours-feries",
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter un jour férié annoncé (Korité, Tabaski…)",
)
async def ajouter_ferie(
    donnees: NouveauJourFerie,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> JourFerieVue:
    nom = " ".join(donnees.nom.split())
    await session.execute(
        insert(JourFerie)
        .values(jour=donnees.jour, nom=nom)
        .on_conflict_do_update(index_elements=["jour"], set_={"nom": nom})
    )
    _tracer(session, request, principal, "ferie.ajoute", jour=donnees.jour.isoformat(), nom=nom)
    await session.commit()
    return JourFerieVue(jour=donnees.jour, nom=nom, saisi=True)


@routeur.delete(
    "/jours-feries/{jour}", status_code=status.HTTP_204_NO_CONTENT, summary="Retirer un jour saisi"
)
async def retirer_ferie(
    jour: date,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> None:
    trouve = await session.scalar(select(JourFerie).where(JourFerie.jour == jour))
    if trouve is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ce jour n'a pas été saisi")
    await session.delete(trouve)
    _tracer(session, request, principal, "ferie.retire", jour=jour.isoformat())
    await session.commit()


async def _ouverture(session: AsyncSession, request: Request) -> list[PointOuverture]:
    """Ce qu'il faut avoir réglé avant de vrais clients, vérifié dans la base."""
    config, regles = parametres(request), await reglages.lire(session)
    partenaires = list(await session.scalars(select(Partenaire).where(Partenaire.est_actif)))
    visites = sum(1 for p in partenaires if p.hygiene_verifiee_le is not None)
    sans_tarif = sum(1 for p in partenaires if not p.tarifs and p.tarif_kg is None)
    return [
        PointOuverture(
            titre="Deux partenaires visités",
            fait=visites >= VISITES_ATTENDUES,
            detail=f"{visites} visite(s) d'hygiène notée(s) sur {VISITES_ATTENDUES} attendues",
            lien="/equipe/partenaires",
        ),
        PointOuverture(
            titre="Les prix de vos partenaires",
            fait=bool(partenaires) and not sans_tarif,
            detail="Sans eux, la marge ne se calcule pas",
            lien="/equipe/partenaires",
        ),
        PointOuverture(
            titre="Coordonnées, RCCM et NIF",
            fait=bool(reglages.emetteur(regles, config).mentions_legales),
            detail="Ils s'impriment sur chaque facture",
            lien="/equipe/reglages",
        ),
        PointOuverture(
            titre="La règle des pièces perdues",
            fait=bool(regles.regle_pieces_perdues or regles.delai_piece_perdue_jours),
            detail="Remplacée ou remboursée, et sous combien de jours",
            lien="/equipe/reglages",
        ),
        PointOuverture(
            titre="Le compte SMS",
            fait=config.sms_branches,
            detail="Sans lui, les messages se copient dans WhatsApp",
        ),
        PointOuverture(
            titre="Le second code de l'équipe",
            fait=regles.second_code_exige or config.second_facteur_exige,
            detail="Un mot de passe volé ne suffit plus à entrer",
            lien="/equipe/reglages",
        ),
    ]


@routeur.get("/a-traiter", summary="Ce qui attend l'équipe aujourd'hui")
async def a_traiter(
    request: Request,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ATraiter:
    a_lire = await messagerie.compter_a_lire(session)
    fils = await session.scalars(
        select(Contrat).where(Contrat.id.in_(a_lire)).order_by(Contrat.structure)
    )
    retard = [
        f for f in map(factures.vue, await factures.impayees(session)) if f.etat == "en_retard"
    ]
    incomplets = await session.scalars(acces.requete_collectes().where(acces.a_regler()))
    return ATraiter(
        messages=[
            MessagesALire(reference=c.reference, structure=c.structure, nombre=a_lire[c.id])
            for c in fils
        ],
        pieces_a_regler=sum(ligne.a_regler for c in incomplets for ligne in c.lignes),
        factures_en_retard=len(retard),
        reste_en_retard=sum(f.reste for f in retard),
        ouverture=await _ouverture(session, request),
    )
