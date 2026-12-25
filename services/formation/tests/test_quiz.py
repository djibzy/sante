"""Le passage : heure du serveur, une tentative, correction après la fermeture, classement."""

import asyncio
from typing import Any

from httpx import AsyncClient

from .aides import QUESTIONS, bonnes, envoyer, etudiant, lire, promotion, publiee
from .conftest import Horloge, jeton


async def _repondre(
    client: AsyncClient, serie: str, qui: dict[str, str], question: dict[str, Any], choix: list[int]
) -> Any:
    corps = {"question_id": question["id"], "choix": choix}
    return await envoyer(client, f"/series/{serie}/reponses", corps, qui)


async def _tout_juste(
    client: AsyncClient, serie: str, qui: dict[str, str], horloge: Horloge, secondes: int
) -> Any:
    etape = await envoyer(client, f"/series/{serie}/passage", entetes=qui)
    while etape["question"]:
        horloge.avancer(seconds=secondes)
        etape = await _repondre(client, serie, qui, etape["question"], bonnes(etape["question"]))
    return etape


async def test_quiz_correction_et_classement_apres_la_fermeture(
    client: AsyncClient, horloge: Horloge
) -> None:
    promo = await promotion(client)
    awa, moussa = await etudiant(client, promo, "Awa"), await etudiant(client, promo, "Moussa")
    await etudiant(client, promo, "Absente")
    serie = await publiee(client, promo)
    fin = await _tout_juste(client, serie, awa, horloge, 5)
    assert fin["terminee"] is True
    assert fin["score"] is None  # le quiz est encore ouvert pour les autres
    assert fin["correction"] is None
    await lire(client, f"/series/{serie}/resultat", awa, 409)
    await _tout_juste(client, serie, moussa, horloge, 2)
    await envoyer(client, f"/series/{serie}/passage?recommencer=true", entetes=awa, attendu=409)
    avant = await lire(client, f"/promotions/{promo['id']}/classement", awa)
    assert (avant["quiz_comptes"], avant["lignes"]) == (0, [])

    horloge.avancer(hours=3)
    resultat = await lire(client, f"/series/{serie}/resultat", awa)
    assert (resultat["score"], resultat["total"]) == (3, 3)
    assert all(c["correcte"] for c in resultat["corrections"])
    classement = await lire(client, f"/promotions/{promo['id']}/classement", awa)
    # Même score : le plus rapide d'abord ; pseudonymes seulement.
    assert [(x["rang"], x["pseudonyme"], x["points"], x["vous"]) for x in classement["lignes"]] == [
        (1, "Moussa", 3, False),
        (2, "Awa", 3, True),
    ]
    assert "Diallo" not in str(classement)


async def test_recharger_ne_redonne_pas_de_temps(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo)
    premiere = await envoyer(client, f"/series/{serie}/passage", entetes=awa)
    assert premiere["question"]["secondes_restantes"] == 30
    assert "bonnes" not in str(premiere)
    horloge.avancer(seconds=20)
    reprise = await envoyer(client, f"/series/{serie}/passage", entetes=awa)
    assert reprise["question"]["id"] == premiere["question"]["id"]
    assert reprise["question"]["secondes_restantes"] == 10
    horloge.avancer(seconds=11)
    suivante = await envoyer(client, f"/series/{serie}/passage", entetes=awa)
    assert suivante["question"]["id"] != premiere["question"]["id"]
    # La question manquée ne se rattrape pas.
    apres = await _repondre(client, serie, awa, premiere["question"], bonnes(premiere["question"]))
    assert apres["question"]["id"] == suivante["question"]["id"]
    horloge.avancer(hours=3)
    corrections = (await lire(client, f"/series/{serie}/resultat", awa))["corrections"]
    assert corrections[0]["hors_delai"] is True
    assert corrections[0]["correcte"] is False


async def test_reponse_en_retard_avec_tolerance(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo)
    etape = await envoyer(client, f"/series/{serie}/passage", entetes=awa)
    horloge.avancer(seconds=32)  # partie à temps, arrivée deux secondes après
    etape = await _repondre(client, serie, awa, etape["question"], bonnes(etape["question"]))
    horloge.avancer(seconds=34)
    await _repondre(client, serie, awa, etape["question"], bonnes(etape["question"]))
    horloge.avancer(hours=3)
    resultat = await lire(client, f"/series/{serie}/resultat", awa)
    assert resultat["score"] == 1  # et le quiz laissé en route est clos
    assert [c["hors_delai"] for c in resultat["corrections"]][:2] == [False, True]


async def test_il_faut_toutes_les_bonnes_reponses(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo, questions=[QUESTIONS[2]])
    etape = await envoyer(client, f"/series/{serie}/passage", entetes=awa)
    assert etape["question"]["plusieurs"] is True
    corps = {"question_id": etape["question"]["id"], "choix": [7]}
    await envoyer(client, f"/series/{serie}/reponses", corps, awa, 422)
    await _repondre(client, serie, awa, etape["question"], [0])
    # Un second envoi ne corrige pas le premier.
    await _repondre(client, serie, awa, etape["question"], [0, 1])
    horloge.avancer(hours=3)
    assert (await lire(client, f"/series/{serie}/resultat", awa))["score"] == 0


async def test_exercice_corrige_a_chaque_question_et_se_refait(
    client: AsyncClient, horloge: Horloge
) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo, type="exercice", ferme_le=None)
    for _ in QUESTIONS:
        etape = await envoyer(client, f"/series/{serie}/passage", entetes=awa)
        assert etape["question"]["secondes_restantes"] is None
        horloge.avancer(minutes=10)
        etape = await _repondre(client, serie, awa, etape["question"], bonnes(etape["question"]))
        assert etape["correction"]["correcte"] is True
    assert (etape["terminee"], etape["score"]) == (True, 3)
    refait = await envoyer(client, f"/series/{serie}/passage?recommencer=true", entetes=awa)
    assert refait["faites"] == 0
    # Un exercice n'entre pas au classement.
    assert (await lire(client, f"/promotions/{promo['id']}/classement", awa))["lignes"] == []


async def test_fermeture_pendant_le_quiz(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo)
    horloge.avancer(hours=1, minutes=59, seconds=50)
    etape = await envoyer(client, f"/series/{serie}/passage", entetes=awa)
    assert etape["question"]["secondes_restantes"] == 10  # jamais après la fermeture
    horloge.avancer(seconds=11)
    # Une camarade ouvre le classement : le quiz laissé en route compte, avec zéro point.
    lignes = (await lire(client, f"/promotions/{promo['id']}/classement", awa))["lignes"]
    assert [(x["pseudonyme"], x["points"]) for x in lignes] == [("Awa", 0)]


async def test_acces_par_promotion_et_par_date(client: AsyncClient, horloge: Horloge) -> None:
    promo, autre = await promotion(client), await promotion(client, annee=2)
    awa, moussa = await etudiant(client, promo, "Awa"), await etudiant(client, autre, "Moussa")
    serie = await publiee(client, promo, ouvre_le="2027-01-11T11:00:00Z")
    await envoyer(client, f"/series/{serie}/passage", entetes=awa, attendu=409)
    for etranger in (moussa, jeton()):
        await envoyer(client, f"/series/{serie}/passage", entetes=etranger, attendu=404)
        await lire(client, f"/series/{serie}/resultat", etranger, 404)
        await lire(client, f"/promotions/{promo['id']}/classement", etranger, 404)
    vue = (await lire(client, f"/promotions/{promo['id']}/series", awa))[0]
    assert (vue["etat"], vue["nombre_questions"]) == ("a_venir", 3)
    horloge.avancer(hours=5)
    assert (await lire(client, f"/promotions/{promo['id']}/series", awa))[0]["etat"] == "fermee"
    await envoyer(client, f"/series/{serie}/passage", entetes=awa, attendu=409)


async def test_envois_simultanes(client: AsyncClient, horloge: Horloge) -> None:
    """Deux doigts trop rapides : une seule réponse compte, une seule question suit."""
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo)
    etape = await envoyer(client, f"/series/{serie}/passage", entetes=awa)
    question = etape["question"]
    suites = await asyncio.gather(
        *(_repondre(client, serie, awa, question, bonnes(question)) for _ in range(4))
    )
    assert len({s["question"]["id"] for s in suites}) == 1
    assert {s["faites"] for s in suites} == {1}
