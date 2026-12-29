"""Un exercice relu attend l'accord de la direction si la personne ne publie pas seule."""

from typing import Any
from uuid import uuid4

from httpx import AsyncClient

from .aides import GESTION, RELECTRICE, envoyer, etudiant, lire, promotion, saisie
from .conftest import Bot, jeton

DIRECTION = jeton(["admin"], nom="Djibril")
AWA_ID = uuid4()
AWA = jeton(["formation:admin"], nom="Awa", publie=["formation:fiche"], compte=AWA_ID)


async def tableau(client: AsyncClient) -> Any:
    return await lire(client, "/accords", DIRECTION)


async def test_exercice_garde_puis_publie(client: AsyncClient, bot: Bot) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await envoyer(client, f"/equipe/promotions/{promo['id']}/series", saisie(), AWA, 201)
    (brouillon,) = (await tableau(client))["brouillons"]
    assert (brouillon["auteur_id"], brouillon["titre"]) == (str(AWA_ID), "Hygiène des mains")
    chemin = f"/equipe/series/{serie['id']}"

    # Pas encore relu par un professionnel de santé : la règle passe avant l'accord.
    await envoyer(client, f"{chemin}/publication", None, AWA, 409)
    assert (await tableau(client))["a_approuver"] == []

    await envoyer(client, f"{chemin}/relecture", entetes=RELECTRICE)
    refus = await envoyer(client, f"{chemin}/publication", None, AWA, 403)
    assert refus["detail"]["code"] == "accord_demande"
    lu = await tableau(client)
    assert lu["brouillons"] == []
    (demande,) = lu["a_approuver"]
    assert {"nom": "Promotion", "valeur": "Soins infirmiers 1, INFSS Bamako", "avant": None} in (
        demande["lignes"]
    )
    assert bot.direction == ["À approuver : Hygiène des mains (Exercice ou examen à publier)."]
    # L'étudiante n'en voit rien tant que la direction n'a pas répondu.
    vues = f"/promotions/{promo['id']}/series"
    assert await lire(client, vues, awa) == []
    corps = {"accepte": True, "version": demande["version"]}
    await envoyer(client, f"/accords/{demande['id']}/decision", corps, DIRECTION)
    assert [s["titre"] for s in await lire(client, vues, awa)] == ["Hygiène des mains"]


async def test_un_droit_par_genre(client: AsyncClient, bot: Bot) -> None:
    """Le droit de publier des fiches de cours ne vaut pas pour les exercices, et inversement."""
    promo = await promotion(client)
    chemin = f"/equipe/promotions/{promo['id']}/series"
    serie = await envoyer(client, chemin, saisie(), GESTION, 201)
    await envoyer(client, f"/equipe/series/{serie['id']}/relecture", entetes=RELECTRICE)
    seule = jeton(["formation:admin"], publie=["formation:serie"])
    await envoyer(client, f"/equipe/series/{serie['id']}/publication", None, AWA, 403)
    await envoyer(client, f"/equipe/series/{serie['id']}/publication", None, seule)
