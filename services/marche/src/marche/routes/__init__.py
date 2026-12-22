"""Routes du marché : public (catalogue, panier, commandes), vendeur (compte qui tient une
boutique) et équipe (marche:admin)."""

from fastapi import HTTPException, Request, status

from marche.config import ROLE_ADMIN_MARCHE, ParametresMarche
from socle.security import exiger_role

EQUIPE = exiger_role(ROLE_ADMIN_MARCHE)


def parametres(request: Request) -> ParametresMarche:
    valeur: ParametresMarche = request.app.state.parametres
    return valeur


def adresse_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def introuvable(quoi: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{quoi} introuvable")
