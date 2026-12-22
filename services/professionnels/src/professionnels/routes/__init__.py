"""Routes de l'API : professionnel (compte connecté, puis diplôme vérifié), gestion
(professionnels:admin) et modération (professionnels:moderateur)."""

from typing import Any

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from professionnels.config import (
    ROLE_ADMIN_PROFESSIONNELS,
    ROLE_MODERATEUR,
    ParametresProfessionnels,
)
from professionnels.models import JournalAudit
from socle.audit import journaliser
from socle.security import Principal, exiger_role, exiger_un_role

GESTION = exiger_role(ROLE_ADMIN_PROFESSIONNELS)
EQUIPE = exiger_un_role(ROLE_ADMIN_PROFESSIONNELS, ROLE_MODERATEUR)


def MODERATION(principal: Principal = Depends(EQUIPE)) -> Principal:  # noqa: N802
    """Le rôle doit être donné en propre : ni la gestion ni l'administrateur général, qui a tous
    les autres rôles, ne lisent un diplôme sans avoir été désignés."""
    if ROLE_MODERATEUR not in principal.roles:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Réservé aux modérateurs désignés")
    return principal


def parametres(request: Request) -> ParametresProfessionnels:
    valeur: ParametresProfessionnels = request.app.state.parametres
    return valeur


def tracer(
    session: AsyncSession,
    request: Request,
    principal: Principal,
    action: str,
    objet_type: str,
    objet_id: object,
    **details: Any,
) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type=objet_type,
        objet_id=objet_id,
        details=details,
        adresse_ip=request.client.host if request.client else None,
    )
