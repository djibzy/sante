"""Les rapports publics : ce qui s'est passé dans une campagne, écrit pour servir à d'autres.

La direction écrit et publie ; les chiffres viennent du bilan et se figent ce jour-là. Aucun nom de
bénévole, aucune petite quantité, aucun budget n'y entre."""

from typing import Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, bilans, horloge, vues
from campagnes.acces import Contexte
from campagnes.comptages import PETIT, SEUIL, Cumul, composer
from campagnes.models import Campagne, Evenement, RapportPublic, Structure
from campagnes.referentiel import Cycle, StatutEvenement
from campagnes.routes import PILOTE, conflit, introuvable, invalide, parametres
from campagnes.schemas import RapportEntree
from socle.db import session_db
from socle.limites import LimiteDebit

routeur = APIRouter(prefix="/api/v1", tags=["rapports publics"])
RAPPORTS_MAX = 200


async def chiffres(session: AsyncSession, campagne: Campagne) -> list[dict[str, str]]:
    """Les totaux qui se montrent à tous. Ce qui n'a pas été mesuré, ou vaut zéro, n'y est pas."""
    bilan = await bilans.lire(session, campagne)
    evenements = list(
        await session.scalars(
            select(Evenement).where(
                Evenement.campagne_id == campagne.id, Evenement.statut == StatutEvenement.TENU
            )
        )
    )
    venus = Cumul()
    for e in evenements:
        venus.ajouter(composer(e.participants, e.participants_petit))
    benevoles = bilan["benevoles_mobilises"]
    lignes: list[tuple[str, int | str | None]] = [
        ("Séances sur le terrain", bilan["activites"]["realisees"]),
        ("Participations sur le terrain", _total(bilan["activites"]["participations_observees"])),
        ("Formations tenues", (bilan["formations"] or {}).get("realisees")),
        ("Événements tenus", len(evenements)),
        ("Participations aux événements", _total(venus.vue())),
        ("Bénévoles mobilisés", PETIT if 0 < benevoles < SEUIL else benevoles),
        ("Textes publiés", (bilan["contenus"] or {}).get("publies")),
    ]
    return [{"libelle": nom, "valeur": str(valeur)} for nom, valeur in lignes if valeur]


def _total(cumul: dict[str, Any]) -> str | None:
    """Un total exact, ou « au moins » ce qui est sûr."""
    if cumul["exact"]:
        return str(cumul["valeur"]) if cumul["valeur"] else None
    if cumul["minimum_connu"]:
        return f"au moins {cumul['minimum_connu']}"
    return PETIT if cumul["petits"] == 1 and cumul["parts"] == 1 else None


# --- Tout le monde ----------------------------------------------------------------------------


@routeur.get(
    "/rapports",
    summary="Les rapports publiés (ouvert à tous, sans compte)",
    dependencies=[Depends(LimiteDebit("rapports", nombre=120, secondes=600))],
)
async def lister(
    request: Request, session: AsyncSession = Depends(session_db)
) -> list[dict[str, Any]]:
    lignes = await session.execute(
        select(RapportPublic, Campagne, Structure.nom)
        .join(Campagne, Campagne.id == RapportPublic.campagne_id)
        .outerjoin(Structure, Structure.id == Campagne.structure_id)
        .where(RapportPublic.publie_le.is_not(None))
        .order_by(RapportPublic.publie_le.desc(), RapportPublic.id.desc())
        .limit(RAPPORTS_MAX)
    )
    service = parametres(request).nom_service
    return [vues.rapport_public(r, c, nom or service) for r, c, nom in lignes]


@routeur.get(
    "/rapports/{reference}",
    summary="Un rapport publié, et les événements de sa campagne",
    dependencies=[Depends(LimiteDebit("rapports", nombre=120, secondes=600))],
)
async def lire(
    reference: str, request: Request, session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    ligne = (
        await session.execute(
            select(RapportPublic, Campagne, Structure.nom)
            .join(Campagne, Campagne.id == RapportPublic.campagne_id)
            .outerjoin(Structure, Structure.id == Campagne.structure_id)
            .where(Campagne.numero == acces.numero(reference), RapportPublic.publie_le.is_not(None))
        )
    ).one_or_none()
    if ligne is None:
        raise introuvable("Rapport inconnu")
    rapport, campagne, nom = ligne
    evenements = await session.scalars(
        select(Evenement)
        .where(Evenement.campagne_id == campagne.id, Evenement.statut == StatutEvenement.TENU)
        .order_by(Evenement.jour, Evenement.id)
    )
    return {
        **vues.rapport_public(rapport, campagne, nom or parametres(request).nom_service),
        "evenements": [vues.evenement(e, campagne, 0) for e in evenements],
    }


# --- La direction -----------------------------------------------------------------------------


async def _rapport(session: AsyncSession, campagne: Campagne) -> RapportPublic | None:
    rapport: RapportPublic | None = await session.scalar(
        select(RapportPublic).where(RapportPublic.campagne_id == campagne.id)
    )
    return rapport


async def _pour_la_direction(
    session: AsyncSession, campagne: Campagne, rapport: RapportPublic | None
) -> dict[str, Any]:
    return {
        "titre": rapport.titre if rapport else campagne.nom,
        "recit": rapport.recit if rapport else "",
        "appris": rapport.appris if rapport else campagne.lecons,
        "reutiliser": rapport.reutiliser if rapport else "",
        "publie_le": rapport.publie_le if rapport else None,
        "revision": rapport.revision if rapport else None,
        "chiffres": await chiffres(session, campagne),
    }


@routeur.get("/campagnes/{reference}/rapport-public", summary="Le rapport à publier")
async def preparer(
    reference: str,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    return await _pour_la_direction(session, campagne, await _rapport(session, campagne))


@routeur.put("/campagnes/{reference}/rapport-public", summary="Écrire, publier ou retirer")
async def enregistrer(
    reference: str,
    donnees: RapportEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    rapport = await _rapport(session, campagne)
    if rapport is None:
        rapport = RapportPublic(campagne_id=campagne.id, revision=0)
        session.add(rapport)
    else:
        acces.verifier_revision(rapport, donnees.revision_attendue)
    if donnees.publier:
        if campagne.cycle in (Cycle.BROUILLON, Cycle.PRET):
            raise conflit("La campagne n'a pas commencé : son rapport se publiera ensuite.")
        if not donnees.recit:
            raise invalide("Racontez ce qui s'est passé avant de publier.")
    for champ, valeur in donnees.model_dump(exclude={"publier", "revision_attendue"}).items():
        setattr(rapport, champ, valeur)
    avant = rapport.publie_le
    action = "rapport.enregistre"
    if donnees.publier:
        rapport.publie_le = avant or horloge.aujourd_hui()
        rapport.chiffres = await chiffres(session, campagne)
        action = "rapport.publie"
    elif avant:
        rapport.publie_le = None
        action = "rapport.depublie"
    rapport.revision += 1
    acces.tracer(session, ctx, request, action, "campagne", campagne.reference)
    await session.commit()
    return await _pour_la_direction(session, campagne, rapport)
