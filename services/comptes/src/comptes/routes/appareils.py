"""« Mon compte » : les appareils où je suis connecté, et en déconnecter un.

Un appareil est un jeton de rafraîchissement encore ouvert. Déconnecté, il ne peut plus renouveler
son jeton d'accès : il perd l'accès dans les quinze minutes au plus."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from comptes.jetons import empreinte
from comptes.models import JetonRafraichissement, JournalAudit, Utilisateur
from comptes.routes.auth import NOM_COOKIE, _ip
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1/auth", tags=["mes appareils"])


class Appareil(BaseModel):
    id: UUID
    nom: str
    vu_le: datetime
    actuel: bool


class EtatSession(BaseModel):
    connecte: bool


def _ouverts(utilisateur_id: UUID) -> tuple[object, ...]:
    return (
        JetonRafraichissement.utilisateur_id == utilisateur_id,
        JetonRafraichissement.revoque_le.is_(None),
        JetonRafraichissement.expire_le > datetime.now(UTC),
    )


@routeur.get("/session", summary="Ce navigateur a-t-il une session ouverte ?")
async def session_ouverte(
    jeton_cookie: str | None = Cookie(default=None, alias=NOM_COOKIE),
    session: AsyncSession = Depends(session_db),
) -> EtatSession:
    """Oui ou non, rien d'autre : la page d'accueil montre « Mon compte » sans renouveler le jeton,
    ce qui gênerait un autre site ouvert au même moment."""
    if not jeton_cookie:
        return EtatSession(connecte=False)
    trouve = await session.scalar(
        select(JetonRafraichissement.id)
        .join(Utilisateur, Utilisateur.id == JetonRafraichissement.utilisateur_id)
        .where(
            JetonRafraichissement.empreinte == empreinte(jeton_cookie),
            JetonRafraichissement.revoque_le.is_(None),
            JetonRafraichissement.expire_le > datetime.now(UTC),
            Utilisateur.est_actif,
        )
    )
    return EtatSession(connecte=trouve is not None)


@routeur.get("/appareils", summary="Les appareils où je suis connecté")
async def lister(
    principal: Principal = Depends(principal_requis),
    jeton_cookie: str | None = Cookie(default=None, alias=NOM_COOKIE),
    session: AsyncSession = Depends(session_db),
) -> list[Appareil]:
    ici = empreinte(jeton_cookie) if jeton_cookie else ""
    jetons = await session.scalars(
        select(JetonRafraichissement)
        .where(*_ouverts(principal.id))  # type: ignore[arg-type]
        .order_by(JetonRafraichissement.cree_le.desc())
    )
    appareils = [
        Appareil(
            id=j.id,
            nom="Navigateur" if j.appareil in (None, "navigateur") else str(j.appareil),
            vu_le=j.cree_le,
            actuel=j.empreinte == ici,
        )
        for j in jetons
    ]
    return sorted(appareils, key=lambda a: not a.actuel)


def _tracer(session: AsyncSession, request: Request, principal: Principal, nombre: int) -> None:
    journaliser(
        session,
        JournalAudit,
        action="session.appareil_deconnecte",
        acteur_id=principal.id,
        objet_type="utilisateur",
        objet_id=principal.id,
        details={"nombre": nombre},
        adresse_ip=_ip(request),
    )


@routeur.delete(
    "/appareils/{appareil_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Déconnecter un appareil",
)
async def deconnecter(
    appareil_id: UUID,
    request: Request,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> None:
    """L'appareil a pu renouveler son jeton depuis que la liste est affichée : on suit la chaîne
    jusqu'au jeton encore ouvert."""
    suivant: UUID | None = appareil_id
    jeton: JetonRafraichissement | None = None
    while suivant is not None:
        jeton = await session.get(JetonRafraichissement, suivant, with_for_update=True)
        if jeton is None or jeton.utilisateur_id != principal.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Appareil introuvable")
        suivant = jeton.remplace_par
    if jeton is not None and jeton.revoque_le is None:
        jeton.revoque_le = datetime.now(UTC)
        _tracer(session, request, principal, 1)
        await session.commit()


@routeur.delete(
    "/appareils",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Déconnecter tous les autres appareils",
)
async def deconnecter_les_autres(
    request: Request,
    principal: Principal = Depends(principal_requis),
    jeton_cookie: str | None = Cookie(default=None, alias=NOM_COOKIE),
    session: AsyncSession = Depends(session_db),
) -> None:
    coupes = list(
        await session.scalars(
            update(JetonRafraichissement)
            .where(
                *_ouverts(principal.id),  # type: ignore[arg-type]
                JetonRafraichissement.empreinte
                != (empreinte(jeton_cookie) if jeton_cookie else ""),
            )
            .values(revoque_le=datetime.now(UTC))
            .returning(JetonRafraichissement.id)
        )
    )
    if coupes:
        _tracer(session, request, principal, len(coupes))
    await session.commit()
