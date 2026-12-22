"""L'équipe écrit les séries ; un professionnel de santé les relit ; alors seulement elles se
publient. Une série publiée ne change plus : les étudiants ont tous les mêmes questions."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation import acces, passage
from formation.messager import annoncer
from formation.models import (
    GenrePromotion,
    JournalAudit,
    Promotion,
    Question,
    RappelEnvoye,
    Serie,
    StatutSerie,
)
from formation.rappels import nom_genre
from formation.routes import EQUIPE, GESTION, RELECTURE, adresse_ip, parametres
from formation.schemas import CopieSerie, Publication, SaisieSerie, SerieEquipe
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/equipe", tags=["équipe"])


def _refus(message: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, message)


def _tracer(
    session: AsyncSession, request: Request, principal: Principal, action: str, serie: Serie
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type="serie",
        objet_id=serie.id,
        adresse_ip=adresse_ip(request),
    )


def _remplir(serie: Serie, saisie: SaisieSerie, promotion: Promotion) -> None:
    for champ, valeur in saisie.model_dump(exclude={"questions"}).items():
        setattr(serie, champ, valeur)
    if promotion.genre != GenrePromotion.PACK:
        serie.est_libre = False  # un extrait n'a de sens que dans un pack
    serie.questions = [
        Question(rang=rang, **q.model_dump()) for rang, q in enumerate(saisie.questions, 1)
    ]
    serie.statut, serie.relue_par, serie.relue_le = StatutSerie.BROUILLON, "", None


@routeur.get("/promotions/{promotion_id}/series", summary="Séries d'une promotion")
async def lister(
    promotion_id: UUID,
    _: Principal = Depends(EQUIPE),
    session: AsyncSession = Depends(session_db),
) -> list[SerieEquipe]:
    await acces.promotion(session, promotion_id)
    series = await session.scalars(
        select(Serie)
        .options(selectinload(Serie.questions))
        .where(Serie.promotion_id == promotion_id)
        .order_by(Serie.ouvre_le.desc(), Serie.id)
    )
    return [SerieEquipe.model_validate(s) for s in series]


@routeur.post(
    "/promotions/{promotion_id}/series",
    status_code=status.HTTP_201_CREATED,
    summary="Écrire une série",
)
async def creer(
    promotion_id: UUID,
    saisie: SaisieSerie,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> SerieEquipe:
    promotion = await acces.promotion(session, promotion_id)
    serie = Serie(promotion_id=promotion.id, questions=[])
    _remplir(serie, saisie, promotion)
    session.add(serie)
    await session.flush()
    _tracer(session, request, principal, "serie.creee", serie)
    await session.commit()
    return SerieEquipe.model_validate(serie)


@routeur.put("/series/{serie_id}", summary="Modifier une série (sa relecture est à refaire)")
async def modifier(
    serie_id: UUID,
    saisie: SaisieSerie,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> SerieEquipe:
    serie = await acces.serie(session, serie_id, verrou=True)
    if serie.statut == StatutSerie.PUBLIEE:
        raise _refus("Une série publiée ne se modifie plus")
    serie.questions = []
    await session.flush()  # les anciens rangs sont libres avant d'écrire les nouveaux
    _remplir(serie, saisie, serie.promotion)
    _tracer(session, request, principal, "serie.modifiee", serie)
    await session.commit()
    return SerieEquipe.model_validate(serie)


@routeur.post(
    "/series/{serie_id}/copie",
    status_code=status.HTTP_201_CREATED,
    summary="Reprendre une série pour une autre promotion (un brouillon, à relire)",
)
async def copier(
    serie_id: UUID,
    demande: CopieSerie,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> SerieEquipe:
    origine = await acces.serie(session, serie_id)
    promotion = await acces.promotion(session, demande.promotion_id)
    copie = Serie(promotion_id=promotion.id, questions=[])
    _remplir(copie, SaisieSerie.model_validate(origine, from_attributes=True), promotion)
    session.add(copie)
    await session.flush()
    _tracer(session, request, principal, "serie.copiee", copie)
    await session.commit()
    return SerieEquipe.model_validate(copie)


@routeur.delete(
    "/series/{serie_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Supprimer un brouillon"
)
async def supprimer(
    serie_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> None:
    serie = await acces.serie(session, serie_id, verrou=True)
    if serie.statut == StatutSerie.PUBLIEE:
        raise _refus("Une série publiée ne se supprime plus")
    _tracer(session, request, principal, "serie.supprimee", serie)
    await session.delete(serie)
    await session.commit()


@routeur.post("/series/{serie_id}/relecture", summary="Valider les questions et leurs réponses")
async def relire(
    serie_id: UUID,
    request: Request,
    principal: Principal = Depends(RELECTURE),
    session: AsyncSession = Depends(session_db),
) -> SerieEquipe:
    serie = await acces.serie(session, serie_id, verrou=True)
    if serie.statut != StatutSerie.BROUILLON:
        raise _refus("Cette série est déjà relue")
    if not serie.questions:
        raise _refus("Cette série n'a pas encore de question")
    serie.statut = StatutSerie.RELUE
    serie.relue_par, serie.relue_le = principal.nom[:120], passage.maintenant()
    _tracer(session, request, principal, "serie.relue", serie)
    await session.commit()
    return SerieEquipe.model_validate(serie)


@routeur.post("/series/{serie_id}/publication", summary="Publier, et prévenir les étudiants")
async def publier(
    serie_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> Publication:
    serie = await acces.serie(session, serie_id, verrou=True)
    if serie.statut == StatutSerie.PUBLIEE:
        raise _refus("Cette série est déjà publiée")
    if serie.statut != StatutSerie.RELUE:
        raise _refus("Un professionnel de santé doit d'abord relire cette série")
    if passage.est_fermee(serie, passage.maintenant()):
        raise _refus("La date de fermeture est déjà passée")
    serie.statut = StatutSerie.PUBLIEE
    if serie.ouvre_le <= passage.maintenant():  # l'annonce vaut rappel d'ouverture
        session.add(RappelEnvoye(cle=f"ouverture:{serie.id}", envoye_le=passage.maintenant()))
    _tracer(session, request, principal, "serie.publiee", serie)
    await session.commit()
    comptes = await acces.comptes_acceptes(session, serie.promotion_id)
    # Bamako est à l'heure UTC toute l'année.
    quand = f"{serie.ouvre_le:%d/%m à %H:%M}"
    fin = f", fermeture le {serie.ferme_le:%d/%m à %H:%M}" if serie.ferme_le else ""
    genre = nom_genre(serie)
    reglages = parametres(request)
    texte = f"{genre} : {serie.titre}. Ouverture le {quand}{fin}. {reglages.url_publique}".strip()
    return Publication(
        serie=SerieEquipe.model_validate(serie),
        prevenus_par_telegram=await annoncer(reglages, comptes, texte),
    )
