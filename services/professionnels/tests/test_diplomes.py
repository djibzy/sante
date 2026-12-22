"""La vérification des diplômes : collecte fermée par défaut, photos chiffrées et nettoyées,
lecture réservée et journalisée, décisions, conservation, droits de la personne."""

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import select, text, update

from professionnels.coffre import Coffre, PhotoIllisible, lire_cle
from professionnels.entretien import passer
from professionnels.models import JournalAudit, MembreEquipe, Photo, Profil
from socle.ids import uuid7

from .aides import (
    FICHE,
    GESTION,
    MODERATRICE,
    decider,
    demander,
    en_attente,
    envoyer,
    lire,
    ouvrir,
    photo,
    verifiee,
)
from .conftest import Bot, Horloge, jeton


async def test_fermee_tant_que_la_gestion_n_ouvre_pas(client: AsyncClient) -> None:
    awa = jeton()
    assert (await lire(client, "/notice", {}))["depots_ouverts"] is False
    assert (await demander(client, awa)).status_code == 403
    # Pas d'ouverture sans responsable ni contact dans la notice.
    await envoyer(client, "/equipe/reglages", {"depots_ouverts": True}, attendu=422, methode="PUT")
    await ouvrir(client)
    assert (await lire(client, "/notice", {}))["responsable"] == "Yasal Santé"
    assert (await demander(client, awa)).status_code == 201


async def test_parcours_d_une_demande(client: AsyncClient, bot: Bot, app: FastAPI) -> None:
    await ouvrir(client)
    awa = jeton(nom="Awa Diallo")
    async with app.state.sessions() as session:
        membre = MembreEquipe(
            compte_id=uuid7(), nom="Dr", telephone="+223", role="professionnels:moderateur"
        )
        session.add(membre)
        await session.commit()
    assert (await demander(client, awa, accepte=False)).status_code == 422
    assert (await demander(client, awa, metier="sorcier")).status_code == 422
    recue = await demander(client, awa, [photo(), photo("red")])
    assert recue.json()["statut"] == "en_attente" and recue.json()["identifiant"] is None
    assert bot.recus.pop()[0] == str(membre.compte_id)  # la modératrice est prévenue
    espace = await lire(client, "/moi", awa)
    assert espace["lien_telegram"] == ""

    demande = await en_attente(client)
    assert demande["numero_ordre"] == "ML-1234" and len(demande["photos"]) == 2
    refus = await envoyer(
        client, f"/equipe/demandes/{demande['id']}/decision", {"statut": "refuse"}, MODERATRICE, 422
    )
    assert "pourquoi" in refus["detail"]
    await decider(client, demande["id"], "refuse")
    assert "Photo floue" not in bot.recus[-1][1]
    assert (await lire(client, "/moi", awa))["profil"]["motif"] == "Photo floue"
    await decider(client, demande["id"], "valide", 409)  # la personne doit renvoyer

    # Une nouvelle demande remplace les photos ; la modératrice voit le premier refus.
    assert (await demander(client, awa)).status_code == 201
    demande = await en_attente(client)
    assert len(demande["photos"]) == 1
    assert [a["statut"] for a in demande["antecedents"]] == ["refuse"]
    validee = await decider(client, demande["id"], "valide")
    assert validee["identifiant"].startswith("YP-")
    espace = await lire(client, "/moi", awa)
    assert espace["lien_telegram"] == "https://t.me/+Prive"
    assert (await demander(client, awa)).status_code == 409


async def test_photos_refusees(client: AsyncClient, app: FastAPI) -> None:
    await ouvrir(client)
    awa = jeton()
    assert (await demander(client, awa, [b"%PDF-1.7 du texte"])).status_code == 422
    assert (await demander(client, awa, [photo()[:200]])).status_code == 422
    assert (await demander(client, awa, [photo()] * 4)).status_code == 422
    app.state.parametres.photo_octets_max = 100
    assert (await demander(client, awa)).status_code == 413
    assert (await lire(client, "/moi", awa))["profil"] is None


async def test_photo_nettoyee_chiffree_et_lecture_tracee(client: AsyncClient, app: FastAPI) -> None:
    await ouvrir(client)
    awa = jeton(nom="Awa Diallo")
    marque = b"POSITION-SECRETE"
    await demander(client, awa, [photo(comment=marque)])
    demande = await en_attente(client)
    chemin = f"/api/v1/equipe/demandes/{demande['id']}/photos/{demande['photos'][0]}"

    async with app.state.sessions() as session:
        garde = await session.scalar(text("SELECT contenu FROM photos_diplomes"))
    assert b"JFIF" not in garde

    # Ni la gestion, ni l'administrateur général, ni la personne elle-même.
    for entetes in (GESTION, jeton(["admin"]), awa):
        assert (await client.get(chemin, headers=entetes)).status_code == 403
    assert (await client.get(chemin)).status_code == 401
    lue = await client.get(chemin, headers=MODERATRICE)
    assert lue.status_code == 200 and lue.content.startswith(b"\xff\xd8\xff")
    assert marque not in lue.content
    assert lue.headers["cache-control"] == "no-store"

    journal = await lire(client, "/equipe/journal?action=diplome.consulte", GESTION)
    assert [(ligne["action"], ligne["concerne"]) for ligne in journal] == [
        ("Diplôme consulté", "Awa Diallo")
    ]
    await lire(client, "/equipe/journal", MODERATRICE, 403)
    donnees = await lire(client, "/moi/donnees", awa)
    assert len(donnees["diplome_consulte_le"]) == 1

    # Une photo d'une autre fiche ne se lit pas par celle-ci.
    autre = f"/equipe/demandes/{demande['id']}/photos/{uuid7()}"
    await lire(client, autre, MODERATRICE, 404)


async def test_second_code_exige(client: AsyncClient, app: FastAPI) -> None:
    app.state.parametres.second_facteur_exige = True
    refus = await lire(client, "/equipe/demandes", MODERATRICE, 403)
    assert refus["detail"]["code"] == "second_facteur_exige"


async def test_pas_sa_propre_demande(client: AsyncClient) -> None:
    await ouvrir(client)
    elle = jeton(["professionnels:moderateur"])
    await demander(client, elle)
    demande = await en_attente(client)
    corps = {"statut": "valide"}
    await envoyer(client, f"/equipe/demandes/{demande['id']}/decision", corps, elle, 403)


async def test_suspension_immediate(client: AsyncClient) -> None:
    await ouvrir(client)
    awa, profil = await verifiee(client)
    await lire(client, "/canal", awa)
    await decider(client, profil, "suspendu")
    for chemin in ("/canal", "/annonces?type=emploi", "/annonces/miennes"):
        await lire(client, chemin, awa, 403)
    assert (await lire(client, "/moi", awa))["lien_telegram"] == ""
    assert (await demander(client, awa)).status_code == 409
    # Effacer ses données puis revenir ne cache pas la suspension aux modérateurs.
    await envoyer(client, "/moi/donnees", None, awa, 204, "DELETE")
    await demander(client, awa)
    demande = await en_attente(client)
    assert [a["statut"] for a in demande["antecedents"]] == ["valide", "suspendu"]


async def test_effacement_et_lieu(client: AsyncClient, app: FastAPI) -> None:
    await ouvrir(client)
    awa, _ = await verifiee(client)
    nouveau = {"lieu_travail": "Hôpital de Kati", "ville": "Kati"}
    change = await envoyer(client, "/moi", nouveau, awa, methode="PATCH")
    assert change["ville"] == "Kati" and change["alertes_emploi"] is False
    assert change["statut"] == "valide" and change["metier"] == FICHE["metier"]
    await envoyer(client, "/canal", {"texte": "Bonjour"}, awa, 201)
    await envoyer(client, "/moi/donnees", None, awa, 204, "DELETE")
    assert (await lire(client, "/moi/donnees", awa)) == {"fiche": None}
    async with app.state.sessions() as session:
        for table in ("profils", "photos_diplomes", "messages"):
            assert await session.scalar(text(f"SELECT count(*) FROM {table}")) == 0
    await envoyer(client, "/moi/donnees", None, awa, 204, "DELETE")  # rejouable


async def test_conservation(client: AsyncClient, app: FastAPI, horloge: Horloge) -> None:
    await ouvrir(client)
    await verifiee(client, "Awa Diallo")
    await demander(client, jeton(nom="Moussa Keïta"))
    await decider(client, (await en_attente(client))["id"], "refuse")
    await demander(client, jeton(nom="Fanta Coulibaly"))  # attend toujours
    sessions, parametres = app.state.sessions, app.state.parametres
    async with sessions() as session:
        await session.execute(update(JournalAudit).values(adresse_ip="10.0.0.1"))
        await session.commit()

    horloge.avancer(days=29)
    assert await passer(sessions, parametres) == {
        "photos": 0,
        "refus": 0,
        "adresses": 0,
        "prix_retires": 0,
    }
    horloge.avancer(days=2)
    assert (await passer(sessions, parametres))["photos"] == 2
    horloge.avancer(days=60)
    assert (await passer(sessions, parametres))["refus"] == 1
    horloge.avancer(days=400)
    assert (await passer(sessions, parametres))["adresses"] > 0
    async with sessions() as session:
        noms = set(await session.scalars(select(Profil.nom)))
        assert noms == {"Awa Diallo", "Fanta Coulibaly"}
        assert len((await session.scalars(select(Photo.id))).all()) == 1


def test_coffre() -> None:
    cle = lire_cle("ab" * 32, "production")
    ici, ailleurs = uuid7(), uuid7()
    garde = Coffre(cle).fermer(b"photo", ici)
    assert Coffre(cle).ouvrir(garde, ici) == b"photo"
    for coffre, identifiant in ((Coffre(cle), ailleurs), (Coffre(b"x" * 32), ici)):
        with pytest.raises(PhotoIllisible):
            coffre.ouvrir(garde, identifiant)
    with pytest.raises(RuntimeError):
        lire_cle("", "production")
    with pytest.raises(ValueError):
        lire_cle("court", "production")


async def test_equipe(client: AsyncClient, bot: Bot, app: FastAPI) -> None:
    corps = {"telephone": "70 00 00 21", "role": "professionnels:moderateur"}
    membre = await envoyer(client, "/equipe/membres", corps, attendu=201)
    assert bot.roles == [("professionnels:moderateur", False)]
    await envoyer(client, "/equipe/membres", {**corps, "role": "admin"}, attendu=422)
    await envoyer(client, "/equipe/membres", corps, MODERATRICE, 403)
    soi = jeton(["professionnels:admin"], telephone="+22370000021")
    await envoyer(client, "/equipe/membres", corps, soi, 409)
    await envoyer(client, f"/equipe/membres/{membre['id']}", attendu=204, methode="DELETE")
    assert bot.roles[-1] == ("professionnels:moderateur", True)
    assert await lire(client, "/equipe/membres", GESTION) == []
    app.state.parametres.cle_services = SecretStr("")
    await envoyer(client, "/equipe/membres", corps, attendu=503)


async def test_prix_professionnel_chez_bibou(client: AsyncClient, app: FastAPI, bot: Bot) -> None:
    await ouvrir(client)
    # Sans diplôme vérifié, ni même une demande en attente : refusé.
    moussa = jeton(nom="Moussa")
    await envoyer(client, "/moi/prix-professionnel", None, moussa, 403)
    await demander(client, moussa)
    await envoyer(client, "/moi/prix-professionnel", None, moussa, 403)

    awa, profil = await verifiee(client)
    assert bot.prix == []  # rien ne part sans qu'elle le demande
    await envoyer(client, "/moi/prix-professionnel", None, awa, 204)
    ((comptes, accorde),) = bot.prix
    assert len(comptes) == 1 and accorde is True
    journal = await lire(client, "/equipe/journal", GESTION)
    assert journal[0]["action"] == "Prix professionnel demandé chez Bibou"

    # Une panne se dit, et ne laisse pas croire que c'est fait.
    bot.en_panne = True
    await envoyer(client, "/moi/prix-professionnel", None, awa, 503)
    # Elle n'empêche pas de suspendre ; l'entretien de la nuit rejoue le retrait.
    await decider(client, profil, "suspendu")
    bot.en_panne = False
    bilan = await passer(app.state.sessions, app.state.parametres)
    assert bilan["prix_retires"] == 1 and bot.prix[-1] == (comptes, False)
    await envoyer(client, "/moi/prix-professionnel", None, awa, 403)

    # Rétablie, elle le redemande ; effacer sa fiche le retire.
    await decider(client, profil, "valide")
    await envoyer(client, "/moi/prix-professionnel", None, awa, 204)
    await envoyer(client, "/moi/donnees", None, awa, 204, "DELETE")
    assert bot.prix[-2:] == [(comptes, True), (comptes, False)]
