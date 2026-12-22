"""Routes de l'API Formation : étudiant (compte connecté), équipe (formation:admin) et relecture
(formation:relecteur), et la personne désignée par une école abonnée."""

from fastapi import Depends, HTTPException, Request, status

from formation.config import ROLE_ADMIN_FORMATION, ROLE_RELECTEUR, ParametresFormation
from socle.security import Principal, exiger_role, exiger_un_role

GESTION = exiger_role(ROLE_ADMIN_FORMATION)
EQUIPE = exiger_un_role(ROLE_ADMIN_FORMATION, ROLE_RELECTEUR)


def RELECTURE(principal: Principal = Depends(EQUIPE)) -> Principal:  # noqa: N802
    """Le rôle doit être donné en propre : l'administrateur général, qui a tous les autres, ne
    peut pas valider des questions de santé à la place d'un professionnel."""
    if ROLE_RELECTEUR not in principal.roles:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Réservé au professionnel de santé qui relit les questions"
        )
    return principal


def parametres(request: Request) -> ParametresFormation:
    valeur: ParametresFormation = request.app.state.parametres
    return valeur


def adresse_ip(request: Request) -> str | None:
    return request.client.host if request.client else None
