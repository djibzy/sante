"""Les événements ouverts au public : webinaires, exposés, lives, en deux espaces, sensibilisation
et formation. Tout le monde lit le programme ; un compte Yasal suffit pour s'inscrire.

Un événement se cadre dans une campagne : il ne s'annonce que lorsqu'elle est prête, donc quand sa
direction et son relecteur ont donné leur accord."""

from collections.abc import Sequence
from datetime import timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import ColumnElement, and_, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, horloge, vues
from campagnes.acces import Contexte
from campagnes.comptages import decomposer
from campagnes.models import Campagne, Evenement, InscriptionEvenement
from campagnes.referentiel import (
    LIBELLES_ESPACE_EVENEMENT,
    LIBELLES_GENRE_EVENEMENT,
    Cycle,
    StatutEvenement,
)
from campagnes.routes import PILOTE, conflit, introuvable, invalide
from campagnes.schemas import EvenementEntree
from socle.db import session_db
from socle.ids import uuid7
from socle.limites import LimiteDebit, LimiteParCompte

routeur = APIRouter(prefix="/api/v1", tags=["événements"])
INCONNU = "Événement inconnu"
# Un an de programme passé : assez pour revoir un exposé, sans tout l'historique.
PASSES = timedelta(days=365)
EVENEMENTS_MAX = 200
INSCRITS_MAX = 10_000


def _annonce() -> ColumnElement[bool]:
    """Ce que tout le monde lit : un événement annoncé, d'une campagne sortie du brouillon."""
    return and_(Evenement.statut != StatutEvenement.BROUILLON, Campagne.cycle != Cycle.BROUILLON)


def _inscrits() -> Any:
    return (
        select(func.count())
        .select_from(InscriptionEvenement)
        .where(InscriptionEvenement.evenement_id == Evenement.id)
        .correlate(Evenement)
        .scalar_subquery()
    )


def _ordre(evenement: dict[str, Any]) -> tuple[bool, int, str]:
    """À venir d'abord, du plus proche au plus lointain ; puis le passé, le plus récent en tête."""
    passe = evenement["etat"] == "passe" or evenement["jour"] < horloge.aujourd_hui()
    rang = evenement["jour"].toordinal()
    return passe, -rang if passe else rang, evenement["titre"]


# --- Tout le monde ----------------------------------------------------------------------------


@routeur.get(
    "/evenements",
    summary="Le programme des événements (ouvert à tous, sans compte)",
    dependencies=[Depends(LimiteDebit("evenements", nombre=120, secondes=600))],
)
async def programme(session: AsyncSession = Depends(session_db)) -> dict[str, Any]:
    lignes = await session.execute(
        select(Evenement, Campagne, _inscrits())
        .join(Campagne, Campagne.id == Evenement.campagne_id)
        .where(_annonce(), Evenement.jour >= horloge.aujourd_hui() - PASSES)
        .order_by(Evenement.jour.desc(), Evenement.id)
        .limit(EVENEMENTS_MAX)
    )
    return {
        "evenements": sorted((vues.evenement(e, c, n) for e, c, n in lignes), key=_ordre),
        "espaces": [{"cle": k, "libelle": v} for k, v in LIBELLES_ESPACE_EVENEMENT.items()],
        "genres": [{"cle": k, "libelle": v} for k, v in LIBELLES_GENRE_EVENEMENT.items()],
    }


@routeur.get("/moi/evenements", summary="Les événements où je suis inscrit, avec leur lien")
async def mes_evenements(
    ctx: Contexte = Depends(acces.contexte_sans_exigence),
    session: AsyncSession = Depends(session_db),
) -> list[dict[str, Any]]:
    lignes = await session.execute(
        select(Evenement, Campagne, _inscrits())
        .join(Campagne, Campagne.id == Evenement.campagne_id)
        .join(InscriptionEvenement, InscriptionEvenement.evenement_id == Evenement.id)
        .where(_annonce(), InscriptionEvenement.compte_id == ctx.compte_id)
    )
    return sorted((vues.evenement(e, c, n, inscrit=True) for e, c, n in lignes), key=_ordre)


@routeur.post(
    "/moi/evenements/{evenement_id}/inscription",
    summary="M'inscrire à un événement",
    dependencies=[Depends(LimiteParCompte("evenements", nombre=60, secondes=600))],
)
async def s_inscrire(
    evenement_id: UUID,
    request: Request,
    ctx: Contexte = Depends(acces.contexte_sans_exigence),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    # Le verrou tient les places : deux personnes ne prennent pas la dernière ensemble.
    ligne = (
        await session.execute(
            select(Evenement, Campagne)
            .join(Campagne, Campagne.id == Evenement.campagne_id)
            .where(Evenement.id == evenement_id, _annonce())
            .with_for_update(of=Evenement)
        )
    ).one_or_none()
    if ligne is None:
        raise introuvable(INCONNU)
    evenement, campagne = ligne
    inscrits = await _compter(session, evenement.id)
    deja = await session.scalar(
        select(InscriptionEvenement.id).where(
            InscriptionEvenement.evenement_id == evenement.id,
            InscriptionEvenement.compte_id == ctx.compte_id,
        )
    )
    if deja is None:
        etat = vues.evenement(evenement, campagne, inscrits)["etat"]
        if etat != "ouvert":
            raise conflit(
                "Il n'y a plus de place."
                if etat == "complet"
                else "Les inscriptions à cet événement sont fermées."
            )
        await session.execute(
            insert(InscriptionEvenement)
            .values(
                id=uuid7(), evenement_id=evenement.id, compte_id=ctx.compte_id, nom=ctx.nom[:120]
            )
            .on_conflict_do_nothing()
        )
        acces.tracer(session, ctx, request, "evenement.inscription", "evenement", evenement.id)
        inscrits += 1
        await session.commit()
    return vues.evenement(evenement, campagne, inscrits, inscrit=True)


@routeur.delete(
    "/moi/evenements/{evenement_id}/inscription",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer mon inscription",
)
async def se_desinscrire(
    evenement_id: UUID,
    request: Request,
    ctx: Contexte = Depends(acces.contexte_sans_exigence),
    session: AsyncSession = Depends(session_db),
) -> None:
    inscription = await session.scalar(
        select(InscriptionEvenement).where(
            InscriptionEvenement.evenement_id == evenement_id,
            InscriptionEvenement.compte_id == ctx.compte_id,
        )
    )
    if inscription is not None:
        await session.delete(inscription)
        acces.tracer(session, ctx, request, "evenement.desinscription", "evenement", evenement_id)
        await session.commit()


# --- La direction -----------------------------------------------------------------------------


async def _compter(session: AsyncSession, evenement_id: UUID) -> int:
    nombre = await session.scalar(
        select(func.count())
        .select_from(InscriptionEvenement)
        .where(InscriptionEvenement.evenement_id == evenement_id)
    )
    return nombre or 0


async def _evenement(
    session: AsyncSession, ctx: Contexte, evenement_id: UUID, *, verrou: bool = False
) -> tuple[Evenement, Campagne]:
    evenement = await session.get(Evenement, evenement_id, with_for_update=verrou)
    if evenement is None or not ctx.couvre(evenement.campagne_id):
        raise introuvable(INCONNU)
    return evenement, await acces.campagne_par_id(session, ctx, evenement.campagne_id)


def _remplir(evenement: Evenement, donnees: EvenementEntree, campagne: Campagne) -> None:
    if donnees.heure_debut and donnees.heure_fin and donnees.heure_fin <= donnees.heure_debut:
        raise invalide("L'heure de fin précède l'heure de début.")
    if donnees.statut != StatutEvenement.BROUILLON and campagne.cycle == Cycle.BROUILLON:
        raise conflit(
            "Déclarez d'abord la campagne prête (Cadrage) : l'événement s'annoncera ensuite."
        )
    if donnees.statut == StatutEvenement.TENU and donnees.jour > horloge.aujourd_hui():
        raise invalide("Cet événement n'a pas encore eu lieu.")
    if donnees.statut == StatutEvenement.ANNONCE and not (donnees.lieu or donnees.lien):
        raise invalide("Pour l'annoncer, donnez un lieu ou un lien.")
    exclus = {"revision_attendue", "participants"}
    for champ, valeur in donnees.model_dump(exclude=exclus).items():
        setattr(evenement, champ, valeur)
    evenement.participants, evenement.participants_petit = decomposer(donnees.participants)


@routeur.get("/campagnes/{reference}/evenements", summary="Les événements de la campagne")
async def lister(
    reference: str,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> list[dict[str, Any]]:
    campagne = await acces.campagne(session, ctx, reference)
    lignes: Sequence[Any] = (
        await session.execute(
            select(Evenement, _inscrits())
            .where(Evenement.campagne_id == campagne.id)
            .order_by(Evenement.jour.desc(), Evenement.id)
        )
    ).all()
    return sorted((vues.evenement_de_l_equipe(e, campagne, n) for e, n in lignes), key=_ordre)


@routeur.post(
    "/campagnes/{reference}/evenements",
    status_code=status.HTTP_201_CREATED,
    summary="Préparer un événement",
)
async def creer(
    reference: str,
    donnees: EvenementEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.ouverte(campagne)
    nombre = await session.scalar(
        select(func.count()).select_from(Evenement).where(Evenement.campagne_id == campagne.id)
    )
    if (nombre or 0) >= EVENEMENTS_MAX:
        raise conflit(f"{EVENEMENTS_MAX} événements au plus par campagne.")
    evenement = Evenement(campagne_id=campagne.id)
    _remplir(evenement, donnees, campagne)
    session.add(evenement)
    await session.flush()
    acces.tracer(session, ctx, request, "evenement.cree", "evenement", evenement.id)
    await session.commit()
    return vues.evenement_de_l_equipe(evenement, campagne, 0)


@routeur.patch("/evenements/{evenement_id}", summary="Corriger, annoncer ou clore un événement")
async def modifier(
    evenement_id: UUID,
    donnees: EvenementEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    evenement, campagne = await _evenement(session, ctx, evenement_id, verrou=True)
    # Le compte rendu et la rediffusion arrivent parfois une fois la campagne close.
    acces.evaluable(campagne)
    acces.verifier_revision(evenement, donnees.revision_attendue)
    _remplir(evenement, donnees, campagne)
    evenement.revision += 1
    acces.tracer(
        session, ctx, request, "evenement.modifie", "evenement", evenement.id,
        {"statut": evenement.statut},
    )  # fmt: skip
    await session.commit()
    return vues.evenement_de_l_equipe(evenement, campagne, await _compter(session, evenement.id))


@routeur.delete(
    "/evenements/{evenement_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un événement sans inscrit",
)
async def supprimer(
    evenement_id: UUID,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> None:
    evenement, campagne = await _evenement(session, ctx, evenement_id, verrou=True)
    acces.ouverte(campagne)
    if await _compter(session, evenement.id):
        raise conflit("Des personnes sont inscrites : annulez l'événement, elles le verront.")
    acces.tracer(session, ctx, request, "evenement.supprime", "evenement", evenement.id)
    await session.delete(evenement)
    await session.commit()


@routeur.get("/evenements/{evenement_id}/inscrits", summary="Les noms des personnes inscrites")
async def inscrits(
    evenement_id: UUID,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> list[str]:
    evenement, _ = await _evenement(session, ctx, evenement_id)
    return list(
        await session.scalars(
            select(InscriptionEvenement.nom)
            .where(InscriptionEvenement.evenement_id == evenement.id)
            .order_by(InscriptionEvenement.nom, InscriptionEvenement.id)
            .limit(INSCRITS_MAX)
        )
    )
