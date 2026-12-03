"""Limites de débit, partagées par la base : contre l'envoi massif de commandes, d'essais de
connexion ou de demandes de suivi.

Les appels acceptés sont notés dans la base PostgreSQL du service (table `limites_debit`,
déclarée par chaque service avec `LimiteDebitMixin`) : tous les processus d'un service, et un
service redémarré, voient les mêmes. Aucun service de plus n'est nécessaire.

Fenêtre glissante exacte, comme avant en mémoire : au plus `nombre` appels acceptés pendant les
`secondes` précédentes ; l'attente annoncée est celle du plus ancien appel encore compté. Un
appel refusé n'est pas noté. Un verrou de transaction par limite et par origine fait passer les
appels simultanés l'un après l'autre : deux processus ne prennent jamais la même dernière place.

L'origine est l'adresse IP (`LimiteDebit`) ou, sur une route où la personne est connectée, son
compte (`LimiteParCompte`) : des personnes réunies derrière la même connexion (une salle, un
opérateur mobile) ne se bloquent pas entre elles. Une ligne ne garde que le nom de la limite,
l'origine (adresse ou identifiant de compte) et l'heure de l'appel ; elle est effacée dès que sa
fenêtre est passée.
"""

import math
import time

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import BigInteger, Double, Identity, Index, String, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from socle.security import Principal, principal_optionnel

# Entre deux effacements de toutes les lignes passées, dans un même processus. Les lignes d'une
# origine encore active sont effacées à chacun de ses appels.
_EFFACEMENT_SECONDES = 600

_VERROU = text("SELECT pg_advisory_xact_lock(hashtextextended(:nom || ' ' || :cle, 0))")
_OUBLIER = text("DELETE FROM limites_debit WHERE nom = :nom AND cle = :cle AND instant < :depuis")
_COMPTER = text("SELECT count(*), min(instant) FROM limites_debit WHERE nom = :nom AND cle = :cle")
_NOTER = text(
    "INSERT INTO limites_debit (nom, cle, instant, expire) VALUES (:nom, :cle, :instant, :expire)"
)
_EFFACER = text("DELETE FROM limites_debit WHERE expire < :instant")


class LimiteDebitMixin:
    """Table des appels acceptés ; chaque service la déclare sous le nom `limites_debit`."""

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    nom: Mapped[str] = mapped_column(String(40), nullable=False)
    cle: Mapped[str] = mapped_column(String(80), nullable=False)
    # Secondes depuis le 1er janvier 1970 (UTC), comme `time.time()`.
    instant: Mapped[float] = mapped_column(Double, nullable=False)
    expire: Mapped[float] = mapped_column(Double, nullable=False, index=True)

    @declared_attr.directive
    def __table_args__(cls) -> tuple[Index]:
        # Les appels d'une origine, pour une limite, dans l'ordre : compter et oublier vite.
        return (Index("ix_limites_debit_origine", "nom", "cle", "instant"),)


def maintenant() -> float:
    """Heure de l'horloge murale, commune aux processus d'une machine (remplacée en test)."""
    return time.time()


def _duree(secondes: int) -> str:
    minutes = math.ceil(secondes / 60)
    return "une minute" if minutes <= 1 else f"{minutes} minutes"


class _Limite:
    origine = "cette connexion"

    def __init__(self, nom: str, nombre: int, secondes: int) -> None:
        self.nom = nom
        self.nombre = nombre
        self.secondes = secondes

    async def _compter(self, request: Request, cle: str) -> None:
        sessions: async_sessionmaker[AsyncSession] = request.app.state.sessions
        instant = maintenant()
        valeurs = {"nom": self.nom, "cle": cle}
        attente = 0
        async with sessions() as session:
            await session.execute(_VERROU, valeurs)
            await session.execute(_OUBLIER, {**valeurs, "depuis": instant - self.secondes})
            nombre, plus_ancien = (await session.execute(_COMPTER, valeurs)).one()
            if nombre >= self.nombre:
                # L'attente réelle : jusqu'à ce que le plus ancien appel sorte de la fenêtre.
                attente = max(1, math.ceil(self.secondes - (instant - plus_ancien)))
            else:
                await session.execute(
                    _NOTER, {**valeurs, "instant": instant, "expire": instant + self.secondes}
                )
            await _effacer_si_besoin(request, session, instant)
            await session.commit()
        if attente:
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                f"Trop de demandes depuis {self.origine}. Réessayez dans {_duree(attente)}.",
                headers={"Retry-After": str(attente)},
            )


async def _effacer_si_besoin(request: Request, session: AsyncSession, instant: float) -> None:
    """Efface les lignes passées de toutes les origines, au plus une fois toutes les dix minutes
    par processus."""
    etat = request.app.state.__dict__
    if instant < etat.get("limites_prochain_effacement", 0.0):
        return
    etat["limites_prochain_effacement"] = instant + _EFFACEMENT_SECONDES
    await session.execute(_EFFACER, {"instant": instant})


def _adresse(request: Request) -> str:
    return request.client.host if request.client else "inconnue"


class LimiteDebit(_Limite):
    """Par adresse IP : pour les routes ouvertes à tous (inscription, connexion, suivi public)."""

    async def __call__(self, request: Request) -> None:
        await self._compter(request, _adresse(request))


class LimiteParCompte(_Limite):
    """Par compte connecté ; par adresse si personne n'est connecté."""

    origine = "ce compte"

    async def __call__(
        self, request: Request, principal: Principal | None = Depends(principal_optionnel)
    ) -> None:
        if principal is None:
            await self._compter(request, f"ip:{_adresse(request)}")
        else:
            await self._compter(request, f"compte:{principal.id}")
