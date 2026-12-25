"""Ajouter une liste de centres depuis un fichier : le modèle, l'aperçu, puis l'enregistrement.

Le même fichier est envoyé deux fois : d'abord pour voir ce qui sera ajouté, puis pour l'ajouter.
Rien n'est gardé entre les deux."""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from annuaire import fichier as lecture
from annuaire.models import Centre
from annuaire.referentiel import simplifier
from annuaire.routes import VERIFICATION, tracer
from annuaire.schemas import FicheImportee, Ligne, ResultatImport
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/equipe/import", tags=["équipe"])
EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@routeur.get("/modele.xlsx", summary="Le fichier Excel à remplir")
async def modele(_: Principal = Depends(VERIFICATION)) -> Response:
    return Response(
        await run_in_threadpool(lecture.modele),
        media_type=EXCEL,
        headers={"Content-Disposition": 'attachment; filename="centres-yasal-sante.xlsx"'},
    )


def _a_completer(fiche: FicheImportee) -> list[str]:
    manque = []
    if not fiche.toujours_ouvert and not any(fiche.horaires):
        manque.append("horaires")
    if not fiche.services:
        manque.append("services")
    return manque


@routeur.post("", summary="Lire un fichier de centres, puis l'enregistrer en brouillons")
async def importer(
    enregistrer: bool = False,
    fichier: UploadFile = File(...),
    principal: Principal = Depends(VERIFICATION),
    session: AsyncSession = Depends(session_db),
) -> ResultatImport:
    """Une ligne en erreur ou un centre déjà connu est laissé de côté ; les autres s'ajoutent."""
    contenu = await fichier.read(lecture.POIDS_MAX + 1)
    if len(contenu) > lecture.POIDS_MAX:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Fichier trop lourd : 2 Mo au plus")
    try:
        lues = await run_in_threadpool(lecture.lire, contenu)
    except lecture.FichierRefuse as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    connus = {
        (simplifier(nom), commune)
        for nom, commune in (await session.execute(select(Centre.nom, Centre.commune))).all()
    }
    lignes = []
    for lue in lues:
        if lue.fiche is None:
            lignes.append(
                Ligne(
                    numero=lue.numero, nom=lue.nom, commune="", etat="erreur", erreurs=lue.erreurs
                )
            )
            continue
        cle = (simplifier(lue.fiche.nom), lue.fiche.commune)
        lignes.append(
            Ligne(
                numero=lue.numero,
                nom=lue.fiche.nom,
                commune=lue.fiche.commune,
                etat="deja" if cle in connus else "ajout",
                a_completer=_a_completer(lue.fiche),
            )
        )
        if cle in connus:
            continue
        connus.add(cle)
        if enregistrer:
            centre = Centre(**lue.fiche.model_dump())
            session.add(centre)
            await session.flush()
            tracer(session, principal, "centre.importe", "centre", centre.id)
    if enregistrer:
        await session.commit()
    return ResultatImport(enregistre=enregistrer, lignes=lignes)
