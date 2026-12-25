"""La tournée et le linge, pour l'équipe de terrain (et la gestion) : enlever en comptant,
déposer chez le partenaire, rendre en recomptant. Aucun prix dans ces réponses."""

from contextlib import suppress
from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from prestations import acces, calendrier, operations
from prestations.config import ROLE_ADMIN_PRESTATIONS
from prestations.etats import LIBELLES_ISSUE, IssueManquant, StatutCollecte
from prestations.linge import Article, libelle
from prestations.models import Collecte, Contrat, Signature
from prestations.routes import GESTION, TERRAIN, adresse_ip, parametres
from prestations.schemas import (
    Annulation,
    AnnulationPassage,
    CollectePonctuelle,
    CollecteVue,
    ContratResume,
    CorrectionRetour,
    Depot,
    Enlevement,
    EtatMessage,
    NouveauReglement,
    OrdreTournee,
    PageCollectes,
    Rattrapage,
    ReglementVue,
    Retour,
    Tournee,
)
from prestations.tournee import contrats_actifs, ranger, tournee
from prestations.vues import collecte_vue
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1", tags=["tournée et collectes"])


@routeur.get("/tournee", summary="La tournée d'un jour (aujourd'hui par défaut)")
async def tournee_du_jour(
    jour: date | None = Query(None, description="AAAA-MM-JJ"),
    _: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> Tournee:
    return await tournee(session, jour or calendrier.aujourd_hui())


@routeur.get("/tournee/contrats", summary="Structures sous contrat, pour prévoir une collecte")
async def contrats_de_la_tournee(
    _: Principal = Depends(TERRAIN), session: AsyncSession = Depends(session_db)
) -> list[ContratResume]:
    return await contrats_actifs(session)


@routeur.put(
    "/tournee/ordre",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Ranger les structures dans l'ordre de la route",
)
async def ranger_la_tournee(
    donnees: OrdreTournee,
    _: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> None:
    await ranger(session, donnees.contrats)


@routeur.post(
    "/tournee/rattrapage", summary="Rattraper un passage oublié, aujourd'hui ou plus tard"
)
async def rattraper(
    donnees: Rattrapage,
    request: Request,
    principal: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> CollecteVue:
    return collecte_vue(
        await operations.rattraper(session, principal, donnees, adresse_ip(request))
    )


@routeur.post(
    "/tournee/annulations",
    summary="Rien à collecter à ce passage (structure fermée, linge pas prêt…)",
)
async def annuler_passage(
    donnees: AnnulationPassage,
    request: Request,
    principal: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> CollecteVue:
    collecte = await operations.annuler_passage(
        session,
        principal,
        donnees.contrat_id,
        donnees.jour,
        donnees.motif,
        adresse_ip(request),
        gestion=principal.a_role(ROLE_ADMIN_PRESTATIONS),
    )
    return collecte_vue(collecte)


@routeur.post(
    "/collectes",
    status_code=status.HTTP_201_CREATED,
    summary="Enlever le linge d'une structure, compté article par article",
)
async def enlever(
    donnees: Enlevement,
    request: Request,
    principal: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> CollecteVue:
    collecte = await operations.enlever(
        session, parametres(request), principal, donnees, adresse_ip(request)
    )
    return collecte_vue(collecte)


@routeur.post(
    "/collectes/ponctuelles",
    status_code=status.HTTP_201_CREATED,
    summary="Prévoir une collecte hors calendrier (la structure a appelé)",
)
async def prevoir(
    donnees: CollectePonctuelle,
    request: Request,
    principal: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> CollecteVue:
    collecte = await operations.prevoir(
        session,
        principal,
        donnees.contrat_id,
        donnees.prevue_le,
        donnees.observations,
        adresse_ip(request),
    )
    return collecte_vue(collecte)


@routeur.get("/collectes/{reference}", summary="Bon de collecte")
async def detail(
    reference: str,
    _: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> CollecteVue:
    return collecte_vue(await acces.collecte(session, reference))


@routeur.post("/collectes/{reference}/depot", summary="Linge déposé chez le partenaire")
async def deposer(
    reference: str,
    donnees: Depot,
    request: Request,
    principal: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> CollecteVue:
    collecte = await operations.deposer(session, principal, reference, donnees, adresse_ip(request))
    return collecte_vue(collecte)


@routeur.post("/collectes/{reference}/prete", summary="Le partenaire a fini : linge à reprendre")
async def marquer_prete(
    reference: str,
    request: Request,
    principal: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> CollecteVue:
    collecte = await operations.marquer_prete(session, principal, reference, adresse_ip(request))
    return collecte_vue(collecte)


@routeur.post("/collectes/{reference}/retour", summary="Linge rendu, recompté article par article")
async def rendre(
    reference: str,
    donnees: Retour,
    request: Request,
    principal: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> CollecteVue:
    collecte = await operations.rendre(
        session, parametres(request), principal, reference, donnees, adresse_ip(request)
    )
    return collecte_vue(collecte)


@routeur.post("/collectes/{reference}/annulation", summary="Annuler une collecte")
async def annuler(
    reference: str,
    donnees: Annulation,
    request: Request,
    principal: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> CollecteVue:
    collecte = await operations.annuler(
        session,
        principal,
        reference,
        donnees,
        adresse_ip(request),
        gestion=principal.a_role(ROLE_ADMIN_PRESTATIONS),
    )
    return collecte_vue(collecte)


@routeur.get("/collectes/{reference}/message", summary="Le message de ce bon est-il parti ?")
async def message(
    reference: str,
    request: Request,
    _: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> EtatMessage:
    return await operations.etat_message(
        session, parametres(request), await acces.collecte(session, reference)
    )


@routeur.get("/collectes/{reference}/signatures/{moment}.png", summary="Signature d'un bon")
async def signature(
    reference: str,
    moment: Literal["enlevement", "retour"],
    _: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> Response:
    image = await session.scalar(
        select(Signature.image)
        .join(Collecte, Collecte.id == Signature.collecte_id)
        .where(Collecte.numero == acces.numero(reference, "BC"), Signature.moment == moment)
    )
    if image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucune signature")
    return Response(content=image, media_type="image/png")


# --- Pièces manquantes et corrections -----------------------------------------------------------


@routeur.get("/collectes/{reference}/reglements", summary="Pièces manquantes déjà réglées")
async def reglements(
    reference: str,
    principal: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> list[ReglementVue]:
    collecte = await acces.collecte(session, reference)
    gestion = principal.a_role(ROLE_ADMIN_PRESTATIONS)
    return [
        ReglementVue(
            id=r.id,
            libelle_article=libelle(Article(ligne.article), ligne.precision),
            issue=IssueManquant(r.issue),
            libelle_issue=LIBELLES_ISSUE[IssueManquant(r.issue)],
            quantite=r.quantite,
            montant=r.montant if gestion else None,
            note=r.note,
            cree_le=r.cree_le,
        )
        for ligne in collecte.lignes
        for r in ligne.reglements
    ]


@routeur.post(
    "/collectes/{reference}/reglements",
    status_code=status.HTTP_201_CREATED,
    summary="Pièce manquante retrouvée, remplacée ou remboursée",
)
async def regler(
    reference: str,
    donnees: NouveauReglement,
    request: Request,
    principal: Principal = Depends(TERRAIN),
    session: AsyncSession = Depends(session_db),
) -> CollecteVue:
    if donnees.issue == IssueManquant.REMBOURSEE and not principal.a_role(ROLE_ADMIN_PRESTATIONS):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Seule la gestion note un remboursement")
    return collecte_vue(
        await operations.regler(session, principal, reference, donnees, adresse_ip(request))
    )


@routeur.delete(
    "/admin/collectes/{reference}/reglements/{reglement_id}", summary="Règlement noté par erreur"
)
async def retirer_reglement(
    reference: str,
    reglement_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> CollecteVue:
    return collecte_vue(
        await operations.retirer_reglement(
            session, principal, reference, reglement_id, adresse_ip(request)
        )
    )


@routeur.post("/admin/collectes/{reference}/correction", summary="Corriger un retour mal compté")
async def corriger_retour(
    reference: str,
    donnees: CorrectionRetour,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> CollecteVue:
    return collecte_vue(
        await operations.corriger_retour(
            session, parametres(request), principal, reference, donnees, adresse_ip(request)
        )
    )


def _recherche(texte: str) -> ColumnElement[bool]:
    """« BC-1001 » ou « 1001 » : ce bon ; sinon, le nom de la structure."""
    conditions: list[ColumnElement[bool]] = [
        Collecte.contrat.has(Contrat.structure.icontains(texte, autoescape=True))
    ]
    with suppress(HTTPException):
        conditions.append(Collecte.numero == acces.numero(texte, "BC"))
    return or_(*conditions)


@routeur.get("/admin/collectes", summary="Collectes, les plus récentes d'abord")
async def lister(
    contrat: str | None = Query(None, description="Référence du contrat, ex. CT-101"),
    statut: list[StatutCollecte] | None = Query(None),
    q: str | None = Query(None, max_length=100, description="Numéro du bon, ou structure"),
    a_regler: bool = Query(False, description="Où il reste des pièces manquantes à régler"),
    page: int = Query(1, ge=1),
    par_page: int = Query(30, ge=1, le=100),
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> PageCollectes:
    filtres: list[ColumnElement[bool]] = []
    if contrat:
        filtres.append(Collecte.contrat_id == (await acces.contrat(session, contrat)).id)
    if statut:
        filtres.append(Collecte.statut.in_(statut))
    if q and q.strip():
        filtres.append(_recherche(q.strip()))
    if a_regler:
        filtres.append(acces.a_regler())
    total = await session.scalar(select(func.count(Collecte.id)).where(*filtres))
    collectes = await session.scalars(
        acces.requete_collectes()
        .where(*filtres)
        .order_by(Collecte.prevue_le.desc(), Collecte.numero.desc())
        .offset((page - 1) * par_page)
        .limit(par_page)
    )
    return PageCollectes(elements=[collecte_vue(c) for c in collectes], total=total or 0)
