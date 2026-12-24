"""Routes de l'API Prestations : page publique, gestion (prestations:admin) et tournée
(prestations:terrain)."""

from collections.abc import Awaitable, Callable

from fastapi import Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from prestations.config import ROLE_ADMIN_PRESTATIONS, ROLE_TERRAIN, ParametresPrestations
from prestations.reglages import lire as lire_reglages
from socle.db import session_db
from socle.security import Principal, exiger_role, exiger_un_role, refus_second_code


def _avec_reglages(role: Callable[..., Principal]) -> Callable[..., Awaitable[Principal]]:
    """Le rôle, puis le second code si la gestion l'exige à l'écran (en plus du réglage du
    serveur, déjà vérifié avec le rôle)."""

    async def _verifier(
        principal: Principal = Depends(role), session: AsyncSession = Depends(session_db)
    ) -> Principal:
        if not principal.second_facteur and (await lire_reglages(session)).second_code_exige:
            raise refus_second_code()
        return principal

    return _verifier


GESTION = _avec_reglages(exiger_role(ROLE_ADMIN_PRESTATIONS))
TERRAIN = _avec_reglages(exiger_un_role(ROLE_TERRAIN, ROLE_ADMIN_PRESTATIONS))
CLE = Query(None, max_length=64, description="Clé du lien reçu")


def parametres(request: Request) -> ParametresPrestations:
    valeur: ParametresPrestations = request.app.state.parametres
    return valeur


def adresse_ip(request: Request) -> str | None:
    return request.client.host if request.client else None
