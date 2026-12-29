"""Groupes anonymes : personne ne voit qui écrit, la modération reste possible, aucun patient."""

import json
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import text

from professionnels.anonymat import Sceau, indice
from professionnels.entretien import passer

from .aides import (
    GESTION,
    MODERATRICE,
    decider,
    demander,
    en_attente,
    envoyer,
    lire,
    ouvrir,
    verifiee,
)
from .conftest import Bot, Horloge, jeton

QUESTION = {"sujet": "Gardes", "texte": "Comment tenez-vous la nuit ?", "sans_patient": True}
REPONSE = {"texte": "Une sieste avant la garde.", "sans_patient": True}


async def ouvrir_groupe(client: AsyncClient, nom: str = "Entraide") -> str:
    groupe = await envoyer(client, "/equipe/groupes", {"nom": nom}, MODERATRICE, 201)
    return str(groupe["id"])


async def ecrire(
    client: AsyncClient,
    groupe: str,
    entetes: dict[str, str],
    corps: dict[str, Any] = QUESTION,
    attendu: int = 201,
    **autres: Any,
) -> Any:
    return await envoyer(
        client, f"/groupes/{groupe}/messages", {**corps, **autres}, entetes, attendu
    )


async def fil(client: AsyncClient, groupe: str, entetes: dict[str, str], suite: str = "") -> Any:
    return await lire(client, f"/groupes/{groupe}/discussions{suite}", entetes)


async def test_reserve_aux_verifies(client: AsyncClient) -> None:
    await ouvrir(client)
    groupe = await ouvrir_groupe(client)
    for chemin in ("/groupes", f"/groupes/{groupe}/discussions"):
        await lire(client, chemin, {}, 401)
        await lire(client, chemin, jeton(), 403)
        await lire(client, f"/equipe{chemin}", GESTION, 403)  # la gestion ne modère pas
    await ecrire(client, groupe, jeton(), attendu=403)
    awa, fiche = await verifiee(client)
    await ecrire(client, groupe, awa)
    # Suspendue, elle ne lit plus rien dès la requête suivante.
    corps = {"statut": "suspendu", "motif": "Vérification"}
    await envoyer(client, f"/equipe/demandes/{fiche}/decision", corps, MODERATRICE)
    await lire(client, f"/groupes/{groupe}/discussions", awa, 403)


async def test_personne_ne_voit_qui_ecrit(client: AsyncClient, app: FastAPI) -> None:
    await ouvrir(client)
    groupe = await ouvrir_groupe(client)
    awa, fiche_awa = await verifiee(client, "Awa Diallo")
    sira, _ = await verifiee(client, "Sira Koné")
    question = await ecrire(client, groupe, awa)
    await ecrire(client, groupe, sira, REPONSE, reponse_a=question["id"])
    await ecrire(client, groupe, awa, REPONSE, reponse_a=question["id"])
    await ecrire(client, groupe, sira, REPONSE, reponse_a=question["id"])
    autre = await ecrire(client, groupe, sira, sujet="Autre")

    vu = await fil(client, groupe, sira)
    # Le numéro vaut dans une seule discussion : Sira est 2 ici, 1 là.
    assert [r["rang"] for r in vu[1]["reponses"]] == [2, 1, 2]
    assert autre["rang"] == 1
    assert [r["le_mien"] for r in vu[1]["reponses"]] == [True, False, True]
    equipe = await lire(client, f"/equipe/groupes/{groupe}/discussions", MODERATRICE)
    assert not any(r["le_mien"] for r in equipe[1]["reponses"])
    for reponse in (vu, equipe):
        ecrit = json.dumps(reponse)
        for secret in ("Diallo", "Koné", fiche_awa, "empreinte", "infirmier"):
            assert secret not in ecrit

    # Dans la base : ni compte, ni fiche, ni nom à côté du message, ni dans le journal, ni dans les
    # limites d'envoi, dont l'heure trahirait l'auteur.
    async with app.state.sessions() as session:
        compte = (
            await session.execute(
                text("SELECT compte_id FROM profils WHERE id = :id"), {"id": fiche_awa}
            )
        ).scalar_one()
        for table in ("messages_groupes", "limites_debit"):
            lignes = (await session.execute(text(f"SELECT t::text FROM {table} t"))).scalars()
            contenu = "\n".join(
                ligne for ligne in lignes if table != "limites_debit" or "groupe_" in ligne
            )
            assert contenu
            for secret in (str(compte), fiche_awa, "Diallo"):
                assert secret not in contenu
        actions = (
            await session.execute(
                text("SELECT action FROM journal_audit WHERE acteur_id = :c"), {"c": compte}
            )
        ).scalars()
        assert not [a for a in actions if a.startswith("groupe.")]
        # Une autre clé donne une autre empreinte : sans elle, la base ne mène à personne.
        gardee = (await session.execute(text("SELECT empreinte FROM messages_groupes"))).scalars()
        assert Sceau(b"x" * 32).empreinte(compte) not in set(gardee)


async def test_metier_montre_si_assez_nombreux(client: AsyncClient) -> None:
    await ouvrir(client)
    groupe = await ouvrir_groupe(client)
    awa, _ = await verifiee(client)
    assert (await lire(client, "/groupes", awa))["metier_montrable"] is False
    await ecrire(client, groupe, awa, montrer_metier=True, attendu=422)
    for numero in range(4):
        await verifiee(client, f"Membre {numero}")
    await verifiee(client, "Sage-femme", metier="sage_femme")
    etat = await lire(client, "/groupes", awa)
    assert (etat["metier_montrable"], etat["membres"]) == (True, 6)
    assert (await ecrire(client, groupe, awa, montrer_metier=True))["metier"] == "infirmier"
    assert (await ecrire(client, groupe, awa))["metier"] == ""


@pytest.mark.parametrize(
    "texte",
    [
        "Appelez le 76 12 34 56",
        "+223 76123456",
        "écrire à awa.d@example.org",
        "né le 12/03/1980",
        "Mme Traoré est revenue",
        "le patient nommé Issa",
    ],
)
def test_indices_trouves(texte: str) -> None:
    assert indice(texte)


@pytest.mark.parametrize(
    "texte",
    [
        "Paracétamol 1 000 mg, 3 fois par jour",
        "Benzathine 2 400 000 UI",
        "Comment annoncer une nouvelle à une patiente ?",
        "Le protocole de 2024 change-t-il ?",
    ],
)
def test_indices_absents(texte: str) -> None:
    assert indice(texte) is None


async def test_aucun_patient(client: AsyncClient) -> None:
    await ouvrir(client)
    groupe = await ouvrir_groupe(client)
    awa, _ = await verifiee(client)
    await ecrire(client, groupe, awa, sans_patient=False, attendu=422)
    await ecrire(client, groupe, awa, sujet="", attendu=422)
    refus = await ecrire(client, groupe, awa, texte="Mme Traoré est revenue", attendu=422)
    assert "le nom d'une personne" in refus["detail"]
    assert await fil(client, groupe, awa) == []


async def test_signaler_masque_puis_garder(client: AsyncClient, bot: Bot) -> None:
    await ouvrir(client)
    moderateur = bot.nommer("professionnels:moderateur")
    groupe = await ouvrir_groupe(client)
    awa, _ = await verifiee(client, "Awa")
    membres = [(await verifiee(client, f"Membre {n}"))[0] for n in range(3)]
    question = await ecrire(client, groupe, awa)
    chemin = f"/groupes/messages/{question['id']}/signalement"
    avant = len(bot.pour(moderateur))
    # Un même membre qui insiste compte une fois ; le troisième membre fait masquer.
    for entetes in (membres[0], membres[0], membres[1]):
        await envoyer(client, chemin, {"motif": "irrespect"}, entetes, 204)
    assert (await fil(client, groupe, awa))[0]["masque"] is False
    await envoyer(client, chemin, {"motif": "irrespect"}, membres[2], 204)
    vu = (await fil(client, groupe, membres[0]))[0]
    assert (vu["masque"], vu["texte"], vu["sujet"]) == (True, "", "")
    assert await fil(client, groupe, membres[0], "?q=nuit") == []
    alertes = bot.pour(moderateur)[avant:]
    assert len(alertes) == 1
    assert QUESTION["texte"] not in alertes[0]

    assert (await lire(client, "/equipe/attente", MODERATRICE))["groupes"] == 1
    signale = (await lire(client, "/equipe/groupes/signales", MODERATRICE))[0]
    assert signale["motifs"] == ["irrespect"] * 3
    assert QUESTION["texte"] in signale["texte"]
    garde = f"/equipe/groupes/messages/{question['id']}/garde"
    await envoyer(client, garde, None, awa, 403)
    await envoyer(client, garde, None, MODERATRICE, 204)
    assert (await fil(client, groupe, membres[0]))[0]["texte"] == QUESTION["texte"]
    assert await lire(client, "/equipe/groupes/signales", MODERATRICE) == []

    # « Il parle d'un patient » : un seul signalement suffit.
    await envoyer(client, chemin, {"motif": "patient"}, membres[0], 204)
    assert (await fil(client, groupe, membres[1]))[0]["texte"] == ""


async def test_exclure_sans_savoir_qui(client: AsyncClient, horloge: Horloge) -> None:
    await ouvrir(client)
    groupe = await ouvrir_groupe(client)
    awa, _ = await verifiee(client, "Awa Diallo")
    sira, _ = await verifiee(client, "Sira Koné")
    question = await ecrire(client, groupe, awa)
    chemin = f"/equipe/groupes/messages/{question['id']}/exclusion"
    await envoyer(client, chemin, {"jours": 7, "motif": "Insultes"}, MODERATRICE, 204)
    assert (await fil(client, groupe, sira))[0]["retire"] is True
    await ecrire(client, groupe, awa, attendu=403)
    await envoyer(client, "/groupes", {"nom": "Un autre"}, awa, 403)
    await ecrire(client, groupe, sira)
    etat = await lire(client, "/groupes", awa)
    assert (etat["exclu"], etat["exclu_motif"]) == (True, "Insultes")
    [exclusion] = await lire(client, "/equipe/groupes/exclusions", MODERATRICE)
    assert set(exclusion) == {"id", "motif", "jusqu_au", "cree_le"}
    journal = await lire(client, "/equipe/journal", GESTION)
    [ligne] = [x for x in journal if x["action"] == "Auteur anonyme exclu des groupes"]
    assert ligne["concerne"] == ""

    # Effacer sa fiche ne lève pas l'exclusion.
    await envoyer(client, "/moi/donnees", None, awa, 204, "DELETE")
    await lire(client, "/groupes", awa, 403)

    horloge.avancer(days=8)
    assert await lire(client, "/equipe/groupes/exclusions", MODERATRICE) == []


async def test_exclusion_finie_ou_levee(client: AsyncClient, horloge: Horloge) -> None:
    await ouvrir(client)
    groupe = await ouvrir_groupe(client)
    awa, _ = await verifiee(client)
    for jours, avance in ((7, 8), (None, 0)):
        question = await ecrire(client, groupe, awa)
        chemin = f"/equipe/groupes/messages/{question['id']}/exclusion"
        await envoyer(client, chemin, {"jours": jours, "motif": "Insultes"}, MODERATRICE, 204)
        await ecrire(client, groupe, awa, attendu=403)
        horloge.avancer(days=avance)
    [exclusion] = await lire(client, "/equipe/groupes/exclusions", MODERATRICE)
    assert exclusion["jusqu_au"] is None
    lever = f"/equipe/groupes/exclusions/{exclusion['id']}"
    await envoyer(client, lever, None, MODERATRICE, 204, "DELETE")
    await ecrire(client, groupe, awa)


async def test_moderatrice_concernee(client: AsyncClient) -> None:
    """Une modératrice, elle aussi membre, ne décide pas de son propre message."""
    await ouvrir(client)
    groupe = await ouvrir_groupe(client)
    moi = jeton(["professionnels:moderateur"], nom="Dr Fanta")
    await demander(client, moi)
    await decider(client, (await en_attente(client))["id"], "valide")
    question = await ecrire(client, groupe, moi)
    chemin = f"/equipe/groupes/messages/{question['id']}"
    await envoyer(client, f"{chemin}/garde", None, moi, 409)
    await envoyer(
        client, f"{chemin}/exclusion", {"jours": None, "motif": "Essai"}, MODERATRICE, 204
    )
    [exclusion] = await lire(client, "/equipe/groupes/exclusions", moi)
    lever = f"/equipe/groupes/exclusions/{exclusion['id']}"
    await envoyer(client, lever, None, moi, 409, "DELETE")


async def test_proposer_et_fermer(client: AsyncClient, bot: Bot) -> None:
    await ouvrir(client)
    moderateur = bot.nommer("professionnels:moderateur")
    awa, _ = await verifiee(client)
    await envoyer(client, "/groupes", {"nom": "Travail de nuit"}, awa, 204)
    assert "groupe anonyme est proposé" in bot.pour(moderateur)[-1]
    assert (await lire(client, "/groupes", awa))["groupes"] == []
    [propose] = await lire(client, "/equipe/groupes", MODERATRICE)
    await lire(client, f"/groupes/{propose['id']}/discussions", awa, 404)
    chemin, corps = f"/equipe/groupes/{propose['id']}", {"nom": "Travail de nuit"}
    await envoyer(client, chemin, {**corps, "statut": "ouvert"}, MODERATRICE, methode="PUT")
    question = await ecrire(client, propose["id"], awa)
    await envoyer(client, chemin, {**corps, "statut": "ferme"}, MODERATRICE, methode="PUT")
    assert len(await fil(client, propose["id"], awa)) == 1
    await ecrire(client, propose["id"], awa, REPONSE, 404, reponse_a=question["id"])


async def test_equipe_et_numeros(client: AsyncClient) -> None:
    """L'équipe ouvre une discussion : le numéro 1 reste à qui ouvre, donc à personne ici."""
    await ouvrir(client)
    groupe = await ouvrir_groupe(client)
    awa, _ = await verifiee(client)
    chemin = f"/equipe/groupes/{groupe}/messages"
    mot = await envoyer(client, chemin, {"sujet": "Règles", "texte": "Lisez"}, MODERATRICE, 201)
    assert (mot["equipe"], mot["rang"]) == (True, 0)
    assert (await ecrire(client, groupe, awa, REPONSE, reponse_a=mot["id"]))["rang"] == 2
    exclure = f"/equipe/groupes/messages/{mot['id']}/exclusion"
    await envoyer(client, exclure, {"jours": 7, "motif": "Essai"}, MODERATRICE, 409)
    autre = await ouvrir_groupe(client, "Autre")
    await ecrire(client, autre, awa, REPONSE, 404, reponse_a=mot["id"])


async def test_mes_messages(client: AsyncClient) -> None:
    await ouvrir(client)
    groupe = await ouvrir_groupe(client)
    awa, _ = await verifiee(client, "Awa")
    sira, _ = await verifiee(client, "Sira")
    question = await ecrire(client, groupe, awa)
    await ecrire(client, groupe, sira, REPONSE, reponse_a=question["id"])
    await ecrire(client, groupe, sira, sujet="Autre")
    assert len(await fil(client, groupe, awa, "?miennes=true")) == 1
    assert len(await fil(client, groupe, sira, "?miennes=true")) == 2
    await envoyer(client, f"/groupes/messages/{question['id']}", None, sira, 403, "DELETE")
    donnees = await lire(client, "/moi/donnees", awa)
    assert [m["texte"] for m in donnees["messages_des_groupes_anonymes"]] == [QUESTION["texte"]]
    # Effacées : le texte part, la réponse d'une autre reste.
    await envoyer(client, "/moi/donnees", None, awa, 204, "DELETE")
    discussion = (await fil(client, groupe, sira))[-1]
    assert (discussion["retire"], discussion["texte"], discussion["sujet"]) == (True, "", "")
    assert discussion["reponses"][0]["texte"] == REPONSE["texte"]


async def test_conservation(client: AsyncClient, app: FastAPI, horloge: Horloge) -> None:
    await ouvrir(client)
    groupe = await ouvrir_groupe(client)
    awa, _ = await verifiee(client)
    question = await ecrire(client, groupe, awa)
    await ecrire(client, groupe, awa, REPONSE, reponse_a=question["id"])
    bilan = await passer(app.state.sessions, app.state.parametres)
    assert bilan["discussions_anonymes"] == 0
    horloge.avancer(days=400)
    bilan = await passer(app.state.sessions, app.state.parametres)
    assert bilan["discussions_anonymes"] == 1
    assert await fil(client, groupe, awa) == []
