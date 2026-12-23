"""« Je voudrais cette tenue » : la demande, sa photo privée et son effacement."""

from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path

from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image
from sqlalchemy import select

from boutique.entretien import entretenir
from boutique.models import DemandeContact, JournalAudit

from .conftest import jeton
from .test_equipe import GERANT

CHAMPS = {
    "nom": "  Awa   Traoré ",
    "telephone": "76 00 00 00",
    "message": "Tunique vert bouteille et pantalon noir, taille M",
}


def _photo() -> bytes:
    image = Image.new("RGB", (300, 600), (20, 90, 60))
    exif = Image.Exif()
    exif[0x010F] = "Telephone"
    sortie = BytesIO()
    image.save(sortie, "JPEG", exif=exif)
    return sortie.getvalue()


def _fichiers(app: FastAPI) -> list[Path]:
    dossier = Path(app.state.parametres.dossier_medias) / "demandes"
    return list(dossier.iterdir()) if dossier.is_dir() else []


async def test_demander_une_tenue_avec_sa_photo(app: FastAPI, client: AsyncClient) -> None:
    recu = await client.post(
        "/api/v1/contact/tenue",
        data=CHAMPS,
        files={"fichier": ("tenue.jpg", _photo(), "image/jpeg")},
    )
    assert recu.status_code == 201, recu.text

    (demande,) = (await client.get("/api/v1/admin/contact", headers=GERANT)).json()["elements"]
    assert (demande["nom"], demande["telephone"]) == ("Awa Traoré", "+22376000000")
    assert demande["libelle_objet"] == "Une tenue vue en photo"
    assert demande["a_photo"] is True
    assert "photo" not in demande  # le nom du fichier ne sort jamais

    adresse = f"/api/v1/admin/contact/{demande['id']}/photo"
    assert (await client.get(adresse)).status_code == 401
    assert (await client.get(adresse, headers=jeton())).status_code == 403
    image = await client.get(adresse, headers=GERANT)
    assert image.status_code == 200
    assert image.headers["cache-control"] == "private, no-store"
    with Image.open(BytesIO(image.content)) as lue:
        assert lue.format == "WEBP" and not lue.getexif()

    # Le fichier n'a pas d'adresse publique, et son ouverture est journalisée.
    (fichier,) = _fichiers(app)
    assert (await client.get(f"/medias/demandes/{fichier.name}")).status_code == 404
    async with app.state.sessions() as session:
        actions = list(await session.scalars(select(JournalAudit.action)))
    assert actions.count("contact.photo_ouverte") == 1


async def test_demande_sans_photo_et_refus(app: FastAPI, client: AsyncClient) -> None:
    assert (await client.post("/api/v1/contact/tenue", data=CHAMPS)).status_code == 201
    (demande,) = (await client.get("/api/v1/admin/contact", headers=GERANT)).json()["elements"]
    assert demande["a_photo"] is False
    adresse = f"/api/v1/admin/contact/{demande['id']}/photo"
    assert (await client.get(adresse, headers=GERANT)).status_code == 404

    faux = {"fichier": ("tenue.jpg", b"pas une image", "image/jpeg")}
    refus = await client.post("/api/v1/contact/tenue", data=CHAMPS, files=faux)
    assert refus.status_code == 422
    mauvais = await client.post(
        "/api/v1/contact/tenue",
        data=CHAMPS | {"telephone": "123456"},
        files={"fichier": ("tenue.jpg", _photo(), "image/jpeg")},
    )
    assert mauvais.status_code == 422
    assert _fichiers(app) == []  # rien ne reste d'une demande refusée


async def test_la_photo_est_effacee_apres_traitement(app: FastAPI, client: AsyncClient) -> None:
    for _ in range(3):
        await client.post(
            "/api/v1/contact/tenue",
            data=CHAMPS,
            files={"fichier": ("tenue.jpg", _photo(), "image/jpeg")},
        )
    maintenant = datetime.now(UTC)
    async with app.state.sessions() as session:
        traitee, oubliee, _recente = list(
            await session.scalars(select(DemandeContact).order_by(DemandeContact.cree_le))
        )
        traitee.traitee_le = maintenant - timedelta(days=31)
        oubliee.cree_le = maintenant - timedelta(days=183)
        await session.commit()
    dossier = Path(app.state.parametres.dossier_medias)
    bilan = await entretenir(app.state.sessions, maintenant, dossier)
    assert bilan.photos_demandes == 2
    assert len(_fichiers(app)) == 1
    async with app.state.sessions() as session:
        restantes = list(await session.scalars(select(DemandeContact)))
    assert len(restantes) == 3  # la demande reste, sans sa photo
    assert sum(d.photo is not None for d in restantes) == 1
