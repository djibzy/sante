"""La recherche, ouverte à tous : seules paraissent les fiches vérifiées, par ordre alphabétique.
Ce que cherche une personne n'est enregistré nulle part."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from annuaire import horloge
from annuaire.models import Centre, Signalement, StatutCentre
from annuaire.referentiel import COMMUNES, SERVICES, TYPES
from annuaire.routes import filtres_du_texte, introuvable, parametres
from annuaire.schemas import (
    CentreVue,
    Choix,
    CodeService,
    Commune,
    PageCentres,
    Referentiel,
    SaisieSignalement,
    TypeCentre,
)
from annuaire.vues import vue_publique
from socle.db import session_db
from socle.ids import uuid7
from socle.limites import LimiteDebit

routeur = APIRouter(prefix="/api/v1", tags=["recherche"])
SIGNALEMENTS = LimiteDebit("signalement", 10, 3600)
EN_LIGNE = Centre.statut == StatutCentre.EN_LIGNE


@routeur.get("/referentiel", summary="Types, communes et services, avec leur nombre de centres")
async def referentiel(session: AsyncSession = Depends(session_db)) -> Referentiel:
    async def compter(colonne: Any) -> dict[str, int]:
        lignes = await session.execute(
            select(colonne.label("code"), func.count()).where(EN_LIGNE).group_by("code")
        )
        return {code: nombre for code, nombre in lignes.all()}

    types = await compter(Centre.type)
    communes = await compter(Centre.commune)
    services = await compter(func.unnest(Centre.services))
    return Referentiel(
        total=sum(types.values()),
        types=[Choix(code=c, nom=n, nombre=types.get(c, 0)) for c, n in TYPES.items()],
        communes=[Choix(code=c, nom=n, nombre=communes.get(c, 0)) for c, n in COMMUNES.items()],
        services=[Choix(code=c, nom=s.nom, nombre=services.get(c, 0)) for c, s in SERVICES.items()],
    )


@routeur.get("/centres", summary="Chercher un centre de santé")
async def chercher(
    request: Request,
    q: str = Query(default="", max_length=100),
    type: TypeCentre | None = None,
    commune: Commune | None = None,
    service: CodeService | None = None,
    toujours_ouvert: bool = False,
    page: int = Query(default=1, ge=1, le=1000),
    par_page: int = Query(default=20, ge=1, le=50),
    session: AsyncSession = Depends(session_db),
) -> PageCentres:
    filtres = [EN_LIGNE, *filtres_du_texte(q)]
    if type:
        filtres.append(Centre.type == type)
    if commune:
        filtres.append(Centre.commune == commune)
    if service:
        filtres.append(Centre.services.contains([service]))
    if toujours_ouvert:
        filtres.append(Centre.toujours_ouvert)
    total = await session.scalar(select(func.count()).select_from(Centre).where(*filtres))
    trouves = await session.scalars(
        select(Centre)
        .where(*filtres)
        .order_by(func.immutable_unaccent(func.lower(Centre.nom)), Centre.id)
        .offset((page - 1) * par_page)
        .limit(par_page)
    )
    instant, jours = horloge.maintenant(), parametres(request).jours_de_validite
    return PageCentres(
        elements=[vue_publique(c, instant, jours) for c in trouves],
        total=total or 0,
        page=page,
        par_page=par_page,
    )


async def _en_ligne(session: AsyncSession, centre_id: UUID) -> Centre:
    centre = await session.scalar(select(Centre).where(Centre.id == centre_id, EN_LIGNE))
    if centre is None:
        raise introuvable("Centre")
    return centre


@routeur.get("/centres/{centre_id}", summary="La fiche d'un centre")
async def fiche(
    centre_id: UUID, request: Request, session: AsyncSession = Depends(session_db)
) -> CentreVue:
    centre = await _en_ligne(session, centre_id)
    return vue_publique(centre, horloge.maintenant(), parametres(request).jours_de_validite)


@routeur.post(
    "/centres/{centre_id}/signalements",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Signaler une erreur sur une fiche",
    dependencies=[Depends(SIGNALEMENTS)],
)
async def signaler(
    centre_id: UUID, saisie: SaisieSignalement, session: AsyncSession = Depends(session_db)
) -> None:
    """La fiche remonte dans la file de l'équipe ; elle reste en ligne en attendant."""
    centre = await _en_ligne(session, centre_id)
    await session.execute(
        insert(Signalement)
        .values(
            id=uuid7(), centre_id=centre.id, motif=saisie.motif, signale_le=horloge.maintenant()
        )
        .on_conflict_do_nothing(constraint="uq_signalements_centre_motif")
    )
    await session.commit()
