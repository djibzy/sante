"""Preuves des bénévoles : la capture d'écran jointe au relevé, le rappel des preuves manquantes,
et le contenu remis avec la mission (texte, mots-clés, vidéo)."""

from datetime import UTC, date, datetime
from io import BytesIO
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image

from campagnes import fichiers as depot
from campagnes import horloge, rappels
from campagnes.entretien import ramasser_les_fichiers
from campagnes.messager import Bilan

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

ESPACE = f"{API}/espace-benevole/digital"
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def _png(couleur: tuple[int, int, int] = (23, 122, 74)) -> bytes:
    sortie = BytesIO()
    Image.new("RGB", (300, 600), couleur).save(sortie, "PNG")
    return sortie.getvalue()


async def _prendre(client: AsyncClient, entetes: dict[str, str], plan_: dict[str, Any]) -> Any:
    await ok(
        await client.post(
            f"{ESPACE}/choix",
            headers=entetes,
            json={"plan_id": plan_["id"], "offres": [plan_["offres"][0]["id"]]},
        ),
        201,
    )
    espace = await ok(await client.get(ESPACE, headers=entetes))
    return [m for c in espace["campagnes"] for m in c["missions"]][0]


async def _declarer(client: AsyncClient, entetes: dict[str, str], mission: Any) -> Any:
    return await ok(
        await client.post(
            f"{ESPACE}/releves",
            headers=entetes,
            json={
                "affectation_id": mission["id"],
                "publie_le": f"{JOUR}T08:00:00Z",
                "observe_le": f"{JOUR}T10:00:00Z",
                "lien_publication": "https://www.facebook.com/awa/posts/1",
                "mesures": {"vues": 50},
                "revision_attendue": 0,
            },
        )
    )


async def _capturer(
    client: AsyncClient, entetes: dict[str, str], releve: Any, octets: bytes
) -> Any:
    return await client.post(
        f"{ESPACE}/releves/{releve['id']}/capture",
        headers=entetes,
        files={"fichier": ("ecran.png", octets, "application/octet-stream")},
    )


async def _decor(client: AsyncClient) -> tuple[dict[str, Any], dict[str, Any]]:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    contenu = await contenu_valide(client, ca["reference"])
    return ca, await plan(client, ca["reference"], [offre(contenu)])


async def test_la_capture_jointe_au_releve(app: FastAPI, client: AsyncClient) -> None:
    ca, plan_ = await _decor(client)
    awa, _ = await benevole(client, 11, [ca["reference"]])
    moussa, _ = await benevole(
        client, 12, [ca["reference"]], prenom="Moussa", telephone="76 00 00 12"
    )
    releve = await _declarer(client, awa, await _prendre(client, awa, plan_))
    assert releve["capture"] is False

    refus = await _capturer(client, awa, releve, PDF)
    assert refus.status_code == 422 and "image" in refus.json()["detail"]
    assert (await _capturer(client, moussa, releve, _png())).status_code == 404
    jointe = await ok(await _capturer(client, awa, releve, _png()))
    assert jointe["capture"] is True and jointe["statut"] == "soumis"

    # Lue par le bénévole lui-même et par le pilotage ; jamais par un autre bénévole.
    lien = f"{API}/releves-digitaux/{releve['id']}/capture"
    vue = await client.get(lien, headers=PROPRIETAIRE)
    assert vue.status_code == 200 and vue.headers["content-type"] == "image/png"
    assert "no-store" in vue.headers["cache-control"]
    assert (await client.get(lien, headers=awa)).status_code == 200
    assert (await client.get(lien, headers=moussa)).status_code == 404
    mariam = compte(3, "Mariam")
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[ca["reference"]])
    assert (await client.get(lien, headers=mariam)).status_code == 403
    pages = await ok(
        await client.get(f"{API}/campagnes/{ca['reference']}/digital/releves", headers=PROPRIETAIRE)
    )
    assert pages["releves"][0]["capture"] is True

    # Une nouvelle capture remplace l'ancienne : l'entretien retire l'image que rien ne cite.
    dossier = depot.dossier(app.state.parametres)
    avant = {p.name for p in dossier.rglob("*.png")}
    await ok(await _capturer(client, awa, releve, _png((200, 30, 30))))
    assert len({p.name for p in dossier.rglob("*.png")}) == 2
    assert await ramasser_les_fichiers(app.state.sessions, dossier) == 1
    restants = {p.name for p in dossier.rglob("*.png")}
    assert len(restants) == 1 and not restants & avant
    assert (await client.get(lien, headers=PROPRIETAIRE)).status_code == 200


class FauxMessager:
    def __init__(self) -> None:
        self.messages: list[tuple[Any, str]] = []
        self.sms: list[str | None] = []

    async def ecrire(self, messages: list[tuple[Any, str]], texte_sms: str | None = None) -> Bilan:
        self.messages.extend(messages)
        self.sms.append(texte_sms)
        return Bilan(relies=len(messages), non_relies=0)


async def test_rappel_des_preuves_manquantes(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ca, plan_ = await _decor(client)
    awa, _ = await benevole(client, 11, [ca["reference"]])
    moussa, _ = await benevole(
        client, 12, [ca["reference"]], prenom="Moussa", telephone="76 00 00 12"
    )
    await _declarer(client, awa, await _prendre(client, awa, plan_))
    await _prendre(client, moussa, plan_)

    # Le soir de la mission : les rapports restent ouverts jusqu'au lendemain 10 h.
    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2026, 12, 1, 18, 5, tzinfo=UTC))
    messager = FauxMessager()
    soir = date(2026, 12, 1)
    bilan = await rappels.rappeler_les_preuves(
        app.state.sessions, messager, soir, "https://campagnes.exemple.ml"
    )
    assert bilan is not None
    [(compte_id, texte)] = messager.messages  # Awa a déclaré : seul Moussa est relancé
    assert compte_id == UUID(int=12)
    assert "Il manque la preuve" in texte and "aujourd'hui" in texte
    assert "https://campagnes.exemple.ml/benevole/aujourdhui" in texte and "capture" in texte
    assert await rappels.rappeler_les_preuves(app.state.sessions, messager, soir) is None
    # Le lendemain soir, les rapports sont fermés depuis 10 h : la preuve ne passerait plus,
    # elle n'est plus réclamée. La relance passe par le référent, qui peut les rouvrir.
    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2026, 12, 2, 18, 5, tzinfo=UTC))
    async with app.state.sessions() as session:
        assert await rappels.messages_des_preuves(session, date(2026, 12, 2)) == []
    corps = {
        "jour": JOUR,
        "statut": "publie",
        "offres": [
            {
                cle: o[cle]
                for cle in (
                    "id",
                    "titre",
                    "reseau",
                    "format",
                    "consignes",
                    "contenu_id",
                    "contenu_version",
                )
            }
            for o in plan_["offres"]
        ],
        "rapports_jusquau": "2026-12-03T10:00:00Z",
        "revision_attendue": plan_["revision"],
    }
    await ok(
        await client.put(f"{API}/plans-digitaux/{plan_['id']}", json=corps, headers=PROPRIETAIRE)
    )
    async with app.state.sessions() as session:
        [(compte_id, texte)] = await rappels.messages_des_preuves(session, date(2026, 12, 2))
    assert compte_id == UUID(int=12) and "mardi 1 décembre" in texte


async def test_le_contenu_remis_avec_la_mission(client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    contenu = await contenu_valide(client, ref, mots_cles="#ParlonsVIH #Bamako")
    assert contenu["mots_cles"] == "#ParlonsVIH #Bamako"
    video = await ok(
        await client.post(
            f"{API}/campagnes/{ref}/fichiers",
            headers=PROPRIETAIRE,
            files={"fichier": ("clip.png", _png(), "application/octet-stream")},
            data={
                "atteste": "true",
                "contenu_id": contenu["id"],
                "pour_benevoles": "true",
                "categorie": "support",
            },
        ),
        201,
    )
    awa, _ = await benevole(client, 11, [ref])
    # Le fichier fait partie de la version du contenu : elle se valide de nouveau.
    [contenu] = await ok(await client.get(f"{API}/campagnes/{ref}/contenus", headers=PROPRIETAIRE))
    contenu = await ok(
        await client.post(
            f"{API}/contenus/{contenu['id']}/validation",
            headers=PROPRIETAIRE,
            json={
                "valide_direction": True,
                "valide_medical": True,
                "relecteur": "Dr Keïta",
                "reference": "Validation du clip",
                "revision_attendue": contenu["revision"],
            },
        )
    )
    await plan(client, ref, [offre(contenu)])
    espace = await ok(await client.get(ESPACE, headers=awa))
    [proposee] = espace["campagnes"][0]["plans"][0]["offres"]
    assert proposee["mots_cles"] == "#ParlonsVIH #Bamako"
    assert [s["id"] for s in proposee["supports"]] == [video["id"]]

    # Changer les mots-clés crée une version à valider de nouveau.
    modifie = await ok(
        await client.patch(
            f"{API}/contenus/{contenu['id']}",
            headers=PROPRIETAIRE,
            json={
                "titre": contenu["titre"],
                "format": contenu["format"],
                "canal": contenu["canal"],
                "texte_publication": contenu["texte_publication"],
                "mots_cles": "#Autre",
                "revision_attendue": contenu["revision"],
            },
        )
    )
    assert modifie["version"] == contenu["version"] + 1 and modifie["approuve"] is False
