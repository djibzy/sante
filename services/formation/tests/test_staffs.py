"""Les staffs, de l'inscription d'un étudiant de n'importe quelle école au bilan de la séance."""

from datetime import timedelta
from typing import Any
from uuid import uuid4

import jwt
import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from formation import conduite, rappels

from .aides import GESTION, RELECTRICE, envoyer, lire, promotion
from .conftest import Bot, Horloge, jeton

QUESTIONS = [
    {"enonce": f"Question numéro {n} ?", "choix": ["Oui", "Non", "Peut-être"], "bonnes": [1],
     "explication": f"Parce que {n}."}
    for n in range(1, 4)
]  # fmt: skip
SUJET = {
    "sujet": "Le lavage des mains",
    "plan": ["Pourquoi", "Quand", "Comment"],
    "disponibilites": "Mardi ou jeudi soir",
}
CLE = {"X-Cle-Service": "cle"}
SOIR = "2027-01-12T20:00:00Z"  # l'horloge des tests part du 11 à 10 h


def compte(entetes: dict[str, str]) -> str:
    valeur = entetes["Authorization"].removeprefix("Bearer ")
    sujet: str = jwt.decode(valeur, options={"verify_signature": False})["sub"]
    return sujet


class Scene:
    """Un groupe de staffs relié à Telegram, et les étudiants qui y entrent."""

    def __init__(self, app: FastAPI, client: AsyncClient, bot: Bot, horloge: Horloge) -> None:
        self.app, self.client, self.bot, self.horloge = app, client, bot, horloge
        self.promo: dict[str, Any] = {}
        self.groupe = str(uuid4())

    async def transmettre(self, **corps: Any) -> dict[str, Any]:
        reponse = await self.client.post("/interne/v1/telegram/evenements", json=corps, headers=CLE)
        assert reponse.status_code == 200, reponse.text
        resultat: dict[str, Any] = reponse.json()
        return resultat

    async def relier(self, groupe: str, promotion_id: str | None) -> dict[str, Any]:
        lien = await envoyer(self.client, "/equipe/groupes/liaison", {"promotion_id": promotion_id})
        code = lien["commande"].split(" ")[1]
        droits = "invite_users" if promotion_id else "pin_messages"
        assert lien["lien"] == f"https://t.me/EssaiBot?startgroup={code}&admin={droits}"
        return await self.transmettre(type="relier", groupe_id=groupe, titre="Staffs 1", code=code)

    async def ouvrir(self) -> None:
        self.promo = await envoyer(self.client, "/equipe/communaute", {"annee": 1}, attendu=201)
        assert (await self.relier(self.groupe, self.promo["id"]))["accepter"]
        await envoyer(self.client, f"/equipe/groupes/{self.groupe}/lien")

    async def demander(self, pseudonyme: str, attendu: int = 201) -> tuple[dict[str, str], Any]:
        entetes = jeton(nom=f"{pseudonyme} Diallo")
        corps = {"ecole": "INFSS Kayes", "filiere": "Sage-femme", "pseudonyme": pseudonyme,
                 "accepte_notice": True}  # fmt: skip
        chemin = f"/staffs/groupes/{self.promo['id']}/inscriptions"
        return entetes, await envoyer(self.client, chemin, corps, entetes, attendu)

    async def etudiant(self, pseudonyme: str) -> dict[str, str]:
        entetes, demande = await self.demander(pseudonyme)
        await envoyer(
            self.client, f"/equipe/inscriptions/{demande['id']}/decision", {"statut": "acceptee"}
        )
        return entetes

    async def proposer(self, entetes: dict[str, str], **autres: Any) -> dict[str, Any]:
        chemin = f"/promotions/{self.promo['id']}/staffs"
        staff: dict[str, Any] = await envoyer(
            self.client, chemin, {**SUJET, **autres}, entetes, 201
        )
        return staff

    async def retenir(self, staff: dict[str, Any], prevu_le: str = SOIR) -> dict[str, Any]:
        resultat: dict[str, Any] = await envoyer(
            self.client, f"/equipe/staffs/{staff['id']}/decision",
            {"statut": "retenu", "prevu_le": prevu_le},
        )  # fmt: skip
        return resultat

    async def pret(self, entetes: dict[str, str], **autres: Any) -> str:
        """Un staff retenu, préparé, relu et confirmé."""
        staff = await self.proposer(entetes, **autres)
        await self.retenir(staff)
        corps = {"support": "https://exemple.test/mains.pdf", "questions": QUESTIONS}
        await envoyer(
            self.client, f"/staffs/{staff['id']}/preparation", corps, entetes, methode="PUT"
        )
        await envoyer(
            self.client, f"/equipe/staffs/{staff['id']}/relecture", {"valide": True}, RELECTRICE
        )
        await envoyer(self.client, f"/staffs/{staff['id']}/confirmation", None, entetes)
        identifiant: str = staff["id"]
        return identifiant

    async def bouton(self, entetes: dict[str, str], *donnee: object) -> dict[str, Any]:
        genre, staff, *reste = (str(d) for d in donnee)
        valeur = ":".join([genre, staff.replace("-", ""), *reste])
        return await self.transmettre(type="bouton", compte_id=compte(entetes), donnee=valeur)

    async def passer(self, **duree: float) -> int:
        self.horloge.avancer(**duree)
        return await conduite.passer(self.app.state.sessions, self.app.state.parametres)

    async def staff(self, identifiant: str) -> dict[str, Any]:
        liste = await lire(self.client, f"/equipe/promotions/{self.promo['id']}/staffs", GESTION)
        trouve: dict[str, Any] = next(s for s in liste if s["id"] == identifiant)
        return trouve


@pytest.fixture
async def scene(app: FastAPI, client: AsyncClient, bot: Bot, horloge: Horloge) -> Scene:
    app.state.parametres.url_publique = "https://formation.test"
    valeur = Scene(app, client, bot, horloge)
    await valeur.ouvrir()
    return valeur


async def test_toutes_les_ecoles_entrent(scene: Scene, client: AsyncClient) -> None:
    ouverts = (await client.get("/api/v1/staffs")).json()  # sans compte
    assert [o["promotion"]["titre"] for o in ouverts] == ["Staffs, 1re année"]
    await envoyer(client, "/equipe/communaute", {"annee": 1}, attendu=409)
    entetes, demande = await scene.demander("Awa")
    assert demande["statut"] == "en_attente" and demande["lien_telegram"] == ""
    corps = {"ecole": "INFSS", "filiere": "Infirmier", "pseudonyme": "Bis", "accepte_notice": True}
    chemin = f"/staffs/groupes/{scene.promo['id']}/inscriptions"
    await envoyer(client, chemin, corps, entetes, 409)
    await envoyer(client, chemin, {**corps, "accepte_notice": False}, jeton(), 422)

    vues = await lire(client, f"/equipe/promotions/{scene.promo['id']}/inscriptions", GESTION)
    assert (vues[0]["ecole"], vues[0]["filiere"]) == ("INFSS Kayes", "Sage-femme")
    entree = {"type": "entree", "groupe_id": scene.groupe}
    inconnu = await scene.transmettre(**entree, compte_id=None)
    assert not inconnu["accepter"] and "inscrivez-vous" in inconnu["texte"]
    en_attente = await scene.transmettre(**entree, compte_id=compte(entetes))
    assert not en_attente["accepter"] and "attend" in en_attente["texte"]

    decision = f"/equipe/inscriptions/{demande['id']}/decision"
    await envoyer(client, decision, {"statut": "acceptee"})
    assert "https://t.me/+Staffs123" in scene.bot.recus[-1][1]
    accepte = await scene.transmettre(**entree, compte_id=compte(entetes))
    assert accepte["accepter"] and accepte["texte_groupe"] == "Bienvenue à Awa, Sage-femme !"
    assert "vrai patient" in accepte["texte"]

    # Retirée par l'équipe, elle sort aussi du groupe Telegram.
    await envoyer(client, decision, {"statut": "refusee"})
    assert scene.bot.groupe[-1]["action"] == "exclure"
    assert not (await scene.transmettre(**entree, compte_id=compte(entetes)))["accepter"]


async def test_code_de_groupe(scene: Scene, client: AsyncClient) -> None:
    rate = await scene.transmettre(type="relier", groupe_id=str(uuid4()), titre="X", code="FAUX")
    assert not rate["accepter"]
    entree = str(uuid4())
    assert "j'annoncerai" in (await scene.relier(entree, None))["texte"]
    # Un nouveau groupe pour la même promotion remplace l'ancien.
    nouveau = str(uuid4())
    await scene.relier(nouveau, scene.promo["id"])
    vue = await lire(client, "/equipe/communaute", GESTION)
    assert {g["id"] for g in vue["groupes"]} == {entree, nouveau} and vue["telegram_regle"]
    assert vue["lien_invitation"].endswith("?start=staffs")
    assert (await lire(client, f"/equipe/groupes/{nouveau}/etat", GESTION))["membres"] == 12
    await envoyer(client, f"/equipe/groupes/{entree}/invitation", attendu=204)
    assert scene.bot.groupe[-1]["boutons"] == [
        [{"texte": "Rejoindre les staffs", "commencer": "staffs"}]
    ]
    scene.bot.refus = {"message", "lien"}
    await envoyer(client, f"/equipe/groupes/{entree}/invitation", attendu=409)
    await envoyer(client, f"/equipe/groupes/{nouveau}/lien", attendu=409)
    await envoyer(client, f"/equipe/groupes/{entree}/lien", attendu=409)  # garde son lien
    await envoyer(client, f"/equipe/groupes/{entree}", attendu=204, methode="DELETE")
    # Un code sert dans l'heure.
    lien = await envoyer(client, "/equipe/groupes/liaison", {"promotion_id": None})
    scene.horloge.avancer(minutes=61)
    code = lien["commande"].split(" ")[1]
    tard = await scene.transmettre(type="relier", groupe_id=entree, titre="X", code=code)
    assert not tard["accepter"]


async def test_route_interne_fermee(client: AsyncClient, bot: Bot) -> None:
    corps = {"type": "bouton", "compte_id": str(uuid4()), "donnee": "p:x"}
    adresse = "/interne/v1/telegram/evenements"
    assert (await client.post(adresse, json=corps)).status_code == 403
    faux = await client.post(adresse, json=corps, headers={"X-Cle-Service": "autre"})
    assert faux.status_code == 403
    assert (await client.post(adresse, json=corps, headers=CLE)).json()["alerte"]


async def test_candidature(scene: Scene, client: AsyncClient) -> None:
    awa, moussa = await scene.etudiant("Awa"), await scene.etudiant("Moussa")
    chemin = f"/promotions/{scene.promo['id']}/staffs"
    await envoyer(client, chemin, {**SUJET, "plan": ["Un"]}, awa, 422)
    await envoyer(client, chemin, {**SUJET, "avec": ["YS-26-9999"]}, awa, 422)
    await envoyer(client, chemin, SUJET, jeton(), 404)  # pas dans le groupe
    inscriptions = await lire(client, "/inscriptions", moussa)
    staff = await scene.proposer(awa, avec=[inscriptions[0]["matricule"]])
    assert [e["nom"] for e in staff["exposants"]] == ["Awa Diallo", "Moussa Diallo"]
    assert (await lire(client, chemin, moussa))["programme"] == []  # pas encore retenu

    decision = f"/equipe/staffs/{staff['id']}/decision"
    await envoyer(client, decision, {"statut": "refuse"}, attendu=422)  # sans motif
    await envoyer(client, decision, {"statut": "a_corriger", "motif": "Trop large"})
    assert "Trop large" in scene.bot.recus[-1][1]
    mien = f"/staffs/{staff['id']}"
    await envoyer(client, mien, {**SUJET, "sujet": "Les mains au bloc"}, moussa, 404, "PUT")
    corrige = await envoyer(
        client, mien, {**SUJET, "sujet": "Les mains au bloc"}, awa, methode="PUT"
    )
    assert corrige["statut"] == "propose" and len(corrige["exposants"]) == 2
    await envoyer(client, f"{mien}/preparation", {"questions": []}, awa, 409, "PUT")
    hier = {"statut": "retenu", "prevu_le": "2027-01-10T10:00:00Z"}
    await envoyer(client, decision, hier, attendu=409)
    await scene.retenir(staff)
    assert "Introduction (1 min)" in scene.bot.recus[-1][1]
    autre = await scene.proposer(moussa, sujet="La tension")
    refus = await envoyer(
        client, f"/equipe/staffs/{autre['id']}/decision",
        {"statut": "retenu", "prevu_le": "2027-01-12T20:20:00Z"}, attendu=409,
    )  # fmt: skip
    assert "Les mains au bloc" in refus["detail"]
    programme = (await lire(client, chemin, moussa))["programme"]
    assert [s["sujet"] for s in programme] == ["Les mains au bloc"]
    publics = (await client.get("/api/v1/staffs")).json()[0]["prochains"]
    assert publics[0]["exposants"] == []  # aucun nom sans compte
    # L'exposé se note comme les autres, mais sa date se règle dans « Staffs ».
    exposes = await lire(client, f"/equipe/promotions/{scene.promo['id']}/exposes", GESTION)
    assert exposes[0]["titre"] == "Les mains au bloc" and len(exposes[0]["orateurs"]) == 2
    await envoyer(client, f"/equipe/exposes/{exposes[0]['id']}", attendu=409, methode="DELETE")
    await envoyer(client, f"/staffs/{autre['id']}", None, moussa, 204, "DELETE")
    for n in range(3):
        await scene.proposer(moussa, sujet=f"Sujet {n}")
    await envoyer(client, chemin, SUJET, moussa, 409)


async def test_relecture_de_l_exercice(scene: Scene, client: AsyncClient) -> None:
    awa = await scene.etudiant("Awa")
    staff = await scene.proposer(awa)
    await scene.retenir(staff)
    preparation, relecture = (f"/staffs/{staff['id']}/preparation",
                              f"/equipe/staffs/{staff['id']}/relecture")  # fmt: skip
    deux = [{**QUESTIONS[0], "bonnes": [0, 1]}, *QUESTIONS[1:]]
    await envoyer(client, preparation, {"questions": deux}, awa, 422, "PUT")
    await envoyer(client, preparation, {"questions": QUESTIONS[:2]}, awa, 422, "PUT")
    await envoyer(client, preparation, {"questions": QUESTIONS}, awa, methode="PUT")
    vues = await lire(client, f"/equipe/promotions/{scene.promo['id']}/staffs", RELECTRICE)
    assert vues[0]["exposants"] == [] and vues[0]["questions"][0]["bonnes"] == [1]
    await envoyer(client, relecture, {"valide": True}, attendu=403)  # la gestion ne relit pas
    await envoyer(client, relecture, {"valide": False, "motif": "Question 2"}, RELECTRICE)
    assert "Question 2" in scene.bot.recus[-1][1]
    await envoyer(client, relecture, {"valide": True}, RELECTRICE, 409)
    corrigees = [QUESTIONS[0], {**QUESTIONS[1], "bonnes": [0]}, QUESTIONS[2]]
    await envoyer(client, preparation, {"questions": corrigees}, awa, methode="PUT")
    relu = await envoyer(client, relecture, {"valide": True}, RELECTRICE)
    assert relu["statut_questions"] == "relues" and relu["relue_par"] == "Dr Awa Traoré"
    # Changer seulement le support ne redemande pas de relecture ; changer une question, si.
    support = {"support": "https://exemple.test/x.pdf", "questions": corrigees}
    vu = await envoyer(client, preparation, support, awa, methode="PUT")
    assert vu["statut_questions"] == "relues"
    vu = await envoyer(client, preparation, {"questions": QUESTIONS}, awa, methode="PUT")
    assert vu["statut_questions"] == "a_relire"


async def test_la_seance_entiere(scene: Scene, client: AsyncClient) -> None:
    awa, moussa, fanta = [await scene.etudiant(n) for n in ("Awa", "Moussa", "Fanta")]
    entree = str(uuid4())
    await scene.relier(entree, None)
    staff = await scene.pret(awa)
    bot, passer = scene.bot, scene.passer

    # La veille : une annonce par groupe, une seule fois ; déjà confirmée, Awa n'a pas de bouton.
    assert await passer() == 0 and bot.dits() == []
    await passer(hours=10, minutes=1)
    assert [a["groupe"] for a in bot.groupe if a["action"] == "message"] == [scene.groupe, entree]
    assert "Awa Diallo (INFSS Kayes, Sage-femme)" in bot.dits()[0] and bot.boutons == []
    await passer(minutes=1)
    assert len(bot.dits()) == 2
    await rappels.passer(scene.app.state.sessions, scene.app.state.parametres)
    assert not any("Exposé le" in texte for _, texte in bot.recus)  # déjà dit dans le groupe

    # 19 h 45 : annonce épinglée et présences.
    assert "terminé" in (await scene.bouton(moussa, "p", staff))["texte"]  # trop tôt
    assert await passer(hours=23, minutes=43) == 1
    annonce = bot.groupe[-1]
    assert annonce["epingler"] and annonce["boutons"][0][0]["texte"] == "Je suis là"
    assert annonce["boutons"][1][0]["url"] == "https://exemple.test/mains.pdf"
    assert "exercice (9 min)" in annonce["texte"]
    assert (await scene.bouton(moussa, "p", staff))["texte"] == "Présence notée, Moussa."
    await scene.bouton(moussa, "p", staff)
    assert (await scene.bouton(jeton(), "p", staff))["alerte"]
    assert await passer(minutes=1) == 0

    # 20 h : la parole à l'exposante, le groupe fermé.
    assert await passer(minutes=14) == 1
    actions = [(a["action"], a.get("ouverte")) for a in bot.groupe[-3:]]
    assert actions == [("parole", True), ("ecriture", False), ("message", None)]
    assert bot.groupe[-3]["compte_id"] == compte(awa)
    nouvelle = await scene.transmettre(
        type="entree", groupe_id=scene.groupe, compte_id=compte(fanta)
    )
    assert nouvelle["accepter"] and nouvelle["texte_groupe"] == ""  # rien ne coupe l'exposé

    # Deux minutes de plus, puis les questions, puis l'exercice.
    geste = f"/equipe/staffs/{staff}/conduite"
    await envoyer(client, geste, {"geste": "prolonger"})
    assert await passer(minutes=6) == 0
    assert await passer(minutes=1) == 1
    assert bot.groupe[-2]["action"] == "ecriture" and bot.groupe[-2]["ouverte"]
    assert "vos questions" in bot.dits()[-1]
    await envoyer(client, geste, {"geste": "suivant"})
    assert await passer(seconds=3) == 1
    question = bot.groupe[-1]
    assert question["texte"].startswith("Question 1 sur 3 (3 min)")
    assert "B. Non" in question["texte"]
    assert [b["texte"] for b in question["boutons"][0]] == ["A", "B", "C"]

    assert (await scene.bouton(moussa, "r", staff, 1, 0))["texte"] == "Réponse A enregistrée."
    assert (await scene.bouton(moussa, "r", staff, 1, 1))["texte"] == "Réponse B enregistrée."
    assert "votre exercice" in (await scene.bouton(awa, "r", staff, 1, 1))["texte"]
    assert "fini" in (await scene.bouton(fanta, "r", staff, 2, 1))["texte"]  # pas encore posée
    await scene.bouton(fanta, "r", staff, 1, 0)
    assert await passer(minutes=3) == 1
    await scene.bouton(moussa, "r", staff, 2, 1)
    scene.horloge.avancer(minutes=3, seconds=4)
    assert "fini" in (await scene.bouton(fanta, "r", staff, 2, 1))["texte"]
    assert await passer() == 1
    await scene.bouton(moussa, "r", staff, 3, 2)
    assert await passer(minutes=3) == 1

    # Trois corrections espacées, la dernière rouvre le groupe.
    assert "1 réponse juste sur 2." in bot.dits()[-1] and "Réponse : B. Non" in bot.dits()[-1]
    assert await passer(seconds=1) == 0
    assert await passer(seconds=4) == 1
    assert await passer(seconds=4) == 1
    assert "Awa Diallo" in bot.dits()[-1] and bot.groupe[-2]["ouverte"]
    avant = len(bot.recus)
    assert await passer(minutes=10) == 1
    fin = bot.dits()[-1]
    assert "2 présents." in fin and "Moussa (2 sur 3), Fanta (0 sur 3)" in fin
    assert [a["action"] for a in bot.groupe[-4:]] == ["ecriture", "parole", "detacher", "message"]
    prives = dict(bot.recus[avant:])
    assert "2 bonnes réponses sur 3" in prives[compte(moussa)]
    assert "« Peut-être »" in prives[compte(moussa)]  # son erreur, expliquée
    assert "pas de réponse" in prives[compte(fanta)] and compte(awa) not in prives
    assert await passer(minutes=1) == 0

    # Ensuite : le résultat dans l'équipe, l'exercice à refaire, la note, la progression.
    vu = await scene.staff(staff)
    assert vu["statut"] == "termine" and vu["presents"] == 2
    notes = {r["pseudonyme"]: r["bonnes"] for r in vu["resultats"]}
    assert notes == {"Moussa": 2, "Fanta": 0}
    series = await lire(client, f"/promotions/{scene.promo['id']}/series", fanta)
    assert series[0]["titre"] == "Staff : Le lavage des mains" and series[0]["etat"] == "ouverte"
    avis = {"note": 16, "appreciation": "Clair"}
    await envoyer(client, f"/equipe/exposes/{vu['expose_id']}/note", avis)
    chemin = f"/promotions/{scene.promo['id']}/staffs"
    assert (await lire(client, chemin, awa))["les_miens"][0]["note"] == 16
    programme = (await lire(client, chemin, moussa))["programme"]
    assert "note" not in programme[0] and "Clair" not in str(programme)
    progres = await lire(client, f"/promotions/{scene.promo['id']}/progression", moussa)
    assert (progres["staffs_suivis"], progres["staffs_total"]) == (1, 1)
    assert progres["moyenne_staffs"] == 13.3

    donnees = await lire(client, "/moi/donnees", moussa)
    assert len(donnees["reponses_aux_staffs"]) == 3 and donnees["staffs_suivis"]
    await envoyer(client, "/moi/donnees", None, moussa, 204, "DELETE")
    assert (await scene.staff(staff))["presents"] == 1


async def test_sans_confirmation(scene: Scene, client: AsyncClient) -> None:
    awa = await scene.etudiant("Awa")
    staff = (await scene.proposer(awa))["id"]
    await scene.retenir({"id": staff})
    await scene.passer(hours=11)
    assert scene.bot.boutons == [{"texte": "Je serai là", "donnee": f"c:{staff.replace('-', '')}"}]
    scene.bot.recus.clear()
    await scene.passer(hours=20, minutes=1)  # moins de trois heures avant
    assert compte(GESTION) in [c for c, _ in scene.bot.recus]
    await scene.passer(hours=2, minutes=59)
    assert "n'a pas commencé" in scene.bot.recus[-1][1]
    dits = len(scene.bot.dits())
    assert await scene.passer(minutes=5) == 0 and len(scene.bot.dits()) == dits

    # Une autre date : tout repart, et la confirmation est redemandée.
    date = {"prevu_le": "2027-01-14T20:00:00Z"}
    await envoyer(client, f"/equipe/staffs/{staff}/date", date, methode="PUT")
    await scene.passer(hours=24)
    assert len(scene.bot.boutons) == 2
    assert "C'est noté" in (await scene.bouton(awa, "c", staff))["texte"]
    assert (await scene.staff(staff))["exposants"][0]["a_confirme"]


async def test_exercice_propose_et_sans_droit(scene: Scene, client: AsyncClient) -> None:
    """Le bot n'a pas le droit de donner la parole : le groupe reste ouvert, la séance a lieu."""
    awa, moussa = await scene.etudiant("Awa"), await scene.etudiant("Moussa")
    base = {"genre": "exercice", "plan": [], "questions": QUESTIONS}
    chemin = f"/promotions/{scene.promo['id']}/staffs"
    await envoyer(client, chemin, {**SUJET, **base}, awa, 422)  # sans motivation
    staff = await scene.pret(awa, **base, motivation="J'ai du mal avec les temps du lavage")
    assert (await scene.staff(staff))["expose_id"] is None  # ce n'est pas un exposé noté
    scene.bot.refus = {"parole"}
    await scene.passer(hours=33, minutes=45)
    assert "Exercice proposé par Awa Diallo" in scene.bot.dits()[-1]
    await scene.passer(minutes=15)
    assert "J'ai du mal" in scene.bot.dits()[-1]
    assert not any(a["action"] == "ecriture" for a in scene.bot.groupe)
    await scene.passer(minutes=1)
    assert scene.bot.dits()[-1].startswith("Question 1")
    await scene.bouton(moussa, "r", staff, 1, 1)
    await envoyer(client, f"/equipe/staffs/{staff}/conduite", {"geste": "arreter"})
    assert await scene.passer(seconds=3) == 1
    assert "terminé" in scene.bot.dits()[-1]
    assert (await scene.staff(staff))["statut"] == "termine"


async def test_expose_sans_exercice_relu(scene: Scene, client: AsyncClient) -> None:
    awa = await scene.etudiant("Awa")
    staff = (await scene.proposer(awa))["id"]
    await scene.retenir({"id": staff})
    questions = {"questions": QUESTIONS}
    await envoyer(client, f"/staffs/{staff}/preparation", questions, awa, methode="PUT")
    await envoyer(client, f"/equipe/staffs/{staff}/confirmation")
    await scene.passer(hours=33, minutes=45)
    assert "exercice" not in scene.bot.dits()[-1]
    for minutes in (15, 5, 5):
        assert await scene.passer(minutes=minutes) == 1
    assert "terminé" in scene.bot.dits()[-1]
    assert await lire(client, f"/promotions/{scene.promo['id']}/series", awa) == []


async def test_pannes(scene: Scene, client: AsyncClient) -> None:
    awa = await scene.etudiant("Awa")
    staff = await scene.pret(awa)
    await scene.passer(hours=33, minutes=45)
    scene.bot.en_panne = True
    assert await scene.passer(minutes=15) == 0
    scene.bot.en_panne = False
    assert await scene.passer(seconds=3) == 1  # le même pas, refait
    assert "C'est parti" in scene.bot.dits()[-1]
    await scene.passer(minutes=20)  # le programme s'est arrêté pendant l'exposé
    assert scene.bot.groupe[-1]["action"] == "detacher"  # la parole est rendue au groupe
    assert "interrompue" in scene.bot.recus[-1][1]
    assert (await scene.staff(staff))["etape"] == "finie"

    autre = await scene.proposer(awa, sujet="La tension")
    await scene.retenir(autre, "2027-01-20T20:00:00Z")
    await envoyer(client, f"/equipe/staffs/{autre['id']}/confirmation")
    dits = len(scene.bot.dits())
    await scene.passer(days=8)  # arrêté toute la journée : pas de vieille séance qui démarre
    assert len(scene.bot.dits()) == dits
    vu = await scene.staff(autre["id"])
    assert (vu["statut"], vu["etape"]) == ("retenu", "finie")
    date = {"prevu_le": "2027-02-14T20:00:00Z"}
    vu = await envoyer(client, f"/equipe/staffs/{autre['id']}/date", date, methode="PUT")
    assert vu["etape"] == "attente"
    await envoyer(client, f"/equipe/staffs/{autre['id']}/annulation", {"motif": "Férié"})
    assert "Férié" in scene.bot.recus[-1][1]


async def test_une_classe_a_aussi_ses_staffs(scene: Scene, client: AsyncClient) -> None:
    classe = await promotion(client)
    await envoyer(client, f"/staffs/groupes/{classe['id']}/inscriptions",
                  {"ecole": "INFSS", "filiere": "Infirmier", "pseudonyme": "Awa",
                   "accepte_notice": True}, jeton(), 404)  # fmt: skip
    assert await lire(client, f"/equipe/promotions/{classe['id']}/staffs", GESTION) == []


async def test_commencee_en_avance(scene: Scene, client: AsyncClient) -> None:
    """L'équipe commence avant l'heure : l'exposé se note quand même dès la fin."""
    awa = await scene.etudiant("Awa")
    staff = await scene.pret(awa)
    await scene.passer(hours=33, minutes=46)
    await envoyer(client, f"/equipe/staffs/{staff}/conduite", {"geste": "suivant"})
    assert await scene.passer(seconds=3) == 1
    assert "C'est parti" in scene.bot.dits()[-1]
    await envoyer(client, f"/equipe/staffs/{staff}/conduite", {"geste": "arreter"})
    assert await scene.passer(seconds=3) == 1
    vu = await scene.staff(staff)
    await envoyer(client, f"/equipe/exposes/{vu['expose_id']}/note", {"note": 12})


async def test_date_fixee_le_jour_meme(scene: Scene, client: AsyncClient) -> None:
    """Pas d'alerte « sans réponse » avant d'avoir laissé une demi-heure pour répondre."""
    awa = await scene.etudiant("Awa")
    staff = await scene.proposer(awa)
    dans_deux_heures = (scene.horloge.instant + timedelta(hours=2)).isoformat()
    await scene.retenir(staff, dans_deux_heures)
    scene.bot.recus.clear()
    await scene.passer(seconds=3)
    assert compte(GESTION) not in [c for c, _ in scene.bot.recus]
    await scene.passer(minutes=31)
    assert "Pas de réponse" in scene.bot.recus[-1][1]
