"""Les rappels du bénévole dans l'application, et l'alarme de ses missions dans son agenda."""

from datetime import UTC, datetime
from typing import Any

import pytest
from httpx import AsyncClient

from campagnes import horloge

from .aides import (
    API,
    JOUR,
    PROPRIETAIRE,
    activite,
    benevole,
    campagne,
    contenu_valide,
    lancer,
    mission,
    nommer_editeur,
    offre,
    ok,
    plan,
)

RAPPELS = f"{API}/espace-benevole/rappels"


async def test_mes_rappels_et_l_alarme(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    contenu = await contenu_valide(client, ref)
    awa, fiche = await benevole(client, 11, [ref])
    # Demain, une causerie à 9 h ; aujourd'hui (midi), des publications qui ouvrent à 18 h.
    seance = await activite(client, ref, jour="2026-12-02", lieu="Lycée de Lafiabougou")
    terrain = await mission(client, ref, fiche, seance, heure_debut="09:00", heure_fin="11:00")
    plan_ = await plan(client, ref, [offre(contenu)], ouvre_le=f"{JOUR}T18:00:00Z")

    vue: dict[str, Any] = await ok(await client.get(RAPPELS, headers=awa))
    titres = [r["titre"] for r in vue["rappels"]]
    assert "Les publications du jour ouvrent à 18:00" in titres
    assert "Demain à 09:00 : Accueil des participants" in titres
    assert vue["nombre"] == 2

    # À 19 h, le plan est ouvert ; une fois la publication prise, la preuve est attendue.
    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2026, 12, 1, 19, 0, tzinfo=UTC))
    vue = await ok(await client.get(RAPPELS, headers=awa))
    assert "Les publications du jour sont prêtes jusqu'à 22:00" in [
        r["titre"] for r in vue["rappels"]
    ]
    await ok(
        await client.post(
            f"{API}/espace-benevole/digital/choix",
            headers=awa,
            json={"plan_id": plan_["id"], "offres": [plan_["offres"][0]["id"]]},
        ),
        201,
    )
    vue = await ok(await client.get(RAPPELS, headers=awa))
    natures = [r["nature"] for r in vue["rappels"]]
    assert natures.count("preuve") == 1 and "publication" not in natures
    # La preuve est attendue jusqu'au lendemain 10 h, et le rappel le dit.
    [preuve] = [r for r in vue["rappels"] if r["nature"] == "preuve"]
    assert preuve["titre"] == (
        "Envoyez la preuve de votre publication (aujourd'hui), avant demain 10:00"
    )
    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2026, 12, 2, 9, 0, tzinfo=UTC))
    vue = await ok(await client.get(RAPPELS, headers=awa))
    [preuve] = [r for r in vue["rappels"] if r["nature"] == "preuve"]
    assert preuve["titre"] == "Envoyez la preuve de votre publication (le 01/12), avant 10:00"
    # Passé 10 h, les rapports sont fermés : la preuve n'est plus réclamée.
    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2026, 12, 2, 10, 5, tzinfo=UTC))
    vue = await ok(await client.get(RAPPELS, headers=awa))
    assert "preuve" not in [r["nature"] for r in vue["rappels"]]
    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2026, 12, 1, 19, 0, tzinfo=UTC))

    # L'alarme : un fichier d'agenda pour la mission, avec son lieu et l'alarme demandée.
    ics = await client.get(
        f"{API}/espace-benevole/missions/{terrain['id']}/agenda.ics?avant=30", headers=awa
    )
    assert ics.status_code == 200 and ics.headers["content-type"].startswith("text/calendar")
    texte = ics.text
    assert "DTSTART:20261202T090000Z" in texte and "DTEND:20261202T110000Z" in texte
    assert "TRIGGER:-PT30M" in texte and "LOCATION:Lycée de Lafiabougou" in texte
    assert "SUMMARY:Accueil des participants" in texte
    refus = await client.get(
        f"{API}/espace-benevole/missions/{terrain['id']}/agenda.ics?avant=7", headers=awa
    )
    assert refus.status_code == 422
    autre, _ = await benevole(client, 12, [ref], prenom="Moussa", telephone="76 00 00 12")
    cachee = await client.get(
        f"{API}/espace-benevole/missions/{terrain['id']}/agenda.ics", headers=autre
    )
    assert cachee.status_code == 404

    # Une campagne en pause ne rappelle rien.
    ca = await ok(await client.get(f"{API}/campagnes/{ref}", headers=PROPRIETAIRE))
    await ok(
        await client.post(
            f"{API}/campagnes/{ref}/cycle",
            headers=PROPRIETAIRE,
            json={"cycle": "en_pause", "revision_attendue": ca["revision"]},
        )
    )
    assert (await ok(await client.get(RAPPELS, headers=awa)))["nombre"] == 0
