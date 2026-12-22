"""Ce que le public trouve, sans compte."""

import logging
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from httpx import AsyncClient

from annuaire.models import Centre
from annuaire.vues import ouvert

from .aides import SEMAINE, appeler, chercher, en_ligne
from .conftest import Horloge


async def test_chercher_par_mot_et_par_filtre(client: AsyncClient, horloge: Horloge) -> None:
    await en_ligne(client)
    await en_ligne(client, nom="Étoile dentaire", type="cabinet", commune="commune-5",
                   quartier="Plateau", repere="", services=["dents"])  # fmt: skip
    await en_ligne(client, nom="Hôpital fictif", type="hopital", commune="commune-3",
                   quartier="Rive", repere="", toujours_ouvert=True, horaires=[None] * 7,
                   services=["urgences", "maternite"])  # fmt: skip
    # Par ordre alphabétique, accents compris.
    assert await chercher(client) == ["CSCom d'essai", "Étoile dentaire", "Hôpital fictif"]
    assert await chercher(client, q="hopital") == ["Hôpital fictif"]
    assert await chercher(client, q="un dentiste au plateau") == ["Étoile dentaire"]
    assert await chercher(client, q="accouchement") == ["CSCom d'essai", "Hôpital fictif"]
    assert await chercher(client, q="mairie") == ["CSCom d'essai"]
    assert await chercher(client, q="maternité rive") == ["Hôpital fictif"]
    assert await chercher(client, q="100%") == []
    assert await chercher(client, service="maternite", commune="commune-4") == ["CSCom d'essai"]
    assert await chercher(client, type="cabinet") == ["Étoile dentaire"]
    assert await chercher(client, toujours_ouvert=True) == ["Hôpital fictif"]
    assert (await client.get("/api/v1/centres", params={"type": "guerisseur"})).status_code == 422

    listes = await appeler(client, "GET", "/referentiel")
    assert listes["total"] == 3
    assert {s["code"]: s["nombre"] for s in listes["services"] if s["nombre"]} == {
        "urgences": 1, "consultation": 1, "maternite": 2, "dents": 1,
    }  # fmt: skip
    assert [c["nombre"] for c in listes["communes"]] == [0, 0, 1, 1, 1, 0]


async def test_fiche_publique(client: AsyncClient, horloge: Horloge) -> None:
    centre_id = await en_ligne(client)
    vue = await appeler(client, "GET", f"/centres/{centre_id}")
    assert vue["telephone"] == "+22320220001"
    assert vue["services"] == ["consultation", "maternite"]  # dans l'ordre du référentiel
    assert vue["ouvert_maintenant"] is True
    assert vue["a_confirmer"] is False
    # Rien de la cuisine de l'équipe.
    assert not {"statut", "verifie_par", "essais", "signalements"} & vue.keys()
    horloge.avancer(days=91)
    assert (await appeler(client, "GET", f"/centres/{centre_id}"))["a_confirmer"] is True
    await appeler(client, "GET", f"/centres/{uuid4()}", attendu=404)


NUIT = [{"ouvre": "20:00", "ferme": "06:00"}, *[None] * 6]  # garde du lundi au mardi matin


@pytest.mark.parametrize(
    ("horaires", "instant", "attendu"),
    [
        (SEMAINE, (11, 8, 0), True),
        (SEMAINE, (11, 7, 59), False),
        (SEMAINE, (11, 16, 0), False),
        (SEMAINE, (16, 10, 0), False),  # samedi
        (NUIT, (11, 23, 30), True),
        (NUIT, (12, 5, 59), True),
        (NUIT, (12, 6, 0), False),
        (NUIT, (11, 5, 0), False),  # la nuit d'avant, dimanche, était fermée
    ],
)
def test_ouvert(
    horaires: list[dict[str, str] | None], instant: tuple[int, int, int], attendu: bool
) -> None:
    jour, heure, minute = instant
    centre = Centre(toujours_ouvert=False, horaires=horaires)
    assert ouvert(centre, datetime(2027, 1, jour, heure, minute, tzinfo=UTC)) is attendu


async def test_signaler_une_erreur(client: AsyncClient, horloge: Horloge) -> None:
    centre_id = await en_ligne(client)
    chemin = f"/centres/{centre_id}/signalements"
    for _ in range(2):  # la même erreur deux fois ne fait qu'une ligne
        await appeler(client, "POST", chemin, {"motif": "telephone"}, attendu=204)
    # Pas de texte libre : rien de personnel ne peut arriver par là.
    await appeler(client, "POST", chemin, {"motif": "j'ai mal"}, attendu=422)
    corps = {"motif": "telephone", "texte": "Je suis malade"}
    await appeler(client, "POST", chemin, corps, attendu=422)
    assert await chercher(client) == ["CSCom d'essai"]  # la fiche reste en ligne
    for _ in range(6):
        await appeler(client, "POST", chemin, {"motif": "lieu"}, attendu=204)
    await appeler(client, "POST", chemin, {"motif": "lieu"}, attendu=429)


def test_la_recherche_ne_reste_pas_dans_le_journal_d_acces(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    journal = logging.getLogger("uvicorn.access")
    with caplog.at_level(logging.INFO, logger=journal.name):
        chemin = "/api/v1/centres?q=maternite&commune=commune-4"
        journal.info('%s - "%s %s HTTP/%s" %d', "127.0.0.1:1", "GET", chemin, "1.1", 200)
    assert caplog.messages == ['127.0.0.1:1 - "GET /api/v1/centres HTTP/1.1" 200']
