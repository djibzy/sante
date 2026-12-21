"""Exposés, questions proposées, progression, copie d'une série, équipe et rappels."""

from datetime import timedelta
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import func, select

from formation import rappels
from formation.models import RappelEnvoye

from .aides import (
    GESTION,
    QUESTIONS,
    RELECTRICE,
    bonnes,
    envoyer,
    etudiant,
    lire,
    promotion,
    publiee,
    saisie,
)
from .conftest import Bot, Horloge, jeton

QUESTION = QUESTIONS[0]


async def _inscription(client: AsyncClient, qui: dict[str, str]) -> str:
    identifiant: str = (await lire(client, "/inscriptions", qui))[0]["id"]
    return identifiant


async def _expose(client: AsyncClient, promo: dict[str, Any], orateurs: list[str]) -> Any:
    corps = {"titre": "Le lavage des mains", "prevu_le": "2027-01-12T09:00:00Z",
             "lieu": "Salle 3", "orateurs": orateurs}  # fmt: skip
    return await envoyer(client, f"/equipe/promotions/{promo['id']}/exposes", corps, attendu=201)


async def test_expose_planifie_puis_note(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa, moussa = await etudiant(client, promo, "Awa"), await etudiant(client, promo, "Moussa")
    expose = await _expose(client, promo, [await _inscription(client, awa)])
    assert expose["orateurs"][0]["nom"] == "Awa Diallo"
    note = f"/equipe/exposes/{expose['id']}/note"
    await envoyer(client, note, {"note": 15}, attendu=409)  # pas encore présenté
    horloge.avancer(days=2)
    await envoyer(client, note, {"note": 21}, attendu=422)
    await envoyer(client, note, {"note": 15, "appreciation": "Clair."})

    chemin = f"/promotions/{promo['id']}/exposes"
    mien = (await lire(client, chemin, awa))[0]
    assert (mien["est_orateur"], mien["note"], mien["appreciation"]) == (True, 15, "Clair.")
    vu = (await lire(client, chemin, moussa))[0]
    # Les autres voient le programme, ni la note ni le vrai nom.
    assert (vu["est_orateur"], vu["note"], vu["appreciation"]) == (False, None, "")
    assert vu["orateurs"][0]["pseudonyme"] == "Awa"
    assert "Diallo" not in str(vu)
    await lire(client, chemin, jeton(), 404)
    await lire(client, f"/equipe{chemin}", RELECTRICE, 403)
    await envoyer(client, f"/equipe/exposes/{expose['id']}", attendu=409, methode="DELETE")


async def test_expose_modifie_et_annule(client: AsyncClient, horloge: Horloge) -> None:
    promo, autre = await promotion(client), await promotion(client, annee=2)
    awa, moussa = await etudiant(client, promo, "Awa"), await etudiant(client, promo, "Moussa")
    ailleurs = await _inscription(client, await etudiant(client, autre, "Fanta"))
    ids = [await _inscription(client, q) for q in (awa, moussa)]
    expose = await _expose(client, promo, ids[:1])
    chemin = f"/equipe/exposes/{expose['id']}"
    corps = {"titre": "Les gants", "prevu_le": "2027-01-13T09:00:00Z"}
    await envoyer(client, chemin, {**corps, "orateurs": [ailleurs]}, attendu=422, methode="PUT")
    await envoyer(client, chemin, {**corps, "support": "http://x"}, attendu=422, methode="PUT")
    change = await envoyer(client, chemin, {**corps, "orateurs": ids}, methode="PUT")
    assert [o["pseudonyme"] for o in change["orateurs"]] == ["Awa", "Moussa"]
    change = await envoyer(client, chemin, {**corps, "orateurs": ids[1:]}, methode="PUT")
    assert [o["pseudonyme"] for o in change["orateurs"]] == ["Moussa"]
    await envoyer(client, chemin, attendu=204, methode="DELETE")
    assert await lire(client, f"/promotions/{promo['id']}/exposes", awa) == []


async def test_question_proposee_puis_retenue(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    chemin = f"/promotions/{promo['id']}/propositions"
    await envoyer(client, chemin, {**QUESTION, "bonnes": [9]}, awa, 422)
    await envoyer(client, chemin, QUESTION, jeton(), 404)
    for _ in range(10):
        await envoyer(client, chemin, QUESTION, awa, 201)
    await envoyer(client, chemin, QUESTION, awa, 409)

    recues = await lire(client, f"/equipe{chemin}", GESTION)
    assert (len(recues), recues[0]["pseudonyme"]) == (10, "Awa")
    serie = await envoyer(client, f"/equipe/promotions/{promo['id']}/series", saisie(), attendu=201)
    await envoyer(client, f"/equipe/series/{serie['id']}/relecture", entetes=RELECTRICE)
    decision = f"/equipe/propositions/{recues[0]['id']}/decision"
    await envoyer(client, decision, {"statut": "retenue"}, attendu=422)  # dans quel brouillon ?
    corps = {"statut": "retenue", "serie_id": serie["id"]}
    await envoyer(client, decision, corps, awa, 403)
    await envoyer(client, decision, corps)
    await envoyer(client, decision, corps, attendu=409)
    apres = (await lire(client, f"/equipe/promotions/{promo['id']}/series", GESTION))[0]
    # La question d'un étudiant ne passe jamais sans relecture : celle de la série tombe.
    assert (len(apres["questions"]), apres["statut"]) == (4, "brouillon")
    refus = {"statut": "refusee", "motif": "Déjà posée"}
    await envoyer(client, f"/equipe/propositions/{recues[1]['id']}/decision", refus)
    miennes = await lire(client, chemin, awa)
    assert sorted(p["statut"] for p in miennes)[-2:] == ["refusee", "retenue"]
    assert "Déjà posée" in str(miennes)
    assert len((await lire(client, "/moi/donnees", awa))["questions_proposees"]) == 10


async def test_une_question_n_entre_pas_dans_une_serie_publiee_ni_ailleurs(
    client: AsyncClient, horloge: Horloge
) -> None:
    promo, autre = await promotion(client), await promotion(client, annee=2)
    awa = await etudiant(client, promo, "Awa")
    question = await envoyer(client, f"/promotions/{promo['id']}/propositions", QUESTION, awa, 201)
    chemin = f"/equipe/propositions/{question['id']}/decision"
    for serie, attendu in (
        (await publiee(client, promo), 409),
        (await publiee(client, autre), 404),
    ):
        await envoyer(client, chemin, {"statut": "retenue", "serie_id": serie}, attendu=attendu)


async def test_progression_et_export(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "=Awa")
    serie = await publiee(client, promo)
    etape = await envoyer(client, f"/series/{serie}/passage", entetes=awa)
    corps = {"question_id": etape["question"]["id"], "choix": bonnes(etape["question"])}
    await envoyer(client, f"/series/{serie}/reponses", corps, awa)
    await _expose(client, promo, [await _inscription(client, awa)])
    chemin = f"/promotions/{promo['id']}/progression"
    ouvert = await lire(client, chemin, awa)
    assert (ouvert["quiz_total"], ouvert["moyenne_quiz"]) == (0, None)  # rien ne fuit

    horloge.avancer(days=2)
    apres = await lire(client, chemin, awa)
    assert (apres["quiz_faits"], apres["quiz_total"], apres["moyenne_quiz"]) == (1, 1, 6.7)
    assert (apres["exposes_faits"], apres["moyenne_exposes"]) == (1, None)
    ligne = (await lire(client, f"/equipe{chemin}", GESTION))[0]
    assert (ligne["nom"], ligne["moyenne_quiz"]) == ("=Awa Diallo", 6.7)
    await lire(client, f"/equipe{chemin}", awa, 403)
    tableau = await client.get(f"/api/v1/equipe{chemin}.csv", headers=GESTION)
    assert "'=Awa Diallo;'=Awa;0;0;1;1;6,7" in tableau.text  # jamais une formule


async def test_un_exercice_refait_reste_compte(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo, type="exercice", secondes_par_question=None)
    # Un exercice s'arrête sur la correction de chaque question avant la suivante.
    while (etape := await envoyer(client, f"/series/{serie}/passage", entetes=awa))["question"]:
        corps = {"question_id": etape["question"]["id"], "choix": bonnes(etape["question"])}
        await envoyer(client, f"/series/{serie}/reponses", corps, awa)
    await envoyer(client, f"/series/{serie}/passage?recommencer=true", entetes=awa)
    apres = await lire(client, f"/promotions/{promo['id']}/progression", awa)
    assert (apres["exercices_faits"], apres["exercices_total"]) == (1, 1)


async def test_copier_vers_une_autre_promotion(client: AsyncClient, horloge: Horloge) -> None:
    promo, autre = await promotion(client), await promotion(client, annee=3)
    serie = await publiee(client, promo, est_mensuelle=True)
    copie = await envoyer(
        client, f"/equipe/series/{serie}/copie", {"promotion_id": autre["id"]}, attendu=201
    )
    assert (copie["promotion_id"], copie["statut"]) == (autre["id"], "brouillon")
    assert (copie["est_mensuelle"], len(copie["questions"])) == (True, 3)
    assert copie["relue_par"] == ""


async def test_equipe(client: AsyncClient, bot: Bot) -> None:
    corps = {"telephone": "70 00 00 05", "role": "formation:relecteur"}
    await envoyer(client, "/equipe/membres", corps, RELECTRICE, 403)
    await envoyer(client, "/equipe/membres", {**corps, "role": "admin"}, attendu=422)
    inconnu = {**corps, "telephone": "70 00 00 99"}
    await envoyer(client, "/equipe/membres", inconnu, attendu=404)
    membre = await envoyer(client, "/equipe/membres", corps, attendu=201)
    await envoyer(client, "/equipe/membres", corps, attendu=201)  # sans doublon
    assert len(await lire(client, "/equipe/membres", GESTION)) == 1
    chemin = f"/equipe/membres/{membre['id']}"
    bot.en_panne = True
    await envoyer(client, chemin, attendu=503, methode="DELETE")
    bot.en_panne = False
    await envoyer(client, chemin, attendu=204, methode="DELETE")
    assert bot.roles[-1] == ("formation:relecteur", True)
    assert await lire(client, "/equipe/membres", GESTION) == []


async def test_personne_ne_se_nomme_relecteur(client: AsyncClient, bot: Bot) -> None:
    moi = jeton(["formation:admin"], telephone="+22370000005")
    corps = {"telephone": "70 00 00 05", "role": "formation:relecteur"}
    await envoyer(client, "/equipe/membres", corps, moi, 409)
    assert bot.roles == []


async def test_rappels_du_quiz_une_seule_fois(
    app: FastAPI, client: AsyncClient, horloge: Horloge, bot: Bot
) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    await etudiant(client, promo, "Moussa")
    serie = await publiee(client, promo, ouvre_le="2027-01-11T11:00:00Z",
                          ferme_le="2027-01-11T21:00:00Z")  # fmt: skip

    async def rappeler() -> list[str]:
        bot.recus.clear()
        await rappels.passer(app.state.sessions, app.state.parametres)
        return [texte for _, texte in bot.recus]

    assert await rappeler() == []
    horloge.avancer(hours=1, minutes=1)
    assert [t[:13] for t in await rappeler()] == ["C'est ouvert."] * 2
    assert await rappeler() == []
    etape = await envoyer(client, f"/series/{serie}/passage", entetes=awa)
    while etape["question"]:
        corps = {"question_id": etape["question"]["id"], "choix": bonnes(etape["question"])}
        etape = await envoyer(client, f"/series/{serie}/reponses", corps, awa)
    horloge.avancer(hours=7)
    bot.en_panne = True
    with pytest.raises(httpx.HTTPStatusError):
        await rappeler()
    bot.en_panne = False
    fermeture = await rappeler()  # la panne n'a pas fait perdre le rappel
    assert len(fermeture) == 1 and "Ferme le 11/01 à 21:00" in fermeture[0]
    horloge.avancer(hours=3)
    assert len(await rappeler()) == 1  # la correction, à Awa seulement
    async with app.state.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(RappelEnvoye)) == 3


async def test_publiee_deja_ouverte_sans_second_message(
    app: FastAPI, client: AsyncClient, horloge: Horloge, bot: Bot
) -> None:
    promo = await promotion(client)
    await etudiant(client, promo, "Awa")
    await publiee(client, promo, est_mensuelle=True)
    assert "Grand exercice du mois" in bot.recus[-1][1]
    assert await rappels.passer(app.state.sessions, app.state.parametres) == 0


async def test_rappel_d_un_expose(
    app: FastAPI, client: AsyncClient, horloge: Horloge, bot: Bot
) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    await _expose(client, promo, [await _inscription(client, awa)])
    assert await rappels.passer(app.state.sessions, app.state.parametres) == 1
    assert "Exposé le 12/01 à 09:00, Salle 3" in bot.recus[-1][1]
    horloge.instant += timedelta(hours=1)
    assert await rappels.passer(app.state.sessions, app.state.parametres) == 0
