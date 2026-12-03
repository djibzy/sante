"""Limites de débit partagées par la base (socle.limites) : plusieurs processus, un redémarrage,
des appels simultanés voient les mêmes compteurs."""

import asyncio
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI, HTTPException
from sqlalchemy import func, select

from boutique.main import creer_app
from boutique.models import CompteurLimite
from socle import limites
from socle.limites import LimiteDebit

DEBUT = 1_796_000_000.0


class Horloge:
    def __init__(self) -> None:
        self.instant = DEBUT

    def __call__(self) -> float:
        return self.instant


@pytest.fixture
def horloge(monkeypatch: pytest.MonkeyPatch) -> Horloge:
    valeur = Horloge()
    monkeypatch.setattr(limites, "maintenant", valeur)
    return valeur


@pytest.fixture
async def autre_processus(app: FastAPI) -> AsyncIterator[FastAPI]:
    """Une seconde copie du service, sur la même base : comme un second processus."""
    seconde = creer_app(app.state.parametres)
    yield seconde
    await seconde.state.moteur.dispose()


def requete(application: FastAPI, adresse: str = "41.73.10.1") -> Any:
    return SimpleNamespace(app=application, client=SimpleNamespace(host=adresse))


async def refus(limite: LimiteDebit, application: FastAPI, adresse: str = "41.73.10.1") -> int:
    """Attend un refus et rend l'attente annoncée (en secondes)."""
    with pytest.raises(HTTPException) as erreur:
        await limite(requete(application, adresse))
    assert erreur.value.status_code == 429
    assert erreur.value.headers is not None
    return int(erreur.value.headers["Retry-After"])


async def test_par_adresse(app: FastAPI, horloge: Horloge) -> None:
    limite = LimiteDebit("essai", nombre=3, secondes=60)
    for _ in range(3):
        await limite(requete(app))
        horloge.instant += 10
    # Le plus ancien appel sort de la fenêtre 60 secondes après lui : dans 30 secondes.
    assert await refus(limite, app) == 30
    await limite(requete(app, "41.73.10.2"))  # une autre adresse n'est pas touchée
    horloge.instant += 31
    await limite(requete(app))
    await refus(limite, app)


async def test_partagee_entre_processus(
    app: FastAPI, autre_processus: FastAPI, horloge: Horloge
) -> None:
    limite = LimiteDebit("essai", nombre=3, secondes=60)
    await limite(requete(app))
    await limite(requete(autre_processus))
    await limite(requete(app))
    await refus(limite, autre_processus)
    await refus(limite, app)


async def test_tient_apres_un_redemarrage(app: FastAPI, horloge: Horloge) -> None:
    limite = LimiteDebit("essai", nombre=2, secondes=60)
    await limite(requete(app))
    await limite(requete(app))
    await app.state.moteur.dispose()
    redemarre = creer_app(app.state.parametres)
    try:
        await refus(limite, redemarre)
    finally:
        await redemarre.state.moteur.dispose()


async def test_un_refus_n_est_pas_compte(app: FastAPI, horloge: Horloge) -> None:
    limite = LimiteDebit("essai", nombre=2, secondes=60)
    await limite(requete(app))
    await limite(requete(app))
    for _ in range(5):
        await refus(limite, app)
    async with app.state.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(CompteurLimite)) == 2


async def test_appels_simultanes(app: FastAPI, autre_processus: FastAPI, horloge: Horloge) -> None:
    """40 appels au même instant, sur deux processus : exactement 10 passent."""
    limite = LimiteDebit("essai", nombre=10, secondes=60)

    async def appel(application: FastAPI) -> bool:
        try:
            await limite(requete(application))
        except HTTPException:
            return False
        return True

    resultats = await asyncio.gather(
        *(appel(app if rang % 2 else autre_processus) for rang in range(40))
    )
    assert sum(resultats) == 10


async def lignes(app: FastAPI) -> set[str]:
    async with app.state.sessions() as session:
        return set(await session.scalars(select(CompteurLimite.cle)))


async def test_lignes_passees_effacees(app: FastAPI, horloge: Horloge) -> None:
    limite = LimiteDebit("essai", nombre=3, secondes=60)
    await limite(requete(app, "41.73.10.1"))  # efface aussi, et repousse le prochain effacement
    horloge.instant += 300
    await limite(requete(app, "41.73.10.2"))
    # Pas encore dix minutes depuis le dernier effacement : l'appel passé de .1 reste.
    assert await lignes(app) == {"41.73.10.1", "41.73.10.2"}
    horloge.instant += 300
    await limite(requete(app, "41.73.10.3"))
    assert await lignes(app) == {"41.73.10.3"}
