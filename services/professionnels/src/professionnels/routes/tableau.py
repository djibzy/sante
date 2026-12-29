"""Pour l'équipe : ce qui attend, la règle de vérification, les chiffres et les membres qui
cherchent un poste."""

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from professionnels import acces, horloge
from professionnels.config import ROLE_ADMIN_PROFESSIONNELS, ROLE_MODERATEUR
from professionnels.models import (
    Annonce,
    Changement,
    Groupe,
    Message,
    Metier,
    Profil,
    SignalementGroupe,
    StatutAnnonce,
    StatutGroupe,
    StatutProfil,
    TypeAnnonce,
)
from professionnels.routes import EQUIPE, GESTION
from professionnels.routes.annonces import repondre_encore
from professionnels.schemas import (
    Attente,
    Chiffres,
    ChiffresAnnonces,
    Compte,
    Disponible,
    Regle,
)
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/equipe", tags=["équipe"])
VERIFIE = Profil.statut == StatutProfil.VALIDE


async def _compter(session: AsyncSession, *conditions: ColumnElement[bool]) -> int:
    return await session.scalar(select(func.count()).where(*conditions)) or 0


async def _diplomes_en_attente(session: AsyncSession) -> int:
    return await _compter(session, Profil.statut == StatutProfil.EN_ATTENTE) + await _compter(
        session, Changement.statut == StatutProfil.EN_ATTENTE
    )


@routeur.get("/attente", summary="Ce qui attend, pour les onglets")
async def attente(
    principal: Principal = Depends(EQUIPE), session: AsyncSession = Depends(session_db)
) -> Attente:
    vue = Attente()
    if ROLE_MODERATEUR in principal.roles:
        vue.diplomes = await _diplomes_en_attente(session)
        vue.signales = await _compter(session, Message.signale.is_(True))
        signales = await session.scalar(
            select(func.count(func.distinct(SignalementGroupe.message_id)))
        )
        vue.groupes = (signales or 0) + await _compter(
            session, Groupe.statut == StatutGroupe.PROPOSE
        )
    if principal.a_role(ROLE_ADMIN_PROFESSIONNELS):
        vue.annonces = await _compter(session, Annonce.statut == StatutAnnonce.PROPOSEE)
    return vue


@routeur.get("/regle", summary="La règle de vérification écrite par la gestion")
async def regle(
    _: Principal = Depends(EQUIPE), session: AsyncSession = Depends(session_db)
) -> Regle:
    return Regle(texte=(await acces.reglages(session)).regle_verification)


async def _annonces(session: AsyncSession, type_: TypeAnnonce) -> ChiffresAnnonces:
    du_type = Annonce.type == type_
    return ChiffresAnnonces(
        publiees=await _compter(session, du_type, Annonce.publiee_le.is_not(None)),
        en_ligne=await _compter(
            session, du_type, Annonce.statut == StatutAnnonce.PUBLIEE, repondre_encore()
        ),
        pourvues=await _compter(session, du_type, Annonce.statut == StatutAnnonce.POURVUE),
    )


@routeur.get("/chiffres", summary="Combien de membres, par métier et par ville ; les annonces")
async def chiffres(
    _: Principal = Depends(GESTION), session: AsyncSession = Depends(session_db)
) -> Chiffres:
    """Des nombres seulement, sans aucun nom : ils peuvent se montrer à un partenaire."""
    nombre = func.count().label("nombre")
    metiers = await session.execute(
        select(Profil.metier, nombre)
        .where(VERIFIE)
        .group_by(Profil.metier)
        .order_by(nombre.desc(), Profil.metier)
    )
    # « bamako » et « Bamako » sont la même ville.
    ville = func.lower(func.trim(Profil.ville))
    villes = await session.execute(
        select(func.min(func.trim(Profil.ville)), nombre)
        .where(VERIFIE)
        .group_by(ville)
        .order_by(nombre.desc(), ville)
        .limit(30)
    )
    il_y_a_un_mois = horloge.maintenant() - timedelta(days=30)
    return Chiffres(
        membres=await _compter(session, VERIFIE),
        nouveaux_30_jours=await _compter(session, VERIFIE, Profil.cree_le >= il_y_a_un_mois),
        en_attente=await _diplomes_en_attente(session),
        disponibles=await _compter(session, VERIFIE, Profil.disponible_le.is_not(None)),
        par_metier=[Compte(cle=cle, nombre=n) for cle, n in metiers.all()],
        par_ville=[Compte(cle=cle, nombre=n) for cle, n in villes.all()],
        emplois=await _annonces(session, TypeAnnonce.EMPLOI),
        formations=await _annonces(session, TypeAnnonce.FORMATION),
    )


@routeur.get("/disponibles", summary="Les membres qui disent chercher un poste")
async def disponibles(
    q: Annotated[str, Query(max_length=80)] = "",
    metier: Metier | None = None,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> list[Disponible]:
    """Leur contact sert à leur proposer un poste : leur nom ne part chez un employeur qu'avec leur
    accord. `q` : une ville, une spécialité ou un nom."""
    conditions = [VERIFIE, Profil.disponible_le.is_not(None)]
    if metier is not None:
        conditions.append(Profil.metier == metier)
    if cherche := q.strip():
        colonnes = (Profil.ville, Profil.specialite, Profil.nom)
        conditions.append(or_(*(c.icontains(cherche, autoescape=True) for c in colonnes)))
    lignes = await session.scalars(
        select(Profil).where(*conditions).order_by(Profil.disponible_le.desc()).limit(300)
    )
    return [Disponible.model_validate(p) for p in lignes]
