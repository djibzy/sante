"""L'examen blanc (une durée pour toute la copie) et la révision espacée."""

from typing import Any

from httpx import AsyncClient

from .aides import QUESTIONS, bonnes, envoyer, etudiant, lire, promotion, publiee, saisie
from .conftest import Horloge

EXAMEN = {"type": "examen", "ferme_le": None, "secondes_par_question": None, "duree_minutes": 60}


async def _noter(
    client: AsyncClient, serie: str, qui: dict[str, str], q: dict[str, Any], choix: list[int],
    attendu: int = 204,
) -> None:  # fmt: skip
    corps = {"question_id": q["id"], "choix": choix}
    await envoyer(client, f"/series/{serie}/examen/reponses", corps, qui, attendu, "PUT")


async def test_examen_on_change_davis_puis_on_rend(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo, **EXAMEN)
    copie = await envoyer(client, f"/series/{serie}/examen", entetes=awa)
    assert (len(copie["questions"]), copie["secondes_restantes"]) == (3, 3600)
    assert "bonnes" not in str(copie)
    await envoyer(client, f"/series/{serie}/passage", entetes=awa, attendu=409)
    await lire(client, f"/series/{serie}/resultat", awa, 409)
    q1, q2, _ = copie["questions"]
    await _noter(client, serie, awa, q1, [1 - bonnes(q1)[0]] if len(q1["choix"]) == 2 else [2])
    await _noter(client, serie, awa, q1, bonnes(q1))
    await _noter(client, serie, awa, q2, bonnes(q2))
    await _noter(client, serie, awa, q2, [9], 422)
    horloge.avancer(minutes=20)
    reprise = await envoyer(client, f"/series/{serie}/examen", entetes=awa)
    assert reprise["secondes_restantes"] == 2400  # fermer la page n'arrête pas l'heure
    assert reprise["questions"][0]["choisis"] == bonnes(q1)
    rendue = await envoyer(client, f"/series/{serie}/examen/remise", entetes=awa)
    assert (rendue["terminee"], rendue["score"], rendue["questions"]) == (True, 2, [])
    await _noter(client, serie, awa, q2, [0], 409)
    corrections = (await lire(client, f"/series/{serie}/resultat", awa))["corrections"]
    assert [c["question_id"] for c in corrections] == [q["id"] for q in copie["questions"]]

    # Refait et moins bien réussi : la meilleure note reste.
    await envoyer(client, f"/series/{serie}/examen?recommencer=true", entetes=awa)
    await envoyer(client, f"/series/{serie}/examen/remise", entetes=awa)
    vue = (await lire(client, f"/promotions/{promo['id']}/series", awa))[0]
    assert (vue["score"], vue["meilleur_score"]) == (0, 2)
    progres = await lire(client, f"/promotions/{promo['id']}/progression", awa)
    assert (progres["examens_faits"], progres["examens_total"]) == (1, 1)
    assert progres["moyenne_examens"] == 13.3


async def test_examen_rendu_a_lheure(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo, **EXAMEN)
    copie = await envoyer(client, f"/series/{serie}/examen", entetes=awa)
    q1, q2, _ = copie["questions"]
    horloge.avancer(minutes=60, seconds=2)  # partie à temps, arrivée après
    await _noter(client, serie, awa, q1, bonnes(q1))
    horloge.avancer(seconds=2)
    await _noter(client, serie, awa, q2, bonnes(q2), 409)
    assert (await envoyer(client, f"/series/{serie}/examen", entetes=awa))["score"] == 1


async def test_examen_oublie_se_clot_seul(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo, **EXAMEN)
    await envoyer(client, f"/series/{serie}/examen", entetes=awa)
    horloge.avancer(hours=2)
    vue = (await lire(client, f"/promotions/{promo['id']}/series", awa))[0]
    assert (vue["etat"], vue["score"]) == ("terminee", 0)


async def test_examen_a_date_commune(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    commun = {**EXAMEN, "ferme_le": "2027-01-11T10:30:00Z"}
    serie = await publiee(client, promo, **commun)
    copie = await envoyer(client, f"/series/{serie}/examen", entetes=awa)
    assert copie["secondes_restantes"] == 1800  # jamais après la fermeture
    rendue = await envoyer(client, f"/series/{serie}/examen/remise", entetes=awa)
    assert (rendue["score"], rendue["se_refait"]) == (None, False)
    await lire(client, f"/series/{serie}/resultat", awa, 409)
    vue = (await lire(client, f"/promotions/{promo['id']}/series", awa))[0]
    assert (vue["score"], vue["meilleur_score"]) == (None, None)
    await envoyer(client, f"/series/{serie}/examen?recommencer=true", entetes=awa, attendu=409)
    assert (await lire(client, f"/promotions/{promo['id']}/revision", awa))["total"] == 0
    horloge.avancer(hours=1)
    assert (await lire(client, f"/series/{serie}/resultat", awa))["score"] == 0


async def test_un_examen_demande_une_duree(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    corps = saisie(**{**EXAMEN, "duree_minutes": None})
    await envoyer(client, f"/equipe/promotions/{promo['id']}/series", corps, attendu=422)


async def test_revision_espacee(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo, type="exercice", ferme_le=None, questions=QUESTIONS[:2])
    # Ratée dans l'exercice : c'est elle qui vient d'abord.
    ratee = ""
    for n in range(2):
        q = (await envoyer(client, f"/series/{serie}/passage", entetes=awa))["question"]
        ratee = ratee or q["id"]
        choix = bonnes(q) if n else [1 - bonnes(q)[0]]
        corps = {"question_id": q["id"], "choix": choix}
        await envoyer(client, f"/series/{serie}/reponses", corps, awa)
    chemin = f"/promotions/{promo['id']}/revision"
    etat = await lire(client, chemin, awa)
    assert (etat["total"], etat["nouvelles"], etat["a_revoir"]) == (2, 2, 0)
    assert etat["question"]["id"] == ratee
    assert "bonnes" not in etat["question"]

    async def repondre(question: dict[str, Any], juste: bool) -> str:
        choix = bonnes(question) if juste else [1 - bonnes(question)[0]]
        corps = {"question_id": question["id"], "choix": choix}
        rendu = await envoyer(client, chemin, corps, awa)
        assert rendu["correction"]["correcte"] is juste
        return str(rendu["revoir_le"])

    premiere = etat["question"]
    assert (await repondre(premiere, True)).startswith("2027-01-12T10:00")
    # Un double envoi ne fait pas sauter une étape.
    assert (await repondre(premiere, True)).startswith("2027-01-12T10:00")
    seconde = (await lire(client, chemin, awa))["question"]
    assert (await repondre(seconde, False)).startswith("2027-01-11T10:10")
    fini = await lire(client, chemin, awa)
    assert fini["question"] is None
    assert fini["prochaine_le"].startswith("2027-01-11T10:10")
    horloge.avancer(days=1)
    etat = await lire(client, chemin, awa)
    assert (etat["a_revoir"], etat["question"]["id"]) == (2, seconde["id"])
    assert (await repondre(premiere, True)).startswith("2027-01-15")
    donnees = await lire(client, "/moi/donnees", awa)
    assert len(donnees["revision"]) == 2


async def test_la_revision_ne_livre_pas_les_reponses(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa, moussa = await etudiant(client, promo, "Awa"), await etudiant(client, promo, "Moussa")
    await publiee(client, promo)  # quiz ouvert
    examen = await publiee(client, promo, **EXAMEN)
    chemin = f"/promotions/{promo['id']}/revision"
    assert (await lire(client, chemin, awa))["total"] == 0
    copie = await envoyer(client, f"/series/{examen}/examen", entetes=awa)
    corps = {"question_id": copie["questions"][0]["id"], "choix": [0]}
    await envoyer(client, chemin, corps, awa, 404)
    await envoyer(client, f"/series/{examen}/examen/remise", entetes=awa)
    assert (await lire(client, chemin, awa))["total"] == 3
    assert (await lire(client, chemin, moussa))["total"] == 0
    await envoyer(client, f"/series/{examen}/examen?recommencer=true", entetes=awa)
    assert (await lire(client, chemin, awa))["total"] == 0
