"""Ce qui se passe quand plusieurs personnes agissent en même temps, ou en nombre : un conflit se
dit clairement, une limite suit le compte et non la salle, une liste arrive page par page."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select, text

from campagnes import horloge
from campagnes.models import Affectation, DemandeAcces
from campagnes.routes import habilitations
from socle import uuid7

from .aides import (
    API,
    JOUR,
    PROPRIETAIRE,
    acces_donnes,
    benevole,
    campagne,
    compte,
    contenu_valide,
    corps_demande,
    demander,
    habiliter,
    lancer,
    nommer_editeur,
    offre,
    ok,
    plan,
)
from .conftest import MIDI

ESPACE = f"{API}/espace-benevole/digital"
LIEN = "https://www.facebook.com/awa/posts/777"


async def test_deux_envois_au_meme_instant_un_conflit_clair(
    app: FastAPI,
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """La même demande part deux fois (double appui, deux onglets) : la base n'en garde qu'une,
    et le second envoi reçoit un conflit lisible, pas une erreur interne."""
    awa = compte(10, "Awa Secrète")
    premiere = await demander(client, awa, nom="Awa Secrète")

    async def rien_vu(*_: Any, **__: Any) -> None:
        return None  # le second envoi a lu avant que le premier ne soit enregistré

    monkeypatch.setattr(habilitations, "_demande", rien_vu)
    corps = corps_demande(
        await ok(await client.get(f"{API}/demande", headers=awa)), nom="Awa Secrète"
    )
    with caplog.at_level(logging.WARNING, logger="socle.application"):
        second = await client.post(f"{API}/demande", json=corps, headers=awa)
    assert second.status_code == 409, second.text
    assert "Rechargez la page" in second.json()["detail"]
    # Le journal nomme la contrainte, jamais les valeurs envoyées.
    ecrit = " ".join(r.getMessage() for r in caplog.records)
    assert "uq_demandes_acces_compte_id" in ecrit
    assert "Awa" not in ecrit and "Lafiabougou" not in ecrit and str(UUID(int=10)) not in ecrit
    async with app.state.sessions() as session:
        demandes = list(await session.scalars(select(DemandeAcces)))
    assert [str(d.id) for d in demandes] == [premiere["id"]]
    # Une erreur de base ne recopie pas non plus les valeurs dans son message.
    assert app.state.moteur.sync_engine.hide_parameters is True


async def test_le_meme_lien_declare_par_deux_benevoles_au_meme_instant(
    app: FastAPI, client: AsyncClient
) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    contenu = await contenu_valide(client, ca["reference"])
    du_jour = await plan(client, ca["reference"], [offre(contenu)])
    awa, _ = await benevole(client, 20, [ca["reference"]])
    binta, _ = await benevole(
        client, 21, [ca["reference"]], prenom="Binta", telephone="76 00 00 21"
    )
    choix = {"plan_id": du_jour["id"], "offres": [du_jour["offres"][0]["id"]]}
    for entetes in (awa, binta):
        await ok(await client.post(f"{ESPACE}/choix", json=choix, headers=entetes), 201)

    async def mission(entetes: dict[str, str]) -> dict[str, Any]:
        espace = await ok(await client.get(ESPACE, headers=entetes))
        resultat: dict[str, Any] = espace["campagnes"][0]["missions"][0]
        return resultat

    d_awa, de_binta = await mission(awa), await mission(binta)
    # Awa a déclaré ce lien, mais sa transaction n'est pas encore terminée.
    async with app.state.sessions() as en_cours:
        campagne_id = await en_cours.scalar(
            select(Affectation.campagne_id).where(Affectation.id == UUID(d_awa["id"]))
        )
        await en_cours.execute(
            text(
                "INSERT INTO releves_digitaux (id, affectation_id, campagne_id, publie_le, "
                "observe_le, lien_publication, cle_publication, mesures, revision, statut, "
                "motif_revue, soumis_par, soumis_le) VALUES (:id, :mission, :campagne, :le, :le, "
                ":lien, 'facebook.com/awa/posts/777', '{\"vues\": 9}', 1, 'soumis', "
                "'a_verifier', :compte, :le)"
            ),
            {
                "id": uuid7(),
                "mission": UUID(d_awa["id"]),
                "campagne": campagne_id,
                "le": MIDI,
                "lien": LIEN,
                "compte": UUID(int=20),
            },
        )
        # Binta déclare le même lien : elle ne voit pas encore le relevé d'Awa.
        corps = {
            "affectation_id": de_binta["id"],
            "publie_le": f"{JOUR}T08:00:00Z",
            "observe_le": f"{JOUR}T10:00:00Z",
            "lien_publication": LIEN,
            "mesures": {"vues": 12},
            "revision_attendue": 0,
        }
        appel = asyncio.create_task(client.post(f"{ESPACE}/releves", json=corps, headers=binta))
        await asyncio.sleep(0.4)
        assert not appel.done()  # elle attend la fin de la transaction d'Awa
        await en_cours.commit()
    reponse = await appel
    assert reponse.status_code == 409, reponse.text
    assert "déjà déclarée" in reponse.json()["detail"]
    assert (await mission(binta))["releve"] is None


async def test_une_limite_suit_le_compte_pas_la_salle(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Toute une salle partage la même adresse : chacun a sa propre limite."""
    limite = habilitations.LIMITE_DEMANDES.dependency
    monkeypatch.setattr(limite, "nombre", 2)
    awa, binta = compte(10, "Awa"), compte(11, "Binta")
    premiere = await demander(client, awa)
    corps = corps_demande(
        await ok(await client.get(f"{API}/demande", headers=awa)),
        revision_attendue=premiere["revision"],
    )
    await ok(await client.post(f"{API}/demande", json=corps, headers=awa))
    trop = await client.post(f"{API}/demande", json=corps, headers=awa)
    assert trop.status_code == 429
    assert "ce compte" in trop.json()["detail"] and "10 minutes" in trop.json()["detail"]
    assert 0 < int(trop.headers["retry-after"]) <= 600
    # Binta, derrière la même adresse, n'est pas touchée.
    await demander(client, binta, nom="Binta Traoré")


async def test_les_demandes_se_lisent_dans_l_ordre_d_arrivee(client: AsyncClient) -> None:
    ca = await campagne(client)
    for numero, nom in ((10, "Awa"), (11, "Binta"), (12, "Cheick")):
        await demander(client, compte(numero, nom), "equipe", f"{nom} Diallo")
    url = f"{API}/admin/demandes"
    page = await ok(
        await client.get(url, headers=PROPRIETAIRE, params={"statut": "en_attente", "limite": 2})
    )
    assert [d["nom"] for d in page["demandes"]] == ["Awa Diallo", "Binta Diallo"]
    assert page["en_attente"] == 3 and page["suivant"] == page["demandes"][-1]["id"]
    suite = await ok(
        await client.get(
            url,
            headers=PROPRIETAIRE,
            params={"statut": "en_attente", "limite": 2, "apres": page["suivant"]},
        )
    )
    assert [d["nom"] for d in suite["demandes"]] == ["Cheick Diallo"] and suite["suivant"] is None
    trouve = await ok(await client.get(url, headers=PROPRIETAIRE, params={"q": "bint"}))
    assert [d["nom"] for d in trouve["demandes"]] == ["Binta Diallo"]
    assert (
        await client.get(url, headers=PROPRIETAIRE, params={"limite": 51})
    ).status_code == 422  # jamais plus de 50 lignes par réponse

    # Une fois décidées, les demandes se lisent de la plus récente à la plus ancienne.
    for demande in page["demandes"]:
        await ok(
            await client.post(
                f"{url}/{demande['id']}/decision",
                headers=PROPRIETAIRE,
                json={
                    "action": "approuver",
                    "revision_attendue": demande["revision"],
                    "habilitation": {"role": "direction", "campagnes": [ca["reference"]]},
                },
            )
        )
    decidees = await ok(await client.get(url, headers=PROPRIETAIRE, params={"statut": "approuvee"}))
    assert [d["nom"] for d in decidees["demandes"]] == ["Binta Diallo", "Awa Diallo"]
    assert decidees["en_attente"] == 1


async def test_les_acces_donnes_se_lisent_page_par_page(client: AsyncClient) -> None:
    ca = await campagne(client)
    await nommer_editeur(client)
    await habiliter(client, compte(30), "direction", toutes=True, nom="Direction")
    await habiliter(
        client, compte(31), "responsable_benevoles", campagnes=[ca["reference"]], nom="Mariam"
    )
    await benevole(client, 32, [ca["reference"]])
    url = f"{API}/admin/membres"
    page = await ok(await client.get(url, headers=PROPRIETAIRE, params={"limite": 2}))
    assert [m["nom"] for m in page["membres"]] == ["Direction", "Mariam"] and page["suivant"]
    suite = await ok(
        await client.get(url, headers=PROPRIETAIRE, params={"limite": 2, "apres": page["suivant"]})
    )
    assert [m["libelle_role"] for m in suite["membres"]] == ["Bénévole"]
    assert suite["suivant"] is None
    assert [m["nom"] for m in await acces_donnes(client, q="mari")] == ["Mariam"]
    assert [m["nom"] for m in await acces_donnes(client, role="benevole")] == ["Awa Diallo"]
    # Qui peut tenir l'annuaire : les accès actifs de coordination, et eux seuls.
    assert {m["nom"] for m in await acces_donnes(client, coordination=True)} == {
        "Direction",
        "Mariam",
    }


async def test_la_page_du_benevole_ne_grossit_pas_avec_la_campagne(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client, debut_le="2026-11-01"))
    contenu = await contenu_valide(client, ca["reference"])
    ancien = await plan(client, ca["reference"], [offre(contenu)], jour="2026-11-10")
    du_jour = await plan(client, ca["reference"], [offre(contenu)])
    awa, _ = await benevole(client, 20, [ca["reference"]])
    for plan_ in (ancien, du_jour):
        # Chaque offre se prend le jour de son plan (un jour passé ne se choisit plus).
        moment = datetime.fromisoformat(f"{plan_['jour']}T12:00:00+00:00")
        monkeypatch.setattr(horloge, "maintenant", lambda moment=moment: moment)
        await ok(
            await client.post(
                f"{ESPACE}/choix",
                headers=awa,
                json={"plan_id": plan_["id"], "offres": [plan_["offres"][0]["id"]]},
            ),
            201,
        )
    recent = await ok(await client.get(ESPACE, headers=awa))
    assert recent["plus_anciennes"] is True
    assert recent["depuis"] == str((MIDI - timedelta(days=7)).date())
    assert [m["jour"] for m in recent["campagnes"][0]["missions"]] == [JOUR]
    assert [p["jour"] for p in recent["campagnes"][0]["plans"]] == [JOUR]
    tout = await ok(await client.get(ESPACE, headers=awa, params={"tout": True}))
    assert tout["plus_anciennes"] is False and tout["depuis"] is None
    assert [m["jour"] for m in tout["campagnes"][0]["missions"]] == ["2026-11-10", JOUR]
