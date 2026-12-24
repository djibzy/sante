"""Une question publiée se retire, le relecteur dit quoi corriger, et la réserve de questions."""

from typing import Any

from httpx import AsyncClient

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

EXERCICE = {"type": "exercice", "ferme_le": None}
MOTIF = "La bonne réponse était fausse."


async def _faire(
    client: AsyncClient, serie: str, qui: dict[str, str], rates: tuple[str, ...] = ()
) -> Any:
    etape = await envoyer(client, f"/series/{serie}/passage", entetes=qui)
    while etape["question"]:
        question = etape["question"]
        choix = [] if question["enonce"] in rates else bonnes(question)
        corps = {"question_id": question["id"], "choix": choix}
        etape = await envoyer(client, f"/series/{serie}/reponses", corps, qui)
        if etape["serie"]["type"] == "exercice" and not etape["terminee"]:
            etape = await envoyer(client, f"/series/{serie}/passage", entetes=qui)
    return etape


async def _questions(
    client: AsyncClient, promo: dict[str, Any], serie: str
) -> list[dict[str, Any]]:
    series = await lire(client, f"/equipe/promotions/{promo['id']}/series", GESTION)
    questions: list[dict[str, Any]] = next(s for s in series if s["id"] == serie)["questions"]
    return questions


async def _retirer(
    client: AsyncClient,
    question: str,
    qui: dict[str, str] = GESTION,
    attendu: int = 200,
    **autres: Any,
) -> Any:
    corps = {"motif": MOTIF, **autres}
    return await envoyer(client, f"/equipe/questions/{question}/retrait", corps, qui, attendu)


async def test_retirer_refait_les_notes(client: AsyncClient, horloge: Horloge, bot: Bot) -> None:
    promo = await promotion(client)
    awa, moussa = await etudiant(client, promo, "Awa"), await etudiant(client, promo, "Moussa")
    absente = await etudiant(client, promo, "Absente")
    serie = await publiee(client, promo)
    fausse = QUESTIONS[0]["enonce"]
    await _faire(client, serie, awa, (str(fausse),))
    await _faire(client, serie, moussa)
    question = next(q for q in await _questions(client, promo, serie) if q["enonce"] == fausse)
    await _retirer(client, question["id"], awa, 403)
    bot.recus.clear()
    bilan = await _retirer(client, question["id"])
    assert (bilan["notes_recalculees"], len(bot.recus), bilan["brouillon"]) == (2, 2, None)
    assert MOTIF in bot.recus[0][1]
    await _retirer(client, question["id"], attendu=409)

    # Qui n'a pas commencé n'a plus que deux questions.
    assert (await envoyer(client, f"/series/{serie}/passage", entetes=absente))["total"] == 2
    horloge.avancer(hours=3)
    for qui in (awa, moussa):
        resultat = await lire(client, f"/series/{serie}/resultat", qui)
        assert (resultat["score"], resultat["total"], len(resultat["corrections"])) == (2, 2, 2)
        assert resultat["retirees"] == [{"enonce": fausse, "motif_retrait": MOTIF}]
    progression = await lire(client, f"/promotions/{promo['id']}/progression", awa)
    assert progression["moyenne_quiz"] == 20
    revision = await lire(client, f"/promotions/{promo['id']}/revision", awa)
    assert revision["total"] == 2
    corps = {"question_id": question["id"], "choix": [1]}
    await envoyer(client, f"/promotions/{promo['id']}/revision", corps, awa, 404)


async def test_retirer_la_question_en_cours(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo)
    en_cours = (await envoyer(client, f"/series/{serie}/passage", entetes=awa))["question"]
    await _retirer(client, en_cours["id"], RELECTRICE)  # le professionnel de santé le peut aussi
    corps = {"question_id": en_cours["id"], "choix": [0]}
    refus = await envoyer(client, f"/series/{serie}/reponses", corps, awa, 409)
    assert "retirée" in refus["detail"]
    suite = await envoyer(client, f"/series/{serie}/passage", entetes=awa)
    assert suite["question"]["id"] != en_cours["id"] and suite["total"] == 2


async def test_retirer_pendant_un_examen(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    examen = await publiee(client, promo, type="examen", ferme_le=None, duree_minutes=30)
    copie = await envoyer(client, f"/series/{examen}/examen", entetes=awa)
    premiere, *autres = copie["questions"]
    await _retirer(client, premiere["id"])
    corps = {"question_id": premiere["id"], "choix": bonnes(premiere)}
    refus = await envoyer(client, f"/series/{examen}/examen/reponses", corps, awa, 409, "PUT")
    assert "retirée" in refus["detail"]
    for question in autres:
        corps = {"question_id": question["id"], "choix": bonnes(question)}
        await envoyer(client, f"/series/{examen}/examen/reponses", corps, awa, 204, "PUT")
    rendue = await envoyer(client, f"/series/{examen}/examen/remise", entetes=awa)
    assert (rendue["score"], rendue["total"]) == (2, 2)


async def test_toutes_retirees_la_serie_disparait(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    serie = await publiee(client, promo, **EXERCICE, questions=QUESTIONS[:1])
    await _faire(client, serie, awa)
    await _retirer(client, (await _questions(client, promo, serie))[0]["id"])
    assert await lire(client, f"/promotions/{promo['id']}/series", awa) == []
    await envoyer(client, f"/series/{serie}/passage", entetes=awa, attendu=404)
    progression = await lire(client, f"/promotions/{promo['id']}/progression", awa)
    assert (progression["exercices_faits"], progression["exercices_total"]) == (0, 0)


async def test_corriger_repart_dun_brouillon(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    serie = await publiee(client, promo, **EXERCICE)
    question = (await _questions(client, promo, serie))[0]
    brouillon = (await _retirer(client, question["id"], corriger=True))["brouillon"]
    assert (brouillon["statut"], len(brouillon["questions"])) == ("brouillon", 1)
    await envoyer(client, f"/equipe/series/{brouillon['id']}/publication", attendu=409)
    # Une copie de la série ne reprend pas la question retirée.
    copie = {"promotion_id": promo["id"]}
    reprise = await envoyer(client, f"/equipe/series/{serie}/copie", copie, attendu=201)
    assert len(reprise["questions"]) == 2


async def test_le_relecteur_dit_quoi_corriger(
    client: AsyncClient, horloge: Horloge, bot: Bot
) -> None:
    promo = await promotion(client)
    membre = {"telephone": "76000001", "role": "formation:admin"}
    await envoyer(client, "/equipe/membres", membre, attendu=201)
    serie = await envoyer(client, f"/equipe/promotions/{promo['id']}/series", saisie(), attendu=201)
    premiere, seconde, _ = serie["questions"]
    remarques = {
        "remarques": [
            {"question_id": premiere["id"], "texte": "Précisez : au savon."},
            {"question_id": seconde["id"], "texte": "Choix trop facile."},
        ]
    }
    chemin = f"/equipe/series/{serie['id']}"
    await envoyer(client, f"{chemin}/remarques", remarques, GESTION, 403)
    lue = await envoyer(client, f"{chemin}/remarques", remarques, RELECTRICE)
    assert [q["remarque"] for q in lue["questions"]] == [
        "Précisez : au savon.",
        "Choix trop facile.",
        "",
    ]
    assert "2 questions sont à corriger" in bot.recus[-1][1]

    # Seule la question changée perd sa remarque.
    questions = [
        {**QUESTIONS[0], "enonce": "Combien de temps dure un lavage au savon ?"},
        *QUESTIONS[1:],
    ]
    modifiee = await envoyer(client, chemin, saisie(questions=questions), methode="PUT")
    assert [bool(q["remarque"]) for q in modifiee["questions"]] == [False, True, False]
    validee = await envoyer(client, f"{chemin}/relecture", entetes=RELECTRICE)
    assert (validee["statut"], any(q["remarque"] for q in validee["questions"])) == ("relue", False)


async def test_un_cas_pratique_garde_ses_etapes(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    etapes = [
        {
            "enonce": f"Étape {n} du cas",
            "choix": ["Oui", "Non"],
            "bonnes": [0],
            "cas": "Mme X tousse.",
        }
        for n in range(1, 5)
    ]
    simples = [
        {"enonce": f"Question {n} seule", "choix": ["Oui", "Non"], "bonnes": [0]} for n in range(6)
    ]
    examen = await publiee(
        client, promo, type="examen", ferme_le=None, duree_minutes=30,
        questions=[*simples[:3], *etapes, *simples[3:]],
    )  # fmt: skip
    for _ in range(5):
        copie = await envoyer(client, f"/series/{examen}/examen?recommencer=true", entetes=awa)
        enonces = [q["enonce"] for q in copie["questions"]]
        debut = enonces.index("Étape 1 du cas")
        assert enonces[debut : debut + 4] == [e["enonce"] for e in etapes]
        await envoyer(client, f"/series/{examen}/examen/remise", entetes=awa)


async def test_reserve(client: AsyncClient, horloge: Horloge) -> None:
    promo, autre = await promotion(client), await promotion(client, annee=2)
    themes = [{**q, "theme": "Hygiène"} for q in QUESTIONS]
    serie = await publiee(client, promo, **EXERCICE, questions=themes)
    copie = await envoyer(
        client, f"/equipe/series/{serie}/copie", {"promotion_id": autre["id"]}, attendu=201
    )
    await envoyer(client, f"/equipe/series/{copie['id']}/relecture", entetes=RELECTRICE)
    brouillon = saisie(questions=[{**QUESTIONS[0], "enonce": "Hygiène pas encore relue ?"}])
    await envoyer(client, f"/equipe/promotions/{promo['id']}/series", brouillon, attendu=201)
    trouvees = await lire(client, "/equipe/questions?recherche=HYGIENE", GESTION)
    assert len(trouvees) == 3  # ni double, ni brouillon
    assert len(await lire(client, "/equipe/questions?recherche=hygiene%20gants", GESTION)) == 1
    assert await lire(client, "/equipe/questions?recherche=100%25", GESTION) == []
    assert await lire(client, "/equipe/themes", GESTION) == ["Hygiène"]
    await lire(client, "/equipe/questions", jeton(), 403)
