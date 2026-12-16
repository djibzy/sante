"""Le tableau du jour des coordinateurs : des nombres et des titres, pour toute la coordination."""

from datetime import UTC, datetime
from typing import Any

import pytest
from httpx import AsyncClient

from campagnes import horloge

from .aides import (
    API,
    PROPRIETAIRE,
    benevole,
    campagne,
    compte,
    contenu_valide,
    habiliter,
    lancer,
    nommer_editeur,
    offre,
    ok,
    plan,
)


async def test_le_tableau_du_jour(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    contenu = await contenu_valide(client, ref)
    awa, _ = await benevole(client, 11, [ref])
    await benevole(client, 12, [ref], prenom="Moussa", telephone="76 00 00 12")
    plan_ = await plan(client, ref, [offre(contenu)])
    # Demain, un plan programmé à 18 h.
    await plan(client, ref, [offre(contenu)], jour="2026-12-02", ouvre_le="2026-12-02T18:00:00Z")
    await ok(
        await client.post(
            f"{API}/espace-benevole/digital/choix",
            headers=awa,
            json={"plan_id": plan_["id"], "offres": [plan_["offres"][0]["id"]]},
        ),
        201,
    )

    lien = f"{API}/campagnes/{ref}/tableau-du-jour"
    tableau: dict[str, Any] = await ok(await client.get(lien, headers=PROPRIETAIRE))
    numerique = tableau["digital"]
    assert numerique["plan_du_jour"]["etat"] == "ouvert"
    # Sans heure choisie, le tableau dit l'heure à laquelle la mission ne prend plus de choix.
    assert numerique["plan_du_jour"]["ferme_le"] is None
    assert numerique["plan_du_jour"]["fermeture"].startswith("2026-12-01T22:00")
    assert [p["jour"] for p in numerique["programmes"]] == ["2026-12-02"]
    assert numerique["programmes"][0]["fermeture"].startswith("2026-12-02T22:00")
    assert numerique["prises_aujourdhui"] == 1 and numerique["declarees_aujourdhui"] == 0
    assert numerique["preuves_manquantes"] == 1  # le jour même, la preuve est attendue
    assert "2026-12-03" in numerique["jours_sans_plan"]
    assert "2026-12-01" not in numerique["jours_sans_plan"]
    assert tableau["benevoles"]["habilites"] == 2
    assert tableau["terrain"]["activites"][0]["titre"] == "Causerie au lycée"

    # Le lendemain : la publication d'Awa est passée sans preuve, elle est à relancer.
    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2026, 12, 2, 9, 0, tzinfo=UTC))
    tableau = await ok(await client.get(lien, headers=PROPRIETAIRE))
    assert tableau["benevoles"]["a_relancer"] == 1
    assert tableau["digital"]["benevoles_sans_preuve"] == 1
    assert tableau["digital"]["plan_du_jour"]["etat"] == "programme"

    # Le responsable des bénévoles le voit ; un bénévole, non.
    mariam = compte(3, "Mariam")
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[ref])
    assert (await client.get(lien, headers=mariam)).status_code == 200
    assert (await client.get(lien, headers=awa)).status_code == 403
