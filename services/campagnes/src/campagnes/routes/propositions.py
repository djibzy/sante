"""Ce que les partenaires proposent : prendre part à une mission du catalogue, ou mener leur
propre campagne de sensibilisation. La direction répond ; accepter une participation note le
partenariat, accepter une campagne l'ouvre en brouillon, à cadrer ensemble."""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from campagnes import acces, horloge, vues
from campagnes.acces import Contexte
from campagnes.models import (
    Activite,
    Campagne,
    Membre,
    Partenariat,
    Proposition,
    Structure,
)
from campagnes.referentiel import (
    GenreProposition,
    Role,
    StatutMembre,
    StatutPartenariat,
    StatutProposition,
)
from campagnes.routes import (
    PARTENAIRE,
    conflit,
    gestion_des_acces,
    introuvable,
    invalide,
    parametres,
)
from campagnes.routes.catalogue import ANNONCEES
from campagnes.routes.espaces import OUVERTES
from campagnes.schemas import CampagneProposee, ParticipationEntree, ReponseProposition
from socle.db import session_db
from socle.limites import LimiteParCompte

routeur = APIRouter(prefix="/api/v1", tags=["propositions"])
LIMITE = Depends(LimiteParCompte("propositions", nombre=30, secondes=3600))
EN_ATTENTE_MAX = 20
DEJA = "Votre structure s'est déjà proposée pour cette mission."


async def _vues(session: AsyncSession, propositions: list[Proposition]) -> list[dict[str, Any]]:
    async def par_id(modele: Any, identifiants: set[UUID | None]) -> dict[UUID, Any]:
        lignes = await session.scalars(select(modele).where(modele.id.in_(identifiants - {None})))
        return {ligne.id: ligne for ligne in lignes}

    structures = await par_id(Structure, {p.structure_id for p in propositions})
    activites = await par_id(Activite, {p.activite_id for p in propositions})
    campagnes = await par_id(Campagne, {p.campagne_id for p in propositions})
    return [
        vues.proposition(
            p,
            structures[p.structure_id].nom,
            activites.get(p.activite_id) if p.activite_id else None,
            campagnes.get(p.campagne_id) if p.campagne_id else None,
        )
        for p in propositions
    ]


# --- Le partenaire ----------------------------------------------------------------------------


@routeur.get("/espace-partenaire/propositions", summary="Ce que ma structure a proposé")
async def mes_propositions(
    ctx: Contexte = Depends(PARTENAIRE), session: AsyncSession = Depends(session_db)
) -> list[dict[str, Any]]:
    return await _vues(
        session,
        list(
            await session.scalars(
                select(Proposition)
                .where(
                    Proposition.structure_id == ctx.structure_id,
                    Proposition.statut != StatutProposition.RETIREE,
                )
                .order_by(Proposition.id.desc())
                .limit(100)
            )
        ),
    )


async def _enregistrer(
    session: AsyncSession, ctx: Contexte, request: Request, proposition: Proposition
) -> dict[str, Any]:
    en_attente = await session.scalar(
        select(func.count())
        .select_from(Proposition)
        .where(
            Proposition.structure_id == proposition.structure_id,
            Proposition.statut == StatutProposition.EN_ATTENTE,
        )
    )
    if (en_attente or 0) >= EN_ATTENTE_MAX:
        raise conflit("Vos propositions attendent déjà une réponse. La direction va vous répondre.")
    session.add(proposition)
    try:
        await session.flush()
    except IntegrityError as erreur:  # deux envois au même instant
        raise conflit(DEJA) from erreur
    acces.tracer(
        session, ctx, request, "proposition.envoyee", "proposition", proposition.id,
        {"genre": proposition.genre, "structure": str(proposition.structure_id)},
    )  # fmt: skip
    await session.commit()
    return (await _vues(session, [proposition]))[0]


async def _ma_structure(session: AsyncSession, ctx: Contexte) -> UUID:
    if ctx.structure_id is None:
        raise acces.refuser("Votre accès n'est rattaché à aucune structure.")
    # Verrouillée : les limites se comptent sans que deux envois se croisent.
    await session.get(Structure, ctx.structure_id, with_for_update=True)
    return ctx.structure_id


@routeur.post(
    "/espace-partenaire/participations",
    status_code=status.HTTP_201_CREATED,
    summary="Proposer de prendre part à une mission",
    dependencies=[LIMITE],
)
async def proposer_une_participation(
    donnees: ParticipationEntree,
    request: Request,
    ctx: Contexte = Depends(PARTENAIRE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    structure_id = await _ma_structure(session, ctx)
    activite = await session.get(Activite, donnees.activite_id)
    campagne = await session.get(Campagne, activite.campagne_id) if activite else None
    if (
        activite is None
        or campagne is None
        or activite.places is None
        or campagne.cycle not in ANNONCEES
        or not (
            campagne.recrutement_ouvert or (ctx.couvre(campagne.id) and campagne.portail_partenaire)
        )
    ):
        raise introuvable("Mission inconnue")
    if (
        activite.statut not in OUVERTES
        or activite.jour is None
        or activite.jour < horloge.aujourd_hui()
    ):
        raise conflit("Cette mission est passée ou annulée.")
    deja = await session.scalar(
        select(Proposition.id).where(
            Proposition.structure_id == structure_id,
            Proposition.activite_id == activite.id,
            Proposition.statut.in_((StatutProposition.EN_ATTENTE, StatutProposition.ACCEPTEE)),
        )
    )
    if deja:
        raise conflit(DEJA)
    return await _enregistrer(
        session, ctx, request,
        Proposition(
            genre=GenreProposition.PARTICIPATION,
            structure_id=structure_id,
            compte_id=ctx.compte_id,
            activite_id=activite.id,
            campagne_id=campagne.id,
            nature=donnees.nature,
            apport=donnees.apport,
        ),
    )  # fmt: skip


@routeur.post(
    "/espace-partenaire/campagnes",
    status_code=status.HTTP_201_CREATED,
    summary="Proposer une campagne de sensibilisation",
    dependencies=[LIMITE],
)
async def proposer_une_campagne(
    donnees: CampagneProposee,
    request: Request,
    ctx: Contexte = Depends(PARTENAIRE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    if donnees.debut_le and donnees.fin_le and donnees.fin_le < donnees.debut_le:
        raise invalide("La fin de la campagne précède son début.")
    structure_id = await _ma_structure(session, ctx)
    return await _enregistrer(
        session, ctx, request,
        Proposition(
            genre=GenreProposition.CAMPAGNE,
            structure_id=structure_id,
            compte_id=ctx.compte_id,
            **donnees.model_dump(),
        ),
    )  # fmt: skip


@routeur.post(
    "/espace-partenaire/propositions/{proposition_id}/retrait",
    summary="Retirer une proposition qui attend encore",
    dependencies=[LIMITE],
)
async def retirer(
    proposition_id: UUID,
    request: Request,
    ctx: Contexte = Depends(PARTENAIRE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    p = await session.get(Proposition, proposition_id, with_for_update=True)
    if p is None or p.structure_id != ctx.structure_id:
        raise introuvable("Proposition inconnue")
    if p.statut != StatutProposition.EN_ATTENTE:
        raise conflit("Cette proposition a déjà reçu une réponse. Écrivez à la direction.")
    p.statut = StatutProposition.RETIREE
    p.revision += 1
    acces.tracer(session, ctx, request, "proposition.retiree", "proposition", p.id)
    await session.commit()
    return (await _vues(session, [p]))[0]


# --- La direction -----------------------------------------------------------------------------


@routeur.get("/admin/propositions", summary="Ce que les partenaires proposent")
async def lister(
    statut: StatutProposition = StatutProposition.EN_ATTENTE,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    ctx: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    en_attente = await session.scalar(
        select(func.count())
        .select_from(Proposition)
        .where(Proposition.statut == StatutProposition.EN_ATTENTE)
    )
    propositions = await session.scalars(
        select(Proposition)
        .where(Proposition.statut == statut)
        .order_by(Proposition.id.desc())
        .limit(limite)
    )
    return {
        "en_attente": en_attente or 0,
        "propositions": await _vues(session, list(propositions)),
    }


async def _accepter(
    session: AsyncSession, ctx: Contexte, request: Request, p: Proposition
) -> Campagne:
    """Une participation devient un partenariat promis ; une campagne s'ouvre en brouillon."""
    if p.genre == GenreProposition.CAMPAGNE:
        campagne = Campagne(
            nom=p.nom,
            theme=p.theme,
            objectif=p.objectif,
            public=p.public,
            commune=p.commune,
            debut_le=p.debut_le,
            fin_le=p.fin_le,
            structure_id=p.structure_id,
            portail_partenaire=True,
            cree_par=ctx.compte_id,
        )
        session.add(campagne)
        await session.flush()
        p.campagne_id = campagne.id
        acces.tracer(session, ctx, request, "campagne.creee", "campagne", campagne.reference)
        objet = "Campagne proposée par le partenaire"
    else:
        activite = await session.get(Activite, p.activite_id)
        trouvee = await session.get(Campagne, p.campagne_id, with_for_update=True)
        if activite is None or trouvee is None:
            raise introuvable("Mission inconnue")
        campagne = trouvee
        acces.ouverte(campagne)
        nombre = await session.scalar(
            select(func.count())
            .select_from(Partenariat)
            .where(Partenariat.campagne_id == campagne.id)
        )
        if (nombre or 0) >= parametres(request).partenariats_max_par_campagne:
            raise conflit("Cette campagne a atteint son nombre maximal de partenariats.")
        objet = f"Mission : {activite.titre}"
    if p.apport:
        objet = f"{p.apport} ({objet})"
    partenariat = Partenariat(
        campagne_id=campagne.id,
        structure_id=p.structure_id,
        nature=p.nature,
        objet=objet[:200],
        statut=StatutPartenariat.PROMIS,
        repondu_le=p.cree_le,
    )
    session.add(partenariat)
    await session.flush()
    acces.tracer(
        session, ctx, request, "partenariat.cree", "partenariat", partenariat.id,
        {"campagne": campagne.reference, "structure": str(p.structure_id)},
    )  # fmt: skip
    # Qui a proposé suit désormais cette campagne depuis son espace.
    membre = (
        await session.scalar(
            select(Membre)
            .where(
                Membre.compte_id == p.compte_id,
                Membre.role == Role.PARTENAIRE,
                Membre.statut == StatutMembre.ACTIF,
                Membre.structure_id == p.structure_id,
            )
            .options(selectinload(Membre.campagnes))
            .with_for_update()
        )
        if p.compte_id
        else None
    )
    if membre and not membre.toutes_campagnes and campagne not in membre.campagnes:
        membre.campagnes.append(campagne)
    return campagne


@routeur.post("/admin/propositions/{proposition_id}/reponse", summary="Accepter ou décliner")
async def repondre(
    proposition_id: UUID,
    donnees: ReponseProposition,
    request: Request,
    ctx: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    p = await session.get(Proposition, proposition_id, with_for_update=True)
    if p is None:
        raise introuvable("Proposition inconnue")
    acces.verifier_revision(p, donnees.revision_attendue)
    if p.statut != StatutProposition.EN_ATTENTE:
        raise conflit("Cette proposition a déjà reçu une réponse.")
    details: dict[str, Any] = {"genre": p.genre}
    if donnees.reponse == "accepter":
        details["campagne"] = (await _accepter(session, ctx, request, p)).reference
        p.statut = StatutProposition.ACCEPTEE
    else:
        p.statut = StatutProposition.DECLINEE
    p.reponse, p.decide_par, p.decide_le = donnees.note, ctx.compte_id, horloge.maintenant()
    p.revision += 1
    acces.tracer(session, ctx, request, f"proposition.{p.statut}", "proposition", p.id, details)
    await session.commit()
    return (await _vues(session, [p]))[0]
