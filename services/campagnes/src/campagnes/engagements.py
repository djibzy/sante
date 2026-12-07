"""Ce qu'un bénévole reçoit et donne en dehors de ses missions : la preuve de sa participation
(attestation) et son avis en fin de campagne.

L'avis ne garde aucune réponse nominative : chaque réponse ajoute un à un total, et une ligne à
part note seulement que ce compte a répondu. Les totaux ne se lisent qu'à partir de cinq
réponses.
"""

from datetime import timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import horloge
from campagnes.acces import Contexte
from campagnes.comptages import PETIT, SEUIL
from campagnes.models import (
    Activite,
    Affectation,
    AvisDonne,
    AvisTotal,
    Campagne,
    Profil,
    ReleveDigital,
)
from campagnes.referentiel import (
    FERMEES,
    LIBELLES_AVIS,
    NOTES_AVIS,
    Cycle,
    Genre,
    NatureActivite,
    QuestionAvis,
    StatutMission,
    StatutReleve,
)
from campagnes.schemas import AvisEntree

# L'avis s'ouvre la dernière semaine de la campagne et le reste jusqu'à l'effacement.
OUVERTURE_AVIS = timedelta(days=7)
FAVORABLES = (3, 4)


async def participation(
    session: AsyncSession, campagne: Campagne, profil: Profil
) -> dict[str, Any]:
    """Ce que la coordination a consigné pour ce bénévole dans cette campagne : des nombres."""
    parts: dict[str, dict[str, Any]] = {
        nature.value: {"missions": 0, "heures": 0.0, "dernier_jour": None}
        for nature in NatureActivite
    }
    lignes = await session.execute(
        select(
            Activite.nature,
            func.count(),
            func.coalesce(func.sum(Affectation.heures), 0),
            func.max(Affectation.jour),
        )
        .join(Activite, Activite.id == Affectation.activite_id)
        .where(
            Affectation.campagne_id == campagne.id,
            Affectation.profil_id == profil.id,
            Affectation.genre == Genre.PHYSIQUE,
            Affectation.statut == StatutMission.REALISEE,
        )
        .group_by(Activite.nature)
    )
    for nature, nombre, heures, dernier in lignes:
        parts[nature] = {"missions": nombre, "heures": float(heures or 0), "dernier_jour": dernier}
    # Une publication compte dès qu'elle est déclarée, sauf si la relecture l'a écartée sans
    # en avoir jamais retenu une version : la même règle que dans les totaux du bilan.
    publications = (
        await session.scalar(
            select(func.count())
            .select_from(ReleveDigital)
            .join(Affectation, Affectation.id == ReleveDigital.affectation_id)
            .where(
                ReleveDigital.campagne_id == campagne.id,
                Affectation.profil_id == profil.id,
                or_(
                    ReleveDigital.statut != StatutReleve.REJETE,
                    ReleveDigital.approuve.is_not(None),
                ),
            )
        )
        or 0
    )
    return {
        **parts,
        "publications": publications,
        "attestable": bool(publications or any(p["missions"] for p in parts.values())),
    }


def terminee(campagne: Campagne) -> bool:
    """La campagne est-elle finie (clôturée, archivée, ou passé son dernier jour) ?"""
    if campagne.cycle in FERMEES:
        return True
    return bool(campagne.fin_le and horloge.aujourd_hui() > campagne.fin_le)


def avis_ouvert(campagne: Campagne) -> bool:
    """La campagne reçoit-elle les avis de ses bénévoles ?"""
    if campagne.nominatif_efface_le is not None or campagne.cycle == Cycle.ARCHIVEE:
        return False
    if campagne.cycle == Cycle.CLOTUREE:
        return True
    return bool(
        campagne.cycle == Cycle.EN_COURS
        and campagne.fin_le
        and horloge.aujourd_hui() >= campagne.fin_le - OUVERTURE_AVIS
    )


async def a_repondu(session: AsyncSession, ctx: Contexte, campagne: Campagne) -> bool:
    return bool(
        await session.scalar(
            select(AvisDonne.id).where(
                AvisDonne.campagne_id == campagne.id, AvisDonne.compte_id == ctx.compte_id
            )
        )
    )


async def donner_avis(
    session: AsyncSession, ctx: Contexte, campagne: Campagne, donnees: AvisEntree
) -> None:
    """Ajoute les quatre réponses aux totaux. L'appelant a vérifié que ce compte n'avait pas
    encore répondu ; la contrainte d'unicité le garantit si deux envois se croisent."""
    session.add(AvisDonne(campagne_id=campagne.id, compte_id=ctx.compte_id))
    for question in QuestionAvis:
        ajout = insert(AvisTotal).values(
            campagne_id=campagne.id,
            question=question.value,
            note=getattr(donnees, question.value),
            nombre=1,
        )
        await session.execute(
            ajout.on_conflict_do_update(
                index_elements=[AvisTotal.campagne_id, AvisTotal.question, AvisTotal.note],
                set_={"nombre": AvisTotal.nombre + 1},
            )
        )


def questions() -> list[dict[str, str]]:
    return [{"cle": q.value, "libelle": LIBELLES_AVIS[q]} for q in QuestionAvis]


def notes() -> list[dict[str, Any]]:
    return [{"note": note, "libelle": libelle} for note, libelle in NOTES_AVIS.items()]


async def avis(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    """Les avis reçus, en totaux. En dessous de cinq réponses, rien n'est détaillé : une
    réponse pourrait désigner quelqu'un."""
    totaux: dict[str, dict[int, int]] = {q.value: {} for q in QuestionAvis}
    for question, note, nombre in await session.execute(
        select(AvisTotal.question, AvisTotal.note, AvisTotal.nombre).where(
            AvisTotal.campagne_id == campagne.id
        )
    ):
        if question in totaux:
            totaux[question][note] = nombre
    reponses = sum(totaux[QuestionAvis.CLARTE].values())
    if reponses < SEUIL:
        return {
            "reponses": None,
            "affichage": PETIT if reponses else "Aucun avis reçu",
            "questions": [],
        }
    return {
        "reponses": reponses,
        "affichage": str(reponses),
        "questions": [
            {
                "cle": question.value,
                "libelle": LIBELLES_AVIS[question],
                # Part des réponses « Plutôt oui » et « Tout à fait », en pourcentage.
                "favorables": round(
                    100 * sum(totaux[question].get(n, 0) for n in FAVORABLES) / reponses
                ),
            }
            for question in QuestionAvis
        ],
    }
