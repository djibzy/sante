"""La recherche, ouverte à tous : seules paraissent les fiches vérifiées, par ordre alphabétique.
Les mots tapés ne sont enregistrés nulle part."""

from typing import Any
from uuid import UUID

import segno
from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from annuaire import comptes, feries, horloge
from annuaire.models import Centre, Signalement, StatutCentre, Voix
from annuaire.referentiel import COMMUNES, MOTIFS_SIGNALEMENT, SERVICES, TYPES
from annuaire.routes import comprendre, introuvable, ouvert_la_nuit, parametres
from annuaire.schemas import (
    Affichette,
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
async def referentiel(request: Request, session: AsyncSession = Depends(session_db)) -> Referentiel:
    async def compter(colonne: Any) -> dict[str, int]:
        lignes = await session.execute(
            select(colonne.label("code"), func.count()).where(EN_LIGNE).group_by("code")
        )
        return {code: nombre for code, nombre in lignes.all()}

    types = await compter(Centre.type)
    communes = await compter(Centre.commune)
    services = await compter(func.unnest(Centre.services))
    parlants = set(await session.scalars(select(Voix.service)))
    aujourdhui = horloge.maintenant().date()
    assez = parametres(request).centres_par_commune
    return Referentiel(
        total=sum(types.values()),
        ouvert=all(communes.get(c, 0) >= assez for c in COMMUNES),
        nuit=await session.scalar(
            select(func.count()).select_from(Centre).where(EN_LIGNE, ouvert_la_nuit())
        )
        or 0,
        ferie=(await feries.autour(session, aujourdhui)).get(aujourdhui),
        types=[Choix(code=c, nom=n, nombre=types.get(c, 0)) for c, n in TYPES.items()],
        communes=[Choix(code=c, nom=n, nombre=communes.get(c, 0)) for c, n in COMMUNES.items()],
        services=[
            Choix(code=c, nom=s.nom, nombre=services.get(c, 0), voix=c in parlants)
            for c, s in SERVICES.items()
        ],
    )


@routeur.get("/centres", summary="Chercher un centre de santé")
async def chercher(
    request: Request,
    q: str = Query(default="", max_length=100),
    type: TypeCentre | None = None,
    commune: Commune | None = None,
    service: CodeService | None = None,
    toujours_ouvert: bool = False,
    nuit: bool = False,
    page: int = Query(default=1, ge=1, le=1000),
    par_page: int = Query(default=20, ge=1, le=500),
    session: AsyncSession = Depends(session_db),
) -> PageCentres:
    """`par_page` va jusqu'à 500 pour « Près de moi » : le téléphone reçoit la liste et la trie
    lui-même, la position de la personne ne part jamais."""
    demande = comprendre(q)
    filtres = [EN_LIGNE, *demande.filtres]
    if type:
        filtres.append(Centre.type == type)
    if commune:
        filtres.append(Centre.commune == commune)
    if service:
        filtres.append(Centre.services.contains([service]))
    if toujours_ouvert:
        filtres.append(Centre.toujours_ouvert)
    if nuit:
        filtres.append(ouvert_la_nuit())
    total = await session.scalar(select(func.count()).select_from(Centre).where(*filtres))
    trouves = await session.scalars(
        select(Centre)
        .where(*filtres)
        .order_by(func.immutable_unaccent(func.lower(Centre.nom)), Centre.id)
        .offset((page - 1) * par_page)
        .limit(par_page)
    )
    instant, jours = horloge.maintenant(), parametres(request).jours_de_validite
    fetes = await feries.autour(session, instant.date())
    return PageCentres(
        elements=[vue_publique(c, instant, jours, fetes) for c in trouves],
        compris=bool(demande.filtres),
        besoins=demande.services,
        commune=demande.commune,
        nuit=demande.nuit,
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
    instant = horloge.maintenant()
    fetes = await feries.autour(session, instant.date())
    return vue_publique(centre, instant, parametres(request).jours_de_validite, fetes)


@routeur.get("/centres/{centre_id}/affichette", summary="Le code à scanner d'un centre")
async def affichette(
    centre_id: UUID, request: Request, session: AsyncSession = Depends(session_db)
) -> Affichette:
    centre = await _en_ligne(session, centre_id)
    adresse = f"{parametres(request).url_publique.rstrip('/')}/centre/{centre.id}"
    qr = segno.make(adresse, error="m", micro=False).svg_data_uri(scale=8, border=2)
    return Affichette(adresse=adresse, qr=qr)


@routeur.get("/voix/{service}", summary="Le nom d'un besoin, dit en bambara")
async def voix(service: CodeService, session: AsyncSession = Depends(session_db)) -> Response:
    son = await session.scalar(select(Voix).where(Voix.service == service))
    if son is None:
        raise introuvable("Enregistrement")
    return Response(
        son.contenu, media_type=son.type_mime, headers={"Cache-Control": "public, max-age=3600"}
    )


@routeur.post(
    "/centres/{centre_id}/signalements",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Signaler une erreur sur une fiche",
    dependencies=[Depends(SIGNALEMENTS)],
)
async def signaler(
    centre_id: UUID,
    saisie: SaisieSignalement,
    request: Request,
    taches: BackgroundTasks,
    session: AsyncSession = Depends(session_db),
) -> None:
    """La fiche remonte dans la file de l'équipe, prévenue par Telegram ; elle reste en ligne en
    attendant. La même erreur signalée dix fois ne prévient qu'une fois."""
    centre = await _en_ligne(session, centre_id)
    nouveau = await session.scalar(
        insert(Signalement)
        .values(
            id=uuid7(), centre_id=centre.id, motif=saisie.motif, signale_le=horloge.maintenant()
        )
        .on_conflict_do_nothing(constraint="uq_signalements_centre_motif")
        .returning(Signalement.id)
    )
    texte = (
        f"Annuaire : une erreur est signalée sur « {centre.nom} » "
        f"({centre.quartier}, {COMMUNES[centre.commune]}).\n{MOTIFS_SIGNALEMENT[saisie.motif]}."
    )
    fiche_equipe = f"/equipe/centre/{centre.id}"
    await session.commit()
    if nouveau:
        taches.add_task(comptes.prevenir_equipe, parametres(request), texte, fiche_equipe)
