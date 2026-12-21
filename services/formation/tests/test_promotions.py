"""Entrer dans une promotion, être accepté, relire et publier, effacer ses données."""

import httpx
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import select

from formation import messager
from formation.models import JournalAudit

from .aides import (
    GESTION,
    RELECTRICE,
    demander,
    envoyer,
    etudiant,
    lire,
    promotion,
    publiee,
    saisie,
)
from .conftest import Horloge, jeton


async def test_inscription_puis_acceptation(client: AsyncClient) -> None:
    promo = await promotion(client)
    awa = jeton(nom="Awa Diallo")
    await demander(client, "MAUVAIS2", awa, "Awa", attendu=404)
    # Le code se recopie en minuscules, avec une espace.
    demande = await demander(
        client, promo["code"].lower()[:4] + " " + promo["code"][4:], awa, "Awa"
    )
    assert demande["statut"] == "en_attente"
    assert demande["matricule"] is None
    assert demande["lien_telegram"] == ""
    await demander(client, promo["code"], awa, "Awa", attendu=409)
    # En attente : rien de la promotion ne se voit.
    await lire(client, f"/promotions/{promo['id']}/series", awa, 404)
    await lire(client, f"/promotions/{promo['id']}/classement", awa, 404)

    fiche = (await lire(client, f"/equipe/promotions/{promo['id']}/inscriptions", GESTION))[0]
    assert fiche["nom"] == "Awa Diallo"
    await envoyer(client, f"/equipe/inscriptions/{fiche['id']}/decision", {"statut": "acceptee"})
    mienne = (await lire(client, "/inscriptions", awa))[0]
    assert mienne["matricule"].endswith("-0001")
    assert mienne["lien_telegram"] == "https://t.me/+AbCdEf123"
    assert (await lire(client, "/equipe/promotions", GESTION))[0]["acceptes"] == 1


async def test_notice_et_promotion_fermee(client: AsyncClient) -> None:
    promo = await promotion(client)
    corps = {"code": promo["code"], "pseudonyme": "Awa", "accepte_notice": False}
    await envoyer(client, "/inscriptions", corps, jeton(), 422)
    await envoyer(
        client, f"/equipe/promotions/{promo['id']}", {"est_ouverte": False}, methode="PATCH"
    )
    await demander(client, promo["code"], jeton(), "Awa", attendu=404)


async def test_roles_de_l_equipe(client: AsyncClient) -> None:
    promo = await promotion(client)
    chemin = f"/equipe/promotions/{promo['id']}/series"
    await lire(client, "/equipe/promotions", jeton(), 403)
    await envoyer(client, chemin, saisie(), RELECTRICE, 403)
    # La relectrice lit les questions, pas la liste nominative des étudiants.
    assert await lire(client, chemin, RELECTRICE) == []
    await lire(client, f"/equipe/promotions/{promo['id']}/inscriptions", RELECTRICE, 403)
    assert (await client.get("/api/v1/inscriptions")).status_code == 401


async def test_rien_ne_se_publie_sans_relecture(
    app: FastAPI, client: AsyncClient, horloge: Horloge
) -> None:
    promo = await promotion(client)
    serie = await envoyer(client, f"/equipe/promotions/{promo['id']}/series", saisie(), attendu=201)
    chemin = f"/equipe/series/{serie['id']}"
    await envoyer(client, f"{chemin}/publication", attendu=409)
    await envoyer(client, f"{chemin}/relecture", attendu=403)  # la gestion ne se relit pas
    # L'administrateur général non plus : ce rôle se donne en propre.
    await envoyer(client, f"{chemin}/relecture", entetes=jeton(["admin"]), attendu=403)
    relue = await envoyer(client, f"{chemin}/relecture", entetes=RELECTRICE)
    assert (relue["statut"], relue["relue_par"]) == ("relue", "Dr Awa Traoré")
    # Une question change : la relecture tombe.
    modifiee = await envoyer(client, chemin, saisie(titre="Hygiène"), methode="PUT")
    assert (modifiee["statut"], modifiee["relue_par"]) == ("brouillon", "")
    await envoyer(client, f"{chemin}/publication", attendu=409)
    await envoyer(client, f"{chemin}/relecture", entetes=RELECTRICE)
    await envoyer(client, f"{chemin}/publication")
    await envoyer(client, chemin, saisie(), attendu=409, methode="PUT")
    await envoyer(client, chemin, attendu=409, methode="DELETE")
    async with app.state.sessions() as session:
        actions = list(
            await session.scalars(select(JournalAudit.action).order_by(JournalAudit.cree_le))
        )
    assert actions == [
        "promotion.creee", "serie.creee", "serie.relue", "serie.modifiee", "serie.relue",
        "serie.publiee",
    ]  # fmt: skip


@pytest.mark.parametrize(
    "erreur",
    [
        {"ferme_le": None},
        {"secondes_par_question": None},
        {"ferme_le": "2027-01-11T09:00:00Z"},
        {"questions": [{"enonce": "Une question ?", "choix": ["a", "b"], "bonnes": [2]}]},
        {"questions": [{"enonce": "Une question ?", "choix": ["a", "a"], "bonnes": [0]}]},
    ],
)
async def test_saisies_refusees(client: AsyncClient, erreur: dict[str, object]) -> None:
    promo = await promotion(client)
    chemin = f"/equipe/promotions/{promo['id']}/series"
    await envoyer(client, chemin, saisie(**erreur), attendu=422)


async def test_annonce_telegram_aux_seuls_acceptes(
    app: FastAPI, client: AsyncClient, horloge: Horloge, monkeypatch: pytest.MonkeyPatch
) -> None:
    app.state.parametres.url_comptes = "http://comptes"
    app.state.parametres.cle_services = SecretStr("cle")
    recus: list[dict[str, object]] = []

    def comptes(requete: httpx.Request) -> httpx.Response:
        import json

        assert requete.headers["X-Cle-Service"] == "cle"
        recus.extend(json.loads(requete.content)["messages"])
        return httpx.Response(200, json={"relies": 1, "non_relies": 0})

    vrai = httpx.AsyncClient
    monkeypatch.setattr(
        messager.httpx,
        "AsyncClient",
        lambda **_: vrai(transport=httpx.MockTransport(comptes)),
    )
    promo = await promotion(client)
    await etudiant(client, promo, "Awa")
    await demander(client, promo["code"], jeton(), "Moussa")
    await publiee(client, promo)
    assert len(recus) == 1
    assert "Hygiène des mains" in str(recus[0]["texte"])


async def test_effacer_ses_donnees(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo)
    await envoyer(client, f"/series/{serie}/passage", entetes=awa)
    donnees = await lire(client, "/moi/donnees", awa)
    assert donnees["inscriptions"][0]["nom"] == "Awa Diallo"
    assert donnees["tentatives"][0]["score"] is None  # quiz encore ouvert
    await envoyer(client, "/moi/donnees", entetes=awa, attendu=204, methode="DELETE")
    assert await lire(client, "/moi/donnees", awa) == {"inscriptions": [], "tentatives": []}
