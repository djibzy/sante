"""Routes de l'API Campagnes. Chaque route nomme les rôles qu'elle admet et vérifie le périmètre
de campagne sur le serveur."""

from fastapi import Depends, HTTPException, Request, status

from campagnes import acces
from campagnes.acces import Contexte
from campagnes.config import ParametresCampagnes
from campagnes.referentiel import COORDINATION, PILOTAGE, Role

PILOTE = acces.exiger(*PILOTAGE)
COORDINATEUR = acces.exiger(*COORDINATION)
BENEVOLE = acces.exiger(Role.BENEVOLE)
PARTENAIRE = acces.exiger(Role.PARTENAIRE)


def parametres(request: Request) -> ParametresCampagnes:
    valeur: ParametresCampagnes = request.app.state.parametres
    return valeur


async def gestion_des_acces(ctx: Contexte = Depends(acces.contexte)) -> Contexte:
    if not ctx.gere_les_acces:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Les accès sont gérés par le propriétaire ou par une direction habilitée sur toutes "
            "les campagnes.",
        )
    return ctx


def invalide(message: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message)


def conflit(message: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, message)


def introuvable(message: str = "Fiche inconnue") -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, message)
