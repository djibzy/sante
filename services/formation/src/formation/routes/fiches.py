"""Les fiches de cours : courtes, relues par un professionnel de santé comme les questions, et
ouvertes depuis une correction."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from formation import acces, passage, staffs
from formation.accords import ACCORDS
from formation.messager import annoncer
from formation.models import Fiche, JournalAudit, StatutFiche
from formation.routes import EQUIPE, GESTION, RELECTURE, adresse_ip, parametres
from formation.schemas import FicheEquipe, FicheEtudiant, FicheResume, RemarqueFiche, SaisieFiche
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["fiches de cours"])


def _tracer(
    session: AsyncSession, request: Request, principal: Principal, action: str, fiche: Fiche
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type="fiche",
        objet_id=fiche.id,
        adresse_ip=adresse_ip(request),
    )


async def _fiche(session: AsyncSession, identifiant: UUID, *, verrou: bool = False) -> Fiche:
    trouvee = await session.get(
        Fiche, identifiant, with_for_update=verrou, populate_existing=verrou
    )
    if trouvee is None:
        raise acces.introuvable("Fiche")
    return trouvee


@routeur.get("/promotions/{promotion_id}/fiches", summary="Fiches de cours de ma promotion")
async def les_miennes(
    promotion_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> list[FicheResume]:
    await acces.membre(session, promotion_id, principal.id)
    lignes = await session.scalars(
        select(Fiche)
        .where(Fiche.promotion_id == promotion_id, Fiche.statut == StatutFiche.PUBLIEE)
        .order_by(Fiche.titre, Fiche.id)
    )
    return [FicheResume.model_validate(f) for f in lignes]


@routeur.get("/fiches/{fiche_id}", summary="Lire une fiche de cours")
async def ouvrir(
    fiche_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> FicheEtudiant:
    fiche = await _fiche(session, fiche_id)
    if fiche.statut != StatutFiche.PUBLIEE:
        raise acces.introuvable("Fiche")
    try:
        await acces.membre(session, fiche.promotion_id, principal.id)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_404_NOT_FOUND:
            raise acces.introuvable("Fiche") from None
        raise
    return FicheEtudiant.model_validate(fiche)


@routeur.get("/equipe/promotions/{promotion_id}/fiches", summary="Toutes les fiches")
async def lister(
    promotion_id: UUID,
    _: Principal = Depends(EQUIPE),
    session: AsyncSession = Depends(session_db),
) -> list[FicheEquipe]:
    await acces.promotion(session, promotion_id)
    lignes = await session.scalars(
        select(Fiche).where(Fiche.promotion_id == promotion_id).order_by(Fiche.titre, Fiche.id)
    )
    return [FicheEquipe.model_validate(f) for f in lignes]


@routeur.post(
    "/equipe/promotions/{promotion_id}/fiches",
    status_code=status.HTTP_201_CREATED,
    summary="Écrire une fiche",
)
async def creer(
    promotion_id: UUID,
    saisie: SaisieFiche,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> FicheEquipe:
    promotion = await acces.promotion(session, promotion_id)
    fiche = Fiche(promotion_id=promotion.id, statut=StatutFiche.BROUILLON, **saisie.model_dump())
    session.add(fiche)
    await session.flush()
    _tracer(session, request, principal, "fiche.creee", fiche)
    await session.commit()
    return FicheEquipe.model_validate(fiche)


@routeur.put("/equipe/fiches/{fiche_id}", summary="Modifier une fiche (à relire de nouveau)")
async def modifier(
    fiche_id: UUID,
    saisie: SaisieFiche,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> FicheEquipe:
    """Une fiche publiée quitte l'espace des étudiants jusqu'à sa nouvelle relecture."""
    fiche = await _fiche(session, fiche_id, verrou=True)
    etait_a_corriger, fiche.remarque = bool(fiche.remarque), ""
    fiche.titre, fiche.contenu = saisie.titre, saisie.contenu
    fiche.statut, fiche.relue_par, fiche.relue_le = StatutFiche.BROUILLON, "", None
    _tracer(session, request, principal, "fiche.modifiee", fiche)
    await session.commit()
    if etait_a_corriger:
        reglages = parametres(request)
        await annoncer(
            reglages,
            await staffs.relecteurs(session),
            f"La fiche « {fiche.titre} » est corrigée : elle attend votre relecture. "
            f"{reglages.url_publique}/equipe/promotions/{fiche.promotion_id}/fiches",
        )
    return FicheEquipe.model_validate(fiche)


@routeur.post("/equipe/fiches/{fiche_id}/relecture", summary="Valider une fiche")
async def relire(
    fiche_id: UUID,
    request: Request,
    principal: Principal = Depends(RELECTURE),
    session: AsyncSession = Depends(session_db),
) -> FicheEquipe:
    fiche = await _fiche(session, fiche_id, verrou=True)
    if fiche.statut != StatutFiche.BROUILLON:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette fiche est déjà relue")
    fiche.statut, fiche.remarque = StatutFiche.RELUE, ""
    fiche.relue_par, fiche.relue_le = principal.nom[:120], passage.maintenant()
    _tracer(session, request, principal, "fiche.relue", fiche)
    await session.commit()
    return FicheEquipe.model_validate(fiche)


@routeur.post("/equipe/fiches/{fiche_id}/remarque", summary="Dire ce qui est à corriger")
async def remarquer(
    fiche_id: UUID,
    demande: RemarqueFiche,
    request: Request,
    principal: Principal = Depends(RELECTURE),
    session: AsyncSession = Depends(session_db),
) -> FicheEquipe:
    """Même publiée : une erreur vue par le professionnel de santé sort la fiche aussitôt."""
    fiche = await _fiche(session, fiche_id, verrou=True)
    fiche.remarque = demande.texte
    fiche.statut, fiche.relue_par, fiche.relue_le = StatutFiche.BROUILLON, "", None
    _tracer(session, request, principal, "fiche.a_corriger", fiche)
    await session.commit()
    reglages = parametres(request)
    await annoncer(
        reglages,
        await staffs.gestion(session),
        f"La fiche « {fiche.titre} » est à corriger. "
        f"{reglages.url_publique}/equipe/promotions/{fiche.promotion_id}/fiches",
    )
    return FicheEquipe.model_validate(fiche)


@routeur.post("/equipe/fiches/{fiche_id}/publication", summary="Montrer la fiche aux étudiants")
async def publier(
    fiche_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> FicheEquipe:
    fiche = await _fiche(session, fiche_id, verrou=True)
    if fiche.statut != StatutFiche.RELUE:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Un professionnel de santé doit d'abord relire cette fiche"
        )
    await ACCORDS.exiger(request, session, principal, "fiche.publication", fiche.id, fiche.titre)
    fiche.statut = StatutFiche.PUBLIEE
    _tracer(session, request, principal, "fiche.publiee", fiche)
    await session.commit()
    return FicheEquipe.model_validate(fiche)


@routeur.delete(
    "/equipe/fiches/{fiche_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer une fiche",
)
async def supprimer(
    fiche_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> None:
    fiche = await _fiche(session, fiche_id, verrou=True)
    _tracer(session, request, principal, "fiche.supprimee", fiche)
    await session.delete(fiche)
    await session.commit()
