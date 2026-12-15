"""Routes de l'API Campagnes. Chaque route nomme les rôles qu'elle admet et vérifie le périmètre
de campagne sur le serveur."""

from typing import Annotated

from fastapi import Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces
from campagnes.acces import Contexte
from campagnes.config import ParametresCampagnes
from campagnes.models import Campagne, Profil
from campagnes.referentiel import COORDINATION, PILOTAGE, Role, StatutDemande

# Listes : jamais une table entière dans une réponse. Une page, puis `apres` pour la suivante.
Limite = Annotated[int, Query(ge=1, le=50)]
Recherche = Annotated[str, Query(max_length=80)]

PILOTE = acces.exiger(*PILOTAGE)
COORDINATEUR = acces.exiger(*COORDINATION)
BENEVOLE = acces.comme_benevole
PARTENAIRE = acces.exiger(Role.PARTENAIRE)
PROPRIETAIRE_SEUL = acces.exiger(Role.PROPRIETAIRE)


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


def contient(texte: str) -> str:
    """Pour ILIKE : les caractères jokers de la saisie sont pris au pied de la lettre."""
    echappe = texte.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{echappe}%"


async def fiche_benevole(session: AsyncSession, ctx: Contexte) -> Profil:
    """La fiche du bénévole connecté : son espace ne s'ouvre que si elle est approuvée."""
    profil = await session.get(Profil, ctx.profil_id) if ctx.profil_id else None
    if profil is None or profil.statut_demande != StatutDemande.APPROUVEE:
        raise acces.refuser("Votre fiche doit être approuvée par le responsable des bénévoles.")
    return profil


async def campagnes_nommees(session: AsyncSession, ctx: Contexte) -> list[Campagne]:
    """Les campagnes que nomme l'accès d'un bénévole ou d'un partenaire."""
    return list(
        await session.scalars(
            select(Campagne).where(Campagne.id.in_(ctx.campagnes)).order_by(Campagne.numero)
        )
    )
