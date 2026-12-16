"""Annonces de la coordination et rappels des missions par le bot Telegram (tenu par Comptes)."""

import json
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import SecretStr

from campagnes import horloge, rappels
from campagnes import messager as messager_module
from campagnes.config import ParametresCampagnes
from campagnes.messager import Bilan

from .aides import (
    API,
    JOUR,
    PROPRIETAIRE,
    activite,
    benevole,
    campagne,
    compte,
    contenu_valide,
    habiliter,
    journal,
    lancer,
    mission,
    nommer_editeur,
    offre,
    ok,
    plan,
)

DEMAIN = date(2026, 12, 2)


class FauxMessager:
    """Remplace le service Comptes : garde les messages ; seuls les comptes de `relies` ont
    Telegram."""

    def __init__(self) -> None:
        self.messages: list[tuple[UUID, str]] = []
        self.sms: list[str | None] = []
        self.relies: set[UUID] = set()

    async def ecrire(self, messages: list[tuple[UUID, str]], texte_sms: str | None = None) -> Bilan:
        self.messages.extend(messages)
        self.sms.append(texte_sms)
        nombre = sum(1 for c, _ in messages if c in self.relies)
        return Bilan(relies=nombre, non_relies=len(messages) - nombre)


@pytest.fixture
def messager(app: FastAPI) -> FauxMessager:
    faux = FauxMessager()
    app.state.messager = faux
    return faux


async def annoncer(
    client: AsyncClient, reference: str, entetes: dict[str, str], **corps: Any
) -> Any:
    return await client.post(
        f"{API}/campagnes/{reference}/annonces",
        json={"texte": "Réunion de briefing samedi à 9 h au centre.", **corps},
        headers=entetes,
    )


async def test_annonce_aux_benevoles(
    app: FastAPI, client: AsyncClient, messager: FauxMessager
) -> None:
    await nommer_editeur(client)
    ca = await campagne(client)
    autre = await campagne(client, nom="Autre campagne")
    await benevole(client, 11, [ca["reference"]])
    await benevole(client, 12, [ca["reference"]], prenom="Moussa", telephone="76 00 00 12")
    await benevole(client, 13, [autre["reference"]], prenom="Hors", telephone="76 00 00 13")
    messager.relies = {UUID(int=11)}

    assert (await ok(await client.get(f"{API}/annonces", headers=PROPRIETAIRE)))["telegram"]
    reponse = await ok(await annoncer(client, ca["reference"], PROPRIETAIRE))
    assert reponse == {"destinataires": 2, "sur_telegram": 1, "sans_telegram": 1}
    assert {c for c, _ in messager.messages} == {UUID(int=11), UUID(int=12)}
    texte = messager.messages[0][1]
    assert "Parlons VIH" in texte and ca["reference"] in texte and "briefing samedi" in texte
    assert "annonce.envoyee" in await journal(app)


async def test_annonce_a_l_equipe_seulement(client: AsyncClient, messager: FauxMessager) -> None:
    await nommer_editeur(client)
    ca = await campagne(client)
    await benevole(client, 11, [ca["reference"]])
    await habiliter(
        client, compte(20), "direction", campagnes=[ca["reference"]], nom="Kadia Coulibaly"
    )
    reponse = await ok(
        await annoncer(client, ca["reference"], PROPRIETAIRE, destinataires="equipe")
    )
    assert reponse["destinataires"] == 1
    assert [c for c, _ in messager.messages] == [UUID(int=20)]


async def test_annonce_refusee(app: FastAPI, client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await campagne(client)
    entetes, _ = await benevole(client, 11, [ca["reference"]])
    # Sans bot installé : l'annonce ne part pas, et l'écran le sait.
    assert not (await ok(await client.get(f"{API}/annonces", headers=PROPRIETAIRE)))["telegram"]
    assert (await annoncer(client, ca["reference"], PROPRIETAIRE)).status_code == 409
    app.state.messager = FauxMessager()
    # Un bénévole n'annonce rien ; un texte vide ou trop long est refusé.
    assert (await annoncer(client, ca["reference"], entetes)).status_code == 403
    assert (await annoncer(client, ca["reference"], PROPRIETAIRE, texte="")).status_code == 422
    trop_long = "x" * 501
    assert (
        await annoncer(client, ca["reference"], PROPRIETAIRE, texte=trop_long)
    ).status_code == 422
    # Personne sur une campagne sans bénévole.
    vide = await campagne(client, nom="Vide")
    assert (await annoncer(client, vide["reference"], PROPRIETAIRE)).status_code == 409


async def test_rappel_des_missions_du_lendemain(
    app: FastAPI, client: AsyncClient, messager: FauxMessager
) -> None:
    await nommer_editeur(client)
    ca = await campagne(client)
    _, awa = await benevole(client, 11, [ca["reference"]])
    _, moussa = await benevole(
        client, 12, [ca["reference"]], prenom="Moussa", telephone="76 00 00 12"
    )
    seance = await activite(
        client, ca["reference"], jour=DEMAIN.isoformat(), lieu="Marché de Médine"
    )
    aujourdhui = await activite(client, ca["reference"], titre="Stand du jour")
    await mission(client, ca["reference"], awa, seance)
    await mission(client, ca["reference"], awa, aujourdhui)  # pas demain : pas de rappel
    refusee = await mission(client, ca["reference"], moussa, seance)
    entetes_moussa = compte(12, "Moussa Diallo")
    await ok(
        await client.post(
            f"{API}/espace-benevole/missions/{refusee['id']}/reponse",
            json={"reponse": "decliner", "revision_attendue": refusee["revision"]},
            headers=entetes_moussa,
        )
    )

    bilan = await rappels.rappeler(app.state.sessions, messager, DEMAIN)
    assert bilan is not None
    [(compte_id, texte)] = messager.messages
    assert compte_id == UUID(int=11)
    assert "mercredi 2 décembre" in texte
    assert "08:30–11:30 · Accueil des participants, Marché de Médine" in texte
    assert "Référent : Mariam" in texte and ca["reference"] in texte
    # Pour qui n'a pas Telegram, un SMS court : le jour, sans titre ni lieu.
    [sms] = messager.sms
    assert sms is not None and "mercredi 2 décembre" in sms and len(sms) <= 160
    assert "Médine" not in sms and "Accueil" not in sms
    # Une seule fois par jour, même si le service redémarre.
    assert await rappels.rappeler(app.state.sessions, messager, DEMAIN) is None
    assert len(messager.messages) == 1
    assert "rappels.envoyes" in await journal(app)


async def test_les_publications_du_jour_sont_annoncees_le_matin(
    app: FastAPI, client: AsyncClient, messager: FauxMessager
) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    contenu = await contenu_valide(client, ca["reference"])
    awa, _ = await benevole(client, 11, [ca["reference"]])
    await benevole(client, 12, [ca["reference"]], prenom="Moussa", telephone="76 00 00 12")
    plan_ = await plan(client, ca["reference"], [offre(contenu), offre(contenu, "tiktok", "video")])
    # Awa a déjà pris sa publication : seul Moussa est prévenu.
    await ok(
        await client.post(
            f"{API}/espace-benevole/digital/choix",
            headers=awa,
            json={"plan_id": plan_["id"], "offres": [plan_["offres"][0]["id"]]},
        ),
        201,
    )
    jour = date.fromisoformat(JOUR)
    bilan = await rappels.rappeler_le_matin(
        app.state.sessions, messager, jour, "https://campagnes.exemple.ml/"
    )
    assert bilan is not None
    [(compte_id, texte)] = messager.messages
    assert compte_id == UUID(int=12)
    assert "publications du jour sont prêtes" in texte and "mardi 1 décembre" in texte
    assert "Facebook, TikTok" in texte and ca["reference"] in texte
    assert "https://campagnes.exemple.ml/benevole/aujourdhui" in texte
    assert messager.sms == [
        "Yasal Campagnes. Votre publication du jour est prête : "
        "https://campagnes.exemple.ml/benevole/aujourdhui"
    ]
    # Une seule fois par jour ; rien un jour sans plan publié.
    assert await rappels.rappeler_le_matin(app.state.sessions, messager, jour) is None
    await rappels.rappeler_le_matin(app.state.sessions, messager, DEMAIN)
    assert len(messager.messages) == 1
    assert "rappels.matin_envoyes" in await journal(app)


async def test_l_annonce_du_matin_attend_qu_une_mission_soit_publiee(
    app: FastAPI,
    client: AsyncClient,
    messager: FauxMessager,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    contenu = await contenu_valide(client, ca["reference"])
    await benevole(client, 11, [ca["reference"]])
    jour = date.fromisoformat(JOUR)

    # 10 h, rien de publié : rien ne part, et le jour n'est pas compté comme fait.
    assert await rappels.rappeler_le_matin(app.state.sessions, messager, jour) is None
    assert messager.messages == [] and "rappels.matin_envoyes" not in await journal(app)
    # La mission est lancée à la main un peu après : le passage suivant l'annonce, une fois.
    await plan(client, ca["reference"], [offre(contenu)])
    assert await rappels.rappeler_le_matin(app.state.sessions, messager, jour) is not None
    assert len(messager.messages) == 1
    assert await rappels.rappeler_le_matin(app.state.sessions, messager, jour) is None
    assert len(messager.messages) == 1

    # Passé 22 h, la mission ne prend plus de choix : elle n'est plus annoncée.
    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2026, 12, 1, 22, 0, tzinfo=UTC))
    async with app.state.sessions() as session:
        assert await rappels.messages_du_matin(session, jour) == []


async def test_l_annonce_du_matin_dit_l_heure_d_ouverture_et_se_tait_en_pause(
    app: FastAPI, client: AsyncClient, messager: FauxMessager
) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    contenu = await contenu_valide(client, ca["reference"])
    await benevole(client, 11, [ca["reference"]])
    # Il est midi (conftest.MIDI) : le plan ouvre à 18 h.
    await plan(client, ca["reference"], [offre(contenu)], ouvre_le=f"{JOUR}T18:00:00Z")
    async with app.state.sessions() as session:
        [(_, texte)] = await rappels.messages_du_matin(session, date.fromisoformat(JOUR))
    assert "à partir de 18:00" in texte

    ca = await ok(await client.get(f"{API}/campagnes/{ca['reference']}", headers=PROPRIETAIRE))
    await ok(
        await client.post(
            f"{API}/campagnes/{ca['reference']}/cycle",
            headers=PROPRIETAIRE,
            json={"cycle": "en_pause", "revision_attendue": ca["revision"]},
        )
    )
    async with app.state.sessions() as session:
        assert await rappels.messages_du_matin(session, date.fromisoformat(JOUR)) == []


async def test_le_messager_transmet_le_texte_court_a_comptes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Le texte SMS part avec les messages ; Comptes répond combien partiront par SMS."""
    recus: list[dict[str, Any]] = []

    def repondre(requete: httpx.Request) -> httpx.Response:
        recus.append(json.loads(requete.content))
        return httpx.Response(200, json={"relies": 1, "non_relies": 2, "par_sms": 2})

    vrai_client = httpx.AsyncClient
    monkeypatch.setattr(
        messager_module.httpx,
        "AsyncClient",
        lambda **options: vrai_client(transport=httpx.MockTransport(repondre), **options),
    )
    parametres = ParametresCampagnes(
        url_comptes="http://comptes:8000", cle_services=SecretStr("cle")
    )
    envoi = [(UUID(int=1), "Long message"), (UUID(int=2), "Long message")]
    bilan = await messager_module.MessagerComptes(parametres).ecrire(envoi, "Rappel court")
    assert (bilan.relies, bilan.non_relies, bilan.par_sms) == (1, 2, 2)
    assert recus[0]["texte_sms"] == "Rappel court"
    # Sans texte court, la clé n'est pas envoyée (Comptes plus ancien : rien ne change).
    await messager_module.MessagerComptes(parametres).ecrire(envoi)
    assert "texte_sms" not in recus[1]
