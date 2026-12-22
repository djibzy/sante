"""Offres d'emploi et formations continues : lues par les professionnels vérifiés, proposées par
eux, publiées par la gestion."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from professionnels import acces, horloge
from professionnels.messager import annoncer
from professionnels.models import Annonce, Profil, StatutAnnonce, StatutProfil, TypeAnnonce
from professionnels.routes import GESTION, parametres, tracer
from professionnels.schemas import AnnonceEquipe, AnnonceVue, Refus, SaisieAnnonce
from socle.db import session_db
from socle.limites import LimiteParCompte
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["annonces"])
PROPOSITIONS = LimiteParCompte("annonce", 10, 86_400)


def _verifier_date(saisie: SaisieAnnonce) -> None:
    if saisie.date_limite < horloge.maintenant().date():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La date limite est déjà passée")


def _champs(saisie: SaisieAnnonce) -> dict[str, Any]:
    """Une offre d'emploi n'a pas de coût, une formation pas de contrat."""
    champs = saisie.model_dump()
    champs["cout_fcfa" if saisie.type == TypeAnnonce.EMPLOI else "contrat"] = (
        None if saisie.type == TypeAnnonce.EMPLOI else ""
    )
    return champs


@routeur.get("/annonces", summary="Annonces en cours, celles de mon métier d'abord")
async def lister(
    type: TypeAnnonce,
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> list[AnnonceVue]:
    lignes = await session.scalars(
        select(Annonce)
        .where(
            Annonce.type == type,
            Annonce.statut == StatutAnnonce.PUBLIEE,
            Annonce.date_limite >= horloge.maintenant().date(),
        )
        .order_by(
            or_(Annonce.metiers == [], Annonce.metiers.contains([profil.metier])).desc(),
            Annonce.publiee_le.desc(),
        )
        .limit(200)
    )
    return [AnnonceVue.model_validate(a) for a in lignes]


@routeur.get("/annonces/miennes", summary="Les annonces que j'ai proposées")
async def miennes(
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> list[AnnonceVue]:
    lignes = await session.scalars(
        select(Annonce).where(Annonce.auteur_id == profil.id).order_by(Annonce.cree_le.desc())
    )
    return [AnnonceVue.model_validate(a) for a in lignes]


@routeur.post(
    "/annonces",
    status_code=status.HTTP_201_CREATED,
    summary="Proposer une annonce à l'équipe",
    dependencies=[Depends(PROPOSITIONS)],
)
async def proposer(
    saisie: SaisieAnnonce,
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> AnnonceVue:
    _verifier_date(saisie)
    annonce = Annonce(**_champs(saisie), statut=StatutAnnonce.PROPOSEE, auteur_id=profil.id)
    session.add(annonce)
    await session.commit()
    return AnnonceVue.model_validate(annonce)


@routeur.post("/annonces/{annonce_id}/pourvue", summary="Mon annonce a trouvé : la retirer")
async def pourvue(
    annonce_id: UUID,
    request: Request,
    principal: Principal = Depends(principal_requis),
    profil: Profil = Depends(acces.professionnel_verifie),
    session: AsyncSession = Depends(session_db),
) -> AnnonceVue:
    annonce = await _trouver(session, annonce_id)
    if annonce.auteur_id != profil.id:
        raise acces.introuvable("Annonce")
    await _pourvoir(session, request, principal, annonce)
    return AnnonceVue.model_validate(annonce)


# --- La gestion ---------------------------------------------------------------------------------


def _vue_equipe(annonce: Annonce) -> AnnonceEquipe:
    return AnnonceEquipe(
        **AnnonceVue.model_validate(annonce).model_dump(),
        auteur=annonce.auteur.nom if annonce.auteur else "",
    )


async def _trouver(session: AsyncSession, identifiant: UUID) -> Annonce:
    annonce = await session.scalar(
        select(Annonce)
        .options(selectinload(Annonce.auteur))
        .where(Annonce.id == identifiant)
        .with_for_update(of=Annonce)
    )
    if annonce is None:
        raise acces.introuvable("Annonce")
    return annonce


async def _pourvoir(
    session: AsyncSession, request: Request, principal: Principal, annonce: Annonce
) -> None:
    if annonce.statut != StatutAnnonce.PUBLIEE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette annonce n'est pas en ligne")
    annonce.statut = StatutAnnonce.POURVUE
    tracer(session, request, principal, "annonce.pourvue", "annonce", annonce.id)
    await session.commit()


async def _prevenir(request: Request, session: AsyncSession, annonce: Annonce) -> None:
    """Les professionnels vérifiés du métier visé qui ont demandé ces alertes."""
    emploi = annonce.type == TypeAnnonce.EMPLOI
    conditions = [
        Profil.statut == StatutProfil.VALIDE,
        Profil.alertes_emploi if emploi else Profil.alertes_formation,
    ]
    if annonce.metiers:
        conditions.append(Profil.metier.in_(annonce.metiers))
    comptes = list(await session.scalars(select(Profil.compte_id).where(*conditions)))
    genre = "Nouvelle offre d'emploi" if emploi else "Nouvelle formation"
    p = parametres(request)
    texte = f"{genre} : {annonce.titre}, {annonce.lieu}. {p.url_publique}/annonces"
    await annoncer(p, comptes, f"{texte}?type={annonce.type}")


@routeur.get("/equipe/annonces", summary="Toutes les annonces, les propositions d'abord")
async def toutes(
    _: Principal = Depends(GESTION), session: AsyncSession = Depends(session_db)
) -> list[AnnonceEquipe]:
    lignes = await session.scalars(
        select(Annonce)
        .options(selectinload(Annonce.auteur))
        .order_by((Annonce.statut == StatutAnnonce.PROPOSEE).desc(), Annonce.cree_le.desc())
        .limit(500)
    )
    return [_vue_equipe(a) for a in lignes]


@routeur.post(
    "/equipe/annonces", status_code=status.HTTP_201_CREATED, summary="Publier une annonce"
)
async def creer(
    saisie: SaisieAnnonce,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AnnonceEquipe:
    _verifier_date(saisie)
    annonce = Annonce(
        **_champs(saisie),
        statut=StatutAnnonce.PUBLIEE,
        publiee_le=horloge.maintenant(),
        auteur=None,
    )
    session.add(annonce)
    await session.flush()
    tracer(session, request, principal, "annonce.publiee", "annonce", annonce.id)
    await session.commit()
    await _prevenir(request, session, annonce)
    return _vue_equipe(annonce)


@routeur.put("/equipe/annonces/{annonce_id}", summary="Corriger une annonce")
async def corriger(
    annonce_id: UUID,
    saisie: SaisieAnnonce,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AnnonceEquipe:
    _verifier_date(saisie)
    annonce = await _trouver(session, annonce_id)
    for champ, valeur in _champs(saisie).items():
        setattr(annonce, champ, valeur)
    tracer(session, request, principal, "annonce.corrigee", "annonce", annonce.id)
    await session.commit()
    return _vue_equipe(annonce)


@routeur.post("/equipe/annonces/{annonce_id}/publication", summary="Publier une proposition")
async def publier(
    annonce_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AnnonceEquipe:
    annonce = await _trouver(session, annonce_id)
    if annonce.statut == StatutAnnonce.PUBLIEE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette annonce est déjà publiée")
    if annonce.date_limite < horloge.maintenant().date():
        raise HTTPException(
            status.HTTP_409_CONFLICT, "La date limite est passée : corrigez-la avant de publier"
        )
    premiere = annonce.publiee_le is None
    annonce.statut = StatutAnnonce.PUBLIEE
    annonce.motif = ""
    annonce.publiee_le = horloge.maintenant()
    tracer(session, request, principal, "annonce.publiee", "annonce", annonce.id)
    await session.commit()
    if premiere:  # remise en ligne : personne n'est prévenu deux fois
        await _prevenir(request, session, annonce)
    return _vue_equipe(annonce)


@routeur.post("/equipe/annonces/{annonce_id}/refus", summary="Refuser une proposition")
async def refuser(
    annonce_id: UUID,
    refus: Refus,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AnnonceEquipe:
    annonce = await _trouver(session, annonce_id)
    if annonce.statut != StatutAnnonce.PROPOSEE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette annonce a déjà été traitée")
    annonce.statut = StatutAnnonce.REFUSEE
    annonce.motif = refus.motif
    tracer(session, request, principal, "annonce.refusee", "annonce", annonce.id)
    await session.commit()
    return _vue_equipe(annonce)


@routeur.post("/equipe/annonces/{annonce_id}/retrait", summary="Retirer une annonce du site")
async def retirer(
    annonce_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AnnonceEquipe:
    annonce = await _trouver(session, annonce_id)
    if annonce.statut != StatutAnnonce.PUBLIEE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette annonce n'est pas en ligne")
    annonce.statut = StatutAnnonce.RETIREE
    tracer(session, request, principal, "annonce.retiree", "annonce", annonce.id)
    await session.commit()
    return _vue_equipe(annonce)


@routeur.post("/equipe/annonces/{annonce_id}/pourvue", summary="Marquer une annonce pourvue")
async def marquer_pourvue(
    annonce_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> AnnonceEquipe:
    annonce = await _trouver(session, annonce_id)
    await _pourvoir(session, request, principal, annonce)
    return _vue_equipe(annonce)
