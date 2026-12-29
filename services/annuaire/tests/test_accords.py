"""Sans le droit de publier seul, rien ne change en ligne avant l'accord de la direction."""

from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from annuaire.models import JournalAudit
from socle import publication

from .aides import GESTION, POINTS, VERIFICATRICE, ajouter, appeler, chercher, en_ligne, fiche
from .conftest import Horloge, jeton

DIRECTION = jeton(["admin"], nom="Djibril")
AWA_ID = uuid4()
AWA = jeton(["annuaire:verificateur"], nom="Awa Traoré", publie=[], compte=AWA_ID)
MOUSSA = jeton(["annuaire:verificateur"], nom="Moussa Keïta", publie=["formation:serie"])


@pytest.fixture(autouse=True)
def envois(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, dict[str, Any]]]:
    """Les messages que le service demanderait à Comptes d'envoyer."""
    partis: list[tuple[str, dict[str, Any]]] = []

    async def ecrire(_: Any, chemin: str, corps: dict[str, Any]) -> None:
        partis.append((chemin, corps))

    monkeypatch.setattr(publication, "_ecrire", ecrire)
    return partis


async def proposer(
    client: AsyncClient, centre_id: str, qui: dict[str, str] = AWA, **autres: Any
) -> str:
    """Vérifie la fiche sans le droit de publier : la demande part à la direction."""
    corps = {"fiche": fiche(**autres), "mode": "telephone", "confirmes": POINTS}
    refus = await appeler(
        client, "POST", f"/equipe/centres/{centre_id}/verification", corps, qui, 403
    )
    assert refus["detail"]["code"] == "accord_demande"
    return str(refus["detail"]["demande"])


async def tableau(client: AsyncClient) -> Any:
    return await appeler(client, "GET", "/accords", None, DIRECTION)


async def decider(
    client: AsyncClient, demande: dict[str, Any], attendu: int = 200, **autres: Any
) -> Any:
    corps = {"accepte": True, "version": demande["version"], **autres}
    chemin = f"/accords/{demande['id']}/decision"
    return await appeler(client, "POST", chemin, corps, DIRECTION, attendu)


async def test_une_fiche_attend_l_accord(
    app: FastAPI, client: AsyncClient, horloge: Horloge, envois: list[Any]
) -> None:
    centre = await ajouter(client)
    brouillon = (await tableau(client))["brouillons"][0]
    assert (brouillon["id"], brouillon["titre"]) == (centre["id"], "CSCom d'essai")
    assert brouillon["auteur_id"]  # la personne à qui rappeler de finir

    identifiant = await proposer(client, centre["id"], telephone="20 22 00 09")
    assert await chercher(client) == []
    attente = await tableau(client)
    assert attente["brouillons"] == []  # finie : elle n'est plus à rappeler
    (demande,) = attente["a_approuver"]
    assert (demande["id"], demande["auteur_id"]) == (identifiant, str(AWA_ID))
    assert {"nom": "Téléphone", "valeur": "+22320220009", "avant": None} in demande["lignes"]

    await decider(client, demande)
    assert await chercher(client) == ["CSCom d'essai"]
    assert (await tableau(client))["a_approuver"] == []
    await decider(client, demande, 409)  # une seule fois
    assert [e[0] for e in envois] == [
        "/interne/v1/direction/messages",
        "/interne/v1/telegram/messages",
    ]
    assert envois[1][1]["messages"][0]["compte_id"] == str(AWA_ID)

    async with app.state.sessions() as session:
        traces = list(await session.scalars(select(JournalAudit).order_by(JournalAudit.id)))
    assert [t.action for t in traces] == [
        "centre.ajoute",
        "publication.demandee",
        "publication.approuvee",
        "centre.verifie",
    ]
    assert str(traces[3].acteur_id) == str(AWA_ID)  # au nom de l'auteur


async def test_ce_qui_est_en_ligne_ne_bouge_pas(client: AsyncClient, horloge: Horloge) -> None:
    centre_id = await en_ligne(client)
    await proposer(client, centre_id, nom="Nouveau nom")
    assert await chercher(client) == ["CSCom d'essai"]
    (demande,) = (await tableau(client))["a_approuver"]
    changees = [ligne for ligne in demande["lignes"] if ligne["avant"] is not None]
    assert changees == [{"nom": "Nom", "valeur": "Nouveau nom", "avant": "CSCom d'essai"}]

    # Renvoyée : un motif est exigé, l'auteur le lit, rien n'a changé en ligne.
    await decider(client, demande, 422, accepte=False)
    await decider(client, demande, accepte=False, motif="Rappelez le centre")
    (mienne,) = await appeler(client, "GET", "/accords/miennes", None, AWA)
    assert (mienne["etat"], mienne["motif"]) == ("renvoyee", "Rappelez le centre")
    assert await chercher(client) == ["CSCom d'essai"]


async def test_un_contenu_change_se_relit(client: AsyncClient, horloge: Horloge) -> None:
    centre = await ajouter(client)
    premiere = await proposer(client, centre["id"], nom="Premier nom")
    (lue,) = (await tableau(client))["a_approuver"]
    assert await proposer(client, centre["id"], nom="Second nom") == premiere  # une seule demande
    await decider(client, lue, 409)
    assert await chercher(client) == []
    (relue,) = (await tableau(client))["a_approuver"]
    await decider(client, relue)
    assert await chercher(client) == ["Second nom"]


async def test_chacun_sa_demande(client: AsyncClient, horloge: Horloge) -> None:
    centre = await ajouter(client)
    identifiant = await proposer(client, centre["id"])
    corps = {"fiche": fiche(), "mode": "telephone", "confirmes": POINTS}
    chemin = f"/equipe/centres/{centre['id']}/verification"
    await appeler(client, "POST", chemin, corps, MOUSSA, 409)
    assert await appeler(client, "GET", "/accords/miennes", None, MOUSSA) == []
    await appeler(client, "DELETE", f"/accords/{identifiant}", None, MOUSSA, 404)
    await appeler(client, "DELETE", f"/accords/{identifiant}", None, AWA, 204)
    assert (await tableau(client))["a_approuver"] == []
    await proposer(client, centre["id"], MOUSSA)  # la place est libre


async def test_reserve_a_la_direction(client: AsyncClient) -> None:
    centre = await ajouter(client)
    identifiant = await proposer(client, centre["id"])
    chemin = f"/accords/{identifiant}/decision"
    for qui in (AWA, VERIFICATRICE, GESTION):  # gérer un outil ne donne pas l'accord
        await appeler(client, "GET", "/accords", None, qui, 403)
        await appeler(client, "POST", chemin, {"accepte": True}, qui, 403)
    await appeler(client, "GET", "/accords", attendu=401)
