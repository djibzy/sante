"""Les améliorations du guide : photo ouverte avant de valider, alertes de l'équipe et des auteurs,
nouveau diplôme, identifiant vérifiable, recherche, chiffres, disponibilité, employeurs,
inscriptions, rappels."""

import json
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import text

from professionnels.entretien import passer
from professionnels.identifiants import lire as lire_identifiant
from professionnels.identifiants import meme_nom

from .aides import (
    GESTION,
    MODERATRICE,
    annonce,
    decider,
    demander,
    en_attente,
    envoyer,
    lire,
    ouvrir,
    ouvrir_photos,
    photo,
    verifiee,
)
from .conftest import Bot, Horloge, jeton
from .test_catalogue import formation

DECISION = {"statut": "valide"}


async def changer(client: AsyncClient, entetes: dict[str, str], **autres: Any) -> Any:
    corps = {"nom": "Awa Diallo", "metier": "sage_femme", **autres}
    return await client.post(
        "/api/v1/moi/changement",
        data={"donnees": json.dumps(corps), "accepte_notice": "true"},
        files=[("photos", ("d.jpg", photo("blue"), "image/jpeg"))],
        headers=entetes,
    )


# --- N° 11 : la photo d'abord -------------------------------------------------------------------


async def test_valider_demande_d_avoir_ouvert_chaque_photo(client: AsyncClient) -> None:
    await ouvrir(client)
    awa = jeton(nom="Awa Diallo")
    await demander(client, awa, [photo(), photo("red")])
    demande = await en_attente(client)
    chemin = f"/equipe/demandes/{demande['id']}"
    assert demande["photos_ouvertes"] is False
    refus = await envoyer(client, f"{chemin}/decision", DECISION, MODERATRICE, 409)
    assert "Ouvrez d'abord" in refus["detail"]

    # Une photo sur deux ne suffit pas, ni celles ouvertes par une autre personne.
    un = f"/api/v1{chemin}/photos/{demande['photos'][0]}"
    assert (await client.get(un, headers=MODERATRICE)).status_code == 200
    await ouvrir_photos(client, demande["id"], jeton(["professionnels:moderateur"]))
    await envoyer(client, f"{chemin}/decision", DECISION, MODERATRICE, 409)
    await ouvrir_photos(client, demande["id"])
    assert (await lire(client, chemin, MODERATRICE))["photos_ouvertes"] is True

    # Une demande renvoyée porte de nouvelles photos : elles se regardent de nouveau.
    await demander(client, awa)
    await envoyer(client, f"{chemin}/decision", DECISION, MODERATRICE, 409)
    await ouvrir_photos(client, demande["id"])
    await envoyer(client, f"{chemin}/decision", DECISION, MODERATRICE)


async def test_refuser_sans_ouvrir_puis_retablir_sans_photo(
    client: AsyncClient, app: FastAPI
) -> None:
    await ouvrir(client)
    await demander(client, jeton())
    await decider(client, (await en_attente(client))["id"], "refuse")  # rien n'oblige à ouvrir
    _, profil = await verifiee(client, "Sira Sage")
    await decider(client, profil, "suspendu")
    async with app.state.sessions() as session:  # effacées depuis par l'entretien
        await session.execute(text("DELETE FROM photos_diplomes"))
        await session.commit()
    await envoyer(client, f"/equipe/demandes/{profil}/decision", DECISION, MODERATRICE)


# --- N° 8, 9, 10, 12 : prévenir la bonne personne -----------------------------------------------


async def test_alertes_de_l_equipe_et_de_l_auteur(client: AsyncClient, bot: Bot) -> None:
    gestion = bot.nommer("professionnels:admin")
    moderatrice = bot.nommer("professionnels:moderateur")
    await ouvrir(client)
    awa, _ = await verifiee(client, alertes_emploi=False)
    bot.recus.clear()

    propose = await envoyer(client, "/annonces", annonce(), awa, 201)
    ((compte, texte),) = bot.recus
    assert compte == gestion and "à relire" in texte and "Infirmière de nuit" in texte
    bot.recus.clear()
    await envoyer(client, f"/equipe/annonces/{propose['id']}/refus", {"motif": "Quel contrat ?"})
    ((auteur, texte),) = bot.recus
    assert auteur not in (gestion, moderatrice)
    assert "n'est pas publiée" in texte and "Quel contrat" not in texte

    # Elle corrige et renvoie la même annonce, sans la réécrire.
    chemin = f"/annonces/{propose['id']}"
    sira, _ = await verifiee(client, "Sira Sage")
    await envoyer(client, chemin, annonce(), sira, 404, "PUT")
    await envoyer(client, chemin, annonce(date_limite="2020-01-01"), awa, 422, "PUT")
    await envoyer(client, chemin, annonce(type="formation"), awa, 422, "PUT")
    bot.recus.clear()
    corrigee = await envoyer(client, chemin, annonce(contrat="CDI"), awa, methode="PUT")
    assert (corrigee["statut"], corrigee["motif"], corrigee["contrat"]) == ("proposee", "", "CDI")
    assert len(bot.pour(gestion)) == 1
    await envoyer(client, chemin, annonce(contrat="CDD"), awa, methode="PUT")
    assert len(bot.pour(gestion)) == 1  # déjà prévenue
    await envoyer(client, f"/equipe/annonces/{propose['id']}/publication")
    assert "est en ligne" in bot.pour(auteur)[-1]
    await envoyer(client, chemin, annonce(), awa, 409, "PUT")

    # Un message signalé : les modérateurs, une fois, sans le texte.
    message = await envoyer(client, "/canal", {"texte": "Le patient du lit 4"}, awa, 201)
    bot.recus.clear()
    for _ in range(2):
        await envoyer(client, f"/canal/{message['id']}/signalement", None, sira, 204)
    ((compte, texte),) = bot.recus
    assert compte == moderatrice and "lit 4" not in texte and "/equipe/canal" in texte


async def test_reponse_par_sms_pour_le_diplome_seulement(client: AsyncClient, bot: Bot) -> None:
    await ouvrir(client)
    awa, _ = await verifiee(client)
    assert bot.sms[-1] and "vérifié" in bot.sms[-1] and len(bot.sms[-1]) <= 160
    bot.sms.clear()
    await envoyer(client, "/equipe/annonces", annonce(), attendu=201)
    assert bot.sms == [None]


async def test_ce_qui_attend(client: AsyncClient) -> None:
    await ouvrir(client)
    awa, _ = await verifiee(client)
    await demander(client, jeton(nom="Moussa"))
    await changer(client, awa)
    await envoyer(client, "/annonces", annonce(), awa, 201)
    message = await envoyer(client, "/canal", {"texte": "Bonjour"}, awa, 201)
    await envoyer(client, f"/canal/{message['id']}/signalement", None, awa, 204)
    vide = {"diplomes": 0, "signales": 0, "groupes": 0, "annonces": 0}
    assert await lire(client, "/equipe/attente", GESTION) == {**vide, "annonces": 1}
    moderation = await lire(client, "/equipe/attente", MODERATRICE)
    assert moderation == {**vide, "diplomes": 2, "signales": 1}
    await lire(client, "/equipe/attente", awa, 403)


# --- N° 13 et 14 : journal et équipe ------------------------------------------------------------


async def test_journal_titre_suite_et_noms(client: AsyncClient, bot: Bot, app: FastAPI) -> None:
    compte = bot.nommer("professionnels:admin", "Fatou Serveur")
    membres = await lire(client, "/equipe/membres", GESTION)
    assert [(m["nom"], m["role"]) for m in membres] == [("Fatou Serveur", "professionnels:admin")]
    une = await envoyer(client, "/equipe/annonces", annonce(), attendu=201)
    await envoyer(client, f"/equipe/annonces/{une['id']}/retrait")
    async with app.state.sessions() as session:
        await session.execute(
            text("UPDATE journal_audit SET acteur_id = CAST(:c AS uuid)").bindparams(c=compte)
        )
        # Une ligne d'avant : le titre n'était pas noté.
        await session.execute(
            text("UPDATE journal_audit SET details = '{}' WHERE action = 'annonce.publiee'")
        )
        await session.commit()
    lignes = await lire(client, "/equipe/journal", GESTION)
    assert [ligne["precision"] for ligne in lignes] == ["Infirmière de nuit"] * 2
    assert {ligne["acteur"] for ligne in lignes} == {"Fatou Serveur"}
    suite = await lire(client, f"/equipe/journal?avant={lignes[0]['id']}", GESTION)
    assert [ligne["id"] for ligne in suite] == [lignes[1]["id"]]

    # Comptes en panne : la dernière liste connue sert. Rôle retiré sur le serveur : elle en sort.
    bot.en_panne = True
    assert len(await lire(client, "/equipe/membres", GESTION)) == 1
    bot.en_panne = False
    bot.equipe.clear()
    assert await lire(client, "/equipe/membres", GESTION) == []


# --- N° 15 et 22 : l'identifiant ----------------------------------------------------------------


async def test_verifier_un_identifiant(client: AsyncClient) -> None:
    await ouvrir(client)
    awa, profil = await verifiee(client, "Awa Traoré")
    carte = await lire(client, "/moi/carte", awa)
    assert carte["qr"].startswith("data:image/svg+xml")
    page, ancre = carte["lien"].split("#")
    assert page.endswith("/verifier") and carte["identifiant"] in ancre
    numero = carte["identifiant"]

    async def essai(numero: str, nom: str) -> Any:
        return await envoyer(client, "/verification", {"numero": numero, "nom": nom}, {})

    non = {"valable": False, "metier": ""}
    oui = {"valable": True, "metier": "infirmier"}
    assert await essai(numero, "TRAORE awa") == oui
    assert await essai(numero.lower().replace("-", " "), "Awa Traoré") == oui
    # La même réponse pour tout le reste : on n'apprend ni un nom, ni une suspension.
    assert await essai(numero, "Awa") == non
    assert await essai("YP-01-0001", "Awa Traoré") == non
    assert await essai("YP-26-9999", "Awa Traoré") == non
    assert await essai("n'importe quoi", "Awa Traoré") == non
    await decider(client, profil, "suspendu")
    assert await essai(numero, "Awa Traoré") == non
    await lire(client, "/moi/carte", awa, 403)


def test_lire_et_comparer() -> None:
    assert lire_identifiant(" yp 26 0012 ") == ("26", 12)
    assert lire_identifiant("YP-26-12") is None
    assert meme_nom("Aïssata  Coulibaly", "coulibaly aissata")
    assert not meme_nom("", "") and not meme_nom("Awa", "Awa Diallo")


# --- N° 16, 17, 23 : chercher, compter, se rendre disponible ------------------------------------


async def test_recherche_et_chiffres(client: AsyncClient) -> None:
    await ouvrir(client)
    awa, _ = await verifiee(client, "Awa Diallo", ville="Bamako")
    await verifiee(client, "Sira Sage", ville="bamako ", metier="sage_femme")
    await verifiee(client, "Moussa Keïta", ville="Kati")

    async def noms(chemin: str, entetes: dict[str, str] = MODERATRICE) -> list[str]:
        return [ligne["nom"] for ligne in await lire(client, chemin, entetes)]

    base = "/equipe/demandes?statut=valide"
    assert await noms(f"{base}&q=bamako") == ["Awa Diallo", "Sira Sage"]
    assert await noms(f"{base}&metier=sage_femme") == ["Sira Sage"]
    identifiant = (await lire(client, "/moi", awa))["profil"]["identifiant"]
    assert await noms(f"{base}&q={identifiant}") == ["Awa Diallo"]
    assert await noms(f"{base}&q=%25") == []  # « % » se cherche comme un signe

    offre = await envoyer(client, "/equipe/annonces", annonce(), attendu=201)
    await envoyer(client, "/equipe/annonces", annonce(titre="Laborantin"), attendu=201)
    await envoyer(client, f"/equipe/annonces/{offre['id']}/pourvue")
    assert len(await lire(client, "/equipe/annonces?q=labo", GESTION)) == 1
    assert len(await lire(client, "/equipe/annonces?statut=pourvue&type=emploi", GESTION)) == 1

    chiffres = await lire(client, "/equipe/chiffres", GESTION)
    assert chiffres["membres"] == 3 and chiffres["nouveaux_30_jours"] == 3
    assert chiffres["par_metier"][0] == {"cle": "infirmier", "nombre": 2}
    assert [(v["cle"].lower(), v["nombre"]) for v in chiffres["par_ville"]] == [
        ("bamako", 2),
        ("kati", 1),
    ]
    assert chiffres["emplois"] == {"publiees": 2, "en_ligne": 1, "pourvues": 1}
    await lire(client, "/equipe/chiffres", MODERATRICE, 403)
    # L'accueil dit le nombre, jamais l'offre.
    assert (await lire(client, "/notice", {}))["offres_en_cours"] == 1


async def test_disponible(client: AsyncClient, app: FastAPI, bot: Bot, horloge: Horloge) -> None:
    await ouvrir(client)
    awa, profil = await verifiee(client)
    chemin = "/moi/disponibilite"
    await envoyer(client, chemin, {"disponible": True}, awa, 422, "PUT")
    await envoyer(client, chemin, {"disponible": True, "contact": "12"}, awa, 422, "PUT")
    oui = {"disponible": True, "contact": "76 12 34 56"}
    await envoyer(client, chemin, oui, jeton(), 403, "PUT")
    await envoyer(client, chemin, oui, awa, methode="PUT")
    (vue,) = await lire(client, "/equipe/disponibles?metier=infirmier&q=bama", GESTION)
    assert vue["nom"] == "Awa Diallo" and vue["disponible_contact"] == "+22376123456"
    assert await lire(client, "/equipe/disponibles?metier=medecin", GESTION) == []
    await lire(client, "/equipe/disponibles", MODERATRICE, 403)
    await envoyer(client, chemin, {"disponible": False}, awa, methode="PUT")
    assert await lire(client, "/equipe/disponibles", GESTION) == []

    # Sans nouvelle depuis 90 jours, elle n'est plus proposée, et elle le sait.
    await envoyer(client, chemin, oui, awa, methode="PUT")
    horloge.avancer(days=91)
    bot.recus.clear()
    assert (await passer(app.state.sessions, app.state.parametres))["disponibilites"] == 1
    assert "plus indiqué" in bot.recus[0][1]
    assert (await lire(client, "/moi", awa))["profil"]["disponible_contact"] == ""
    # Suspendue, elle sort de la liste.
    await envoyer(client, chemin, oui, awa, methode="PUT")
    await decider(client, profil, "suspendu")
    assert await lire(client, "/equipe/disponibles", GESTION) == []


# --- N° 18 : un nouveau diplôme -----------------------------------------------------------------


async def test_nouveau_diplome(client: AsyncClient, app: FastAPI, horloge: Horloge) -> None:
    await ouvrir(client)
    assert (await changer(client, jeton())).status_code == 409
    awa, profil = await verifiee(client)
    horloge.avancer(days=100)
    assert (await changer(client, awa, nom="Awa Traoré")).status_code == 201

    # Rien ne change en attendant ; les photos du nouveau diplôme ne sont pas balayées.
    await lire(client, "/canal", awa)
    assert (await lire(client, "/moi", awa))["profil"]["metier"] == "infirmier"
    assert (await passer(app.state.sessions, app.state.parametres))["photos"] == 0
    (demande,) = await lire(client, "/equipe/demandes", MODERATRICE)
    assert demande["changement"] and demande["statut"] == "valide"
    chemin = f"/equipe/demandes/{profil}"
    assert (await lire(client, chemin, MODERATRICE))["nouveau"]["nom"] == "Awa Traoré"

    suite = f"{chemin}/changement"
    await envoyer(client, suite, {"accepter": True}, MODERATRICE, 409)  # photo pas ouverte
    await envoyer(client, suite, {"accepter": False}, MODERATRICE, 422)
    await envoyer(client, suite, {"accepter": False, "motif": "Photo floue"}, MODERATRICE)
    espace = await lire(client, "/moi", awa)
    assert espace["changement"]["motif"] == "Photo floue"
    assert espace["profil"]["statut"] == "valide" and espace["profil"]["nom"] == "Awa Diallo"
    assert await lire(client, "/equipe/demandes", MODERATRICE) == []

    assert (await changer(client, awa, nom="Awa Traoré")).status_code == 201
    await ouvrir_photos(client, profil)
    await envoyer(client, suite, {"accepter": True}, MODERATRICE)
    await envoyer(client, suite, {"accepter": True}, MODERATRICE, 409)
    espace = await lire(client, "/moi", awa)
    assert espace["changement"] is None
    assert (espace["profil"]["nom"], espace["profil"]["metier"]) == ("Awa Traoré", "sage_femme")
    horloge.avancer(days=31)
    assert (await passer(app.state.sessions, app.state.parametres))["photos"] == 1


async def test_suspension_annule_le_nouveau_diplome(client: AsyncClient) -> None:
    await ouvrir(client)
    awa, profil = await verifiee(client)
    await changer(client, awa)
    await decider(client, profil, "suspendu")
    assert await lire(client, "/equipe/demandes", MODERATRICE) == []


# --- N° 19 et 24 : discussions et salons --------------------------------------------------------


async def test_discussions(client: AsyncClient) -> None:
    await ouvrir(client)
    awa, _ = await verifiee(client)
    sira, _ = await verifiee(client, "Sira Sage", metier="sage_femme")
    corps = {"texte": "Qui a le protocole ?", "sujet": "Pansements", "salon": "infirmier"}
    question = await envoyer(client, "/canal", corps, awa, 201)
    await envoyer(client, "/canal", {"texte": "Bonjour à tous"}, awa, 201)
    reponse = await envoyer(
        client, "/canal", {"texte": "Moi", "reponse_a": question["id"]}, sira, 201
    )
    # Répondre à une réponse reste dans la même discussion, qui remonte en tête.
    await envoyer(client, "/canal", {"texte": "Merci", "reponse_a": reponse["id"]}, awa, 201)
    premiere, seconde = await lire(client, "/canal", sira)
    assert premiere["sujet"] == "Pansements"
    assert [(r["texte"], r["le_mien"]) for r in premiere["reponses"]] == [
        ("Moi", True),
        ("Merci", False),
    ]
    assert seconde["reponses"] == []
    (suite,) = await lire(client, f"/canal?avant={premiere['dernier_id']}", sira)
    assert suite["id"] == seconde["id"]

    async def textes(filtre: str) -> list[str]:
        return [d["texte"] for d in await lire(client, f"/canal?{filtre}", sira)]

    assert await textes("salon=infirmier") == ["Qui a le protocole ?"]
    assert await textes("salon=general") == ["Bonjour à tous"]
    assert await textes("q=merci") == ["Qui a le protocole ?"]  # trouvé dans une réponse
    assert await textes("q=pansem") == ["Qui a le protocole ?"]
    await envoyer(
        client, "/canal", {"texte": "?", "reponse_a": seconde["id"][:-4] + "0000"}, awa, 404
    )

    # Retirée, la question perd texte et sujet ; les réponses des autres restent, même après
    # l'effacement de son autrice.
    await envoyer(client, f"/canal/{question['id']}", None, awa, 204, "DELETE")
    premiere = (await lire(client, "/canal", sira))[0]
    assert premiere["retire"] and premiere["sujet"] == "" and len(premiere["reponses"]) == 2
    await envoyer(client, "/moi/donnees", None, awa, 204, "DELETE")
    assert await textes("") == ["Moi"]


# --- N° 21, 27 : employeurs, annonces gardées ---------------------------------------------------


async def test_employeur(client: AsyncClient, bot: Bot, app: FastAPI) -> None:
    gestion = bot.nommer("professionnels:admin")
    clinique = jeton(nom="Clinique du Fleuve")
    base = "/employeurs/annonces"
    await envoyer(client, base, annonce(), clinique, 403)  # fermé à l'installation
    await ouvrir(client, employeurs_ouverts=True)
    await envoyer(client, base, annonce(), {}, 401)
    await envoyer(client, base, formation(), clinique, 422)
    offre = await envoyer(client, base, annonce(), clinique, 201)
    assert len(bot.pour(gestion)) == 1
    (vue,) = await lire(client, "/equipe/annonces", GESTION)
    assert vue["auteur"] == "Clinique du Fleuve" and vue["employeur"] is True

    bot.recus.clear()
    await envoyer(client, f"/equipe/annonces/{offre['id']}/refus", {"motif": "Quel contrat ?"})
    assert "/employeurs" in bot.recus[0][1]
    chemin = f"{base}/{offre['id']}"
    await envoyer(client, chemin, annonce(), jeton(), 404, "PUT")
    await envoyer(client, chemin, annonce(contrat="CDI"), clinique, methode="PUT")
    await envoyer(client, f"/equipe/annonces/{offre['id']}/publication")
    assert (await envoyer(client, f"{chemin}/pourvue", None, clinique))["statut"] == "pourvue"

    # Déposer une offre n'ouvre rien d'autre, et ses données s'effacent.
    await lire(client, "/annonces?type=emploi", clinique, 403)
    assert len((await lire(client, "/moi/donnees", clinique))["offres_deposees"]) == 1
    await envoyer(client, "/moi/donnees", None, clinique, 204, "DELETE")
    assert (await lire(client, "/equipe/annonces", GESTION))[0]["auteur"] == ""
    assert await lire(client, base, clinique) == []


async def test_annonces_gardees(client: AsyncClient) -> None:
    await ouvrir(client)
    awa, _ = await verifiee(client)
    offre = await envoyer(client, "/equipe/annonces", annonce(), attendu=201)
    garde = f"/annonces/{offre['id']}/garde"
    for _ in range(2):
        await envoyer(client, garde, None, awa, 204, "PUT")
    assert (await lire(client, "/annonces?type=emploi", awa))[0]["gardee"] is True
    await envoyer(client, f"/equipe/annonces/{offre['id']}/pourvue")
    (vue,) = await lire(client, "/annonces/gardees", awa)
    assert vue["statut"] == "pourvue" and vue["gardee"]
    await envoyer(client, garde, None, awa, 204, "DELETE")
    assert await lire(client, "/annonces/gardees", awa) == []


# --- Formations : s'inscrire, mise en avant ; rappel avant la date limite -----------------------


async def test_inscription_a_une_formation(
    client: AsyncClient, bot: Bot, app: FastAPI, horloge: Horloge
) -> None:
    await ouvrir(client)
    awa, _ = await verifiee(client)
    sira, _ = await verifiee(client, "Sira Sage")
    cours = await envoyer(client, "/annonces", formation(inscription_ici=True), awa, 201)
    await envoyer(client, f"/equipe/annonces/{cours['id']}/publication")
    chemin = f"/formations/{cours['id']}/inscription"
    personne = {"nom": "Oumar Sy", "telephone": "76 00 00 01", "accepte": True}
    await envoyer(client, chemin, {**personne, "accepte": False}, {}, 422)
    await envoyer(client, chemin, {**personne, "telephone": "1"}, {}, 422)
    bot.recus.clear()
    for _ in range(2):  # un second envoi ne change rien
        await envoyer(client, chemin, personne, {}, 204)
    ((_, texte),) = bot.recus
    assert "Oumar" not in texte and "76" not in texte
    (inscrit,) = await lire(client, f"/annonces/{cours['id']}/inscrits", awa)
    assert inscrit["telephone"] == "+22376000001"
    assert (await lire(client, "/annonces/miennes", awa))[0]["inscrits"] == 1
    assert (await lire(client, "/equipe/annonces", GESTION))[0]["inscrits"] == 1
    await lire(client, f"/annonces/{cours['id']}/inscrits", sira, 404)
    await lire(client, f"/equipe/annonces/{cours['id']}/inscrits", awa, 403)

    sans = await envoyer(client, "/equipe/annonces", formation(), attendu=201)
    await envoyer(client, f"/formations/{sans['id']}/inscription", personne, {}, 409)
    horloge.avancer(days=10)  # la date limite est passée
    await envoyer(client, chemin, {**personne, "telephone": "76 00 00 02"}, {}, 409)
    horloge.avancer(days=60)
    assert (await passer(app.state.sessions, app.state.parametres))["inscrits"] == 0
    horloge.avancer(days=10)
    assert (await passer(app.state.sessions, app.state.parametres))["inscrits"] == 1


async def test_mise_en_avant(client: AsyncClient, horloge: Horloge) -> None:
    await envoyer(client, "/equipe/annonces", formation(titre="Bientôt"), attendu=201)
    payee = await envoyer(
        client,
        "/equipe/annonces",
        formation(titre="Payée", debut_le="2027-03-01", fin_le=None),
        attendu=201,
    )
    chemin = f"/equipe/annonces/{payee['id']}/mise-en-avant"
    await envoyer(client, chemin, {"jusqu_au": "2027-01-10"}, attendu=422)
    await envoyer(client, chemin, {"jusqu_au": "2027-01-12"})
    vues = await lire(client, "/formations", {})
    assert [(f["titre"], f["mise_en_avant"]) for f in vues] == [("Payée", True), ("Bientôt", False)]
    horloge.avancer(days=2)
    assert (await lire(client, "/formations", {}))[0]["titre"] == "Bientôt"
    emploi = await envoyer(client, "/equipe/annonces", annonce(), attendu=201)
    chemin = f"/equipe/annonces/{emploi['id']}/mise-en-avant"
    await envoyer(client, chemin, {"jusqu_au": "2027-02-01"}, attendu=409)  # jamais un emploi


async def test_rappel_avant_la_date_limite(
    client: AsyncClient, bot: Bot, app: FastAPI, horloge: Horloge
) -> None:
    await ouvrir(client)
    await verifiee(client)
    offre = await envoyer(client, "/equipe/annonces", annonce(), attendu=201)  # jusqu'au 20

    async def nuit() -> int:
        bot.recus.clear()
        return (await passer(app.state.sessions, app.state.parametres))["rappels"]

    horloge.avancer(days=5)
    assert await nuit() == 0
    horloge.avancer(days=1, hours=1)
    assert await nuit() == 1 and "Plus que 3 jours" in bot.recus[0][1]
    assert await nuit() == 0
    chemin = f"/equipe/annonces/{offre['id']}"
    await envoyer(client, chemin, annonce(date_limite="2027-01-18"), methode="PUT")
    assert await nuit() == 1 and "demain" in bot.recus[0][1]


@pytest.mark.parametrize("ouverture", ["depots_ouverts", "employeurs_ouverts"])
async def test_ouvrir_demande_un_responsable(client: AsyncClient, ouverture: str) -> None:
    await envoyer(client, "/equipe/reglages", {ouverture: True}, attendu=422, methode="PUT")


async def test_regle_de_verification(client: AsyncClient) -> None:
    await ouvrir(client, regle_verification="Appeler l'école en cas de doute.")
    lue = await lire(client, "/equipe/regle", MODERATRICE)
    assert lue["texte"] == "Appeler l'école en cas de doute."
    await lire(client, "/equipe/regle", jeton(), 403)
