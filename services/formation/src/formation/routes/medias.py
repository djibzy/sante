"""Déposer une image ou un son, et les lire si l'on a droit à la question."""

import asyncio
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from formation import acces, medias, passage, revision
from formation.config import ROLE_ADMIN_FORMATION, ROLE_RELECTEUR
from formation.models import (
    Inscription,
    JournalAudit,
    Media,
    Question,
    Serie,
    StatutInscription,
    StatutSerie,
)
from formation.routes import GESTION, adresse_ip
from formation.schemas import MediaVue
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["images et sons"])


@routeur.post(
    "/equipe/medias", status_code=status.HTTP_201_CREATED, summary="Déposer une image ou un son"
)
async def deposer(
    fichier: UploadFile,
    request: Request,
    principal: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> MediaVue:
    contenu = await fichier.read(medias.POIDS_MAX + 1)
    try:
        type_mime, net = await asyncio.to_thread(medias.preparer, contenu)
    except medias.MediaRefuse as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    media = Media(type_mime=type_mime, contenu=net, cree_le=passage.maintenant())
    session.add(media)
    await session.flush()
    journaliser(
        session,
        JournalAudit,
        action="media.depose",
        acteur_id=principal.id,
        objet_type="media",
        objet_id=media.id,
        details={"type": type_mime, "octets": len(net)},
        adresse_ip=adresse_ip(request),
    )
    await session.commit()
    return MediaVue.model_validate(media)


@routeur.get("/medias/{media_id}", summary="Une image ou un son d'une question")
async def lire(
    media_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Response:
    """L'image se voit avec la question. L'explication parlée donne la réponse : elle suit la même
    règle que la correction."""
    if not (principal.a_role(ROLE_ADMIN_FORMATION) or principal.a_role(ROLE_RELECTEUR)):
        instant = passage.maintenant()
        corrige = (Question.audio_id == media_id) | (Question.audio_bambara_id == media_id)
        permis = await session.scalar(
            select(Question.id)
            .join(Serie, Serie.id == Question.serie_id)
            .join(Inscription, Inscription.promotion_id == Serie.promotion_id)
            .where(
                Inscription.compte_id == principal.id,
                Inscription.statut != StatutInscription.REFUSEE,
                acces.est_ouvert(instant) | Serie.est_libre,
                Serie.statut == StatutSerie.PUBLIEE,
                Serie.ouvre_le <= instant,
                (Question.image_id == media_id)
                | (corrige & revision.permises(Serie.promotion_id, Inscription.id, instant)),
            )
            .limit(1)
        )
        if permis is None:
            raise acces.introuvable("Fichier")
    media = await session.get(Media, media_id)
    if media is None:
        raise acces.introuvable("Fichier")
    return Response(
        media.contenu,
        media_type=media.type_mime,
        headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"},
    )
