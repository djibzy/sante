"""Un employeur dépose lui-même son offre d'emploi : un compte Yasal suffit, sans diplôme. L'offre
passe par la même relecture que les autres. Il ne voit aucun membre, ni combien l'ont lue."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from professionnels import acces
from professionnels.models import Annonce, StatutAnnonce, TypeAnnonce
from professionnels.routes import tracer
from professionnels.routes.annonces import (
    PROPOSITIONS,
    champs,
    demander_relecture,
    pourvoir,
    reprendre,
    trouver,
    verifier,
)
from professionnels.schemas import AnnonceVue, SaisieAnnonce
from socle.db import session_db
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1/employeurs/annonces", tags=["employeurs"])


async def _depots_ouverts(session: AsyncSession = Depends(session_db)) -> None:
    if not (await acces.reglages(session)).employeurs_ouverts:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Le dépôt des offres n'est pas encore ouvert aux employeurs"
        )


def _emploi_seulement(saisie: SaisieAnnonce) -> None:
    if saisie.type != TypeAnnonce.EMPLOI:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Déposez ici une offre d'emploi seulement"
        )


async def _la_sienne(session: AsyncSession, annonce_id: UUID, principal: Principal) -> Annonce:
    annonce = await trouver(session, annonce_id)
    if annonce.depose_par != principal.id:
        raise acces.introuvable("Annonce")
    return annonce


@routeur.get("", summary="Les offres que j'ai déposées")
async def lister(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> list[AnnonceVue]:
    lignes = await session.scalars(
        select(Annonce).where(Annonce.depose_par == principal.id).order_by(Annonce.cree_le.desc())
    )
    return [AnnonceVue.model_validate(a) for a in lignes]


@routeur.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Déposer une offre d'emploi",
    dependencies=[Depends(_depots_ouverts), Depends(PROPOSITIONS)],
)
async def deposer(
    saisie: SaisieAnnonce,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> AnnonceVue:
    _emploi_seulement(saisie)
    verifier(saisie)
    annonce = Annonce(
        **champs(saisie),
        statut=StatutAnnonce.PROPOSEE,
        depose_par=principal.id,
        depose_par_nom=principal.nom[:120],
    )
    session.add(annonce)
    await session.flush()
    tracer(
        session,
        request,
        principal,
        "annonce.deposee",
        "annonce",
        annonce.id,
        titre=annonce.titre,
    )
    await session.commit()
    await demander_relecture(request, session, annonce)
    return AnnonceVue.model_validate(annonce)


@routeur.put(
    "/{annonce_id}",
    summary="Corriger mon offre et la renvoyer",
    dependencies=[Depends(_depots_ouverts), Depends(PROPOSITIONS)],
)
async def renvoyer(
    annonce_id: UUID,
    saisie: SaisieAnnonce,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> AnnonceVue:
    annonce = await _la_sienne(session, annonce_id, principal)
    await reprendre(request, session, annonce, saisie)
    return AnnonceVue.model_validate(annonce)


@routeur.post("/{annonce_id}/pourvue", summary="Le poste est pourvu : retirer mon offre")
async def pourvue(
    annonce_id: UUID,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> AnnonceVue:
    annonce = await _la_sienne(session, annonce_id, principal)
    await pourvoir(session, request, principal, annonce)
    return AnnonceVue.model_validate(annonce)
