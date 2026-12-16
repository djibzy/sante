"""Centre de messagerie : salons de la campagne, conversations privées, non-lus, retraits,
épingles, recherche, alertes Telegram, effacement."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from campagnes import horloge
from campagnes.conservation import conserver
from campagnes.messager import Bilan

from .aides import (
    API,
    PROPRIETAIRE,
    benevole,
    campagne,
    compte,
    habiliter,
    journal,
    nommer_editeur,
    ok,
)

M = f"{API}/messagerie"


class FauxMessager:
    def __init__(self) -> None:
        self.messages: list[tuple[UUID, str]] = []
        self.sms: list[str | None] = []

    async def ecrire(self, messages: list[tuple[UUID, str]], texte_sms: str | None = None) -> Bilan:
        self.messages.extend(messages)
        self.sms.append(texte_sms)
        return Bilan(relies=len(messages))


@pytest.fixture
def messager(app: FastAPI) -> FauxMessager:
    faux = FauxMessager()
    app.state.messager = faux
    return faux


async def fils(client: AsyncClient, entetes: dict[str, str], **params: Any) -> dict[str, Any]:
    resultat: dict[str, Any] = await ok(await client.get(M, headers=entetes, params=params))
    return resultat


def salon(liste: dict[str, Any], nom: str, reference: str | None = None) -> dict[str, Any]:
    return next(
        c
        for c in liste["conversations"]
        if c["salon"] == nom and (reference is None or c["campagne"] == reference)
    )


async def ecrire(
    client: AsyncClient, fil: str, entetes: dict[str, str], texte: str = "Bonjour", **autres: Any
) -> Any:
    return await client.post(
        f"{M}/conversations/{fil}/messages", headers=entetes, json={"texte": texte, **autres}
    )


async def lire(client: AsyncClient, fil: str, entetes: dict[str, str]) -> dict[str, Any]:
    resultat: dict[str, Any] = await ok(
        await client.get(f"{M}/conversations/{fil}", headers=entetes)
    )
    return resultat


async def non_lus(client: AsyncClient, entetes: dict[str, str]) -> int:
    return int((await ok(await client.get(f"{M}/non-lus", headers=entetes)))["non_lus"])


async def preparer(client: AsyncClient) -> dict[str, Any]:
    """Une campagne avec un responsable des bénévoles, deux bénévoles, une partenaire, et une
    autre campagne avec son propre bénévole."""
    await nommer_editeur(client)
    ca = await campagne(client, portail_partenaire=True)
    autre = await campagne(client, nom="Autre campagne")
    ref = ca["reference"]
    mariam = compte(30, "Mariam Traoré")
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[ref], nom="Mariam Traoré")
    awa, _ = await benevole(client, 10, [ref])
    moussa, _ = await benevole(client, 11, [ref], prenom="Moussa", nom="Keïta",
                               telephone="76 00 00 11")  # fmt: skip
    hors, _ = await benevole(client, 12, [autre["reference"]], prenom="Hors", nom="Champ",
                             telephone="76 00 00 12")  # fmt: skip
    structure = await ok(
        await client.post(f"{API}/structures", json={"nom": "Fondation"}, headers=PROPRIETAIRE),
        201,
    )
    fondation = compte(20, "Fondation")
    await habiliter(client, fondation, "partenaire", campagnes=[ref],
                    structure_id=structure["id"], nom="Fondation")  # fmt: skip
    return {
        "ref": ref, "autre": autre["reference"], "mariam": mariam, "awa": awa,
        "moussa": moussa, "hors": hors, "fondation": fondation,
    }  # fmt: skip


async def test_chacun_voit_les_salons_de_son_role(client: AsyncClient) -> None:
    p = await preparer(client)
    ref = p["ref"]

    proprietaire = await fils(client, PROPRIETAIRE)
    assert sorted(c["salon"] for c in proprietaire["conversations"] if c["campagne"] == ref) == [
        "benevoles", "equipe", "partenaires",
    ]  # fmt: skip
    assert proprietaire["coordination"] is True
    assert [c["salon"] for c in (await fils(client, p["awa"]))["conversations"]] == ["benevoles"]
    assert [c["salon"] for c in (await fils(client, p["fondation"]))["conversations"]] == [
        "partenaires"
    ]
    responsable = await fils(client, p["mariam"])
    assert sorted(c["salon"] for c in responsable["conversations"]) == [
        "benevoles", "equipe", "partenaires",
    ]  # fmt: skip
    # Le bénévole d'une autre campagne ne voit que la sienne ; un compte sans rôle, rien.
    hors = await fils(client, p["hors"])
    assert {c["campagne"] for c in hors["conversations"]} == {p["autre"]}
    assert (await client.get(M, headers=compte(99))).status_code == 403
    assert await non_lus(client, compte(99)) == 0

    # Un fil hors de portée est « inconnu ».
    equipe = salon(proprietaire, "equipe", ref)["id"]
    assert (await client.get(f"{M}/conversations/{equipe}", headers=p["awa"])).status_code == 404
    benevoles = salon(proprietaire, "benevoles", ref)["id"]
    assert (await ecrire(client, benevoles, p["hors"])).status_code == 404
    assert (await ecrire(client, benevoles, p["fondation"])).status_code == 404


async def test_ecrire_lire_et_compter_les_non_lus(client: AsyncClient) -> None:
    p = await preparer(client)
    fil = salon(await fils(client, PROPRIETAIRE), "benevoles", p["ref"])["id"]

    premier = await ok(await ecrire(client, fil, PROPRIETAIRE, "Rendez-vous samedi à 9 h"), 201)
    assert premier["mien"] and premier["coordination"] and premier["role"] == "Propriétaire"
    await ok(await ecrire(client, fil, p["mariam"], "Pensez aux t-shirts"), 201)
    assert await non_lus(client, p["awa"]) == 2
    assert await non_lus(client, PROPRIETAIRE) == 1  # le sien ne compte pas
    vue = salon(await fils(client, p["awa"]), "benevoles")
    assert vue["non_lus"] == 2 and vue["extrait"] == "Pensez aux t-shirts"
    assert vue["dernier_auteur"] == "Mariam Traoré"

    # Awa répond en citant le premier message, puis lit le fil.
    reponse = await ok(
        await ecrire(client, fil, p["awa"], "Je serai là", reponse_a=premier["id"]), 201
    )
    assert reponse["reponse_a"]["extrait"] == "Rendez-vous samedi à 9 h"
    assert await non_lus(client, p["awa"]) == 0  # écrire, c'est avoir lu jusque-là

    page = await lire(client, fil, PROPRIETAIRE)
    assert [m["texte"] for m in page["messages"]] == [
        "Rendez-vous samedi à 9 h", "Pensez aux t-shirts", "Je serai là",
    ]  # fmt: skip
    assert page["peut_ecrire"] and page["peut_epingler"] and page["participants"] >= 4
    # « Lu par » : Mariam (auteure du 2e) et Awa ont lu le premier message du propriétaire.
    assert page["messages"][0]["lu_par"] == 2
    await ok(await client.post(f"{M}/conversations/{fil}/lu", headers=p["moussa"], json={}))
    assert (await lire(client, fil, PROPRIETAIRE))["messages"][0]["lu_par"] == 3
    # Un bénévole ne voit pas qui a lu les messages des autres.
    assert "lu_par" not in (await lire(client, fil, p["moussa"]))["messages"][0]

    assert (await ecrire(client, fil, p["awa"], "   ")).status_code == 422
    assert (await ecrire(client, fil, p["awa"], "x" * 1001)).status_code == 422
    # Seule la coordination marque un message important.
    assert (await ecrire(client, fil, p["awa"], "Urgent", important=True)).status_code == 403
    assert (await ok(await ecrire(client, fil, p["mariam"], "Urgent", important=True), 201))[
        "important"
    ]


async def test_salon_d_annonces_et_epingles(app: FastAPI, client: AsyncClient) -> None:
    p = await preparer(client)
    fil = salon(await fils(client, PROPRIETAIRE), "benevoles", p["ref"])["id"]
    reglage = f"{M}/conversations/{fil}/reglages"
    refus = await client.put(reglage, headers=p["awa"], json={"ecriture": "coordination"})
    assert refus.status_code == 403
    await ok(await client.put(reglage, headers=PROPRIETAIRE, json={"ecriture": "coordination"}))

    bloque = await ecrire(client, fil, p["awa"], "Question")
    assert bloque.status_code == 409 and "seule la coordination" in bloque.json()["detail"]
    assert (await lire(client, fil, p["awa"]))["peut_ecrire"] is False
    consigne = await ok(await ecrire(client, fil, p["mariam"], "Consigne du jour"), 201)

    epingle = f"{M}/messages/{consigne['id']}/epingle"
    assert (await client.post(epingle, headers=p["awa"], json={"epingle": True})).status_code == 403
    await ok(await client.post(epingle, headers=PROPRIETAIRE, json={"epingle": True}))
    assert [m["texte"] for m in (await lire(client, fil, p["awa"]))["epingles"]] == [
        "Consigne du jour"
    ]
    actions = await journal(app)
    assert "messagerie.reglee" in actions and "message.epingle" in actions


async def test_conversations_privees(client: AsyncClient) -> None:
    p = await preparer(client)
    ref = p["ref"]
    await fils(client, PROPRIETAIRE)  # le propriétaire passe : on sait qu'il existe

    contacts = await ok(
        await client.get(f"{M}/contacts", headers=p["awa"], params={"campagne": ref})
    )
    noms = [c["nom"] for c in contacts["contacts"]]
    assert "Mariam Traoré" in noms and "Fatoumata, propriétaire" in noms
    ids = {c["compte_id"] for c in contacts["contacts"]}
    assert str(UUID(int=11)) not in ids  # deux bénévoles ne s'écrivent pas en privé
    coordination = await ok(
        await client.get(f"{M}/contacts", headers=p["mariam"], params={"campagne": ref})
    )
    assert {str(UUID(int=n)) for n in (10, 11, 20)} <= {
        c["compte_id"] for c in coordination["contacts"]
    }

    mariam_id = next(c["compte_id"] for c in contacts["contacts"] if c["nom"] == "Mariam Traoré")
    fil = await ok(
        await client.post(
            f"{M}/prives", headers=p["awa"], json={"campagne": ref, "compte_id": mariam_id}
        )
    )
    assert fil["nature"] == "prive" and fil["titre"] == "Mariam Traoré"
    # La même paire retrouve le même fil, dans un sens comme dans l'autre.
    retrouve = await ok(
        await client.post(
            f"{M}/prives",
            headers=p["mariam"],
            json={"campagne": ref, "compte_id": str(UUID(int=10))},
        )
    )
    assert retrouve["id"] == fil["id"] and retrouve["titre"] == "Awa Diallo"

    await ok(await ecrire(client, fil["id"], p["awa"], "Je serai en retard samedi"), 201)
    vu = await lire(client, fil["id"], p["mariam"])
    assert vu["messages"][0]["texte"] == "Je serai en retard samedi"
    assert (await lire(client, fil["id"], p["awa"]))["messages"][0]["lu_par"] == 1
    # Personne d'autre ne lit ce fil, même pas le propriétaire.
    for intrus in (p["moussa"], PROPRIETAIRE, p["fondation"]):
        assert (
            await client.get(f"{M}/conversations/{fil['id']}", headers=intrus)
        ).status_code == 404

    refus = await client.post(
        f"{M}/prives", headers=p["awa"], json={"campagne": ref, "compte_id": str(UUID(int=11))}
    )
    assert refus.status_code == 403


async def test_retirer_un_message(app: FastAPI, client: AsyncClient) -> None:
    p = await preparer(client)
    fil = salon(await fils(client, PROPRIETAIRE), "benevoles", p["ref"])["id"]
    message = await ok(await ecrire(client, fil, p["awa"], "Mon numéro perso : 76 00 00 00"), 201)
    retrait = f"{M}/messages/{message['id']}/retrait"

    assert (
        await client.post(retrait, headers=p["moussa"], json={"motif": "Pas à moi"})
    ).status_code == 403
    retire = await ok(
        await client.post(retrait, headers=p["mariam"], json={"motif": "Numéro personnel"})
    )
    assert retire["retire"] and retire["texte"] == ""
    assert retire["retrait"] == "Retiré par Mariam Traoré : Numéro personnel"
    assert (
        await client.post(retrait, headers=p["awa"], json={"motif": "Doublon"})
    ).status_code == 409
    vue = salon(await fils(client, p["moussa"]), "benevoles")
    assert vue["extrait"] == "Message retiré" and vue["non_lus"] == 0
    assert "message.retire" in await journal(app)


async def test_recherche(client: AsyncClient) -> None:
    p = await preparer(client)
    liste = await fils(client, PROPRIETAIRE)
    equipe = salon(liste, "equipe", p["ref"])["id"]
    benevoles = salon(liste, "benevoles", p["ref"])["id"]
    await ok(await ecrire(client, equipe, PROPRIETAIRE, "Budget des t-shirts validé"), 201)
    await ok(await ecrire(client, benevoles, PROPRIETAIRE, "Distribution des t-shirts samedi"), 201)

    # Plusieurs fils lus par la même personne : la liste et la pastille se comptent fil par fil.
    await ok(await ecrire(client, benevoles, p["mariam"], "Bien reçu"), 201)
    assert salon(await fils(client, PROPRIETAIRE), "benevoles", p["ref"])["non_lus"] == 1
    assert await non_lus(client, PROPRIETAIRE) == 1

    tout = await ok(
        await client.get(f"{M}/recherche", headers=PROPRIETAIRE, params={"q": "T-SHIRT"})
    )
    assert len(tout["resultats"]) == 2
    benevole_ = await ok(
        await client.get(f"{M}/recherche", headers=p["awa"], params={"q": "t-shirt"})
    )
    assert [r["extrait"] for r in benevole_["resultats"]] == ["Distribution des t-shirts samedi"]
    joker = await ok(await client.get(f"{M}/recherche", headers=p["awa"], params={"q": "%%"}))
    assert joker["resultats"] == []
    assert (
        await client.get(f"{M}/recherche", headers=p["awa"], params={"q": "t"})
    ).status_code == 422


async def test_alerte_telegram_sans_le_texte_et_une_seule_fois(
    client: AsyncClient, messager: FauxMessager
) -> None:
    p = await preparer(client)
    fil = salon(await fils(client, PROPRIETAIRE), "benevoles", p["ref"])["id"]
    # Moussa coupe les alertes de ce salon.
    await ok(await client.put(f"{M}/conversations/{fil}/reglages", headers=p["moussa"],
                              json={"muet": True}))  # fmt: skip

    await ok(await ecrire(client, fil, PROPRIETAIRE, "Secret de la réunion"), 201)
    prevenus = {c for c, _ in messager.messages}
    assert UUID(int=10) in prevenus and UUID(int=30) in prevenus
    assert UUID(int=11) not in prevenus  # en sourdine
    assert UUID(int=1) not in prevenus  # l'auteur
    assert all("Secret" not in t and "Nouveau message" in t for _, t in messager.messages)
    assert await non_lus(client, p["moussa"]) == 0  # la sourdine retire aussi la pastille

    # Un second message ne relance pas qui n'a pas encore lu ; après lecture, si.
    messager.messages.clear()
    await ok(await ecrire(client, fil, PROPRIETAIRE, "Encore"), 201)
    assert UUID(int=10) not in {c for c, _ in messager.messages}
    await lire(client, fil, p["awa"])
    await ok(await client.post(f"{M}/conversations/{fil}/lu", headers=p["awa"], json={}))
    await ok(await ecrire(client, fil, p["mariam"], "Important", important=True), 201)
    alerte = next(t for c, t in messager.messages if c == UUID(int=10))
    assert alerte.startswith("⚠️ Message important de Mariam Traoré")


async def test_l_effacement_de_la_personne_et_de_la_campagne(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    p = await preparer(client)
    fil = salon(await fils(client, PROPRIETAIRE), "benevoles", p["ref"])["id"]
    await ok(await ecrire(client, fil, p["moussa"], "Je viens avec deux amis"), 201)
    donnees = await ok(await client.get(f"{API}/moi/donnees", headers=p["moussa"]))
    assert [m["texte"] for m in donnees["messages"]] == ["Je viens avec deux amis"]
    etat = await ok(await client.get(f"{API}/moi/oubli", headers=p["moussa"]))
    assert etat["garde"]["messages"] == 1

    assert (await client.post(f"{API}/moi/oubli", headers=p["moussa"])).status_code == 204
    reste = (await lire(client, fil, PROPRIETAIRE))["messages"][0]
    assert reste["texte"] == "" and reste["auteur"] == "Compte effacé" and reste["retire"]

    # À la fin de conservation, les discussions de la campagne disparaissent.
    await ok(await ecrire(client, fil, PROPRIETAIRE, "Merci à tous"), 201)
    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2027, 1, 31, 3, tzinfo=UTC))
    await conserver(app.state.sessions, app.state.parametres)
    assert (await client.get(f"{M}/conversations/{fil}", headers=PROPRIETAIRE)).status_code == 404
    assert all(
        c["campagne"] != p["ref"] for c in (await fils(client, PROPRIETAIRE))["conversations"]
    )
