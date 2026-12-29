"""L'équipe : écrire une fiche, la vérifier point par point, la mettre en ligne ou la retirer."""

from datetime import datetime, timedelta
from typing import Any, get_args
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from annuaire import comptes, horloge
from annuaire.accords import ACCORDS
from annuaire.models import Centre, JournalAudit, StatutCentre
from annuaire.referentiel import COMMUNES
from annuaire.routes import (
    GESTION,
    VERIFICATION,
    comprendre,
    introuvable,
    parametres,
    tracer,
)
from annuaire.schemas import (
    Bilan,
    CentreEquipe,
    Changement,
    Etape,
    Fiche,
    FicheImportee,
    Point,
    Retrait,
    Verification,
)
from annuaire.vues import vue_equipe
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/equipe", tags=["équipe"])
POINTS = frozenset(get_args(Point))


def _limite(request: Request) -> Any:
    return horloge.maintenant() - timedelta(days=parametres(request).jours_de_validite)


def _a_verifier(request: Request) -> Any:
    """Jamais vérifiée, vérifiée il y a trop longtemps, ou signalée par le public."""
    return (Centre.statut != StatutCentre.RETIRE) & or_(
        Centre.statut == StatutCentre.BROUILLON,
        Centre.verifie_le < _limite(request),
        Centre.signalements.any(),
    )


def _vue(request: Request, centre: Centre) -> CentreEquipe:
    return vue_equipe(centre, horloge.maintenant(), parametres(request).jours_de_validite)


async def _trouver(session: AsyncSession, centre_id: UUID, *, verrou: bool = False) -> Centre:
    requete = (
        select(Centre).options(selectinload(Centre.signalements)).where(Centre.id == centre_id)
    )
    centre = await session.scalar(requete.with_for_update(of=Centre) if verrou else requete)
    if centre is None:
        raise introuvable("Centre")
    return centre


async def _refuser_doublon(session: AsyncSession, fiche: Fiche, sauf: UUID | None = None) -> None:
    requete = select(Centre.id).where(
        func.immutable_unaccent(func.lower(Centre.nom))
        == func.immutable_unaccent(func.lower(fiche.nom)),
        Centre.commune == fiche.commune,
    )
    if sauf is not None:
        requete = requete.where(Centre.id != sauf)
    if await session.scalar(requete.limit(1)):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"« {fiche.nom} » a déjà une fiche en {COMMUNES[fiche.commune]}",
        )


def _ecrire(centre: Centre, fiche: Fiche) -> dict[str, list[Any]]:
    """Reporte la fiche et rend les champs changés, avec leur valeur d'avant et d'après."""
    changes = {}
    for champ, valeur in fiche.model_dump().items():
        if getattr(centre, champ) != valeur:
            changes[champ] = [getattr(centre, champ), valeur]
            setattr(centre, champ, valeur)
    return changes


@routeur.get("/bilan", summary="Où en est l'annuaire")
async def bilan(
    request: Request,
    _: Principal = Depends(VERIFICATION),
    session: AsyncSession = Depends(session_db),
) -> Bilan:
    en_ligne = Centre.statut == StatutCentre.EN_LIGNE
    ligne = (
        await session.execute(
            select(
                func.count().filter(en_ligne),
                func.count().filter(_a_verifier(request)),
                func.count().filter(en_ligne, Centre.verifie_le >= _limite(request)),
            ).select_from(Centre)
        )
    ).one()
    return Bilan(en_ligne=ligne[0], a_verifier=ligne[1], verifies_recemment=ligne[2])


@routeur.get("/centres", summary="Les fiches, celles à vérifier d'abord")
async def lister(
    request: Request,
    a_verifier: bool = False,
    q: str = Query(default="", max_length=100),
    _: Principal = Depends(VERIFICATION),
    session: AsyncSession = Depends(session_db),
) -> list[CentreEquipe]:
    """Dans la file : les erreurs signalées, puis les fiches jamais vérifiées, puis les plus
    anciennes ; un centre qui n'a pas répondu passe après les autres de son rang."""
    filtres = comprendre(q).filtres
    if a_verifier:
        filtres.append(_a_verifier(request))
    rang = case(
        (Centre.statut == StatutCentre.RETIRE, 3),
        (Centre.signalements.any(), 0),
        (Centre.statut == StatutCentre.BROUILLON, 1),
        else_=2,
    )
    lignes = await session.scalars(
        select(Centre)
        .options(selectinload(Centre.signalements))
        .where(*filtres)
        .order_by(rang, Centre.dernier_essai_le.asc().nulls_first(), Centre.verifie_le, Centre.id)
        .limit(500)
    )
    return [_vue(request, c) for c in lignes]


@routeur.get("/centres/{centre_id}", summary="Une fiche")
async def lire(
    centre_id: UUID,
    request: Request,
    _: Principal = Depends(VERIFICATION),
    session: AsyncSession = Depends(session_db),
) -> CentreEquipe:
    return _vue(request, await _trouver(session, centre_id))


@routeur.get("/centres/{centre_id}/historique", summary="Qui a fait quoi sur cette fiche")
async def historique(
    centre_id: UUID,
    request: Request,
    _: Principal = Depends(VERIFICATION),
    session: AsyncSession = Depends(session_db),
) -> list[Etape]:
    """Du plus récent au plus ancien. Les noms viennent de Comptes au moment de la lecture : un
    compte supprimé n'a plus de nom ici non plus."""
    lignes = list(
        await session.scalars(
            select(JournalAudit)
            .where(JournalAudit.objet_type == "centre", JournalAudit.objet_id == str(centre_id))
            .order_by(JournalAudit.cree_le.desc(), JournalAudit.id.desc())
            .limit(100)
        )
    )
    noms = await comptes.noms(parametres(request), {x.acteur_id for x in lignes if x.acteur_id})
    return [
        Etape(
            le=x.cree_le,
            action=x.action,
            par=noms.get(x.acteur_id, "Une personne de l'équipe") if x.acteur_id else "L'outil",
            mode=x.details.get("mode"),
            motif=x.details.get("motif", ""),
            signalements=x.details.get("signalements", []),
            changements=[
                Changement(champ=champ, avant=avant, apres=apres)
                for champ, (avant, apres) in x.details.get("changements", {}).items()
            ],
        )
        for x in lignes
    ]


@routeur.post("/centres", status_code=status.HTTP_201_CREATED, summary="Ajouter un centre")
async def ajouter(
    fiche: Fiche,
    request: Request,
    principal: Principal = Depends(VERIFICATION),
    session: AsyncSession = Depends(session_db),
) -> CentreEquipe:
    """En brouillon : le public ne la voit qu'après la vérification."""
    await _refuser_doublon(session, fiche)
    centre = Centre(**fiche.model_dump(), signalements=[])
    session.add(centre)
    await session.flush()
    tracer(session, principal, "centre.ajoute", "centre", centre.id)
    await session.commit()
    return _vue(request, centre)


@routeur.put("/centres/{centre_id}", summary="Corriger une fiche qui n'est pas en ligne")
async def corriger(
    centre_id: UUID,
    fiche: FicheImportee,
    request: Request,
    principal: Principal = Depends(VERIFICATION),
    session: AsyncSession = Depends(session_db),
) -> CentreEquipe:
    centre = await _trouver(session, centre_id, verrou=True)
    if centre.statut == StatutCentre.EN_LIGNE:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Cette fiche est en ligne : une correction passe par une vérification",
        )
    await _refuser_doublon(session, fiche, centre.id)
    changes = _ecrire(centre, fiche)
    tracer(
        session,
        principal,
        "centre.corrige",
        "centre",
        centre.id,
        champs=list(changes),
        changements=changes,
    )
    await session.commit()
    return _vue(request, centre)


@routeur.post("/centres/{centre_id}/verification", summary="Vérifier et mettre en ligne")
async def verifier(
    centre_id: UUID,
    saisie: Verification,
    request: Request,
    principal: Principal = Depends(VERIFICATION),
    session: AsyncSession = Depends(session_db),
) -> CentreEquipe:
    if saisie.confirmes != POINTS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Confirmez chaque point avec le centre avant de mettre la fiche en ligne",
        )
    await _trouver(session, centre_id)
    await _refuser_doublon(session, saisie.fiche, centre_id)
    await ACCORDS.exiger(
        request, session, principal, "centre.verification", centre_id, saisie.fiche.nom, saisie
    )
    centre = await mettre_en_ligne(session, principal, centre_id, saisie, horloge.maintenant())
    return _vue(request, centre)


async def mettre_en_ligne(
    session: AsyncSession,
    principal: Principal,
    centre_id: UUID,
    saisie: Verification,
    verifie_le: datetime,
) -> Centre:
    """`verifie_le` : le jour où l'équipe a joint le centre, pas celui de l'accord. Une erreur
    signalée depuis reste donc à traiter."""
    centre = await _trouver(session, centre_id, verrou=True)
    await _refuser_doublon(session, saisie.fiche, centre.id)
    changes = _ecrire(centre, saisie.fiche)
    traites = [s for s in centre.signalements if s.signale_le <= verifie_le]
    signalements = [s.motif for s in traites]
    centre.statut = StatutCentre.EN_LIGNE
    centre.motif_retrait = ""
    centre.verifie_le = verifie_le
    centre.verifie_par = principal.id
    centre.verifie_mode = saisie.mode
    centre.essais, centre.dernier_essai_le = 0, None
    for traite in traites:
        centre.signalements.remove(traite)
    tracer(
        session,
        principal,
        "centre.verifie",
        "centre",
        centre.id,
        mode=saisie.mode,
        champs=list(changes),
        changements=changes,
        signalements=signalements,
    )
    await session.commit()
    return centre


@routeur.post("/centres/{centre_id}/sans-reponse", summary="Le centre n'a pas répondu")
async def sans_reponse(
    centre_id: UUID,
    request: Request,
    principal: Principal = Depends(VERIFICATION),
    session: AsyncSession = Depends(session_db),
) -> CentreEquipe:
    centre = await _trouver(session, centre_id, verrou=True)
    centre.essais += 1
    centre.dernier_essai_le = horloge.maintenant()
    tracer(session, principal, "centre.sans_reponse", "centre", centre.id, essais=centre.essais)
    await session.commit()
    return _vue(request, centre)


@routeur.post("/centres/{centre_id}/retrait", summary="Retirer une fiche de l'annuaire")
async def retirer(
    centre_id: UUID,
    saisie: Retrait,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> CentreEquipe:
    """Rien ne s'efface : une nouvelle vérification la remet en ligne."""
    centre = await _trouver(session, centre_id, verrou=True)
    if centre.statut == StatutCentre.RETIRE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette fiche est déjà retirée")
    centre.statut = StatutCentre.RETIRE
    centre.motif_retrait = saisie.motif
    centre.signalements.clear()
    tracer(session, principal, "centre.retire", "centre", centre.id, motif=saisie.motif)
    await session.commit()
    return _vue(request, centre)
