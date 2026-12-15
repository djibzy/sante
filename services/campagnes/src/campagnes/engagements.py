"""Ce qu'un bénévole reçoit et donne en dehors de ses missions : la preuve de sa participation
(attestation) et son avis en fin de campagne.

L'avis ne garde aucune réponse nominative : chaque réponse ajoute un à un total, et une ligne à
part note seulement que ce compte a répondu. Les totaux ne se lisent qu'à partir de cinq
réponses.
"""

from datetime import UTC, timedelta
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
    OuvertureAttestation,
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
    # Les jours de participation : un jour compte une fois, qu'il porte une présence notée ou une
    # publication déclarée (même règle que ci-dessus).
    jours_terrain = await session.scalars(
        select(Affectation.jour)
        .where(
            Affectation.campagne_id == campagne.id,
            Affectation.profil_id == profil.id,
            Affectation.genre == Genre.PHYSIQUE,
            Affectation.statut == StatutMission.REALISEE,
            Affectation.jour.is_not(None),
        )
        .distinct()
    )
    jours_publies = await session.scalars(
        select(ReleveDigital.publie_le)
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
    jours = set(jours_terrain) | {moment.astimezone(UTC).date() for moment in jours_publies}
    return {
        **parts,
        "publications": publications,
        "jours": len(jours),
        "attestable": bool(publications or any(p["missions"] for p in parts.values())),
    }


def duree(campagne: Campagne) -> int | None:
    """Le nombre de jours de la campagne, du premier au dernier inclus ; vide sans ses dates."""
    if campagne.debut_le is None or campagne.fin_le is None:
        return None
    return (campagne.fin_le - campagne.debut_le).days + 1


def _jours(nombre: int) -> str:
    return f"{nombre} jour" + ("s" if nombre > 1 else "")


def progression(
    campagne: Campagne, participation: dict[str, Any], points: int, points_cumules: int
) -> dict[str, Any]:
    """Où en est le bénévole vers son attestation, et le mot qui l'encourage à aller au bout.

    L'attestation se débloque à `attestation_jours_requis` jours de participation (au moins une
    mission tenue ou une publication déclarée), puis s'ouvre au téléchargement selon la règle de
    la campagne : dès le seuil, à la fin de la campagne, ou quand la coordination l'ouvre."""
    faits = participation["jours"] if participation["attestable"] else 0
    requis = campagne.attestation_jours_requis
    total = duree(campagne)
    seuil_atteint = participation["attestable"] and faits >= requis
    ouverture = OuvertureAttestation(campagne.attestation_ouverture)
    finie = terminee(campagne)
    if ouverture == OuvertureAttestation.FIN:
        ouverte = finie
    elif ouverture == OuvertureAttestation.MANUELLE:
        ouverte = campagne.attestation_ouverte_le is not None
    else:
        ouverte = True
    priorite = (
        "Chaque jour tenu vous donne des points : les bénévoles qui ont le plus de points sont "
        "prioritaires sur les campagnes rémunérées organisées par l'organisation ou ses "
        "partenaires."
    )
    if not seuil_atteint:
        reste = requis - faits
        if finie:
            message = (
                f"Votre attestation demandait {_jours(requis)} de participation ; vous en avez "
                f"{_jours(faits)}. Ce sera pour la prochaine campagne : on compte sur vous !"
            )
        elif requis == 1:
            message = (
                "Votre attestation se débloque après une première mission tenue ou une première "
                "publication déclarée. Lancez-vous !"
            )
        else:
            message = (
                f"Encore {_jours(reste)} de participation pour débloquer votre attestation "
                f"({faits} sur {requis}). Courage, vous y êtes presque !"
                if faits and reste <= max(2, requis // 4)
                else f"Encore {_jours(reste)} de participation pour débloquer votre attestation "
                f"({faits} sur {requis}). Chaque mission tenue vous en rapproche."
            )
    elif not ouverte:
        quand = (
            "à la fin de la campagne"
            if ouverture == OuvertureAttestation.FIN
            else "dès que la coordination ouvrira les téléchargements"
        )
        message = (
            f"Bravo, vous avez atteint le seuil : votre attestation sera téléchargeable {quand}. "
            "Continuez d'ici là : chaque jour de plus figure sur votre attestation."
        )
    elif total is not None and faits < total and not finie:
        message = (
            f"Votre attestation est débloquée. Allez jusqu'au bout de la campagne : vous avez "
            f"{_jours(faits)} sur {total}, et chaque jour de plus figure sur votre attestation."
        )
    elif total is not None and faits >= total:
        message = "Bravo : vous avez participé à chaque jour de la campagne. Merci !"
    else:
        message = "Votre attestation est prête. Merci pour votre engagement."
    return {
        "jours_faits": faits,
        "jours_requis": requis,
        "jours_campagne": total,
        "seuil_atteint": seuil_atteint,
        "ouverte": ouverte,
        "telechargeable": seuil_atteint and ouverte,
        "ouverture": ouverture.value,
        "message": message,
        "priorite": priorite,
        "points": points,
        "points_cumules": points_cumules,
    }


def refus(progression_: dict[str, Any]) -> str:
    """Pourquoi l'attestation ne se télécharge pas encore."""
    if not progression_["seuil_atteint"]:
        requis = progression_["jours_requis"]
        if requis == 1:
            return (
                "L'attestation se télécharge après une première mission tenue ou une première "
                "publication déclarée."
            )
        return (
            f"L'attestation se débloque à {_jours(requis)} de participation : "
            f"{progression_['jours_faits']} pour le moment."
        )
    if progression_["ouverture"] == OuvertureAttestation.FIN:
        return "L'attestation se télécharge à la fin de la campagne."
    return "Les téléchargements de l'attestation ne sont pas encore ouverts par la coordination."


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
