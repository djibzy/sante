"""Raccourcis : demandes ouvertes, professionnelle vérifiée, annonce."""

import json
from io import BytesIO
from typing import Any

from httpx import AsyncClient, Response
from PIL import Image

from .conftest import jeton

GESTION = jeton(["professionnels:admin"], nom="Gestion")
MODERATRICE = jeton(["professionnels:moderateur"], nom="Dr Awa Traoré")
FICHE = {
    "metier": "infirmier", "lieu_travail": "CSCom de Banconi", "ville": "Bamako",
    "service": "Maternité", "numero_ordre": "ML-1234", "alertes_emploi": True,
}  # fmt: skip


def photo(couleur: str = "white", format_: str = "JPEG", **options: Any) -> bytes:
    sortie = BytesIO()
    Image.new("RGB", (320, 240), couleur).save(sortie, format_, **options)
    return sortie.getvalue()


async def envoyer(
    client: AsyncClient,
    chemin: str,
    corps: dict[str, Any] | None = None,
    entetes: dict[str, str] = GESTION,
    attendu: int = 200,
    methode: str = "POST",
) -> Any:
    reponse = await client.request(methode, f"/api/v1{chemin}", json=corps, headers=entetes)
    assert reponse.status_code == attendu, reponse.text
    return reponse.json() if reponse.content else None


async def lire(
    client: AsyncClient, chemin: str, entetes: dict[str, str], attendu: int = 200
) -> Any:
    return await envoyer(client, chemin, None, entetes, attendu, "GET")


async def ouvrir(client: AsyncClient, **autres: Any) -> None:
    corps = {"depots_ouverts": True, "responsable": "Yasal Santé", "contact": "76 00 00 00",
             "lien_telegram": "https://t.me/+Prive", **autres}  # fmt: skip
    await envoyer(client, "/equipe/reglages", corps, methode="PUT")


async def demander(
    client: AsyncClient,
    entetes: dict[str, str],
    photos: list[bytes] | None = None,
    accepte: bool = True,
    **autres: Any,
) -> Response:
    return await client.post(
        "/api/v1/demande",
        data={"donnees": json.dumps({**FICHE, **autres}), "accepte_notice": str(accepte).lower()},
        files=[("photos", ("d.jpg", p, "image/jpeg")) for p in photos or [photo()]],
        headers=entetes,
    )


async def en_attente(client: AsyncClient) -> dict[str, Any]:
    demandes = await lire(client, "/equipe/demandes", MODERATRICE)
    chemin = f"/equipe/demandes/{demandes[-1]['id']}"
    derniere: dict[str, Any] = await lire(client, chemin, MODERATRICE)
    return derniere


async def ouvrir_photos(
    client: AsyncClient, profil_id: str, entetes: dict[str, str] = MODERATRICE
) -> None:
    chemin = f"/equipe/demandes/{profil_id}"
    for photo_id in (await lire(client, chemin, entetes))["photos"]:
        lue = await client.get(f"/api/v1{chemin}/photos/{photo_id}", headers=entetes)
        assert lue.status_code == 200, lue.text


async def decider(client: AsyncClient, profil_id: str, statut: str, attendu: int = 200) -> Any:
    """Comme à l'écran : la photo s'ouvre avant de valider."""
    if statut == "valide":
        await ouvrir_photos(client, profil_id)
    corps = {"statut": statut, "motif": "" if statut == "valide" else "Photo floue"}
    return await envoyer(
        client, f"/equipe/demandes/{profil_id}/decision", corps, MODERATRICE, attendu
    )


async def verifiee(
    client: AsyncClient, nom: str = "Awa Diallo", **autres: Any
) -> tuple[dict[str, str], str]:
    """Une professionnelle vérifiée : son en-tête et l'identifiant de sa fiche."""
    entetes = jeton(nom=nom)
    reponse = await demander(client, entetes, **autres)
    assert reponse.status_code == 201, reponse.text
    demande = await en_attente(client)
    assert demande["nom"] == nom
    await decider(client, demande["id"], "valide")
    return entetes, demande["id"]


def annonce(**autres: Any) -> dict[str, Any]:
    return {
        "type": "emploi",
        "titre": "Infirmière de nuit",
        "structure": "Clinique d'essai",
        "lieu": "Bamako",
        "description": "Service de médecine, douze lits.",
        "contact": "70 00 00 00",
        "contrat": "CDD de 6 mois",
        "date_limite": "2027-01-20",
        **autres,
    }
