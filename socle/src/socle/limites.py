"""Limites de débit, en mémoire : contre l'envoi massif de commandes, d'essais de connexion ou
de demandes de suivi.

Une fenêtre glissante par limite et par origine, rangée dans l'application (chaque processus a
la sienne ; suffisant pour un serveur unique, à remplacer par un stockage partagé au-delà).

L'origine est l'adresse IP (`LimiteDebit`) ou, sur une route où la personne est connectée, son
compte (`LimiteParCompte`) : des personnes réunies derrière la même connexion (une salle, un
opérateur mobile) ne se bloquent pas entre elles.
"""

import math
import time
from collections import deque

from fastapi import Depends, HTTPException, Request, status

from socle.security import Principal, principal_optionnel

_MAX_ORIGINES = 50_000


def _duree(secondes: int) -> str:
    minutes = math.ceil(secondes / 60)
    return "une minute" if minutes <= 1 else f"{minutes} minutes"


class _Limite:
    origine = "cette connexion"

    def __init__(self, nom: str, nombre: int, secondes: int) -> None:
        self.nom = nom
        self.nombre = nombre
        self.secondes = secondes

    def _compter(self, request: Request, cle: str) -> None:
        etat: dict[str, dict[str, deque[float]]] = request.app.state.__dict__.setdefault(
            "limites_debit", {}
        )
        appels = etat.setdefault(self.nom, {})
        if len(appels) > _MAX_ORIGINES:
            appels.clear()  # protection mémoire : on repart de zéro plutôt que de saturer
        file = appels.setdefault(cle, deque())
        maintenant = time.monotonic()
        while file and maintenant - file[0] > self.secondes:
            file.popleft()
        if len(file) >= self.nombre:
            # L'attente réelle : jusqu'à ce que le plus ancien appel sorte de la fenêtre.
            attente = max(1, math.ceil(self.secondes - (maintenant - file[0])))
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                f"Trop de demandes depuis {self.origine}. Réessayez dans {_duree(attente)}.",
                headers={"Retry-After": str(attente)},
            )
        file.append(maintenant)


def _adresse(request: Request) -> str:
    return request.client.host if request.client else "inconnue"


class LimiteDebit(_Limite):
    """Par adresse IP : pour les routes ouvertes à tous (inscription, connexion, suivi public)."""

    def __call__(self, request: Request) -> None:
        self._compter(request, _adresse(request))


class LimiteParCompte(_Limite):
    """Par compte connecté ; par adresse si personne n'est connecté."""

    origine = "ce compte"

    def __call__(
        self, request: Request, principal: Principal | None = Depends(principal_optionnel)
    ) -> None:
        if principal is None:
            self._compter(request, f"ip:{_adresse(request)}")
        else:
            self._compter(request, f"compte:{principal.id}")
