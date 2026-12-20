"""Mon parcours : l'historique de mes missions et ma progression, calculés à chaque lecture ; rien
des autres bénévoles."""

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

PARCOURS = f"{API}/espace-benevole/parcours"


async def _presences(client: AsyncClient, seance: dict[str, Any], *notees: Any) -> None:
    corps = [{"id": m["id"], "revision_attendue": m["revision"], "presence": p} for m, p in notees]
    await ok(
        await client.post(
            f"{API}/activites/{seance['id']}/presences",
            json={"presences": corps},
            headers=PROPRIETAIRE,
        )
    )


async def _choisir(client: AsyncClient, entetes: dict[str, str], plan_: Any) -> None:
    await ok(
        await client.post(
            f"{API}/espace-benevole/digital/choix",
            headers=entetes,
            json={"plan_id": plan_["id"], "offres": [plan_["offres"][0]["id"]]},
        ),
        201,
    )


async def test_historique_et_progression_du_benevole(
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

    # Sans mission : niveau « Nouveau », historique vide.
    vide = await ok(await client.get(PARCOURS, headers=awa_h))
    assert vide["historique"] == [] and vide["points_cumules"] == 0
    assert vide["campagnes"][0]["niveau"] == "nouveau"
    assert vide["campagnes"][0]["prochain_niveau"] == {"libelle": "Débutant", "points_manquants": 1}

    seance = await activite(client, ref, titre="Causerie")
    m_awa = await mission(client, ref, awa, seance)
    m_moussa = await mission(client, ref, moussa, seance)
    await _presences(client, seance, (m_awa, "present"), (m_moussa, "absent"))
    plan_ = await plan(client, ref, [offre(contenu)])
    await _choisir(client, awa_h, plan_)
    await _choisir(client, moussa_h, plan_)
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

    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2026, 12, 2, 9, 0, tzinfo=UTC))
    vue = await ok(await client.get(PARCOURS, headers=awa_h))
    [prog] = vue["campagnes"]
    assert prog["reference"] == ref and prog["libelle_niveau"] == "Débutant"
    assert prog["points"] == 4 and vue["points_cumules"] == 4
    assert prog["prochain_niveau"] == {"libelle": "Actif", "points_manquants": 2}
    assert prog["presences"] == 1 and prog["preuves"] == 1 and prog["fiabilite"] == 100
    assert prog["derniere_activite"] == JOUR
    assert {(h["genre"], h["resultat"], h["points"]) for h in vue["historique"]} == {
        ("terrain", "present", 3),
        ("digitale", "a_relire", 1),
    }
    assert {h["libelle_genre"] for h in vue["historique"]} == {
        "Activité de terrain",
        "Publication · Facebook",
    }
    assert [n["libelle"] for n in vue["niveaux"]] == ["Débutant", "Actif", "Pilier"]
    assert not vue["historique_tronque"]
    # Rien de Moussa dans le parcours d'Awa : ni son nom, ni ses missions.
    assert "Moussa" not in str(vue) and m_moussa["id"] not in str(vue)

    autre = await ok(await client.get(PARCOURS, headers=moussa_h))
    assert autre["campagnes"][0]["points"] == 0
    assert autre["campagnes"][0]["libelle_niveau"] == "À démarrer"
    assert {h["resultat"] for h in autre["historique"]} == {"absent", "sans_preuve"}
    assert sum(h["points"] for h in autre["historique"]) == -3

    # Sans accès de bénévole, pas de parcours.
    refus = await client.get(PARCOURS, headers=PROPRIETAIRE)
    assert refus.status_code == 403
