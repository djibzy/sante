"""La capture d'écran jointe à un relevé : la preuve que la publication a bien eu lieu.

Le bénévole la joint à son propre relevé ; la direction la lit en relisant. Une image seulement,
réencodée sans métadonnée, jamais servie par une adresse publique, effacée avec le relevé à la fin
de la conservation. Une capture peut montrer des noms ou des commentaires d'autres personnes :
elle n'est lue que par le bénévole et le pilotage de la campagne.
"""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from campagnes import acces, digital, fichiers, horloge, vues
from campagnes.acces import Contexte
from campagnes.models import Affectation, PlanDigital, ReleveDigital
from campagnes.referentiel import PILOTAGE, MotifRevue, Role, StatutMission, StatutReleve
from campagnes.routes import BENEVOLE, conflit, introuvable, invalide, parametres
from campagnes.routes.espaces import LIMITE_SAISIES
from socle import uuid7
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["digital"])

CAPTURE_MAX = 5 * 1024 * 1024
LECTEURS = acces.exiger(*PILOTAGE, Role.BENEVOLE)
PAS_A_MOI = "Ce relevé ne vous appartient pas."


async def _releve(
    session: AsyncSession, ctx: Contexte, releve_id: UUID, *, verrou: bool = False
) -> tuple[ReleveDigital, Affectation]:
    requete = (
        select(ReleveDigital, Affectation)
        .join(Affectation, Affectation.id == ReleveDigital.affectation_id)
        .where(ReleveDigital.id == releve_id)
    )
    if verrou:
        requete = requete.with_for_update(of=ReleveDigital)
    ligne = (await session.execute(requete)).first()
    if ligne is None or not ctx.couvre(ligne[0].campagne_id):
        raise introuvable(PAS_A_MOI)
    releve, mission = ligne
    if ctx.role == Role.BENEVOLE and mission.profil_id != ctx.profil_id:
        raise introuvable(PAS_A_MOI)
    return releve, mission


@routeur.post(
    "/espace-benevole/digital/releves/{releve_id}/capture",
    summary="Joindre une capture d'écran de ma publication (elle remplace la précédente)",
    dependencies=[LIMITE_SAISIES],
)
async def joindre_une_capture(
    releve_id: UUID,
    request: Request,
    fichier: UploadFile = File(...),
    ctx: Contexte = Depends(BENEVOLE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    releve, mission = await _releve(session, ctx, releve_id, verrou=True)
    campagne = await acces.campagne_par_id(session, ctx, releve.campagne_id)
    acces.ouverte(campagne)
    acces.nominatif_ouvert(campagne, parametres(request))
    if mission.statut == StatutMission.ANNULEE:
        raise conflit("Cette mission est annulée : elle ne reçoit plus de preuve.")
    plan = await session.get(PlanDigital, mission.plan_id) if mission.plan_id else None
    if plan is not None:
        digital.verifier_fenetre(plan, horloge.maintenant())
    octets = await fichier.read(CAPTURE_MAX + 1)
    if len(octets) > CAPTURE_MAX:
        raise invalide("Capture trop lourde : 5 Mo au plus.")
    try:
        reconnu = await run_in_threadpool(fichiers.reconnaitre_capture, octets)
    except fichiers.FichierRefuse as exc:
        raise invalide(str(exc)) from exc
    # Un nouveau nom à chaque capture : l'ancienne image, que plus rien ne cite, est retirée par
    # l'entretien de la nuit.
    releve.capture_id, releve.capture_extension = uuid7(), reconnu.extension
    cible = fichiers.chemin_capture(fichiers.dossier(parametres(request)), releve)
    assert cible is not None
    await run_in_threadpool(fichiers.ecrire_a, cible, reconnu.contenu)
    # Une preuve nouvelle se relit : le relevé repart « à relire », la dernière version relue
    # reste comptée en attendant.
    releve.statut, releve.motif_revue = StatutReleve.SOUMIS, MotifRevue.A_VERIFIER
    releve.soumis_le = horloge.maintenant()
    releve.relu_par = releve.relu_le = None
    releve.revision += 1
    acces.tracer(
        session, ctx, request, "digital.capture", "releve", releve.id,
        {"campagne": campagne.reference, "taille": len(reconnu.contenu)},
    )  # fmt: skip
    await session.commit()
    return vues.releve(releve, equipe=False)


@routeur.get("/releves-digitaux/{releve_id}/capture", summary="Voir la capture jointe à un relevé")
async def voir_la_capture(
    releve_id: UUID,
    request: Request,
    ctx: Contexte = Depends(LECTEURS),
    session: AsyncSession = Depends(session_db),
) -> FileResponse:
    releve, _ = await _releve(session, ctx, releve_id)
    cible = fichiers.chemin_capture(fichiers.dossier(parametres(request)), releve)
    if cible is None or not await run_in_threadpool(cible.is_file):
        raise introuvable("Aucune capture n'est jointe à ce relevé.")
    types = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}
    return FileResponse(
        cible,
        media_type=types.get(releve.capture_extension, "application/octet-stream"),
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": "inline",
        },
    )
