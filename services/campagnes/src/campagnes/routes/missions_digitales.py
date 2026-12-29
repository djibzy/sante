"""Missions digitales, côté coordination : la direction compose le plan du jour, fixe les
objectifs et relit les relevés ; le responsable des bénévoles voit les plans publiés."""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, bilans, digital, horloge, vues
from campagnes.acces import Contexte
from campagnes.models import (
    Affectation,
    Contenu,
    ObjectifDigital,
    OffreDigitale,
    PlanDigital,
    Profil,
    ReleveDigital,
)
from campagnes.referentiel import (
    FORMATS,
    PILOTAGE,
    Genre,
    Role,
    StatutMission,
    StatutPlan,
    StatutReleve,
    nom_reseau,
)
from campagnes.routes import COORDINATEUR, PILOTE, PROPRIETAIRE_SEUL, introuvable, parametres
from campagnes.routes.annonces import benevoles_habilites
from campagnes.schemas import (
    AccordMission,
    ObjectifsEntree,
    PlanEntree,
    PublicationEntree,
    RevueEntree,
)
from socle.db import session_db
from socle.publication import prevenir_direction

routeur = APIRouter(prefix="/api/v1", tags=["missions digitales"])
# Publient une mission : le pilotage, et les partenaires sur leur propre chaîne.
PUBLIENT = acces.exiger(*PILOTAGE, Role.PARTENAIRE)


@routeur.get("/campagnes/{reference}/digital", summary="Plans, objectifs et synthèse digitale")
async def tableau_digital(
    reference: str,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    if not ctx.a(*PILOTAGE):
        publies = await digital.plans(session, campagne.id, StatutPlan.PUBLIE)
        return {
            "pilotage": False,
            "plans": [digital.vue_plan(p, campagne, equipe=False) for p in publies],
        }
    contenus = await session.scalars(
        select(Contenu).where(Contenu.campagne_id == campagne.id).order_by(Contenu.id)
    )
    objectifs = await session.scalars(
        select(ObjectifDigital)
        .where(ObjectifDigital.campagne_id == campagne.id)
        .order_by(ObjectifDigital.reseau, ObjectifDigital.format, ObjectifDigital.mesure)
    )
    return {
        "pilotage": True,
        "plans": [
            digital.vue_plan(p, campagne, equipe=True)
            for p in await digital.plans(session, campagne.id)
        ],
        "contenus_valides": [
            {
                "id": c.id,
                "titre": c.titre,
                "version": c.version,
                "texte": c.texte_publication,
                "prevu_le": c.prevu_le,
                "lien": c.lien,
                # Le kit déjà validé, et qui l'a relu : la prochaine publication les reprend.
                "legendes": dict(c.legendes),
                "comptes": {r: list(v) for r, v in c.comptes.items()},
                "liens_comptes": dict(c.liens_comptes),
                "relecteur": c.relecteur,
            }
            for c in contenus
            if vues.contenu_approuve(c, campagne)
        ],
        "objectifs": [vues.objectif(o) for o in objectifs],
        "synthese": await bilans.synthese_digitale(session, campagne),
    }


@routeur.get(
    "/campagnes/{reference}/publications-du-jour",
    summary="Qui a publié aujourd'hui, qui a choisi sans publier, qui n'a rien pris",
)
async def publications_du_jour(
    reference: str,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """L'écran du jour de l'équipe : chaque bénévole de la campagne et où il en est aujourd'hui.
    Seules les huit données de coordination servent : nom, téléphone, zone, équipe."""
    campagne = await acces.campagne(session, ctx, reference)
    jour = horloge.aujourd_hui()
    membres = await benevoles_habilites(session, campagne)
    ids = {m.profil_id for m in membres if m.profil_id}
    profils = (
        list(
            await session.scalars(
                select(Profil)
                .where(Profil.id.in_(ids), Profil.efface_le.is_(None))
                .order_by(Profil.prenom, Profil.nom)
            )
        )
        if ids
        else []
    )
    missions = (
        await session.execute(
            select(Affectation.profil_id, Affectation.titre, ReleveDigital.publie_le)
            .outerjoin(ReleveDigital, ReleveDigital.affectation_id == Affectation.id)
            .where(
                Affectation.campagne_id == campagne.id,
                Affectation.genre == Genre.DIGITALE,
                Affectation.jour == jour,
                Affectation.statut != StatutMission.ANNULEE,
            )
            .order_by(Affectation.id)
        )
    ).all()
    publie: dict[Any, Any] = {}
    choisi: dict[Any, str] = {}
    for profil_id, titre, publie_le in missions:
        choisi.setdefault(profil_id, titre)
        if publie_le is not None:
            publie.setdefault(profil_id, publie_le)
    plan_publie = await session.scalar(
        select(PlanDigital.id)
        .where(
            PlanDigital.campagne_id == campagne.id,
            PlanDigital.jour <= jour,
            func.coalesce(PlanDigital.fin, PlanDigital.jour) >= jour,
            PlanDigital.statut == StatutPlan.PUBLIE,
        )
        .limit(1)
    )
    benevoles = []
    for p in profils:
        etat = "publie" if p.id in publie else "choisi" if p.id in choisi else "rien"
        benevoles.append(vues.benevole_du_jour(p, etat, choisi.get(p.id, ""), publie.get(p.id)))
    return {
        "jour": jour,
        "plan_publie": plan_publie is not None,
        "publie": sum(b["etat"] == "publie" for b in benevoles),
        "choisi": sum(b["etat"] == "choisi" for b in benevoles),
        "rien": sum(b["etat"] == "rien" for b in benevoles),
        "benevoles": benevoles,
    }


@routeur.post(
    "/campagnes/{reference}/digital/plans",
    status_code=status.HTTP_201_CREATED,
    summary="Composer le plan d'un jour",
)
async def creer_un_plan(
    reference: str,
    donnees: PlanEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.ouverte(campagne)
    seul = await digital.publie_seul(session, ctx, campagne)
    plan = await digital.enregistrer_plan(session, campagne, None, donnees, sans_accord=seul)
    plan.auteur_id, plan.auteur_role = ctx.compte_id, str(ctx.role or "")
    if plan.statut == StatutPlan.PUBLIE:
        plan.valide_par, plan.valide_le = ctx.compte_id, horloge.maintenant()
    acces.tracer(
        session, ctx, request, "digital.plan_cree", "plan", plan.id,
        {"campagne": campagne.reference, "statut": plan.statut},
    )  # fmt: skip
    await session.commit()
    return digital.vue_plan(plan, campagne, equipe=True)


@routeur.put("/plans-digitaux/{plan_id}", summary="Corriger, publier ou fermer un plan")
async def modifier_un_plan(
    plan_id: UUID,
    donnees: PlanEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    plan = await session.scalar(
        select(PlanDigital)
        .where(PlanDigital.id == plan_id)
        .options(digital.AVEC_OFFRES)
        .with_for_update(of=PlanDigital)
    )
    if plan is None or not ctx.couvre(plan.campagne_id):
        raise introuvable("Plan inconnu")
    campagne = await acces.campagne_par_id(session, ctx, plan.campagne_id)
    acces.ouverte(campagne)
    avant = plan.statut
    seul = await digital.publie_seul(session, ctx, campagne)
    plan = await digital.enregistrer_plan(session, campagne, plan, donnees, sans_accord=seul)
    if avant != StatutPlan.PUBLIE and plan.statut == StatutPlan.PUBLIE:
        plan.valide_par, plan.valide_le = ctx.compte_id, horloge.maintenant()
    acces.tracer(
        session, ctx, request, "digital.plan_modifie", "plan", plan.id,
        {"campagne": campagne.reference, "statut": plan.statut},
    )  # fmt: skip
    await session.commit()
    return digital.vue_plan(plan, campagne, equipe=True)


@routeur.post(
    "/campagnes/{reference}/missions",
    status_code=status.HTTP_201_CREATED,
    summary="Publier une mission : le texte, les réseaux, quand",
)
async def publier_une_mission(
    reference: str,
    donnees: PublicationEntree,
    request: Request,
    ctx: Contexte = Depends(PUBLIENT),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """Une mission du jour, programmée ou de longue durée, en un envoi. Publiée tout de suite par
    le propriétaire et par une direction qui publie seule ; sinon « à valider » (toujours pour un
    partenaire, qui publie sur sa chaîne)."""
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.ouverte(campagne)
    plan = await digital.publier(session, ctx, campagne, donnees)
    action = {
        StatutPlan.PUBLIE: "digital.mission_publiee",
        StatutPlan.A_VALIDER: "digital.mission_a_valider",
    }.get(StatutPlan(plan.statut), "digital.plan_cree")
    acces.tracer(
        session, ctx, request, action, "plan", plan.id,
        {"campagne": campagne.reference, "statut": plan.statut},
    )  # fmt: skip
    await session.commit()
    if plan.statut == StatutPlan.A_VALIDER:
        await prevenir_direction(request, "campagnes", f"À approuver : {donnees.titre} (mission).")
    return digital.vue_plan(plan, campagne, equipe=True)


@routeur.post(
    "/plans-digitaux/{plan_id}/accord", summary="Publier une mission à valider, ou la renvoyer"
)
async def accorder_une_mission(
    plan_id: UUID,
    donnees: AccordMission,
    request: Request,
    ctx: Contexte = Depends(PROPRIETAIRE_SEUL),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    plan = await session.scalar(
        select(PlanDigital)
        .where(PlanDigital.id == plan_id)
        .options(digital.AVEC_OFFRES)
        .with_for_update(of=PlanDigital)
    )
    if plan is None or not ctx.couvre(plan.campagne_id):
        raise introuvable("Mission inconnue")
    acces.verifier_revision(plan, donnees.revision_attendue)
    campagne = await acces.campagne_par_id(session, ctx, plan.campagne_id)
    acces.ouverte(campagne)
    await digital.donner_accord(session, ctx, campagne, plan, donnees.accepte)
    acces.tracer(
        session, ctx, request,
        "digital.mission_validee" if donnees.accepte else "digital.mission_refusee",
        "plan", plan.id, {"campagne": campagne.reference},
    )  # fmt: skip
    await session.commit()
    return digital.vue_plan(plan, campagne, equipe=True)


@routeur.put("/campagnes/{reference}/digital/objectifs", summary="Fixer les cibles digitales")
async def fixer_les_objectifs(
    reference: str,
    donnees: ObjectifsEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> list[dict[str, Any]]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.ouverte(campagne)
    objectifs = await digital.enregistrer_objectifs(session, campagne, donnees)
    acces.tracer(
        session, ctx, request, "digital.objectifs", "campagne", campagne.reference,
        {"nombre": len(objectifs)},
    )  # fmt: skip
    await session.commit()
    return [vues.objectif(o) for o in objectifs]


@routeur.get("/campagnes/{reference}/digital/releves", summary="Relevés déclarés, par page")
async def lister_les_releves(
    reference: str,
    statut: StatutReleve | None = None,
    apres: UUID | None = None,
    limite: Annotated[int, Query(ge=1, le=50)] = 25,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    requete = (
        select(ReleveDigital, Affectation, Profil, OffreDigitale)
        .join(Affectation, Affectation.id == ReleveDigital.affectation_id)
        .join(Profil, Profil.id == Affectation.profil_id)
        .join(OffreDigitale, OffreDigitale.id == Affectation.offre_id)
        .where(ReleveDigital.campagne_id == campagne.id)
        .order_by(ReleveDigital.id)
        .limit(limite + 1)
    )
    if statut:
        requete = requete.where(ReleveDigital.statut == statut)
    if apres:
        requete = requete.where(ReleveDigital.id > apres)
    lignes = (await session.execute(requete)).all()
    page = lignes[:limite]
    return {
        "releves": [
            {
                **vues.releve(releve, equipe=True),
                "benevole": f"{profil.prenom} {profil.nom}",
                "titre": offre.titre,
                "jour": mission.jour,
                "nom_reseau": nom_reseau(offre.reseau),
                "nom_format": FORMATS.get(offre.format, offre.format),
                "mission_annulee": mission.statut == "annulee",
            }
            for releve, mission, profil, offre in page
        ],
        "suivant": page[-1][0].id if len(lignes) > limite else None,
    }


@routeur.post("/releves-digitaux/{releve_id}/revue", summary="Relire un relevé déclaré")
async def relire_un_releve(
    releve_id: UUID,
    donnees: RevueEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    releve = await digital.relire(session, ctx, parametres(request), request, releve_id, donnees)
    return vues.releve(releve, equipe=True)
