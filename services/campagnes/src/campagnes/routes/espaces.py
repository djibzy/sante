"""Les espaces personnels : le bénévole voit sa fiche et ses missions, répond, choisit ses
missions digitales et déclare ses compteurs ; le partenaire voit ce qui est partagé avec sa
structure. Ni l'un ni l'autre ne reçoit l'annuaire, le cadrage interne ou les relevés d'autrui.
"""

from datetime import date, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from campagnes import acces, bilans, capacite, diffusion, digital, horloge, indicateurs, vues
from campagnes.acces import Contexte
from campagnes.models import (
    Activite,
    Affectation,
    Campagne,
    Contenu,
    Fichier,
    Membre,
    OffreDigitale,
    Partenariat,
    PlanDigital,
    Profil,
    Structure,
)
from campagnes.referentiel import (
    FERMEES,
    LIBELLES_MISSION,
    Cycle,
    Genre,
    Presence,
    Reponse,
    Role,
    StatutActivite,
    StatutMission,
    StatutPartenariat,
    StatutPlan,
)
from campagnes.routes import (
    BENEVOLE,
    PARTENAIRE,
    campagnes_nommees,
    conflit,
    fiche_benevole,
    introuvable,
    parametres,
)
from campagnes.schemas import AVERTISSEMENT, ChoixEntree, ReleveEntree, ReponseEntree
from socle.db import session_db
from socle.limites import LimiteParCompte

routeur = APIRouter(prefix="/api/v1", tags=["espaces"])
# Par compte : des bénévoles réunis derrière la même connexion ne se bloquent pas entre eux.
LIMITE_SAISIES = Depends(LimiteParCompte("saisies-benevole", nombre=120, secondes=600))
PAS_A_MOI = "Cette mission ne vous est pas confiée."
# La page du bénévole montre les jours récents et à venir ; le reste se demande.
RECENT = timedelta(days=7)


# --- Le bénévole ------------------------------------------------------------------------------


@routeur.get("/espace-benevole", summary="Ma fiche et mes missions de terrain")
async def espace_benevole(
    request: Request,
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    profil = await fiche_benevole(session, ctx)
    campagnes = {c.id: c for c in await campagnes_nommees(session, ctx)}
    lignes = await session.execute(
        select(Affectation, Activite.lieu, Activite.nature)
        .join(Activite, Activite.id == Affectation.activite_id)
        .where(
            Affectation.profil_id == profil.id,
            Affectation.genre == Genre.PHYSIQUE,
            Affectation.campagne_id.in_(ctx.campagnes),
        )
        .order_by(Affectation.jour.nulls_last(), Affectation.heure_debut.nulls_last())
        .limit(200)
    )
    return {
        "profil": vues.profil_personnel(profil),
        "campagnes": [
            {
                "reference": c.reference,
                "nom": c.nom,
                "ouverte": c.cycle not in FERMEES,
                "identite": vues.identite(c),
            }
            for c in campagnes.values()
        ],
        "missions": [
            vues.mission(a, campagnes[a.campagne_id], lieu, nature) for a, lieu, nature in lignes
        ],
        # Celles qui cherchent encore des bénévoles : il s'inscrit d'un geste.
        "a_prendre": await _a_prendre(session, request, profil, campagnes),
        "avertissement": AVERTISSEMENT,
    }


@routeur.post(
    "/espace-benevole/missions/{mission_id}/reponse",
    summary="Confirmer ma présence, ou dire que je ne peux pas",
    dependencies=[LIMITE_SAISIES],
)
async def repondre(
    mission_id: UUID,
    donnees: ReponseEntree,
    request: Request,
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    profil = await fiche_benevole(session, ctx)
    mission = await session.get(Affectation, mission_id, with_for_update=True)
    if (
        mission is None
        or mission.profil_id != profil.id
        or mission.genre != Genre.PHYSIQUE
        or not ctx.couvre(mission.campagne_id)
    ):
        raise introuvable(PAS_A_MOI)
    campagne = await acces.campagne_par_id(session, ctx, mission.campagne_id)
    activite = await session.get(Activite, mission.activite_id)
    lieu, nature = (activite.lieu, activite.nature) if activite else ("", "terrain")
    voulue = Reponse.ACCEPTEE if donnees.reponse == "accepter" else Reponse.REFUSEE
    if mission.reponse == voulue:
        # Déjà enregistrée : rien à refaire.
        return vues.mission(mission, campagne, lieu, nature)
    acces.ouverte(campagne)
    acces.nominatif_ouvert(campagne, parametres(request))
    acces.verifier_revision(mission, donnees.revision_attendue)
    if not vues.peut_repondre(mission, campagne):
        raise conflit("Cette mission ne reçoit plus de réponse.")
    if voulue == Reponse.ACCEPTEE and mission.jour is None:
        raise conflit("Votre référent doit dater la mission avant votre confirmation.")
    mission.reponse, mission.repondu_le = voulue, horloge.maintenant()
    if voulue == Reponse.REFUSEE:
        mission.statut = StatutMission.ANNULEE
    elif mission.statut == StatutMission.PROPOSEE:
        mission.statut = StatutMission.ACCEPTEE
    mission.revision += 1
    acces.tracer(
        session, ctx, request, "affectation.reponse", "affectation", mission.id,
        {"campagne": campagne.reference, "reponse": voulue},
    )  # fmt: skip
    await session.commit()
    return vues.mission(mission, campagne, lieu, nature)


# Une activité où l'on s'inscrit : l'équipe a donné un nombre de places, et elle aura bien lieu.
OUVERTES = (StatutActivite.A_PREPARER, StatutActivite.CONFIRMEE)
PLUS_OUVERTE = "Cette mission ne prend plus d'inscription."


def places_prises() -> Any:
    """Les places déjà prises d'une activité, missions annulées exclues."""
    return (
        select(func.count())
        .select_from(Affectation)
        .where(Affectation.activite_id == Activite.id, Affectation.statut != StatutMission.ANNULEE)
        .correlate(Activite)
        .scalar_subquery()
    )


async def _a_prendre(
    session: AsyncSession, request: Request, profil: Profil, campagnes: dict[UUID, Campagne]
) -> list[dict[str, Any]]:
    """Les missions de terrain à prendre : campagnes en cours, jours à venir, places libres, et
    aucune déjà à lui."""
    en_cours = []
    for c in campagnes.values():
        fin = acces.fin_de_conservation(c, parametres(request))
        if c.cycle == Cycle.EN_COURS and c.fin_le and fin and fin >= horloge.aujourd_hui():
            en_cours.append(c.id)
    if not en_cours:
        return []
    prises = places_prises()
    miennes = select(Affectation.activite_id).where(
        Affectation.profil_id == profil.id,
        Affectation.genre == Genre.PHYSIQUE,
        Affectation.statut != StatutMission.ANNULEE,
    )
    lignes = await session.execute(
        select(Activite, prises)
        .where(
            Activite.campagne_id.in_(en_cours),
            Activite.places.is_not(None),
            Activite.jour >= horloge.aujourd_hui(),
            Activite.statut.in_(OUVERTES),
            Activite.places > prises,
            Activite.id.not_in(miennes),
        )
        .order_by(Activite.jour, Activite.heure_debut.nulls_last(), Activite.id)
        .limit(20)
    )
    return [
        vues.activite_a_prendre(a, campagnes[a.campagne_id], (a.places or 0) - nombre)
        for a, nombre in lignes
    ]


async def membre_a_rattacher(
    session: AsyncSession, ctx: Contexte, campagne: Campagne
) -> Membre | None:
    """Un bénévole déjà accepté rejoint, en s'inscrivant à une mission, une campagne dont le
    recrutement est ouvert. Jamais un membre de l'équipe sous sa casquette de bénévole : la
    campagne s'ajouterait à ses accès de direction."""
    if not campagne.recrutement_ouvert:
        return None
    return await session.scalar(
        select(Membre)
        .where(Membre.id == ctx.membre_id, Membre.role == Role.BENEVOLE)
        .options(selectinload(Membre.campagnes))
        .with_for_update()
    )


@routeur.post(
    "/espace-benevole/activites/{activite_id}/participation",
    status_code=status.HTTP_201_CREATED,
    summary="Prendre une mission de terrain qui cherche des bénévoles",
    dependencies=[LIMITE_SAISIES],
)
async def participer(
    activite_id: UUID,
    request: Request,
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """La mission naît acceptée. L'activité est verrouillée : deux personnes au même instant ne
    prennent pas la dernière place. « Je ne peux pas » la rend."""
    profil = await fiche_benevole(session, ctx)
    activite = await session.get(Activite, activite_id, with_for_update=True)
    if activite is None or activite.places is None:
        raise introuvable("Mission inconnue")
    campagne = await session.get(Campagne, activite.campagne_id)
    membre = None
    if campagne is not None and not ctx.couvre(campagne.id):
        membre = await membre_a_rattacher(session, ctx, campagne)
    if campagne is None or not (membre or ctx.couvre(campagne.id)):
        raise introuvable("Mission inconnue")
    mission = await session.scalar(
        select(Affectation)
        .where(
            Affectation.activite_id == activite.id,
            Affectation.profil_id == profil.id,
            Affectation.statut != StatutMission.ANNULEE,
        )
        .limit(1)
    )
    if mission is not None:  # un second appui : la mission est déjà à lui
        return vues.mission(mission, campagne, activite.lieu, activite.nature)
    acces.ouverte(campagne)
    acces.active(campagne)
    acces.datee(campagne)
    acces.nominatif_ouvert(campagne, parametres(request))
    passee = activite.jour is None or activite.jour < horloge.aujourd_hui()
    if campagne.cycle != Cycle.EN_COURS or activite.statut not in OUVERTES or passee:
        raise conflit(PLUS_OUVERTE)
    prises = await session.scalar(select(places_prises()).where(Activite.id == activite.id))
    if (prises or 0) >= activite.places:
        raise conflit("Toutes les places viennent d'être prises. Merci d'avoir voulu aider.")
    await capacite.reserver(
        session, "affectations", parametres(request).affectations_max,
        "Le nombre maximal de missions est atteint.",
    )  # fmt: skip
    mission = Affectation(
        campagne_id=campagne.id,
        profil_id=profil.id,
        genre=Genre.PHYSIQUE,
        activite_id=activite.id,
        titre=activite.titre,
        jour=activite.jour,
        heure_debut=activite.heure_debut,
        heure_fin=activite.heure_fin,
        referent=activite.responsable,
        statut=StatutMission.ACCEPTEE,
        presence=Presence.A_CONFIRMER,
        reponse=Reponse.ACCEPTEE,
        repondu_le=horloge.maintenant(),
        cree_par=ctx.compte_id,
        revision=1,
    )
    session.add(mission)
    if membre is not None and campagne not in membre.campagnes:
        membre.campagnes.append(campagne)
    await session.flush()
    acces.tracer(
        session, ctx, request, "affectation.inscription", "affectation", mission.id,
        {
            "campagne": campagne.reference,
            "activite": str(activite.id),
            "campagne_rejointe": membre is not None,
        },
    )  # fmt: skip
    await session.commit()
    return vues.mission(mission, campagne, activite.lieu, activite.nature)


async def _supports(session: AsyncSession, contenus: set[UUID]) -> dict[UUID, list[dict[str, Any]]]:
    """Les fichiers remis aux bénévoles avec chacun de ces contenus."""
    if not contenus:
        return {}
    remis: dict[UUID, list[dict[str, Any]]] = {}
    lignes = list(
        await session.scalars(
            select(Fichier)
            .where(Fichier.contenu_id.in_(contenus), Fichier.pour_benevoles)
            .order_by(Fichier.id)
        )
    )
    # La miniature d'une vidéo la suit : le bénévole la voit avant de télécharger la vidéo.
    miniatures = (
        {
            m.miniature_de: m
            for m in await session.scalars(
                select(Fichier).where(Fichier.miniature_de.in_([f.id for f in lignes]))
            )
        }
        if lignes
        else {}
    )
    for f in lignes:
        assert f.contenu_id is not None
        miniature = miniatures.get(f.id)
        remis.setdefault(f.contenu_id, []).append(
            {
                "id": f.id,
                "nom": f.nom,
                "type_mime": f.type_mime,
                "taille": f.taille,
                # Le format du visuel (9:16, 4:5, 1:1, 16:9) : l'écran dit à quels réseaux il
                # convient le mieux.
                "largeur": f.largeur,
                "hauteur": f.hauteur,
                "cibles": list(f.cibles),
                "libelles_cibles": [vues.CIBLES.get(c, c) for c in f.cibles],
                "miniature": (
                    {"id": miniature.id, "nom": miniature.nom, "taille": miniature.taille}
                    if miniature
                    else None
                ),
            }
        )
    return remis


def fait_pour(supports: list[dict[str, Any]], reseau: str, format_: str) -> bool:
    """Un support au moins est fait pour ce réseau et ce format, ou pour tous les réseaux."""
    cible = f"{reseau}:{format_}"
    return any(not s["cibles"] or cible in s["cibles"] for s in supports)


def pour_le_reseau(
    supports: list[dict[str, Any]], reseau: str, format_: str
) -> list[dict[str, Any]]:
    """La version faite pour ce réseau et ce format (ou pour tous), puis celles faites pour ses
    autres formats (le Reel et la publication carrée de Facebook) : le bénévole voit tout ce que
    son réseau accepte, rien d'autre. S'il n'y en a aucune, toutes, pour qu'il ait toujours de
    quoi publier."""
    cible = f"{reseau}:{format_}"
    propres = [s for s in supports if not s["cibles"] or cible in s["cibles"]]
    autres = [
        s
        for s in supports
        if s not in propres and any(c.split(":")[0] == reseau for c in s["cibles"])
    ]
    return propres + autres or supports


def publications_de_l_offre(
    contenu_publications: list[dict[str, Any]], supports: list[dict[str, Any]], cible: str
) -> list[dict[str, Any]]:
    """Les publications du dossier (D53) pour ce réseau et ce format, dans l'ordre, chacune avec
    ses fichiers remis (une vue écrite à la main, sans identifiant de contenu)."""
    par_id = {str(s["id"]): s for s in supports}
    return [
        {
            "titre": p.get("titre", ""),
            "texte": p.get("texte", ""),
            "notes": list(p.get("notes", [])),
            "fichiers": [par_id[i] for i in p.get("fichiers", []) if i in par_id],
        }
        for p in contenu_publications
        if p.get("cible") == cible
    ]


def _mission_digitale(mission: Affectation) -> dict[str, Any]:
    offre = mission.offre
    assert offre is not None
    return {
        "id": mission.id,
        "plan_id": mission.plan_id,
        "offre_id": mission.offre_id,
        "titre": vues.titre_sans_reseau(mission.titre, offre.reseau),
        "jour": mission.jour,
        "statut": mission.statut,
        "libelle_statut": LIBELLES_MISSION[StatutMission(mission.statut)],
        "nom_reseau": vues.nom_reseau(offre.reseau),
        "nom_format": vues.FORMATS.get(offre.format, offre.format),
        "mesures": [
            {"cle": m, "libelle": vues.MESURES[m]}
            for m in vues.mesures_admises(offre.reseau, offre.format)
        ],
        "lien_possible": (offre.reseau, offre.format) not in vues.SANS_LIEN,
        # La preuve s'envoie jusqu'à cet instant, pas seulement le jour même.
        "rapports_jusquau": vues.fin_des_rapports(offre.plan),
        "rapports_ouverts": vues.rapports_ouverts(offre.plan),
        "releve": vues.releve(mission.releve, equipe=False) if mission.releve else None,
    }


async def digital_de_la_campagne(
    session: AsyncSession,
    campagne: Campagne,
    missions: list[Affectation],
    depuis: date | None,
) -> dict[str, Any]:
    """Ce que l'écran d'un bénévole montre d'une campagne : les publications proposées et ses
    propres missions. Sans mission (`missions` vide), c'est ce que voit un bénévole qui n'a encore
    rien pris : l'aperçu de la coordination."""
    ouverte = campagne.cycle not in FERMEES
    en_pause = campagne.cycle == Cycle.EN_PAUSE
    propres = {m.offre_id: m for m in missions if m.campagne_id == campagne.id}
    plans = []
    plans_publies = await digital.plans(
        session, campagne.id, StatutPlan.PUBLIE, StatutPlan.FERME, depuis=depuis
    )
    supports = await _supports(session, {o.contenu_id for p in plans_publies for o in p.offres})
    for plan in plans_publies:
        # Un jour passé ne se choisit plus : son relevé ne pourrait plus être déclaré. Un
        # plan programmé reste caché jusqu'à son heure d'ouverture.
        ouvert = ouverte and not en_pause and vues.etat_plan(plan) == "ouvert"
        offres = []
        groupes: dict[UUID, int] = {}
        for offre in plan.offres:
            propre = propres.get(offre.id)
            valide = (
                vues.contenu_approuve(offre.contenu, campagne)
                and offre.contenu.version == offre.contenu_version
            )
            if not (propre or (ouvert and valide)):
                continue  # ni choisie par moi, ni proposable
            du_dossier = (
                publications_de_l_offre(
                    offre.contenu.publications,
                    supports.get(offre.contenu_id, []),
                    f"{offre.reseau}:{offre.format}",
                )
                if valide
                else []
            )
            offres.append(
                {
                    **vues.offre(offre, offre.contenu, campagne, equipe=False),
                    # La vidéo, le visuel ou le son à publier : remis avec le texte validé.
                    # Ceux des publications du dossier pour ce format, sinon la version faite
                    # pour le réseau et le format de l'offre.
                    "supports": (
                        list({s["id"]: s for p in du_dossier for s in p["fichiers"]}.values())
                        if du_dossier
                        else pour_le_reseau(
                            supports.get(offre.contenu_id, []), offre.reseau, offre.format
                        )
                        if valide
                        else []
                    ),
                    "publications": du_dossier,
                    "consignes_reseau": (
                        offre.contenu.consignes_reseaux.get(offre.reseau, "") if valide else ""
                    ),
                    # Les réseaux d'un même texte forment une seule mission à l'écran : un
                    # numéro de groupe, sans l'identifiant du contenu (réservé à l'équipe).
                    "groupe": groupes.setdefault(offre.contenu_id, len(groupes)),
                    # Rien n'est fait pour ce réseau : l'écran dit, de lui-même, pour quels
                    # réseaux des contenus sont prêts.
                    "fait_pour_le_reseau": valide
                    and fait_pour(supports.get(offre.contenu_id, []), offre.reseau, offre.format),
                    "choisie": propre is not None and propre.statut != StatutMission.ANNULEE,
                    "mission_id": propre.id if propre else None,
                }
            )
        if offres:
            prises = sum(1 for o in plan.offres if o.id in propres)
            plans.append(
                {
                    **vues.plan(plan, offres),
                    "ouvert": ouvert,
                    "restants": max(plan.max_choix - prises, 0) if ouvert else 0,
                }
            )
    return {
        "reference": campagne.reference,
        "nom": campagne.nom,
        "identite": vues.identite(campagne),
        "ouverte": ouverte,
        "en_pause": en_pause,
        "plans": plans,
        "missions": [_mission_digitale(m) for m in propres.values()],
    }


@routeur.get("/espace-benevole/digital", summary="Les offres du jour et mes missions digitales")
async def espace_digital(
    tout: bool = False,
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """Par défaut, les jours récents et à venir : la page d'un téléphone ne grossit pas avec la
    durée de la campagne. `tout` rend aussi les publications plus anciennes."""
    profil = await fiche_benevole(session, ctx)
    aujourdhui = horloge.aujourd_hui()
    depuis = None if tout else aujourdhui - RECENT
    miennes = (
        Affectation.profil_id == profil.id,
        Affectation.genre == Genre.DIGITALE,
        Affectation.campagne_id.in_(ctx.campagnes),
    )
    plus_anciennes = False
    if depuis:
        plus_anciennes = bool(
            await session.scalar(
                select(Affectation.id).where(*miennes, Affectation.jour < depuis).limit(1)
            )
        )
    # Une mission plus ancienne dont les rapports restent ouverts (la direction les a prolongés)
    # reste à l'écran : sa preuve peut encore être envoyée.
    recentes = (
        [
            or_(
                Affectation.jour >= depuis,
                PlanDigital.rapports_jusquau >= horloge.maintenant(),
            )
        ]
        if depuis
        else []
    )
    missions = list(
        await session.scalars(
            select(Affectation)
            .join(OffreDigitale, OffreDigitale.id == Affectation.offre_id)
            .join(PlanDigital, PlanDigital.id == OffreDigitale.plan_id)
            .where(*miennes, *recentes)
            .options(
                selectinload(Affectation.releve),
                selectinload(Affectation.offre).selectinload(OffreDigitale.contenu),
                selectinload(Affectation.offre).selectinload(OffreDigitale.plan),
            )
            # Dans l'ordre du plan : deux missions prises ensemble ne s'échangent pas d'un écran
            # à l'autre.
            .order_by(Affectation.jour, OffreDigitale.position, Affectation.id)
        )
    )
    resultat = [
        await digital_de_la_campagne(session, campagne, missions, depuis)
        for campagne in await campagnes_nommees(session, ctx)
    ]
    return {
        "campagnes": resultat,
        "depuis": depuis,
        "plus_anciennes": plus_anciennes,
        "petit_nombre": "moins de 5",
        "avertissement": AVERTISSEMENT,
    }


@routeur.post(
    "/espace-benevole/digital/choix",
    status_code=status.HTTP_201_CREATED,
    summary="Choisir mes missions digitales du jour",
    dependencies=[LIMITE_SAISIES],
)
async def choisir(
    donnees: ChoixEntree,
    request: Request,
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    await fiche_benevole(session, ctx)
    creees = await digital.choisir(session, ctx, parametres(request), request, donnees)
    return {"missions": [m.id for m in creees], "deja_choisies": not creees}


@routeur.post(
    "/espace-benevole/digital/releves",
    summary="Déclarer les compteurs de ma publication (le relevé remplace le précédent)",
    dependencies=[LIMITE_SAISIES],
)
async def declarer(
    donnees: ReleveEntree,
    request: Request,
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    await fiche_benevole(session, ctx)
    releve = await digital.declarer(session, ctx, parametres(request), request, donnees)
    return vues.releve(releve, equipe=False)


# --- Le partenaire ----------------------------------------------------------------------------


async def partenaire_de_la_campagne(
    session: AsyncSession, campagne: Campagne, structure_id: UUID | None
) -> dict[str, Any]:
    """Ce que l'espace d'un partenaire montre d'une campagne. Sans structure, c'est l'aperçu d'un
    partenaire qui n'a encore aucun partenariat consigné."""
    activites = await session.scalars(
        select(Activite)
        .where(Activite.campagne_id == campagne.id, Activite.partage_partenaire.is_(True))
        .order_by(Activite.jour.nulls_last(), Activite.id)
    )
    synthese = await bilans.synthese_digitale(session, campagne)
    tableau = await indicateurs.lire(session, campagne)
    soutiens = (
        list(
            await session.scalars(
                select(Partenariat)
                .where(
                    Partenariat.campagne_id == campagne.id,
                    Partenariat.structure_id == structure_id,
                )
                .order_by(Partenariat.id)
            )
        )
        if structure_id
        else []
    )
    remis = list(
        await session.scalars(
            select(Fichier)
            .where(Fichier.campagne_id == campagne.id, Fichier.pour_partenaires)
            .order_by(Fichier.id)
        )
    )
    contenus = {
        c.id: c
        for c in await session.scalars(
            select(Contenu).where(Contenu.id.in_({f.contenu_id for f in remis if f.contenu_id}))
        )
    }
    en_attente = (await diffusion.lire(session, [campagne])).en_attente
    return {
        "reference": campagne.reference,
        "nom": campagne.nom,
        "theme": campagne.theme,
        "identite": vues.identite(campagne),
        "libelle_cycle": vues.LIBELLES_CYCLE[vues.Cycle(campagne.cycle)],
        "debut_le": campagne.debut_le,
        "fin_le": campagne.fin_le,
        "commune": campagne.commune,
        "objectif_partenaire": campagne.objectif_partenaire,
        "relecture_clinique_requise": campagne.relecture_clinique_requise,
        "ouverte": campagne.cycle not in FERMEES,
        "activites": [vues.activite_partagee(a) for a in activites],
        # Seulement ce que la direction a relu, en totaux : ni noms, ni liens.
        "digital": [
            {
                "nom_reseau": ligne["nom_reseau"],
                "nom_format": ligne["nom_format"],
                "libelle": ligne["libelle"],
                "relu": ligne["relu"],
            }
            for ligne in synthese["lignes"]
            if ligne["relu"]["parts"]
        ],
        # Les indicateurs que la direction partage : leur définition et leur total.
        "indicateurs": [
            {
                "code": i["code"],
                "libelle": i["libelle"],
                "definition": i["definition"],
                "cible": i["cible"],
                "total": i["total"]["affichage"],
                "atteint": i["atteint"],
            }
            for i in tableau["indicateurs"]
            if i["partage_partenaire"]
        ],
        # Ce que la structure apporte et ce qui lui est dû : sa ligne, jamais celle
        # d'une autre.
        "partenariats": [vues.partenariat_partage(p) for p in soutiens],
        # Les fichiers remis aux partenaires ; ceux d'un contenu, une fois sa version
        # validée.
        "fichiers": [
            vues.fichier(f, contenus.get(f.contenu_id) if f.contenu_id else None, equipe=False)
            for f in remis
            if not f.contenu_id
            or (
                vues.contenu_approuve(contenus[f.contenu_id], campagne)
                # Programmé : seule la chaîne qui l'a déposé le voit avant l'heure.
                and (
                    f.contenu_id not in en_attente
                    or (structure_id and contenus[f.contenu_id].structure_id == structure_id)
                )
            )
        ],
    }


@routeur.get("/espace-partenaire", summary="Ce que YASAL partage avec ma structure")
async def espace_partenaire(
    ctx: Contexte = Depends(PARTENAIRE), session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    structure = await session.get(Structure, ctx.structure_id) if ctx.structure_id else None
    if structure is None:
        raise acces.refuser("Votre accès n'est rattaché à aucune structure.")
    campagnes = []
    for campagne in await campagnes_nommees(session, ctx):
        if not campagne.portail_partenaire:
            continue
        campagnes.append(await partenaire_de_la_campagne(session, campagne, ctx.structure_id))
    return {
        "structure": structure.nom,
        "campagnes": campagnes,
        "note": "Vous voyez uniquement ce que la direction partage avec votre structure.",
    }


@routeur.post(
    "/espace-partenaire/partenariats/{partenariat_id}/reponse",
    summary="Nous prenons, ou pas cette fois",
    dependencies=[LIMITE_SAISIES],
)
async def repondre_a_une_demande(
    partenariat_id: UUID,
    donnees: ReponseEntree,
    request: Request,
    ctx: Contexte = Depends(PARTENAIRE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    p = await session.get(Partenariat, partenariat_id, with_for_update=True)
    if p is None or p.structure_id != ctx.structure_id or not ctx.couvre(p.campagne_id):
        raise introuvable("Demande inconnue")
    campagne = await acces.campagne_par_id(session, ctx, p.campagne_id)
    if not campagne.portail_partenaire:
        raise introuvable("Demande inconnue")
    acces.verifier_revision(p, donnees.revision_attendue)
    acces.ouverte(campagne)
    if p.statut != StatutPartenariat.DEMANDE:
        raise conflit("Cette demande n'attend plus de réponse. Écrivez à la direction.")
    if donnees.reponse == "accepter":
        p.statut = StatutPartenariat.PROMIS
        if p.montant_promis is None:
            p.montant_promis = p.montant_demande
    else:
        p.statut = StatutPartenariat.REFUSE
    p.repondu_le = horloge.maintenant()
    p.revision += 1
    acces.tracer(
        session, ctx, request, "partenariat.reponse", "partenariat", p.id,
        {"campagne": campagne.reference, "statut": p.statut},
    )  # fmt: skip
    await session.commit()
    return vues.partenariat_partage(p)
