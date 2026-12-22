"""La progression : la sienne pour l'étudiant, celle de toute la promotion pour la gestion."""

import csv
import io
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from formation import acces, passage, suivi
from formation.models import Inscription, JournalAudit, StatutInscription
from formation.routes import GESTION, adresse_ip
from formation.schemas import Progression, ProgressionEtudiant
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["progression"])


@routeur.get("/promotions/{promotion_id}/progression", summary="Ma progression")
async def la_mienne(
    promotion_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Progression:
    moi = (await acces.membre(session, promotion_id, principal.id)).id
    return (await suivi.progressions(session, promotion_id, [moi], passage.maintenant()))[moi]


async def de_la_promotion(session: AsyncSession, promotion_id: UUID) -> list[ProgressionEtudiant]:
    await acces.promotion(session, promotion_id)
    inscriptions = {
        i.id: i
        for i in await session.scalars(
            select(Inscription)
            .where(
                Inscription.promotion_id == promotion_id,
                Inscription.statut == StatutInscription.ACCEPTEE,
            )
            .order_by(Inscription.numero)
        )
    }
    calculees = await suivi.progressions(
        session, promotion_id, list(inscriptions), passage.maintenant()
    )
    return [
        ProgressionEtudiant(
            **calculees[i.id].model_dump(),
            matricule=i.matricule or "",
            nom=i.nom,
            pseudonyme=i.pseudonyme,
        )
        for i in inscriptions.values()
    ]


@routeur.get("/equipe/promotions/{promotion_id}/progression", summary="Progression des étudiants")
async def lister(
    promotion_id: UUID,
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> list[ProgressionEtudiant]:
    return await de_la_promotion(session, promotion_id)


def _cellule(valeur: object) -> object:
    """Un nom saisi par un étudiant ne doit pas devenir une formule dans un tableur."""
    if isinstance(valeur, str) and valeur.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{valeur}"
    if isinstance(valeur, float):
        return str(valeur).replace(".", ",")
    return "" if valeur is None else valeur


COLONNES = {
    "matricule": "Matricule",
    "nom": "Nom",
    "pseudonyme": "Pseudonyme",
    "exercices_faits": "Exercices faits",
    "exercices_total": "Exercices proposés",
    "quiz_faits": "Quiz passés",
    "quiz_total": "Quiz proposés",
    "moyenne_quiz": "Moyenne des quiz sur 20",
    "examens_faits": "Examens blancs passés",
    "examens_total": "Examens blancs proposés",
    "moyenne_examens": "Moyenne des examens blancs sur 20",
    "exposes_faits": "Exposés présentés",
    "moyenne_exposes": "Moyenne des exposés sur 20",
    "questions_retenues": "Questions retenues",
    "staffs_suivis": "Staffs suivis",
    "staffs_total": "Staffs tenus",
    "moyenne_staffs": "Moyenne des exercices de staff sur 20",
}


@routeur.get("/equipe/promotions/{promotion_id}/progression.csv", summary="Pour un tableur")
async def exporter(
    promotion_id: UUID,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> Response:
    return await en_tableau(session, promotion_id, request, principal)


async def en_tableau(
    session: AsyncSession, promotion_id: UUID, request: Request, principal: Principal
) -> Response:
    lignes = await de_la_promotion(session, promotion_id)
    sortie = io.StringIO()
    redacteur = csv.writer(sortie, delimiter=";")
    redacteur.writerow(COLONNES.values())
    for ligne in lignes:
        redacteur.writerow([_cellule(getattr(ligne, champ)) for champ in COLONNES])
    journaliser(
        session,
        JournalAudit,
        action="progression.exportee",
        acteur_id=principal.id,
        objet_type="promotion",
        objet_id=promotion_id,
        details={"etudiants": len(lignes)},
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return Response(
        "\ufeff" + sortie.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="progression.csv"'},
    )
