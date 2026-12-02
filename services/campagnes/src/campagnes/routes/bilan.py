"""Le bilan d'une campagne, pour le pilotage : à l'écran et en tableur."""

from functools import partial
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, bilans, documents, exports, horloge, indicateurs, moyens, vues
from campagnes.acces import Contexte
from campagnes.models import Action, Activite, Risque, Structure
from campagnes.routes import PILOTE, parametres
from socle.db import session_db
from socle.tableurs import en_csv

routeur = APIRouter(prefix="/api/v1", tags=["bilan"])


@routeur.get("/campagnes/{reference}/bilan", summary="Bilan : prévu, déclaré, relu")
async def bilan(
    reference: str,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    return await bilans.lire(session, await acces.campagne(session, ctx, reference))


@routeur.get("/campagnes/{reference}/bilan.csv", summary="Le bilan digital en tableur")
async def bilan_csv(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> Response:
    campagne = await acces.campagne(session, ctx, reference)
    donnees = await bilans.lire(session, campagne)
    lignes = [
        (
            ligne["nom_reseau"],
            ligne["nom_format"],
            ligne["libelle"],
            ligne["cible"],
            ligne["declare"]["affichage"],
            ligne["declare"]["parts"],
            ligne["relu"]["affichage"],
            ligne["relu"]["parts"],
        )
        for ligne in donnees["digital"]["lignes"]
    ]
    acces.tracer(session, ctx, request, "bilan.exporte", "campagne", campagne.reference)
    await session.commit()
    contenu = en_csv(
        ("Réseau", "Format", "Compteur", "Cible", "Déclaré", "Relevés", "Relu", "Relevés relus"),
        lignes,
    )
    return Response(
        contenu,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="bilan-{campagne.reference}.csv"'},
    )


@routeur.get("/campagnes/{reference}/rapport.pdf", summary="Le rapport de la campagne (PDF)")
async def rapport(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> Response:
    """Cadrage, ce qui a été fait, indicateurs, plan d'action, risques, budget, partenariats,
    avis des bénévoles, évaluation : de quoi rendre compte à une structure ou à un partenaire.
    Aucune fiche de bénévole n'y figure."""
    campagne = await acces.campagne(session, ctx, reference)
    activites = list(
        await session.scalars(select(Activite).where(Activite.campagne_id == campagne.id))
    )
    structure = (
        await session.get(Structure, campagne.structure_id) if campagne.structure_id else None
    )
    actions = list(
        await session.scalars(
            select(Action)
            .where(Action.campagne_id == campagne.id)
            .order_by(Action.position, Action.id)
        )
    )
    titres = {a.id: a.titre for a in actions}
    risques = await session.scalars(
        select(Risque).where(Risque.campagne_id == campagne.id).order_by(Risque.id)
    )
    contenu = documents.rapport_pdf(
        documents.Rapport(
            emetteur=parametres(request).nom_service,
            campagne=vues.campagne_detail(
                campagne, activites, structure, parametres(request), complet=True
            ),
            bilan=await bilans.lire(session, campagne),
            actions=[vues.action(a, titres) for a in actions],
            risques=[vues.risque(r) for r in risques],
            indicateurs=await indicateurs.lire(session, campagne),
            editee_le=horloge.aujourd_hui(),
            annexes=documents.annexes_moyens(await moyens.tableau(session, campagne)),
        )
    )
    acces.tracer(session, ctx, request, "rapport.exporte", "campagne", campagne.reference)
    await session.commit()
    return Response(
        contenu,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="rapport-{campagne.reference}.pdf"'},
    )


@routeur.get(
    "/campagnes/{reference}/export.zip", summary="L'export de la campagne, sans donnée nominative"
)
async def exporter_la_campagne(
    reference: str,
    request: Request,
    fichiers: bool = False,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> Response:
    """Une archive ZIP : cadrage, activités, contenus, plans, plan d'action, risques,
    indicateurs, budget, partenariats, bilan, rapport, et les fichiers si `fichiers` est vrai et
    qu'ils ne pèsent pas trop. Ni fiche de bénévole, ni mission nommée, ni relevé."""
    campagne = await acces.campagne(session, ctx, reference)
    p = parametres(request)
    matiere = await exports.rassembler(session, campagne, p)
    contenu, details = await run_in_threadpool(
        partial(
            exports.composer,
            matiere,
            avec_fichiers=fichiers,
            poids_max=p.export_fichiers_octets_max,
        )
    )
    acces.tracer(
        session, ctx, request, "campagne.exportee", "campagne", campagne.reference, details
    )
    await session.commit()
    return Response(
        contenu,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="campagne-{campagne.reference}.zip"'
        },
    )
