"""Listes de classe, réglages, fiches, images et sons, sans réseau, relances, tableau de bord."""

from io import BytesIO
from typing import Any
from uuid import uuid4

import httpx
from httpx import AsyncClient
from PIL import Image
from sqlalchemy import text

from formation import rappels

from .aides import (
    GESTION,
    QUESTIONS,
    RELECTRICE,
    demander,
    envoyer,
    etudiant,
    lire,
    promotion,
    publiee,
    regler,
    saisie,
)
from .conftest import Bot, Horloge, jeton

EXERCICE = {"type": "exercice", "ferme_le": None}
OGG = b"OggS" + bytes(200)


async def test_accepter_la_classe_dun_coup(client: AsyncClient, horloge: Horloge, bot: Bot) -> None:
    promo = await promotion(client)
    demandes = {}
    for nom in ("Moussa KEÏTA", "Aminata Traoré", "Inconnu Total"):
        demandes[nom] = (await demander(client, promo["code"], jeton(nom=nom), nom[:6]))["id"]
    base = f"/equipe/promotions/{promo['id']}"
    noms = ["1. Keita Moussa", "2\tTraore Aminatta", "3. Fanta Coulibaly", "", "42"]
    bilan = await envoyer(client, f"{base}/rapprochement", {"noms": noms})
    assert [(d["nom"], d["accord"]) for d in bilan["demandes"]] == [
        ("Moussa KEÏTA", "exact"),
        ("Aminata Traoré", "proche"),
        ("Inconnu Total", "absent"),
    ]
    assert bilan["sans_demande"] == ["3. Fanta Coulibaly"]
    choisies = [demandes["Moussa KEÏTA"], demandes["Aminata Traoré"]]
    await envoyer(
        client, f"{base}/acceptation", {"inscriptions": [*choisies, str(uuid4())]}, attendu=409
    )
    acceptes = await envoyer(client, f"{base}/acceptation", {"inscriptions": choisies})
    assert all(a["matricule"] for a in acceptes) and len(bot.recus) == 2
    await envoyer(client, f"{base}/acceptation", {"inscriptions": choisies}, attendu=409)
    await envoyer(client, f"{base}/rapprochement", {"noms": noms}, RELECTRICE, 403)


async def test_toutes_ou_aucune(client: AsyncClient, horloge: Horloge) -> None:
    abonnement = {"ecole": "INFSS", "places": 1, "prix_par_etudiant_fcfa": 1, "fin": "2027-12-31"}
    ecole = await envoyer(client, "/equipe/abonnements", abonnement, attendu=201)
    promo = await promotion(client)
    base = f"/equipe/promotions/{promo['id']}"
    await envoyer(
        client, f"{base}/abonnement", {"abonnement_id": ecole["id"]}, attendu=204, methode="PUT"
    )
    ids = [(await demander(client, promo["code"], jeton(), n))["id"] for n in ("Awa", "Moussa")]
    await envoyer(client, f"{base}/acceptation", {"inscriptions": ids}, attendu=409)
    etats = {i["statut"] for i in await lire(client, f"{base}/inscriptions", GESTION)}
    assert etats == {"en_attente"}


async def test_corriger_une_promotion(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    chemin = f"/equipe/promotions/{promo['id']}"
    corrigee = await envoyer(client, chemin, {"ecole": "INFSS Kayes", "annee": 2}, methode="PATCH")
    assert (corrigee["ecole"], corrigee["annee"], corrigee["code"]) == (
        "INFSS Kayes",
        2,
        promo["code"],
    )
    await envoyer(client, chemin, {"annee": 7}, attendu=422, methode="PATCH")
    groupe = await envoyer(client, "/equipe/communaute", {"annee": 1}, attendu=201)
    await envoyer(
        client, f"/equipe/promotions/{groupe['id']}", {"annee": 2}, attendu=409, methode="PATCH"
    )


async def test_le_bot_dit_sil_marche(client: AsyncClient, horloge: Horloge, app: Any) -> None:
    etat = (await lire(client, "/equipe/reglages", GESTION))["bot"]
    assert (etat["regle"], etat["joignable"], etat["rappels_en_marche"]) == (False, False, False)
    essai = await envoyer(client, "/equipe/reglages/essai-telegram")
    assert essai["recu"] is False and "réglé" in essai["message"]


async def test_le_bot_en_panne_se_voit(
    client: AsyncClient, horloge: Horloge, app: Any, bot: Bot
) -> None:
    await rappels.passer(app.state.sessions, app.state.parametres)
    etat = (await lire(client, "/equipe/reglages", GESTION))["bot"]
    assert (etat["regle"], etat["joignable"], etat["nom"], etat["rappels_en_marche"]) == (
        True, True, "EssaiBot", True,
    )  # fmt: skip
    assert (await envoyer(client, "/equipe/reglages/essai-telegram"))["recu"] is True
    horloge.avancer(minutes=11)
    bot.en_panne = True
    etat = (await lire(client, "/equipe/reglages", GESTION))["bot"]
    assert (etat["joignable"], etat["rappels_en_marche"]) == (False, False)
    assert (await envoyer(client, "/equipe/reglages/essai-telegram"))["recu"] is False


async def test_propositions_deja_vues(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    proposee = await envoyer(
        client, f"/promotions/{promo['id']}/propositions", QUESTIONS[0], awa, 201
    )
    liste = f"/equipe/promotions/{promo['id']}/propositions"
    assert await lire(client, f"{liste}?deja_vues=true", GESTION) == []
    refus = {"statut": "refusee", "motif": "Déjà posée"}
    await envoyer(client, f"/equipe/propositions/{proposee['id']}/decision", refus)
    assert await lire(client, liste, GESTION) == []
    assert (await lire(client, f"{liste}?deja_vues=true", GESTION))[0]["motif"] == "Déjà posée"


def _photo() -> bytes:
    sortie = BytesIO()
    exif = Image.Exif()
    exif[0x010F] = "TelephoneSecret"
    Image.new("RGB", (3000, 1500), (200, 30, 30)).save(sortie, "JPEG", exif=exif)
    return sortie.getvalue()


async def _deposer(
    client: AsyncClient, contenu: bytes, qui: dict[str, str] = GESTION
) -> httpx.Response:
    return await client.post(
        "/api/v1/equipe/medias", files={"fichier": ("x", contenu)}, headers=qui
    )


async def test_images_et_sons(client: AsyncClient, horloge: Horloge, app: Any) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    assert (await _deposer(client, b"du texte")).status_code == 422
    assert (await _deposer(client, _photo(), awa)).status_code == 403
    image, son = (await _deposer(client, _photo())).json(), (await _deposer(client, OGG)).json()
    assert (image["type_mime"], son["type_mime"]) == ("image/webp", "audio/ogg")
    question = {**QUESTIONS[0], "image_id": image["id"], "audio_id": son["id"]}
    base = f"/equipe/promotions/{promo['id']}/series"
    await envoyer(client, base, saisie(questions=[question]), attendu=422)  # image non décrite
    question["image_description"] = "Un lavabo"
    perdue = {**question, "audio_id": str(uuid4())}
    await envoyer(client, base, saisie(questions=[perdue]), attendu=422)

    lue = await client.get(f"/api/v1/medias/{image['id']}", headers=GESTION)
    vue = Image.open(BytesIO(lue.content))
    assert vue.size == (1200, 600) and b"TelephoneSecret" not in lue.content
    await lire(client, f"/medias/{image['id']}", awa, 404)  # pas encore publiée

    serie = await publiee(client, promo, questions=[question])
    assert (await client.get(f"/api/v1/medias/{image['id']}", headers=awa)).status_code == 200
    # Le son dit la réponse : pas avant la fermeture du quiz.
    await lire(client, f"/medias/{son['id']}", awa, 404)
    await envoyer(client, f"/series/{serie}/passage", entetes=awa)
    horloge.avancer(hours=3)
    assert (await client.get(f"/api/v1/medias/{son['id']}", headers=awa)).status_code == 200
    await lire(client, f"/medias/{image['id']}", jeton(), 404)
    correction = (await lire(client, f"/series/{serie}/resultat", awa))["corrections"][0]
    assert (correction["image_id"], correction["audio_id"]) == (image["id"], son["id"])

    oubliee = (await _deposer(client, OGG)).json()
    horloge.avancer(days=3)
    await rappels.passer(app.state.sessions, app.state.parametres)
    await lire(client, f"/medias/{oubliee['id']}", GESTION, 404)
    assert (await client.get(f"/api/v1/medias/{son['id']}", headers=GESTION)).status_code == 200


async def test_fiches_de_cours(client: AsyncClient, horloge: Horloge) -> None:
    promo, autre = await promotion(client), await promotion(client, annee=2)
    awa = await etudiant(client, promo, "Awa")
    corps = {
        "titre": "Le lavage des mains",
        "contenu": "Mouiller, savonner, frotter, rincer, sécher.",
    }
    fiche = await envoyer(client, f"/equipe/promotions/{promo['id']}/fiches", corps, attendu=201)
    chemin = f"/equipe/fiches/{fiche['id']}"
    questions = [{**QUESTIONS[0], "fiche_id": fiche["id"]}]
    await envoyer(
        client, f"/equipe/promotions/{autre['id']}/series", saisie(questions=questions), attendu=422
    )
    serie = await publiee(client, promo, **EXERCICE, questions=questions)
    question = (await envoyer(client, f"/series/{serie}/passage", entetes=awa))["question"]
    reponse = {"question_id": question["id"], "choix": [1]}
    etape = await envoyer(client, f"/series/{serie}/reponses", reponse, awa)
    assert etape["correction"]["fiche"] is None  # pas relue : l'étudiant ne la voit pas
    await lire(client, f"/fiches/{fiche['id']}", awa, 404)
    await envoyer(client, f"{chemin}/publication", attendu=409)
    await envoyer(client, f"{chemin}/relecture", entetes=GESTION, attendu=403)
    await envoyer(client, f"{chemin}/relecture", entetes=RELECTRICE)
    await envoyer(client, f"{chemin}/publication")
    correction = (await lire(client, f"/series/{serie}/resultat", awa))["corrections"][0]
    assert correction["fiche"] == {"id": fiche["id"], "titre": corps["titre"]}
    assert (await lire(client, f"/fiches/{fiche['id']}", awa))["contenu"] == corps["contenu"]
    await lire(client, f"/fiches/{fiche['id']}", await etudiant(client, autre, "Moussa"), 404)
    # Une erreur vue par le professionnel de santé la retire aussitôt.
    await envoyer(client, f"{chemin}/remarque", {"texte": "Précisez la durée."}, RELECTRICE)
    assert await lire(client, f"/promotions/{promo['id']}/fiches", awa) == []


async def test_sans_reseau(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    image = (await _deposer(client, _photo())).json()["id"]
    questions = [
        {**QUESTIONS[0], "image_id": image, "image_description": "Un lavabo"},
        *QUESTIONS[1:],
    ]
    serie = await publiee(client, promo, **EXERCICE, questions=questions)
    quiz = await publiee(client, promo, titre="Le quiz")
    await lire(client, f"/series/{quiz}/hors-ligne", awa, 409)  # ses réponses ne sortent pas
    paquet = await lire(client, f"/series/{serie}/hors-ligne", awa)
    assert paquet["questions"][0]["image"].startswith("data:image/webp;base64,")
    envoi = {
        "envoi_id": str(uuid4()),
        "reponses": [
            {"question_id": q["question_id"], "choix": q["bonnes"]} for q in paquet["questions"][:2]
        ],
    }
    chemin = f"/series/{serie}/hors-ligne"
    fait = await envoyer(client, chemin, envoi, awa)
    assert (fait["score"], fait["total"], fait["terminee"]) == (2, 3, True)
    assert (await envoyer(client, chemin, envoi, awa))[
        "score"
    ] == 2  # le même envoi, reçu deux fois
    rien = {"envoi_id": str(uuid4()), "reponses": [{"question_id": str(uuid4()), "choix": []}]}
    assert (await envoyer(client, chemin, rien, awa))["score"] == 0
    vue = await lire(client, f"/promotions/{promo['id']}/series", awa)
    assert next(s for s in vue if s["id"] == serie)["meilleur_score"] == 2
    await lire(client, chemin, jeton(), 404)


async def test_relancer_doucement(
    client: AsyncClient, horloge: Horloge, app: Any, bot: Bot
) -> None:
    promo = await promotion(client)
    awa, moussa = await etudiant(client, promo, "Awa"), await etudiant(client, promo, "Moussa")
    premiere = await publiee(client, promo, **EXERCICE)
    await publiee(client, promo, **EXERCICE, titre="Un autre")
    for qui in (awa, moussa):
        await envoyer(client, f"/series/{premiere}/passage", entetes=qui)
    inscription = (await lire(client, "/inscriptions", moussa))[0]["id"]
    await envoyer(
        client, f"/inscriptions/{inscription}", {"relances": False}, moussa, methode="PATCH"
    )
    await envoyer(client, f"/inscriptions/{inscription}", {"relances": True}, awa, 404, "PATCH")

    async def relances() -> int:
        bot.recus.clear()
        await rappels.passer(app.state.sessions, app.state.parametres)
        return sum("Un exercice vous attend" in texte for _, texte in bot.recus)

    horloge.avancer(days=6)
    assert await relances() == 0
    horloge.avancer(days=1, hours=12)  # 22 h : on laisse dormir
    assert await relances() == 0
    horloge.avancer(hours=12)
    assert await relances() == 1  # Awa seule ; Moussa a dit non
    assert await relances() == 0
    horloge.avancer(days=30)
    assert await relances() == 0


async def test_tableau_de_bord(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    serie = await publiee(client, promo, **EXERCICE, questions=QUESTIONS[:1])
    etudiants = [await etudiant(client, promo, f"Nom {n}") for n in range(5)]

    async def repondre(qui: dict[str, str]) -> None:
        chemin = f"/series/{serie}/passage?recommencer=true"
        question = (await envoyer(client, chemin, entetes=qui))["question"]
        corps = {"question_id": question["id"], "choix": [0]}
        await envoyer(client, f"/series/{serie}/reponses", corps, qui)

    for qui in etudiants:
        await repondre(qui)
    tableau = await lire(client, "/equipe/tableau", GESTION)
    suivi = tableau["promotions"][0]
    assert (suivi["acceptes"], suivi["actifs"], suivi["concernes"]) == (5, 5, 0)
    ratee = tableau["questions_difficiles"][0]
    assert (ratee["reponses"], ratee["reussite"]) == (5, 0)
    horloge.avancer(days=15)
    for qui in etudiants[:2]:
        await repondre(qui)
    horloge.avancer(days=7)
    suivi = (await lire(client, "/equipe/tableau", GESTION))["promotions"][0]
    assert (suivi["actifs"], suivi["troisieme_semaine"], suivi["concernes"]) == (0, 2, 5)
    await lire(client, "/equipe/tableau", etudiants[0], 403)


async def test_classement_du_mois(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    janvier = await publiee(client, promo)
    await envoyer(client, f"/series/{janvier}/passage", entetes=awa)
    horloge.avancer(days=30)
    dates = {"ouvre_le": "2027-02-10T10:00:00Z", "ferme_le": "2027-02-10T12:00:00Z"}
    await publiee(client, promo, titre="Février", **dates)
    horloge.avancer(hours=3)
    chemin = f"/promotions/{promo['id']}/classement"
    annee = await lire(client, chemin, awa)
    assert (annee["quiz_comptes"], annee["mois_disponibles"]) == (2, ["2027-02", "2027-01"])
    fevrier = await lire(client, f"{chemin}?mois=2027-02", awa)
    assert (fevrier["quiz_comptes"], fevrier["lignes"]) == (1, [])
    assert len((await lire(client, f"{chemin}?mois=2027-01", awa))["lignes"]) == 1
    await lire(client, f"{chemin}?mois=2027-13", awa, 422)


async def test_une_note_par_orateur(client: AsyncClient, horloge: Horloge) -> None:
    promo = await promotion(client)
    awa, moussa = await etudiant(client, promo, "Awa"), await etudiant(client, promo, "Moussa")
    ids = [
        i["id"]
        for i in await lire(client, f"/equipe/promotions/{promo['id']}/inscriptions", GESTION)
    ]
    corps = {"titre": "Le paludisme", "prevu_le": "2027-01-12T10:00:00Z", "orateurs": ids}
    expose = await envoyer(client, f"/equipe/promotions/{promo['id']}/exposes", corps, attendu=201)
    horloge.avancer(days=2)
    note = {
        "note": 12,
        "appreciation": "Bon plan.",
        "orateurs": [{"inscription_id": ids[0], "note": 16, "appreciation": "Très clair."}],
    }
    chemin = f"/equipe/exposes/{expose['id']}/note"
    intrus = {**note, "orateurs": [{"inscription_id": str(uuid4()), "note": 1}]}
    await envoyer(client, chemin, intrus, attendu=422)
    await envoyer(client, chemin, note)
    programme = f"/promotions/{promo['id']}/exposes"
    pour_awa = (await lire(client, programme, awa))[0]
    pour_moussa = (await lire(client, programme, moussa))[0]
    assert (pour_awa["note"], pour_awa["appreciation"]) == (16, "Très clair.\nBon plan.")
    assert (pour_moussa["note"], pour_moussa["appreciation"]) == (12, "Bon plan.")
    assert all(o["note"] is None and o["nom"] == "" for o in pour_moussa["orateurs"])
    progression = await lire(client, f"/promotions/{promo['id']}/progression", awa)
    assert progression["moyenne_exposes"] == 16


async def test_attestation(client: AsyncClient, horloge: Horloge, app: Any) -> None:
    promo = await promotion(client)
    awa = await etudiant(client, promo, "Awa")
    chemin = f"/promotions/{promo['id']}/attestation.pdf"
    await lire(client, chemin, awa, 409)  # rien à attester
    await regler(client, responsable="Yasal Santé")
    async with app.state.sessions() as session:
        await session.execute(
            text(
                "INSERT INTO staffs (id, promotion_id, auteur_id, genre, statut, sujet, plan,"
                " questions, statut_questions, etape, prevu_le)"
                " SELECT gen_random_uuid(), promotion_id, id, 'expose', 'termine',"
                " 'Le paludisme « grave » œdème', '[]', '[]',"
                " 'absentes', 'finie', '2027-01-10T10:00Z' FROM inscriptions"
            )
        )
        await session.execute(
            text(
                "INSERT INTO exposants (staff_id, inscription_id) SELECT id, auteur_id FROM staffs"
            )
        )
        await session.commit()
    pdf = await client.get(f"/api/v1{chemin}", headers=awa)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    await lire(client, chemin, jeton(), 404)
