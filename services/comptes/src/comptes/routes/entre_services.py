"""Entre services, suite de `interne` : écrire à toute une équipe, et mettre un nom sur un compte.
Mêmes règles : réseau interne seulement, clé partagée exigée."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import any_, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from comptes import groupes
from comptes.models import LiaisonTelegram, MessageTelegram, Utilisateur
from comptes.routes.auth import _parametres
from comptes.routes.interne import ROLES_DELEGUES, service_reconnu
from socle.db import session_db
from socle.security import ROLE_ADMIN

routeur = APIRouter(
    prefix="/interne/v1",
    tags=["entre services"],
    include_in_schema=False,
    dependencies=[Depends(service_reconnu)],
)


class MessageEquipe(BaseModel):
    source: str = Field(pattern=r"^[a-z]{3,30}$")
    roles: list[str] = Field(min_length=1, max_length=10)
    texte: str = Field(min_length=1, max_length=4000)
    bouton: groupes.Bouton | None = None


@routeur.post("/equipe/messages", summary="Écrire, par le bot, à l'équipe du service appelant")
async def ecrire_a_l_equipe(
    envoi: MessageEquipe, request: Request, session: AsyncSession = Depends(session_db)
) -> dict[str, int]:
    """Seulement ses propres rôles. Une personne qui en porte deux reçoit un seul message."""
    p = _parametres(request)
    if not set(envoi.roles) <= ROLES_DELEGUES.get(envoi.source, frozenset()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ces rôles ne sont pas ceux de ce service")
    if not p.telegram_actif:
        return {"envoyes": 0}
    comptes = list(
        await session.scalars(
            select(Utilisateur.id)
            .join(LiaisonTelegram, LiaisonTelegram.utilisateur_id == Utilisateur.id)
            .where(
                Utilisateur.est_actif,
                or_(*(literal(r) == any_(Utilisateur.roles) for r in envoi.roles)),
            )
        )
    )
    bouton = envoi.bouton.pour_telegram(envoi.source, p.telegram_bot) if envoi.bouton else None
    for compte in comptes:
        session.add(
            MessageTelegram(
                utilisateur_id=compte, source=envoi.source, texte=envoi.texte, bouton=bouton
            )
        )
    await session.commit()
    return {"envoyes": len(comptes)}


class MessageDirection(BaseModel):
    source: str = Field(pattern=r"^[a-z]{3,30}$")
    texte: str = Field(min_length=1, max_length=1000)


@routeur.post("/direction/messages", summary="Dire à la direction qu'une demande l'attend")
async def ecrire_a_la_direction(
    envoi: MessageDirection, request: Request, session: AsyncSession = Depends(session_db)
) -> dict[str, int]:
    if not _parametres(request).telegram_actif:
        return {"envoyes": 0}
    comptes = list(
        await session.scalars(
            select(Utilisateur.id)
            .join(LiaisonTelegram, LiaisonTelegram.utilisateur_id == Utilisateur.id)
            .where(Utilisateur.est_actif, literal(ROLE_ADMIN) == any_(Utilisateur.roles))
        )
    )
    session.add_all(
        MessageTelegram(utilisateur_id=c, source=envoi.source, texte=envoi.texte) for c in comptes
    )
    await session.commit()
    return {"envoyes": len(comptes)}


class DemandeNoms(BaseModel):
    comptes: list[UUID] = Field(max_length=200)


@routeur.post("/comptes/noms", summary="Le nom de chaque compte encore ouvert")
async def noms(
    demande: DemandeNoms, session: AsyncSession = Depends(session_db)
) -> dict[UUID, str]:
    lignes = await session.execute(
        select(Utilisateur.id, Utilisateur.nom).where(
            Utilisateur.id.in_(demande.comptes), Utilisateur.est_actif
        )
    )
    return {compte: nom for compte, nom in lignes.all()}
