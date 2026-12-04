"""Routes entre services, jamais appelées par un navigateur.

Caddy ferme `/interne/*` depuis l'extérieur ; les services les appellent sur le réseau interne de
Compose (`http://comptes:8000`), avec la clé partagée `COMPTES_CLE_SERVICES` dans l'en-tête
`X-Cle-Service`. Sans clé réglée, tout est refusé.
"""

import hmac
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from comptes.models import LiaisonTelegram, MessageTelegram
from comptes.routes.auth import _parametres
from socle.db import session_db

routeur = APIRouter(prefix="/interne/v1", tags=["entre services"], include_in_schema=False)


def service_reconnu(request: Request, x_cle_service: str = Header(default="")) -> None:
    attendue = _parametres(request).cle_services.get_secret_value()
    if not attendue or not hmac.compare_digest(x_cle_service.encode(), attendue.encode()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Service non reconnu")


class MessagePourCompte(BaseModel):
    compte_id: UUID
    texte: str = Field(min_length=1, max_length=4000)


class EnvoiTelegram(BaseModel):
    source: str = Field(pattern=r"^[a-z]{3,30}$")
    messages: list[MessagePourCompte] = Field(min_length=1, max_length=2000)


class BilanEnvoi(BaseModel):
    """Combien de messages partiront (comptes reliés) et combien non (comptes sans Telegram)."""

    relies: int
    non_relies: int


@routeur.post(
    "/telegram/messages",
    summary="Écrire, par le bot Telegram, aux comptes qui y sont reliés",
    dependencies=[Depends(service_reconnu)],
)
async def ecrire(
    envoi: EnvoiTelegram, request: Request, session: AsyncSession = Depends(session_db)
) -> BilanEnvoi:
    """Les messages vont dans la boîte d'envoi ; le service comptes-telegram les remet. Un compte
    non relié est compté, sans plus : la réponse ne dit pas lesquels."""
    if not _parametres(request).telegram_actif:
        return BilanEnvoi(relies=0, non_relies=len(envoi.messages))
    comptes = {m.compte_id for m in envoi.messages}
    relies = set(
        await session.scalars(
            select(LiaisonTelegram.utilisateur_id).where(
                LiaisonTelegram.utilisateur_id.in_(comptes)
            )
        )
    )
    nombre = 0
    for message in envoi.messages:
        if message.compte_id in relies:
            session.add(
                MessageTelegram(
                    utilisateur_id=message.compte_id, source=envoi.source, texte=message.texte
                )
            )
            nombre += 1
    await session.commit()
    return BilanEnvoi(relies=nombre, non_relies=len(envoi.messages) - nombre)
