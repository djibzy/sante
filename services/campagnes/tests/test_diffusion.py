"""Un texte est « publié » quand sa mission s'est ouverte aux bénévoles : le bilan, les
indicateurs et le tableau du jour le comptent sans que personne ait à le marquer. Programmé pour
plus tard, il ne se montre pas avant l'heure."""

from datetime import UTC, datetime
from io import BytesIO
from typing import Any

import pytest
from httpx import AsyncClient
from PIL import Image

from campagnes import horloge

from .aides import (
    API,
    JOUR,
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


def _il_est(monkeypatch: pytest.MonkeyPatch, jour: int, heure: int = 12) -> None:
    instant = datetime(2026, 12, jour, heure, 0, tzinfo=UTC)
    monkeypatch.setattr(horloge, "maintenant", lambda: instant)


async def _lire(client: AsyncClient, chemin: str, entetes: dict[str, str] = PROPRIETAIRE) -> Any:
    return await ok(await client.get(f"{API}{chemin}", headers=entetes))


async def _titres(client: AsyncClient, entetes: dict[str, str]) -> set[str]:
    vue = await _lire(client, "/bibliotheque", entetes)
    return {e["titre"] for ca in vue["campagnes"] for ch in ca["chaines"] for e in ch["elements"]}


async def test_une_mission_ouverte_publie_son_texte(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ref = (await lancer(client, await campagne(client)))["reference"]
    bilan = f"/campagnes/{ref}/bilan"
    # Prévu hier : en retard tant qu'aucune mission ne l'a porté.
    ouvert = await contenu_valide(client, ref, titre="Ouvert", prevu_le="2026-11-30")
    programme = await contenu_valide(client, ref, titre="Programmé")
    await contenu_valide(client, ref, titre="Sans mission")
    assert (await _lire(client, bilan))["contenus"]["publies"] == 0
    assert (await _lire(client, f"/campagnes/{ref}/pilotage"))["contenus"]["en_retard"] == 1

    # Deux réseaux, un seul texte ; et une mission qui n'ouvre que le 9, en deuxième semaine.
    await plan(client, ref, [offre(ouvert), offre(ouvert, "tiktok", "video")])
    await plan(client, ref, [offre(programme)], jour="2026-12-09", ouvre_le="2026-12-09T10:00:00Z")
    assert (await _lire(client, bilan))["contenus"] == {"nombre": 3, "prets": 0, "publies": 1}
    assert (await _lire(client, f"/campagnes/{ref}/pilotage"))["contenus"]["en_retard"] == 0

    par_titre = {c["titre"]: c for c in await _lire(client, f"/campagnes/{ref}/contenus")}
    assert par_titre["Ouvert"]["diffuse_le"] == JOUR
    assert par_titre["Ouvert"]["libelle_statut"] == "Publié"
    assert par_titre["Programmé"]["diffuse_le"] is None

    indicateur = {
        "code": "R1", "libelle": "Contenus publiés", "niveau": "realisations",
        "calcul": "contenus_publies",
    }  # fmt: skip
    await ok(
        await client.post(
            f"{API}/campagnes/{ref}/indicateurs", json=indicateur, headers=PROPRIETAIRE
        ),
        201,
    )
    _il_est(monkeypatch, 9)
    assert (await _lire(client, bilan))["contenus"]["publies"] == 2
    (ligne,) = (await _lire(client, f"/campagnes/{ref}/indicateurs"))["indicateurs"]
    assert ligne["total"]["affichage"] == "2"
    assert {k: v["affichage"] for k, v in ligne["valeurs"].items()} == {"1": "1", "2": "1"}


async def test_un_texte_programme_ne_se_voit_pas_avant_l_heure(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await nommer_editeur(client)
    ca = await campagne(client, portail_partenaire=True)
    ref = (await lancer(client, ca))["reference"]
    awa, _ = await benevole(client, 10, [ref])
    centre = await ok(
        await client.post(f"{API}/structures", json={"nom": "Centre"}, headers=PROPRIETAIRE), 201
    )
    partenaire = compte(40, "Centre")
    await habiliter(client, partenaire, "partenaire", campagnes=[ref], structure_id=centre["id"])

    cree = await contenu_valide(client, ref, titre="La surprise de demain")
    image = BytesIO()
    Image.new("RGB", (1080, 1080), (30, 30, 200)).save(image, "PNG")
    fichier = await ok(
        await client.post(
            f"{API}/campagnes/{ref}/fichiers",
            headers=PROPRIETAIRE,
            files={"fichier": ("surprise.png", image.getvalue(), "image/png")},
            data={
                "atteste": "true", "categorie": "support", "contenu_id": cree["id"],
                "pour_benevoles": "true", "pour_partenaires": "true",
            },
        ),
        201,
    )  # fmt: skip
    # Le fichier a créé une version : elle se valide de nouveau.
    courant = (await _lire(client, f"/campagnes/{ref}/contenus"))[0]
    valide = await ok(
        await client.post(
            f"{API}/contenus/{cree['id']}/validation",
            headers=PROPRIETAIRE,
            json={
                "valide_direction": True, "valide_medical": True, "relecteur": "Dr Keïta",
                "reference": "Validation", "revision_attendue": courant["revision"],
            },
        )
    )  # fmt: skip
    adresse = f"{API}/fichiers/{fichier['id']}"
    await plan(client, ref, [offre(valide)], jour="2026-12-02", ouvre_le="2026-12-02T10:00:00Z")

    async def ce_que_voit(entetes: dict[str, str]) -> tuple[bool, int]:
        return (
            "La surprise de demain" in await _titres(client, entetes),
            (await client.get(adresse, headers=entetes)).status_code,
        )

    async def fichiers_remis() -> list[int]:
        supports = await _lire(client, "/espace-benevole/fichiers", awa)
        espace = await _lire(client, "/espace-partenaire", partenaire)
        return [len(supports["campagnes"][0]["fichiers"]), len(espace["campagnes"][0]["fichiers"])]

    assert await ce_que_voit(PROPRIETAIRE) == (True, 200)
    assert await ce_que_voit(awa) == (False, 404)
    assert await ce_que_voit(partenaire) == (False, 404)
    assert await fichiers_remis() == [0, 0]

    _il_est(monkeypatch, 2)
    assert await ce_que_voit(awa) == (True, 200)
    assert await ce_que_voit(partenaire) == (True, 200)
    assert await fichiers_remis() == [1, 1]
