"""Packs payés, abonnements d'écoles : qui entre, jusqu'à quand, et ce que voit l'école."""

import asyncio
from typing import Any
from uuid import uuid4

from httpx import AsyncClient

from formation import rappels

from .aides import GESTION, demander, envoyer, etudiant, lire, promotion, publiee
from .conftest import Bot, Horloge, jeton

EXERCICE = {"type": "exercice", "ferme_le": None}
PAIEMENT = {"montant_fcfa": 5000, "moyen": "orange_money", "reference": "OM-1"}


async def _pack(client: AsyncClient, **autres: Any) -> dict[str, Any]:
    corps = {
        "titre": "Pack examen",
        "filiere": "Toutes filières",
        "annee": 3,
        "prix_fcfa": 5000,
        "duree_jours": 90,
        "comment_payer": "Orange Money",
        **autres,
    }
    pack: dict[str, Any] = await envoyer(client, "/equipe/packs", corps, attendu=201)
    await envoyer(client, f"/equipe/packs/{pack['id']}", {"est_ouverte": True}, methode="PATCH")
    return pack


async def _cliente(
    client: AsyncClient, pack: dict[str, Any], nom: str = "Awa"
) -> tuple[dict[str, str], str]:
    qui = jeton(nom=f"{nom} Diallo")
    corps = {"pseudonyme": nom, "accepte_notice": True}
    demande = await envoyer(client, f"/packs/{pack['id']}/demande", corps, qui, 201)
    return qui, demande["id"]


async def test_un_pack_souvre_au_paiement_et_se_ferme_a_sa_date(
    client: AsyncClient, horloge: Horloge, bot: Bot
) -> None:
    pack = await _pack(client)
    payante = await publiee(client, pack, **EXERCICE)
    extrait = await publiee(client, pack, **EXERCICE, titre="Extrait", est_libre=True)
    vitrine = (await client.get("/api/v1/packs")).json()  # sans compte
    assert (vitrine[0]["prix_fcfa"], vitrine[0]["questions"], vitrine[0]["extraits"]) == (
        5000,
        6,
        1,
    )
    assert "code" not in vitrine[0]

    awa, demande = await _cliente(client, pack)
    etats = {
        s["id"]: s["etat"] for s in await lire(client, f"/promotions/{pack['id']}/series", awa)
    }
    assert etats == {payante: "verrouillee", extrait: "ouverte"}
    await envoyer(client, f"/series/{payante}/passage", entetes=awa, attendu=403)
    await lire(client, f"/promotions/{pack['id']}/revision", awa, 403)
    await envoyer(client, f"/series/{extrait}/passage", entetes=awa)
    # Accepter sans paiement n'est pas possible : l'argent laisse toujours une trace.
    await envoyer(
        client, f"/equipe/inscriptions/{demande}/decision", {"statut": "acceptee"}, attendu=409
    )

    bot.recus.clear()
    ouverte = await envoyer(
        client, f"/equipe/inscriptions/{demande}/paiements", PAIEMENT, attendu=201
    )
    assert ouverte["expire_le"].startswith("2027-04-11")
    assert "11/04/2027" in bot.recus[0][1]
    await envoyer(client, f"/series/{payante}/passage", entetes=awa)

    horloge.avancer(days=90)
    assert (await lire(client, "/inscriptions", awa))[0]["acces"] == "expire"
    await envoyer(client, f"/series/{payante}/passage", entetes=awa, attendu=403)
    await envoyer(client, f"/series/{extrait}/passage", entetes=awa)
    await envoyer(client, f"/series/{extrait}/passage", entetes=jeton(), attendu=404)


async def test_prolonger_et_annuler_un_paiement(client: AsyncClient, horloge: Horloge) -> None:
    pack = await _pack(client)
    awa, demande = await _cliente(client, pack)
    chemin = f"/equipe/inscriptions/{demande}/paiements"
    await envoyer(client, chemin, PAIEMENT, attendu=201)
    await envoyer(client, chemin, PAIEMENT, attendu=409)  # le même reçu ne sert pas deux fois
    await envoyer(client, chemin, {**PAIEMENT, "montant_fcfa": 0}, attendu=422)
    horloge.avancer(days=10)
    suite = await envoyer(client, chemin, {"montant_fcfa": 0, "moyen": "offert"}, attendu=201)
    assert suite["expire_le"].startswith("2027-07-10")  # à la suite, rien n'est perdu
    paiements = await lire(client, f"/equipe/promotions/{pack['id']}/paiements", GESTION)
    offert, premier = paiements
    await envoyer(client, f"/equipe/paiements/{offert['id']}/annulation")
    await envoyer(client, f"/equipe/paiements/{offert['id']}/annulation", attendu=409)
    assert (await lire(client, "/inscriptions", awa))[0]["expire_le"].startswith("2027-04-11")
    await envoyer(client, f"/equipe/paiements/{premier['id']}/annulation")
    assert (await lire(client, "/inscriptions", awa))[0]["acces"] == "ferme"
    await envoyer(client, chemin, PAIEMENT, attendu=201)  # la référence annulée se reprend

    # L'étudiante efface ses données : la somme reste, plus rien ne mène à elle.
    await envoyer(client, "/moi/donnees", None, awa, 204, "DELETE")
    restes = await lire(client, f"/equipe/promotions/{pack['id']}/paiements", GESTION)
    assert len(restes) == 3
    assert all(p["inscription_id"] is None for p in restes)


async def test_le_pack_reste_a_lequipe(client: AsyncClient, horloge: Horloge) -> None:
    pack = await _pack(client)
    awa, demande = await _cliente(client, pack)
    for chemin, corps, methode in (
        ("/equipe/packs", {}, "POST"),
        (f"/equipe/packs/{pack['id']}", {"prix_fcfa": 1}, "PATCH"),
        (f"/equipe/inscriptions/{demande}/paiements", PAIEMENT, "POST"),
        (f"/equipe/promotions/{pack['id']}/paiements", None, "GET"),
        ("/equipe/abonnements", None, "GET"),
    ):
        await envoyer(client, chemin, corps, awa, 403, methode)
    # Le code interne d'un pack n'est pas une porte d'entrée.
    await demander(client, pack["code"], jeton(), "Curieux", 404)
    # En vente sans dire comment payer : refusé.
    corps = {
        "titre": "Sans consigne",
        "filiere": "Toutes",
        "annee": 3,
        "prix_fcfa": 1,
        "duree_jours": 1,
    }
    autre = await envoyer(client, "/equipe/packs", corps, attendu=201)
    await envoyer(
        client, f"/equipe/packs/{autre['id']}", {"est_ouverte": True}, attendu=409, methode="PATCH"
    )
    await envoyer(
        client,
        f"/equipe/promotions/{pack['id']}",
        {"est_ouverte": False},
        attendu=409,
        methode="PATCH",
    )
    corps = {"pseudonyme": "Awa", "accepte_notice": True}
    await envoyer(client, f"/packs/{autre['id']}/demande", corps, awa, 404)
    # Un nouveau prix se voit aussitôt en vitrine.
    await envoyer(client, f"/equipe/packs/{pack['id']}", {"prix_fcfa": 4000}, methode="PATCH")
    assert (await client.get("/api/v1/packs")).json()[0]["prix_fcfa"] == 4000


async def test_rappel_avant_la_fin_du_pack(
    client: AsyncClient, horloge: Horloge, bot: Bot, app: Any
) -> None:
    pack = await _pack(client)
    _, demande = await _cliente(client, pack)
    await envoyer(client, f"/equipe/inscriptions/{demande}/paiements", PAIEMENT, attendu=201)
    horloge.avancer(days=84)
    bot.recus.clear()
    for _ in range(2):
        await rappels.passer(app.state.sessions, app.state.parametres)
    assert sum("se termine le 11/04" in texte for _, texte in bot.recus) == 1


async def _abonnement(client: AsyncClient, **autres: Any) -> dict[str, Any]:
    corps = {"ecole": "INFSS Bamako", "places": 2, "prix_par_etudiant_fcfa": 2000,
             "fin": "2027-07-31", **autres}  # fmt: skip
    resultat: dict[str, Any] = await envoyer(client, "/equipe/abonnements", corps, attendu=201)
    return resultat


async def _rattacher(
    client: AsyncClient, promo: dict[str, Any], abonnement: str | None, attendu: int = 204
) -> None:
    corps = {"abonnement_id": abonnement}
    await envoyer(
        client,
        f"/equipe/promotions/{promo['id']}/abonnement",
        corps,
        attendu=attendu,
        methode="PUT",
    )


async def test_places_de_labonnement(client: AsyncClient, horloge: Horloge) -> None:
    premiere, seconde = await promotion(client), await promotion(client, annee=2)
    ecole = await _abonnement(client)
    await _rattacher(client, premiere, ecole["id"])
    await _rattacher(client, seconde, ecole["id"])
    await etudiant(client, premiere, "Awa")
    demandes = [
        (await demander(client, seconde["code"], jeton(), nom))["id"] for nom in ("Moussa", "Fanta")
    ]
    # Une seule place reste : deux acceptations en même temps ne la prennent pas toutes les deux.
    reponses = await asyncio.gather(
        *(
            client.post(
                f"/api/v1/equipe/inscriptions/{d}/decision",
                json={"statut": "acceptee"},
                headers=GESTION,
            )
            for d in demandes
        )
    )
    assert sorted(r.status_code for r in reponses) == [200, 409]
    corps = {"ecole": "INFSS", "places": 1, "prix_par_etudiant_fcfa": 2000, "fin": "2027-07-31"}
    await envoyer(client, f"/equipe/abonnements/{ecole['id']}", corps, attendu=409, methode="PUT")
    versement = {"montant_fcfa": 1500, "moyen": "virement"}
    await envoyer(client, f"/equipe/abonnements/{ecole['id']}/paiements", versement, attendu=201)
    vue = (await lire(client, "/equipe/abonnements", GESTION))[0]
    assert (vue["places_prises"], vue["attendu_fcfa"], vue["recu_fcfa"]) == (2, 4000, 1500)
    trop = await promotion(client, annee=3)
    await etudiant(client, trop, "Oumar")
    await _rattacher(client, trop, ecole["id"], 409)
    await _rattacher(client, await _pack(client), ecole["id"], 409)


async def test_fin_de_labonnement_met_en_pause(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo, **EXERCICE)
    ecole = await _abonnement(client, fin="2027-01-11")
    await _rattacher(client, promo, ecole["id"])
    await envoyer(client, f"/series/{serie}/passage", entetes=awa)  # le dernier jour compte
    horloge.avancer(days=1)
    assert (await lire(client, "/inscriptions", awa))[0]["acces"] == "en_pause"
    await envoyer(client, f"/series/{serie}/passage", entetes=awa, attendu=403)
    await _rattacher(client, promo, None)
    await envoyer(client, f"/series/{serie}/passage", entetes=awa)


async def test_lecole_ne_voit_que_ses_classes(client: AsyncClient, horloge: Horloge) -> None:
    promo, autre = await promotion(client), await promotion(client, annee=2)
    await etudiant(client, promo, "Awa")
    ecole = await _abonnement(client)
    await _rattacher(client, promo, ecole["id"])
    code = (await envoyer(client, f"/equipe/abonnements/{ecole['id']}/code"))["code_responsable"]
    directrice = jeton(nom="Mme Koné")
    await envoyer(client, "/ecole", {"code": code.lower()}, directrice, 204)
    await envoyer(client, "/ecole", {"code": code}, jeton(), 404)  # le code a servi
    suivie = (await lire(client, "/ecole", directrice))[0]
    assert [p["id"] for p in suivie["promotions"]] == [promo["id"]]
    assert "prix" not in str(suivie)
    chemin = f"/ecole/promotions/{promo['id']}/progression"
    assert [e["nom"] for e in await lire(client, chemin, directrice)] == ["Awa Diallo"]
    tableau = await client.get(f"/api/v1{chemin}.csv", headers=directrice)
    assert "Awa Diallo" in tableau.text
    await lire(client, f"/ecole/promotions/{autre['id']}/progression", directrice, 404)
    await lire(client, f"/ecole/promotions/{uuid4()}/progression", directrice, 404)
    await lire(client, chemin, jeton(), 404)
    await lire(client, f"/equipe/promotions/{promo['id']}/inscriptions", directrice, 403)
    responsable = (await lire(client, "/equipe/abonnements", GESTION))[0]["responsables"][0]
    assert responsable["nom"] == "Mme Koné"
    horloge.instant = horloge.instant.replace(month=8)
    await lire(client, chemin, directrice, 403)
    await envoyer(
        client, f"/equipe/responsables/{responsable['id']}", attendu=204, methode="DELETE"
    )
    assert await lire(client, "/ecole", directrice) == []
