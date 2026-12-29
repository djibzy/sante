"""L'équipe écrit les séries ; un professionnel de santé les relit ; alors seulement elles se
publient. Une série publiée ne change plus : les étudiants ont tous les mêmes questions. Une
question fausse se retire (formation.retrait) : les notes sont recalculées sans elle."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation import acces, passage, retrait, staffs
from formation.accords import ACCORDS
from formation.messager import annoncer
from formation.models import (
    Fiche,
    GenrePromotion,
    JournalAudit,
    Media,
    Promotion,
    Question,
    RappelEnvoye,
    Serie,
    StatutSerie,
)
from formation.rappels import nom_genre
from formation.routes import EQUIPE, GESTION, RELECTURE, adresse_ip, parametres
from formation.schemas import (
    CopieSerie,
    Publication,
    QuestionSerie,
    RemarquesSerie,
    Retrait,
    RetraitQuestion,
    SaisieSerie,
    SerieEquipe,
)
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


async def _verifier_liens(session: AsyncSession, saisie: SaisieSerie, promotion: Promotion) -> None:
    """Images, sons et fiches doivent exister ; une fiche reste dans sa promotion."""
    medias = {
        m for q in saisie.questions for m in (q.image_id, q.audio_id, q.audio_bambara_id) if m
    }
    connus = set(await session.scalars(select(Media.id).where(Media.id.in_(medias))))
    if medias - connus:
        raise _introuvable("Une image ou un son n'existe plus : déposez-le de nouveau")
    fiches = {q.fiche_id for q in saisie.questions if q.fiche_id}
    dans_la_promotion = set(
        await session.scalars(
            select(Fiche.id).where(Fiche.id.in_(fiches), Fiche.promotion_id == promotion.id)
        )
    )
    if fiches - dans_la_promotion:
        raise _introuvable("Une fiche de cours n'est pas dans cette promotion")


def _introuvable(message: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message)


def _contenu(question: Question | QuestionSerie) -> tuple[object, ...]:
    return tuple(
        tuple(v) if isinstance(v := getattr(question, champ), list) else v
        for champ in QuestionSerie.model_fields
    )


def _remplir(serie: Serie, saisie: SaisieSerie, promotion: Promotion) -> None:
    """Une question restée telle quelle garde la remarque du relecteur : elle n'est pas corrigée."""
    remarques = {_contenu(q): q.remarque for q in serie.questions if q.remarque}
    for champ, valeur in saisie.model_dump(exclude={"questions"}).items():
        setattr(serie, champ, valeur)
    if promotion.genre != GenrePromotion.PACK:
        serie.est_libre = False  # un extrait n'a de sens que dans un pack
    serie.questions = [
        Question(rang=rang, remarque=remarques.get(_contenu(q), ""), **q.model_dump())
        for rang, q in enumerate(saisie.questions, 1)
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
    await _verifier_liens(session, saisie, promotion)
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
        raise _refus("Une série publiée ne se modifie plus : retirez la question fausse")
    await _verifier_liens(session, saisie, serie.promotion)
    etait_a_corriger = any(q.remarque for q in serie.questions)
    # Les anciens rangs doivent être libres avant d'écrire les nouveaux.
    for rang, question in enumerate(serie.questions, 1):
        question.rang = -rang
    await session.flush()
    _remplir(serie, saisie, serie.promotion)
    _tracer(session, request, principal, "serie.modifiee", serie)
    await session.commit()
    if etait_a_corriger and not any(q.remarque for q in serie.questions):
        reglages = parametres(request)
        await annoncer(
            reglages,
            await staffs.relecteurs(session),
            f"« {serie.titre} » est corrigée : elle attend votre relecture. "
            f"{reglages.url_publique}/equipe/promotions/{serie.promotion_id}",
        )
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
    _remplir(copie, retrait.saisie_de(origine, promotion.id), promotion)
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
    for question in serie.questions:
        question.remarque = ""
    serie.statut = StatutSerie.RELUE
    serie.relue_par, serie.relue_le = principal.nom[:120], passage.maintenant()
    _tracer(session, request, principal, "serie.relue", serie)
    await session.commit()
    return SerieEquipe.model_validate(serie)


@routeur.post("/series/{serie_id}/remarques", summary="Dire ce qui est à corriger")
async def remarquer(
    serie_id: UUID,
    demande: RemarquesSerie,
    request: Request,
    principal: Principal = Depends(RELECTURE),
    session: AsyncSession = Depends(session_db),
) -> SerieEquipe:
    serie = await acces.serie(session, serie_id, verrou=True)
    if serie.statut == StatutSerie.PUBLIEE:
        raise _refus("Cette série est publiée : retirez la question fausse")
    textes = {r.question_id: r.texte for r in demande.remarques}
    if set(textes) - {q.id for q in serie.questions}:
        raise _refus("Cette série vient de changer : relisez-la")
    for question in serie.questions:
        question.remarque = textes.get(question.id, "")
    serie.statut, serie.relue_par, serie.relue_le = StatutSerie.BROUILLON, "", None
    _tracer(session, request, principal, "serie.a_corriger", serie)
    await session.commit()
    reglages = parametres(request)
    pluriel = "questions sont" if len(textes) > 1 else "question est"
    await annoncer(
        reglages,
        await staffs.gestion(session),
        f"« {serie.titre} » : {len(textes)} {pluriel} à corriger. "
        f"{reglages.url_publique}/equipe/promotions/{serie.promotion_id}",
    )
    return SerieEquipe.model_validate(serie)


@routeur.post(
    "/questions/{question_id}/retrait", summary="Retirer une question publiée, refaire les notes"
)
async def retirer(
    question_id: UUID,
    demande: RetraitQuestion,
    request: Request,
    principal: Principal = Depends(EQUIPE),
    session: AsyncSession = Depends(session_db),
) -> Retrait:
    """L'équipe ou le professionnel de santé : qui voit l'erreur la retire. Une question corrigée
    repart d'un brouillon et passe par la relecture, comme toute autre."""
    serie_id = await session.scalar(select(Question.serie_id).where(Question.id == question_id))
    if serie_id is None:
        raise acces.introuvable("Question")
    serie = await acces.serie(session, serie_id, verrou=True)
    if serie.statut != StatutSerie.PUBLIEE:
        raise _refus("Cette série n'est pas publiée : modifiez-la")
    question = passage.la_question(serie, question_id)
    if question.retiree_le is not None:
        raise _refus("Cette question est déjà retirée")
    question.retiree_le, question.motif_retrait = passage.maintenant(), demande.motif
    question.remarque = ""
    recalculees, comptes = await retrait.refaire_les_notes(session, serie)
    brouillon = None
    if demande.corriger:
        brouillon = Serie(promotion_id=serie.promotion_id, questions=[])
        _remplir(brouillon, retrait.saisie_corrigee(serie, question), serie.promotion)
        session.add(brouillon)
        await session.flush()
        _tracer(session, request, principal, "serie.creee", brouillon)
    journaliser(
        session,
        JournalAudit,
        action="question.retiree",
        acteur_id=principal.id,
        objet_type="question",
        objet_id=question.id,
        details={"serie": str(serie.id), "motif": demande.motif, "notes": recalculees},
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    reglages = parametres(request)
    texte = (
        f"Une question de « {serie.titre} » est retirée : {demande.motif} "
        f"Elle ne compte plus dans votre note. {reglages.url_publique}"
    )
    return Retrait(
        serie=SerieEquipe.model_validate(serie),
        brouillon=SerieEquipe.model_validate(brouillon) if brouillon else None,
        notes_recalculees=recalculees,
        prevenus_par_telegram=await annoncer(reglages, comptes, texte.strip()),
    )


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
    if serie.promotion.archivee_le is not None:
        raise _refus("Cette promotion est archivée")
    if passage.est_fermee(serie, passage.maintenant()):
        raise _refus("La date de fermeture est déjà passée")
    await ACCORDS.exiger(request, session, principal, "serie.publication", serie.id, serie.titre)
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
