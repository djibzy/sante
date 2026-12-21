"""Passer un exercice ou un quiz, voir sa correction et le classement de sa promotion."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from formation import acces, passage
from formation.models import (
    Inscription,
    Question,
    Serie,
    StatutInscription,
    StatutSerie,
    Tentative,
    TypeSerie,
)
from formation.routes import parametres
from formation.schemas import (
    Avancement,
    Classement,
    EnvoiReponse,
    LigneClassement,
    Resultat,
    SerieEtudiant,
    SerieResume,
)
from socle.db import session_db
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["séries"])


def _etat(serie: Serie, essai: Tentative | None, instant: datetime) -> str:
    if instant < serie.ouvre_le:
        return "a_venir"
    if passage.est_fermee(serie, instant):
        return "terminee" if essai else "fermee"
    if essai is None:
        return "ouverte"
    return "terminee" if essai.terminee_le else "commencee"


async def _membre(session: AsyncSession, promotion_id: UUID, principal: Principal) -> Inscription:
    inscription = await acces.inscription_active(session, promotion_id, principal.id)
    if inscription is None:
        raise acces.introuvable("Promotion")
    return inscription


async def _clore_les_oubliees(session: AsyncSession, promotion_id: UUID, instant: datetime) -> None:
    """Quiz fermés laissés en route : ils se terminent avec ce qui a été répondu."""
    lignes = await session.execute(
        select(Tentative.serie_id, Tentative.inscription_id)
        .join(Serie, Serie.id == Tentative.serie_id)
        .where(
            Serie.promotion_id == promotion_id,
            Serie.ferme_le <= instant,
            Tentative.terminee_le.is_(None),
        )
        .order_by(Tentative.id)
    )
    for serie_id, inscription_id in lignes.all():
        serie = await acces.serie(session, serie_id)
        essai = await passage.tentative(session, serie_id, inscription_id)
        if essai is not None:
            passage.avancer(serie, essai, instant)
    await session.commit()


@routeur.get("/promotions/{promotion_id}/series", summary="Exercices et quiz de ma promotion")
async def lister(
    promotion_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> list[SerieEtudiant]:
    inscription = await _membre(session, promotion_id, principal)
    instant = passage.maintenant()
    await _clore_les_oubliees(session, promotion_id, instant)
    nombre = (
        select(func.count()).where(Question.serie_id == Serie.id).correlate(Serie).scalar_subquery()
    )
    lignes = await session.execute(
        select(Serie, Tentative, nombre)
        .outerjoin(
            Tentative,
            (Tentative.serie_id == Serie.id) & (Tentative.inscription_id == inscription.id),
        )
        .where(Serie.promotion_id == promotion_id, Serie.statut == StatutSerie.PUBLIEE)
        .order_by(Serie.ouvre_le.desc(), Serie.id)
    )
    return [
        SerieEtudiant(
            **SerieResume.model_validate(serie).model_dump(),
            nombre_questions=total,
            etat=_etat(serie, essai, instant),
            score=essai.score
            if essai and essai.terminee_le and passage.resultats_visibles(serie, instant)
            else None,
        )
        for serie, essai, total in lignes.all()
    ]


@routeur.post("/series/{serie_id}/passage", summary="Commencer, ou reprendre où l'on en était")
async def commencer(
    serie_id: UUID,
    recommencer: bool = False,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Avancement:
    serie, inscription = await acces.serie_etudiant(session, serie_id, principal.id)
    instant = passage.maintenant()
    if instant < serie.ouvre_le:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette série n'est pas encore ouverte")
    essai = await passage.tentative(session, serie.id, inscription.id)
    if essai is not None and essai.terminee_le and recommencer:
        if serie.type == TypeSerie.QUIZ:
            raise HTTPException(status.HTTP_409_CONFLICT, "Un quiz ne se passe qu'une fois")
        await session.delete(essai)
        await session.flush()
        essai = None
    if essai is None:
        if passage.est_fermee(serie, instant):
            raise HTTPException(status.HTTP_409_CONFLICT, "Cette série est fermée")
        essai = passage.nouvelle(serie, inscription.id, instant)
        session.add(essai)
        await session.flush()
    en_cours = passage.avancer(serie, essai, instant)
    await session.commit()
    return passage.vue(serie, essai, en_cours, instant)


@routeur.post("/series/{serie_id}/reponses", summary="Répondre à la question en cours")
async def repondre(
    serie_id: UUID,
    envoi: EnvoiReponse,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Avancement:
    serie, inscription = await acces.serie_etudiant(session, serie_id, principal.id)
    essai = await passage.tentative(session, serie.id, inscription.id)
    if essai is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Commencez d'abord cette série")
    instant = passage.maintenant()
    reponse = passage.repondre(
        serie, essai, envoi.question_id, envoi.choix, instant, parametres(request).grace_secondes
    )
    if serie.type == TypeSerie.EXERCICE:
        # La correction se lit avant la suite : la question suivante est servie à la demande.
        if len(essai.reponses) == len(essai.ordre):
            passage.avancer(serie, essai, instant)
        en_cours = None
    else:
        en_cours = passage.avancer(serie, essai, instant)
    await session.commit()
    return passage.vue(serie, essai, en_cours, instant, reponse)


@routeur.get("/series/{serie_id}/resultat", summary="Ma correction")
async def resultat(
    serie_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Resultat:
    serie, inscription = await acces.serie_etudiant(session, serie_id, principal.id)
    instant = passage.maintenant()
    if not passage.resultats_visibles(serie, instant):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "La correction s'ouvre à la fermeture du quiz"
        )
    essai = await passage.tentative(session, serie.id, inscription.id)
    if essai is None:
        raise acces.introuvable("Tentative")
    if passage.est_fermee(serie, instant):
        passage.avancer(serie, essai, instant)
        await session.commit()
    if not essai.terminee_le:
        raise HTTPException(status.HTTP_409_CONFLICT, "Terminez d'abord cette série")
    return Resultat(
        serie=SerieResume.model_validate(serie),
        total=len(essai.ordre),
        score=essai.score,
        corrections=[passage.correction(serie, r) for r in essai.reponses],
    )


@routeur.get("/promotions/{promotion_id}/classement", summary="Classement de ma promotion")
async def classement(
    promotion_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Classement:
    """Points des quiz fermés ; à égalité, le plus rapide. Seuls les pseudonymes se voient."""
    moi = await _membre(session, promotion_id, principal)
    instant = passage.maintenant()
    await _clore_les_oubliees(session, promotion_id, instant)
    comptes = (
        Serie.promotion_id == promotion_id,
        Serie.type == TypeSerie.QUIZ,
        Serie.statut == StatutSerie.PUBLIEE,
        Serie.ferme_le <= instant,
    )
    points, duree = func.sum(Tentative.score), func.sum(Tentative.duree_ms)
    lignes = await session.execute(
        select(Inscription.id, Inscription.pseudonyme, points, func.count(), duree)
        .join(Tentative, Tentative.inscription_id == Inscription.id)
        .join(Serie, Serie.id == Tentative.serie_id)
        .where(*comptes, Inscription.statut == StatutInscription.ACCEPTEE)
        .group_by(Inscription.id)
        .order_by(points.desc(), duree, Inscription.id)
    )
    return Classement(
        quiz_comptes=await session.scalar(select(func.count()).select_from(Serie).where(*comptes))
        or 0,
        lignes=[
            LigneClassement(
                rang=rang,
                pseudonyme=pseudonyme,
                points=total,
                quiz_faits=faits,
                duree_ms=temps,
                vous=identifiant == moi.id,
            )
            for rang, (identifiant, pseudonyme, total, faits, temps) in enumerate(lignes.all(), 1)
        ],
    )
