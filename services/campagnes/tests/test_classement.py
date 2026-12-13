"""Le classement des bénévoles : un niveau calculé à partir des missions et des relevés, jamais
enregistré sur la fiche ; qui relancer ; qui le voit."""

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


async def _presences(client: AsyncClient, seance: dict[str, Any], *notees: Any) -> None:
    corps = [{"id": m["id"], "revision_attendue": m["revision"], "presence": p} for m, p in notees]
    await ok(
        await client.post(
            f"{API}/activites/{seance['id']}/presences",
            json={"presences": corps},
            headers=PROPRIETAIRE,
        )
    )


async def test_classement_par_niveau_et_relances(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    contenu = await contenu_valide(client, ref)
    awa_h, awa = await benevole(client, 11, [ref])
    moussa_h, moussa = await benevole(
        client, 12, [ref], prenom="Moussa", nom="Traoré", telephone="76 00 00 12"
    )
    _, fanta = await benevole(
        client, 13, [ref], prenom="Fanta", nom="Koné", telephone="76 00 00 13", zone="Hamdallaye"
    )

    # Le 1er décembre : deux missions de terrain, une publication prise par chacun.
    seance = await activite(client, ref, titre="Causerie")
    m_awa = await mission(client, ref, awa, seance)
    m_moussa = await mission(client, ref, moussa, seance)
    await _presences(client, seance, (m_awa, "present"), (m_moussa, "absent"))
    plan_ = await plan(client, ref, [offre(contenu)])
    for entetes in (awa_h, moussa_h):
        await ok(
            await client.post(
                f"{API}/espace-benevole/digital/choix",
                headers=entetes,
                json={"plan_id": plan_["id"], "offres": [plan_["offres"][0]["id"]]},
            ),
            201,
        )
    [mission_awa] = [
        m
        for c in (await ok(await client.get(f"{API}/espace-benevole/digital", headers=awa_h)))[
            "campagnes"
        ]
        for m in c["missions"]
    ]
    await ok(
        await client.post(
            f"{API}/espace-benevole/digital/releves",
            headers=awa_h,
            json={
                "affectation_id": mission_awa["id"],
                "publie_le": f"{JOUR}T08:00:00Z",
                "observe_le": f"{JOUR}T10:00:00Z",
                "lien_publication": "https://www.facebook.com/awa/posts/1",
                "mesures": {"vues": 50},
                "revision_attendue": 0,
            },
        )
    )

    # Le lendemain : la publication de Moussa est passée sans preuve.
    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2026, 12, 2, 9, 0, tzinfo=UTC))
    vue = await ok(await client.get(f"{API}/campagnes/{ref}/classement", headers=PROPRIETAIRE))
    lignes = {b["prenom"]: b for b in vue["benevoles"]}
    assert [b["prenom"] for b in vue["benevoles"]] == ["Awa", "Fanta", "Moussa"]
    assert lignes["Awa"]["points"] == 4 and lignes["Awa"]["libelle_niveau"] == "Débutant"
    assert lignes["Awa"]["fiabilite"] == 100 and lignes["Awa"]["a_relancer"] == []
    assert lignes["Awa"]["derniere_activite"] == JOUR
    assert lignes["Fanta"]["niveau"] == "nouveau" and lignes["Fanta"]["fiabilite"] is None
    assert lignes["Moussa"]["points"] == 0 and lignes["Moussa"]["niveau"] == "a_demarrer"
    assert lignes["Moussa"]["a_relancer"] == [
        "1 publication sans preuve",
        "0 % des missions tenues",
    ]
    assert vue["a_relancer"] == 1
    assert {r["niveau"]: r["nombre"] for r in vue["repartition"]}["debutant"] == 1
    assert "niveau" not in (
        await ok(await client.get(f"{API}/profils/{awa['id']}", headers=PROPRIETAIRE))
    )

    relancer = await ok(
        await client.get(f"{API}/campagnes/{ref}/classement?tri=relancer", headers=PROPRIETAIRE)
    )
    assert relancer["benevoles"][0]["prenom"] == "Moussa"
    terrain = await ok(
        await client.get(f"{API}/campagnes/{ref}/classement?activite=terrain", headers=PROPRIETAIRE)
    )
    assert {b["prenom"]: b["points"] for b in terrain["benevoles"]}["Awa"] == 3
    zone = await ok(
        await client.get(f"{API}/campagnes/{ref}/classement?q=hamdal", headers=PROPRIETAIRE)
    )
    assert [b["prenom"] for b in zone["benevoles"]] == ["Fanta"]

    # Un bénévole ne voit pas le classement.
    refus = await client.get(f"{API}/campagnes/{ref}/classement", headers=awa_h)
    assert refus.status_code == 403
    assert fanta["id"]
