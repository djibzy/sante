"""Le pilotage d'une campagne : plan d'action, risques, évaluation finale, point du jour.

La direction (ou le propriétaire) écrit ; le responsable des bénévoles lit le plan, où des
actions lui reviennent. Rien ici ne désigne un bénévole.
"""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, droits, horloge, journees, pilotage, vues
from campagnes.acces import Contexte
from campagnes.models import Action, Campagne, Risque
from campagnes.referentiel import (
    LIBELLES_ACTION,
    LIBELLES_GRAVITE,
    LIBELLES_PHASE,
    LIBELLES_RISQUE,
    Cycle,
    Gravite,
    Phase,
    StatutAction,
    StatutRisque,
)
from campagnes.routes import COORDINATEUR, PILOTE, conflit, introuvable, invalide, parametres
from campagnes.schemas import (
    AVERTISSEMENT,
    ActionEntree,
    EvaluationEntree,
    JourneeRetenue,
    RisqueEntree,
)
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["pilotage"])
SANS_CONTENU = status.HTTP_204_NO_CONTENT
# Une action attend au plus une autre ; on ne remonte pas la chaîne plus loin que ce nombre.
CHAINE = 60


@routeur.get("/reference/journees", summary="Répertoire des journées mondiales de la santé")
async def journees_mondiales(
    ctx: Contexte = Depends(COORDINATEUR), session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    return await journees.repertoire(session, ctx, horloge.aujourd_hui())


@routeur.put(
    "/reference/journees/{cle}/retenue",
    status_code=SANS_CONTENU,
    summary="Retenir une journée mondiale pour l'équipe, ou l'écarter",
)
async def retenir_une_journee(
    cle: str,
    donnees: JourneeRetenue,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> None:
    if not ctx.toutes_campagnes:
        raise acces.refuser("Retenir une journée demande un accès à toutes les campagnes.")
    if cle not in journees.PAR_CLE:
        raise introuvable("Journée inconnue")
    if await journees.retenir(session, cle, donnees.retenue):
        action = "journee.retenue" if donnees.retenue else "journee.ecartee"
        acces.tracer(session, ctx, request, action, "journee", cle)
    await session.commit()


@routeur.get("/campagnes/{reference}/pilotage", summary="Le point du jour : ce qui attend")
async def point_du_jour(
    reference: str,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    point = await pilotage.a_traiter(session, campagne)
    # Chacun ne reçoit que ce que ses espaces traitent.
    return {
        ligne: valeur
        for ligne, valeur in point.items()
        if any(ctx.ouvre(e) for e in droits.LIGNES_DU_JOUR[ligne])
    }


@routeur.put("/campagnes/{reference}/evaluation", summary="Consigner les leçons et les suites")
async def evaluer(
    reference: str,
    donnees: EvaluationEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """L'évaluation s'écrit pendant la campagne ou après sa clôture, jusqu'à l'archivage."""
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.verifier_revision(campagne, donnees.revision_attendue)
    if campagne.cycle not in (Cycle.EN_COURS, Cycle.EN_PAUSE, Cycle.CLOTUREE):
        raise conflit("L'évaluation s'écrit pendant la campagne ou après sa clôture.")
    campagne.lecons, campagne.suites = donnees.lecons, donnees.suites
    campagne.evaluee_le = horloge.maintenant()
    campagne.revision += 1
    acces.tracer(session, ctx, request, "campagne.evaluee", "campagne", campagne.reference)
    await session.commit()
    return {
        "lecons": campagne.lecons,
        "suites": campagne.suites,
        "evaluee_le": campagne.evaluee_le,
        "revision": campagne.revision,
    }


# --- Plan d'action --------------------------------------------------------------------------------


async def _actions(session: AsyncSession, campagne: Campagne) -> list[Action]:
    return list(
        await session.scalars(
            select(Action)
            .where(Action.campagne_id == campagne.id)
            .order_by(Action.position, Action.id)
        )
    )


def _plan(actions: list[Action]) -> dict[str, Any]:
    titres = {a.id: a.titre for a in actions}
    return {
        "actions": [vues.action(a, titres) for a in actions],
        "phases": [{"cle": p.value, "libelle": LIBELLES_PHASE[p]} for p in Phase],
        "statuts": [{"cle": s.value, "libelle": LIBELLES_ACTION[s]} for s in StatutAction],
        "avertissement": AVERTISSEMENT,
    }


async def _controler_action(
    session: AsyncSession, campagne: Campagne, action: Action, donnees: ActionEntree
) -> None:
    if donnees.statut == StatutAction.FAITE and not donnees.preuve:
        raise invalide(
            "Une action faite cite sa preuve : un compte rendu, un document, une date de réunion."
        )
    if donnees.statut == StatutAction.BLOQUEE and not donnees.blocage:
        raise invalide("Dites en quelques mots ce qui bloque cette action.")
    if donnees.depend_de is None:
        return
    # L'action attendue est de la même campagne, et la chaîne ne revient pas sur elle-même.
    suivante: UUID | None = donnees.depend_de
    for _ in range(CHAINE):
        if suivante is None:
            return
        if suivante == action.id:
            raise invalide("Une action ne peut pas s'attendre elle-même, même par détour.")
        attendue = await session.get(Action, suivante)
        if attendue is None or attendue.campagne_id != campagne.id:
            raise invalide("L'action attendue doit appartenir au plan de cette campagne.")
        suivante = attendue.depend_de
    raise invalide("La chaîne des actions qui s'attendent est trop longue.")


def _remplir_action(action: Action, donnees: ActionEntree) -> None:
    for champ in (
        "titre", "phase", "responsable", "echeance", "statut", "depend_de", "preuve", "blocage",
    ):  # fmt: skip
        setattr(action, champ, getattr(donnees, champ))


@routeur.get("/campagnes/{reference}/actions", summary="Le plan d'action de la campagne")
async def lire_le_plan(
    reference: str,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    return _plan(await _actions(session, campagne))


@routeur.post(
    "/campagnes/{reference}/actions",
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter une action au plan",
)
async def creer_une_action(
    reference: str,
    donnees: ActionEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.evaluable(campagne)
    nombre, derniere = (
        await session.execute(
            select(func.count(), func.coalesce(func.max(Action.position), 0)).where(
                Action.campagne_id == campagne.id
            )
        )
    ).one()
    if nombre >= parametres(request).actions_max_par_campagne:
        raise conflit("Ce plan a atteint son nombre maximal d'actions.")
    action = Action(campagne_id=campagne.id, position=derniere + 1)
    await _controler_action(session, campagne, action, donnees)
    _remplir_action(action, donnees)
    session.add(action)
    await session.flush()
    acces.tracer(
        session, ctx, request, "action.creee", "action", action.id, {"campagne": reference}
    )
    await session.commit()
    return vues.action(action, {a.id: a.titre for a in await _actions(session, campagne)})


@routeur.post(
    "/campagnes/{reference}/actions/plan-type",
    status_code=status.HTTP_201_CREATED,
    summary="Proposer un plan d'action type, à corriger",
)
async def proposer_un_plan(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.ouverte(campagne)
    if await session.scalar(select(Action.id).where(Action.campagne_id == campagne.id).limit(1)):
        raise conflit("Ce plan a déjà des actions : le plan type se propose sur un plan vide.")
    actions = await pilotage.proposer_le_plan(session, campagne)
    acces.tracer(
        session, ctx, request, "action.plan_type", "campagne", campagne.reference,
        {"actions": len(actions)},
    )  # fmt: skip
    await session.commit()
    return _plan(actions)


async def _action(session: AsyncSession, ctx: Contexte, action_id: UUID) -> tuple[Action, Campagne]:
    action = await session.get(Action, action_id, with_for_update=True)
    if action is None or not ctx.couvre(action.campagne_id):
        raise introuvable("Action inconnue")
    return action, await acces.campagne_par_id(session, ctx, action.campagne_id)


@routeur.patch("/actions/{action_id}", summary="Corriger une action, noter son avancement")
async def modifier_une_action(
    action_id: UUID,
    donnees: ActionEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    action, campagne = await _action(session, ctx, action_id)
    acces.verifier_revision(action, donnees.revision_attendue)
    acces.evaluable(campagne)
    await _controler_action(session, campagne, action, donnees)
    avant = action.statut
    _remplir_action(action, donnees)
    action.revision += 1
    details = {"campagne": campagne.reference}
    if avant != action.statut:
        details["statut"] = action.statut
    acces.tracer(session, ctx, request, "action.modifiee", "action", action.id, details)
    await session.commit()
    return vues.action(action, {a.id: a.titre for a in await _actions(session, campagne)})


@routeur.delete("/actions/{action_id}", status_code=SANS_CONTENU, summary="Retirer une action")
async def supprimer_une_action(
    action_id: UUID,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> None:
    action, campagne = await _action(session, ctx, action_id)
    acces.evaluable(campagne)
    if action.statut == StatutAction.FAITE:
        raise conflit("Une action faite reste au plan, avec sa preuve : elle ne se retire pas.")
    acces.tracer(
        session, ctx, request, "action.supprimee", "action", action.id,
        {"campagne": campagne.reference},
    )  # fmt: skip
    await session.delete(action)
    await session.commit()


# --- Risques --------------------------------------------------------------------------------------


@routeur.get(
    "/campagnes/{reference}/risques", summary="Les risques de la campagne et leurs parades"
)
async def lister_les_risques(
    reference: str,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    risques = await session.scalars(
        select(Risque).where(Risque.campagne_id == campagne.id).order_by(Risque.id)
    )
    return {
        "risques": [vues.risque(r) for r in risques],
        "niveaux": [{"cle": g.value, "libelle": LIBELLES_GRAVITE[g]} for g in Gravite],
        "statuts": [{"cle": s.value, "libelle": LIBELLES_RISQUE[s]} for s in StatutRisque],
    }


@routeur.post(
    "/campagnes/{reference}/risques",
    status_code=status.HTTP_201_CREATED,
    summary="Noter un risque",
)
async def creer_un_risque(
    reference: str,
    donnees: RisqueEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.evaluable(campagne)
    nombre = await session.scalar(
        select(func.count()).select_from(Risque).where(Risque.campagne_id == campagne.id)
    )
    if (nombre or 0) >= parametres(request).risques_max_par_campagne:
        raise conflit("Cette campagne a atteint son nombre maximal de risques notés.")
    risque = Risque(campagne_id=campagne.id, **donnees.model_dump(exclude={"revision_attendue"}))
    session.add(risque)
    await session.flush()
    acces.tracer(session, ctx, request, "risque.cree", "risque", risque.id, {"campagne": reference})
    await session.commit()
    return vues.risque(risque)


async def _risque(session: AsyncSession, ctx: Contexte, risque_id: UUID) -> tuple[Risque, Campagne]:
    risque = await session.get(Risque, risque_id, with_for_update=True)
    if risque is None or not ctx.couvre(risque.campagne_id):
        raise introuvable("Risque inconnu")
    return risque, await acces.campagne_par_id(session, ctx, risque.campagne_id)


@routeur.patch("/risques/{risque_id}", summary="Corriger un risque, noter son suivi")
async def modifier_un_risque(
    risque_id: UUID,
    donnees: RisqueEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    risque, campagne = await _risque(session, ctx, risque_id)
    acces.verifier_revision(risque, donnees.revision_attendue)
    acces.evaluable(campagne)
    for champ, valeur in donnees.model_dump(exclude={"revision_attendue"}).items():
        setattr(risque, champ, valeur)
    risque.revision += 1
    acces.tracer(
        session, ctx, request, "risque.modifie", "risque", risque.id,
        {"campagne": campagne.reference, "statut": risque.statut},
    )  # fmt: skip
    await session.commit()
    return vues.risque(risque)


@routeur.delete("/risques/{risque_id}", status_code=SANS_CONTENU, summary="Retirer un risque")
async def supprimer_un_risque(
    risque_id: UUID,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> None:
    risque, campagne = await _risque(session, ctx, risque_id)
    acces.evaluable(campagne)
    acces.tracer(
        session, ctx, request, "risque.supprime", "risque", risque.id,
        {"campagne": campagne.reference},
    )  # fmt: skip
    await session.delete(risque)
    await session.commit()
