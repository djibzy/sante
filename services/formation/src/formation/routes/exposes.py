"""Les exposés : la gestion les planifie et les note ; la promotion voit le programme ; seuls les
orateurs lisent leur note."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation import acces, passage
from formation.messager import annoncer
from formation.models import Expose, Inscription, JournalAudit, Orateur, Staff, StatutInscription
from formation.routes import GESTION, adresse_ip, parametres
from formation.schemas import ExposeVue, NoteExpose, OrateurVue, SaisieExpose
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["exposés"])
ORATEURS = selectinload(Expose.orateurs).selectinload(Orateur.inscription)


def avis(expose: Expose, orateur: Orateur) -> tuple[int | None, str]:
    """Ce que lit cet orateur : sa note à lui, sinon celle de l'exposé ; les deux appréciations."""
    textes = [t for t in (orateur.appreciation, expose.appreciation) if t]
    return expose.note if orateur.note is None else orateur.note, "\n".join(textes)


def _vue(expose: Expose, *, moi: UUID | None = None, gestion: bool = False) -> ExposeVue:
    ma_place = next((o for o in expose.orateurs if o.inscription_id == moi), None)
    note, appreciation = avis(expose, ma_place) if ma_place else (None, "")
    if gestion:
        note, appreciation = expose.note, expose.appreciation
    return ExposeVue(
        id=expose.id,
        titre=expose.titre,
        consigne=expose.consigne,
        lieu=expose.lieu,
        prevu_le=expose.prevu_le,
        support=expose.support,
        orateurs=[
            OrateurVue(
                inscription_id=o.inscription_id,
                pseudonyme=o.inscription.pseudonyme,
                nom=o.inscription.nom if gestion else "",
                note=o.note if gestion else None,
                appreciation=o.appreciation if gestion else "",
            )
            for o in sorted(expose.orateurs, key=lambda o: o.inscription.numero)
        ],
        est_orateur=ma_place is not None,
        note=note,
        appreciation=appreciation,
    )


async def _de_la_promotion(session: AsyncSession, promotion_id: UUID) -> list[Expose]:
    return list(
        await session.scalars(
            select(Expose)
            .options(ORATEURS)
            .where(Expose.promotion_id == promotion_id)
            .order_by(Expose.prevu_le, Expose.id)
        )
    )


async def _expose(session: AsyncSession, identifiant: UUID) -> Expose:
    trouve = await session.scalar(
        select(Expose)
        .options(ORATEURS)
        .where(Expose.id == identifiant)
        .execution_options(populate_existing=True)
    )
    if trouve is None:
        raise acces.introuvable("Exposé")
    return trouve


async def _remplir(session: AsyncSession, expose: Expose, saisie: SaisieExpose) -> None:
    demandes = set(saisie.orateurs)
    connus = await session.scalar(
        select(func.count())
        .select_from(Inscription)
        .where(
            Inscription.id.in_(demandes),
            Inscription.promotion_id == expose.promotion_id,
            Inscription.statut == StatutInscription.ACCEPTEE,
        )
    )
    if connus != len(demandes):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Un orateur n'est pas dans cette promotion"
        )
    for champ, valeur in saisie.model_dump(exclude={"orateurs"}).items():
        setattr(expose, champ, valeur)
    gardes = [o for o in expose.orateurs if o.inscription_id in demandes]
    deja = {o.inscription_id for o in gardes}
    expose.orateurs = [*gardes, *(Orateur(inscription_id=i) for i in demandes - deja)]


async def _hors_staff(session: AsyncSession, expose: Expose) -> None:
    if await session.scalar(select(Staff.id).where(Staff.expose_id == expose.id)) is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Cet exposé est un staff : il se règle dans « Staffs »"
        )


def _tracer(
    session: AsyncSession, request: Request, principal: Principal, action: str, expose: Expose
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type="expose",
        objet_id=expose.id,
        adresse_ip=adresse_ip(request),
    )


@routeur.get("/promotions/{promotion_id}/exposes", summary="Programme des exposés")
async def programme(
    promotion_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> list[ExposeVue]:
    moi = await acces.membre(session, promotion_id, principal.id)
    return [_vue(e, moi=moi.id) for e in await _de_la_promotion(session, promotion_id)]


@routeur.get("/equipe/promotions/{promotion_id}/exposes", summary="Exposés, noms et notes")
async def lister(
    promotion_id: UUID,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> list[ExposeVue]:
    await acces.promotion(session, promotion_id)
    return [_vue(e, gestion=True) for e in await _de_la_promotion(session, promotion_id)]


@routeur.post(
    "/equipe/promotions/{promotion_id}/exposes",
    status_code=status.HTTP_201_CREATED,
    summary="Planifier un exposé",
)
async def planifier(
    promotion_id: UUID,
    saisie: SaisieExpose,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ExposeVue:
    promotion = await acces.promotion(session, promotion_id)
    expose = Expose(promotion_id=promotion.id, orateurs=[])
    await _remplir(session, expose, saisie)
    session.add(expose)
    await session.flush()
    _tracer(session, request, principal, "expose.planifie", expose)
    await session.commit()
    return _vue(await _expose(session, expose.id), gestion=True)


@routeur.put("/equipe/exposes/{expose_id}", summary="Modifier un exposé")
async def modifier(
    expose_id: UUID,
    saisie: SaisieExpose,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ExposeVue:
    expose = await _expose(session, expose_id)
    await _hors_staff(session, expose)
    await _remplir(session, expose, saisie)
    _tracer(session, request, principal, "expose.modifie", expose)
    await session.commit()
    return _vue(await _expose(session, expose_id), gestion=True)


@routeur.post("/equipe/exposes/{expose_id}/note", summary="Noter un exposé présenté")
async def noter(
    expose_id: UUID,
    saisie: NoteExpose,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> ExposeVue:
    expose = await _expose(session, expose_id)
    if expose.prevu_le > passage.maintenant():
        raise HTTPException(status.HTTP_409_CONFLICT, "Cet exposé n'a pas encore eu lieu")
    orateurs = {o.inscription_id: o for o in expose.orateurs}
    if {o.inscription_id for o in saisie.orateurs} - set(orateurs):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Un orateur n'est pas dans cet exposé"
        )
    expose.note, expose.appreciation = saisie.note, saisie.appreciation
    for ligne in saisie.orateurs:
        orateur = orateurs[ligne.inscription_id]
        orateur.note, orateur.appreciation = ligne.note, ligne.appreciation
    _tracer(session, request, principal, "expose.note", expose)
    await session.commit()
    reglages = parametres(request)
    await annoncer(
        reglages,
        [o.inscription.compte_id for o in expose.orateurs],
        f"Votre exposé « {expose.titre} » a reçu son appréciation. Vous seul la voyez, dans votre "
        f"espace : {reglages.url_publique}",
    )
    return _vue(expose, gestion=True)


@routeur.delete(
    "/equipe/exposes/{expose_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Annuler un exposé",
)
async def annuler(
    expose_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> None:
    expose = await _expose(session, expose_id)
    await _hors_staff(session, expose)
    if expose.note is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Un exposé noté ne se supprime plus")
    _tracer(session, request, principal, "expose.annule", expose)
    await session.delete(expose)
    await session.commit()
