"""La page d'accueil que l'équipe compose : ce que tout le monde lit, et les images publiques."""

from io import BytesIO
from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image

from .aides import API, PROPRIETAIRE, campagne, compte, habiliter, journal, ok

AFFICHES = f"{API}/admin/affiches"
CORPS = {"genre": "publication", "titre": "Journée de dépistage", "lien": "/missions"}


def _photo(cote: int = 2400) -> bytes:
    sortie = BytesIO()
    exif = Image.Exif()
    exif[0x010E] = "chez Awa"
    Image.new("RGB", (cote, cote // 2), "#1b6b45").save(sortie, "JPEG", exif=exif)
    return sortie.getvalue()


async def _publier(client: AsyncClient, **autres: Any) -> dict[str, Any]:
    resultat: dict[str, Any] = await ok(
        await client.post(AFFICHES, headers=PROPRIETAIRE, json={**CORPS, **autres}), 201
    )
    return resultat


async def _titres(client: AsyncClient) -> list[str]:
    return [a["titre"] for a in await ok(await client.get(f"{API}/accueil"))]


async def test_l_accueil_montre_ce_qui_est_publie(client: AsyncClient, app: FastAPI) -> None:
    affiche = await _publier(client)
    await _publier(client, titre="Cachée", visible=False)
    await _publier(client, titre="Demain", debut_le="2026-12-02")
    await _publier(client, titre="Finie", debut_le="2026-11-01", jusqu_au="2026-11-30")
    assert await _titres(client) == ["Journée de dépistage"]
    assert len(await ok(await client.get(AFFICHES, headers=PROPRIETAIRE))) == 4

    url = f"{AFFICHES}/{affiche['id']}"
    corps = {**CORPS, "titre": "Dépistage gratuit", "revision_attendue": affiche["revision"]}
    await ok(await client.patch(url, headers=PROPRIETAIRE, json=corps))
    await ok(await client.patch(url, headers=PROPRIETAIRE, json=corps), 409)
    assert await _titres(client) == ["Dépistage gratuit"]
    assert (await client.delete(url, headers=PROPRIETAIRE)).status_code == 204
    assert await _titres(client) == []
    assert {"accueil.affiche_creee", "accueil.affiche_supprimee"} <= set(await journal(app))


async def test_une_image_publique_sans_metadonnee(client: AsyncClient) -> None:
    affiche = await _publier(client, genre="banniere")
    url = f"{AFFICHES}/{affiche['id']}"
    image = f"{API}/accueil/images/{affiche['id']}"
    await ok(await client.get(image), 404)
    envoi = {"fichier": ("photo.jpg", _photo(), "image/jpeg")}
    affiche = await ok(await client.put(f"{url}/image", headers=PROPRIETAIRE, files=envoi))
    servie = await client.get(affiche["image"])
    assert servie.headers["content-type"] == "image/webp"
    assert servie.headers["cache-control"] == "public, max-age=3600"
    with Image.open(BytesIO(servie.content)) as lue:
        assert lue.size == (1600, 800) and not lue.getexif()
    faux = {"fichier": ("photo.jpg", b"<svg onload=alert(1)>", "image/jpeg")}
    await ok(await client.put(f"{url}/image", headers=PROPRIETAIRE, files=faux), 422)
    # Retirée de l'accueil, son image ne se lit plus.
    corps = {**CORPS, "visible": False, "revision_attendue": affiche["revision"]}
    await ok(await client.patch(url, headers=PROPRIETAIRE, json=corps))
    assert (await client.get(image)).headers["cache-control"] == "no-store"
    await ok(await client.get(image), 404)


async def test_seul_qui_gere_les_acces_publie(client: AsyncClient) -> None:
    ca = await campagne(client)
    issa = compte(41, "Issa Koné")
    await habiliter(client, issa, "direction", campagnes=[ca["reference"]], nom="Issa Koné")
    await ok(await client.post(AFFICHES, headers=issa, json=CORPS), 403)
    await ok(await client.post(AFFICHES, json=CORPS), 401)
    for lien in ("javascript:alert(1)", "//ailleurs.example", "http://127.0.0.1"):
        corps = {**CORPS, "lien": lien}
        await ok(await client.post(AFFICHES, headers=PROPRIETAIRE, json=corps), 422)
