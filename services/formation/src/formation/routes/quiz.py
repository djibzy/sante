"""Passer un exercice ou un quiz, voir sa correction et le classement de sa promotion."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from formation import acces, activite, examen, hors_ligne, passage, suivi
from formation.models import (
    GenrePromotion,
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
    CopieExamen,
    EnvoiHorsLigne,
    EnvoiReponse,
    LigneClassement,
    PaquetHorsLigne,
    QuestionRetiree,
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


@routeur.get("/promotions/{promotion_id}/series", summary="Exercices et quiz de ma promotion")
async def lister(
    promotion_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> list[SerieEtudiant]:
    """Qui n'a pas (ou plus) l'accès à un pack en voit le sommaire, et peut ouvrir ses extraits."""
    inscription = await acces.mon_inscription(session, promotion_id, principal.id)
    instant = passage.maintenant()
    ouvert = acces.etat(inscription, instant) == "ouvert"
    pack = inscription.promotion.genre == GenrePromotion.PACK
    if not ouvert and (not pack or inscription.statut == StatutInscription.REFUSEE):
        acces.exiger_ouvert(inscription)
    await suivi.clore_les_oubliees(session, promotion_id, instant)
    nombre = (
        select(func.count())
        .where(Question.serie_id == Serie.id, Question.retiree_le.is_(None))
        .correlate(Serie)
        .scalar_subquery()
    )
    lignes = await session.execute(
        select(Serie, Tentative, nombre)
        .outerjoin(
            Tentative,
            (Tentative.serie_id == Serie.id) & (Tentative.inscription_id == inscription.id),
        )
        .where(Serie.promotion_id == promotion_id, Serie.statut == StatutSerie.PUBLIEE, nombre > 0)
        .order_by(Serie.ouvre_le.desc(), Serie.id)
    )
    return [
        SerieEtudiant(
            **SerieResume.model_validate(serie).model_dump(),
            nombre_questions=total,
            etat=_etat(serie, essai, instant) if ouvert or serie.est_libre else "verrouillee",
            score=essai.score
            if essai and essai.terminee_le and passage.resultats_visibles(serie, instant)
            else None,
            meilleur_score=essai.meilleur_score
            if essai and passage.resultats_visibles(serie, instant)
            else None,
        )
        for serie, essai, total in lignes.all()
    ]


def _verifier_genre(serie: Serie, *, examen_attendu: bool) -> None:
    if (serie.type == TypeSerie.EXAMEN) != examen_attendu:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Cette série n'est pas un examen blanc"
            if examen_attendu
            else "Un examen blanc s'ouvre en entier",
        )


async def _tentative(
    session: AsyncSession,
    serie: Serie,
    inscription: Inscription,
    instant: datetime,
    *,
    recommencer: bool,
) -> Tentative:
    """Celle en cours ou déjà terminée ; une nouvelle si c'est la première fois, ou si l'étudiant
    demande à refaire une série qui se refait."""
    if instant < serie.ouvre_le:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette série n'est pas encore ouverte")
    essai = await passage.tentative(session, serie.id, inscription.id)
    if essai is not None and not (essai.terminee_le and recommencer):
        return essai
    if essai is not None and not passage.se_refait(serie):
        nom = "Un quiz" if serie.type == TypeSerie.QUIZ else "Cet examen"
        raise HTTPException(status.HTTP_409_CONFLICT, f"{nom} ne se passe qu'une fois")
    if passage.est_fermee(serie, instant):
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette série est fermée")
    nouvel_essai = passage.nouvelle(serie, inscription.id, instant)
    if essai is not None:
        nouvel_essai.deja_terminee = True
        nouvel_essai.meilleur_score = essai.meilleur_score
        await session.delete(essai)
        await session.flush()
    if serie.type == TypeSerie.EXAMEN:
        examen.distribuer(nouvel_essai, instant)
    session.add(nouvel_essai)
    await session.flush()
    return nouvel_essai


@routeur.post("/series/{serie_id}/passage", summary="Commencer, ou reprendre où l'on en était")
async def commencer(
    serie_id: UUID,
    recommencer: bool = False,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Avancement:
    serie, inscription = await acces.serie_etudiant(session, serie_id, principal.id)
    _verifier_genre(serie, examen_attendu=False)
    instant = passage.maintenant()
    essai = await _tentative(session, serie, inscription, instant, recommencer=recommencer)
    en_cours = passage.avancer(serie, essai, instant)
    await activite.noter(session, inscription, instant)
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
    _verifier_genre(serie, examen_attendu=False)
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
    await activite.noter(session, inscription, instant)
    await session.commit()
    return passage.vue(serie, essai, en_cours, instant, reponse)


@routeur.post("/series/{serie_id}/examen", summary="Ouvrir l'examen blanc, ou y revenir")
async def ouvrir_examen(
    serie_id: UUID,
    recommencer: bool = False,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> CopieExamen:
    serie, inscription = await acces.serie_etudiant(session, serie_id, principal.id)
    _verifier_genre(serie, examen_attendu=True)
    instant = passage.maintenant()
    essai = await _tentative(session, serie, inscription, instant, recommencer=recommencer)
    passage.avancer(serie, essai, instant)
    await activite.noter(session, inscription, instant)
    await session.commit()
    return examen.vue(serie, essai, instant)


@routeur.get("/series/{serie_id}/hors-ligne", summary="Garder un exercice sur son téléphone")
async def emporter(
    serie_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> PaquetHorsLigne:
    """Un exercice seulement : son corrigé part avec lui. Un quiz et un examen sont chronométrés
    par le serveur, ils demandent le réseau."""
    serie, _ = await acces.serie_etudiant(session, serie_id, principal.id)
    hors_ligne.verifier(serie, passage.maintenant())
    return await hors_ligne.paquet(session, serie)


@routeur.post("/series/{serie_id}/hors-ligne", summary="Envoyer un exercice fait sans réseau")
async def recevoir(
    serie_id: UUID,
    envoi: EnvoiHorsLigne,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Avancement:
    serie, inscription = await acces.serie_etudiant(session, serie_id, principal.id)
    instant = passage.maintenant()
    hors_ligne.verifier(serie, instant)
    essai = await hors_ligne.recevoir(session, serie, inscription.id, envoi, instant)
    await activite.noter(session, inscription, instant)
    await session.commit()
    return passage.vue(serie, essai, None, instant)


async def _copie(
    session: AsyncSession, serie_id: UUID, principal: Principal
) -> tuple[Serie, Tentative]:
    serie, inscription = await acces.serie_etudiant(session, serie_id, principal.id)
    _verifier_genre(serie, examen_attendu=True)
    essai = await passage.tentative(session, serie.id, inscription.id)
    if essai is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Commencez d'abord cet examen")
    return serie, essai


@routeur.put(
    "/series/{serie_id}/examen/reponses",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Enregistrer une réponse, qui peut encore changer",
)
async def noter_reponse(
    serie_id: UUID,
    envoi: EnvoiReponse,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> None:
    serie, essai = await _copie(session, serie_id, principal)
    instant = passage.maintenant()
    passage.avancer(serie, essai, instant, parametres(request).grace_secondes)
    if essai.terminee_le is not None:
        await session.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, "Le temps est écoulé, la copie est rendue")
    examen.repondre(serie, essai, envoi.question_id, envoi.choix, instant)
    await session.commit()


@routeur.post("/series/{serie_id}/examen/remise", summary="Rendre sa copie")
async def remettre(
    serie_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> CopieExamen:
    serie, essai = await _copie(session, serie_id, principal)
    instant = passage.maintenant()
    if essai.terminee_le is None:  # un second envoi ne change rien
        passage.rendre(essai, min(instant, passage.limite_examen(serie, essai)))
    await session.commit()
    return examen.vue(serie, essai, instant)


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
            status.HTTP_409_CONFLICT,
            "La correction s'ouvre à la fermeture du quiz"
            if serie.type == TypeSerie.QUIZ
            else "La correction s'ouvre à la fermeture de l'examen",
        )
    essai = await passage.tentative(session, serie.id, inscription.id)
    if essai is None:
        raise acces.introuvable("Tentative")
    if passage.est_fermee(serie, instant) or serie.type == TypeSerie.EXAMEN:
        passage.avancer(serie, essai, instant)
        await session.commit()
    if not essai.terminee_le:
        raise HTTPException(status.HTTP_409_CONFLICT, "Terminez d'abord cette série")
    return Resultat(
        serie=SerieResume.model_validate(serie),
        total=len(essai.ordre),
        score=essai.score,
        corrections=[
            passage.correction(serie, r)
            for r in sorted(essai.reponses, key=lambda r: essai.ordre.index(str(r.question_id)))
        ],
        retirees=[QuestionRetiree.model_validate(q) for q in serie.questions if q.retiree_le],
    )


@routeur.get("/promotions/{promotion_id}/classement", summary="Classement de ma promotion")
async def classement(
    promotion_id: UUID,
    mois: Annotated[str, Query(pattern=r"^(\d{4}-(0[1-9]|1[0-2]))?$")] = "",
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Classement:
    """Points des quiz fermés ; à égalité, le plus rapide. Seuls les pseudonymes se voient. Avec un
    mois (« 2027-01 »), les quiz fermés ce mois-là : chacun repart à zéro."""
    moi = await acces.membre(session, promotion_id, principal.id)
    instant = passage.maintenant()
    await suivi.clore_les_oubliees(session, promotion_id, instant)
    # Bamako est à l'heure UTC : le mois se lit sur l'heure enregistrée.
    ferme_en = func.to_char(func.timezone("UTC", Serie.ferme_le), "YYYY-MM")
    restante = (
        select(Question.id)
        .where(Question.serie_id == Serie.id, Question.retiree_le.is_(None))
        .exists()
    )
    tous = (
        Serie.promotion_id == promotion_id,
        Serie.type == TypeSerie.QUIZ,
        Serie.statut == StatutSerie.PUBLIEE,
        Serie.ferme_le <= instant,
        restante,
    )
    disponibles = await session.scalars(
        select(ferme_en).where(*tous).distinct().order_by(ferme_en.desc())
    )
    comptes = (*tous, ferme_en == mois) if mois else tous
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
        mois=mois,
        mois_disponibles=list(disponibles),
    )
