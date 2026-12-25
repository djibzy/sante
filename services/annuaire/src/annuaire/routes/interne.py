"""Ce que Comptes annonce à l'annuaire : un compte supprimé, ou qui change de nom ou de numéro.

Jamais ouvert à l'extérieur : Caddy n'envoie ici que `/api/*` et `/sante`, et la clé partagée entre
les services est exigée."""

import hmac
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from annuaire.models import JournalAudit, MembreEquipe
from annuaire.routes import parametres
from socle.audit import journaliser
from socle.db import session_db

routeur = APIRouter(prefix="/interne/v1", tags=["entre services"], include_in_schema=False)


def service_reconnu(request: Request, x_cle_service: str = Header(default="")) -> None:
    attendue = parametres(request).cle_services.get_secret_value()
    if not attendue or not hmac.compare_digest(x_cle_service.encode(), attendue.encode()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Service non reconnu")


class Identite(BaseModel):
    nom: str = Field(min_length=1, max_length=120)
    telephone: str = Field(min_length=1, max_length=20)


@routeur.put(
    "/comptes/{compte_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Un compte a changé de nom ou de numéro",
    dependencies=[Depends(service_reconnu)],
)
async def changer(
    compte_id: UUID, identite: Identite, session: AsyncSession = Depends(session_db)
) -> None:
    await session.execute(
        update(MembreEquipe)
        .where(MembreEquipe.compte_id == compte_id)
        .values(nom=identite.nom, telephone=identite.telephone)
    )
    await session.commit()


@routeur.delete(
    "/comptes/{compte_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Un compte est supprimé : la personne quitte l'équipe",
    dependencies=[Depends(service_reconnu)],
)
async def oublier(compte_id: UUID, session: AsyncSession = Depends(session_db)) -> None:
    """Son nom et son numéro s'effacent ; l'historique des fiches garde l'action, sans nom."""
    retires = list(
        await session.scalars(
            delete(MembreEquipe)
            .where(MembreEquipe.compte_id == compte_id)
            .returning(MembreEquipe.role)
        )
    )
    if retires:
        journaliser(
            session,
            JournalAudit,
            action="membre.compte_supprime",
            objet_type="compte",
            objet_id=compte_id,
            details={"roles": retires},
        )
    await session.commit()
