"""Postes de l'équipe et leurs autorisations.

La gestion crée des postes (vendeuse, responsable des devis…) et coche pour chacun ce qu'il
permet. Une personne de la gestion sans poste a tous les droits, comme avant les postes.

Personne ne donne plus qu'il n'a : un poste ne se crée, ne se modifie ou ne se donne qu'avec des
autorisations que l'on a soi-même. Chaque appel de la gestion vérifie l'autorisation sur le
serveur (``exiger``), l'interface ne fait que cacher ce qui serait refusé.
"""

from collections.abc import Callable, Coroutine
from enum import StrEnum
from typing import Any

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from boutique.config import ROLE_ADMIN_BOUTIQUE
from boutique.equipe.etats import RoleMembre
from socle.db import session_db
from socle.security import Principal, exiger_role


class Autorisation(StrEnum):
    COMMANDES_VOIR = "commandes.voir"
    COMMANDES_TRAITER = "commandes.traiter"
    COMMANDES_CONFIER = "commandes.confier"
    COMMANDES_AVIS = "commandes.avis"
    PAIEMENTS = "paiements"
    CLIENTS = "clients"
    CATALOGUE = "catalogue"
    LIVRAISONS = "livraisons"
    CHIFFRES = "chiffres"
    EQUIPE_MEMBRES = "equipe.membres"
    EQUIPE_POSTES = "equipe.postes"


TOUTES = frozenset(Autorisation)

# Dans l'ordre de l'écran, par groupe.
GROUPES: list[tuple[str, list[Autorisation]]] = [
    (
        "Commandes et devis",
        [
            Autorisation.COMMANDES_VOIR,
            Autorisation.COMMANDES_TRAITER,
            Autorisation.COMMANDES_CONFIER,
            Autorisation.COMMANDES_AVIS,
            Autorisation.PAIEMENTS,
        ],
    ),
    ("Clients", [Autorisation.CLIENTS]),
    ("Boutique", [Autorisation.CATALOGUE, Autorisation.LIVRAISONS, Autorisation.CHIFFRES]),
    ("Équipe", [Autorisation.EQUIPE_MEMBRES, Autorisation.EQUIPE_POSTES]),
]

LIBELLES: dict[Autorisation, str] = {
    Autorisation.COMMANDES_VOIR: "Voir les commandes et les demandes de devis",
    Autorisation.COMMANDES_TRAITER: (
        "Accepter les demandes : établir les devis, corriger les articles, faire avancer les "
        "commandes"
    ),
    Autorisation.COMMANDES_CONFIER: "Confier une commande à un partenaire ou à l'équipe",
    Autorisation.COMMANDES_AVIS: "Donner son avis sur une commande ou un devis",
    Autorisation.PAIEMENTS: "Encaisser, rembourser et émettre les factures",
    Autorisation.CLIENTS: "Écrire aux clients et relire leurs avis",
    Autorisation.CATALOGUE: "Catalogue, prix, stock et codes de réduction",
    Autorisation.LIVRAISONS: "Livraisons, zones et livreurs",
    Autorisation.CHIFFRES: "Tableau de bord et exports comptables",
    Autorisation.EQUIPE_MEMBRES: "Ajouter ou retirer des personnes et leur donner un poste",
    Autorisation.EQUIPE_POSTES: "Créer et modifier les postes et leurs autorisations",
}

REFUS = "Votre poste ne permet pas cette action : demandez-le à la gestion"


async def droits_de(session: AsyncSession, principal: Principal) -> frozenset[Autorisation]:
    """Les autorisations d'une personne de la gestion : celles de son poste, ou toutes si elle
    n'en a pas (gérante, ou personne de la gestion ajoutée avant les postes)."""
    # Import ici : models importe les états de l'équipe.
    from boutique.models import MembreEquipe

    if not principal.a_role(ROLE_ADMIN_BOUTIQUE):
        return frozenset()
    membre = await session.scalar(
        select(MembreEquipe)
        .where(MembreEquipe.compte_id == principal.id)
        .options(selectinload(MembreEquipe.poste))
    )
    if membre is None or membre.poste is None or membre.role != RoleMembre.GESTION:
        return TOUTES
    if not membre.est_actif:
        return frozenset()
    return frozenset(Autorisation(a) for a in membre.poste.autorisations if a in TOUTES)


_gestion = exiger_role(ROLE_ADMIN_BOUTIQUE)


def exiger(
    *autorisations: Autorisation,
) -> Callable[..., Coroutine[Any, Any, Principal]]:
    """Dépendance : la personne a le rôle de la gestion et l'une de ces autorisations."""

    async def _verifier(
        principal: Principal = Depends(_gestion), session: AsyncSession = Depends(session_db)
    ) -> Principal:
        droits = await droits_de(session, principal)
        if not any(a in droits for a in autorisations):
            raise HTTPException(status.HTTP_403_FORBIDDEN, REFUS)
        return principal

    return _verifier


def valeurs(autorisations: list[str] | frozenset[Autorisation]) -> list[Autorisation]:
    """Les autorisations connues, dans l'ordre de l'écran."""
    connues = {str(a) for a in autorisations}
    return [a for a in Autorisation if a.value in connues]


async def est_proprietaire(session: AsyncSession, principal: Principal) -> bool:
    """Le propriétaire : une personne de la gestion qu'aucun poste ne limite (celle qui a
    ouvert la boutique, ou qu'on a ajoutée à la gestion sans poste). Les réglages de la
    boutique (numéro WhatsApp, prix des logos) n'appartiennent qu'à lui : aucun poste ne les
    donne, même avec toutes les cases cochées."""
    from boutique.models import MembreEquipe

    if not principal.a_role(ROLE_ADMIN_BOUTIQUE):
        return False
    membre = await session.scalar(
        select(MembreEquipe).where(MembreEquipe.compte_id == principal.id)
    )
    if membre is None:
        return True
    return membre.role == RoleMembre.GESTION and membre.est_actif and membre.poste_id is None


REFUS_PROPRIETAIRE = "Seul le propriétaire de la boutique peut changer ce réglage"


async def exiger_proprietaire(
    principal: Principal = Depends(_gestion), session: AsyncSession = Depends(session_db)
) -> Principal:
    """Dépendance : la personne est le propriétaire de la boutique."""
    if not await est_proprietaire(session, principal):
        raise HTTPException(status.HTTP_403_FORBIDDEN, REFUS_PROPRIETAIRE)
    return principal
