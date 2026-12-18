"""Vidéos des campagnes : déposées avec une miniature, téléchargées par les bénévoles, effacées
un jour après la clôture pour ne pas remplir le disque."""

from datetime import timedelta
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image

from campagnes import horloge
from campagnes.entretien import effacer_les_videos, ramasser_les_fichiers

from .aides import API, PROPRIETAIRE, benevole, campagne, journal, lancer, nommer_editeur, ok
from .conftest import MIDI

MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 64
PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"


def _image(couleur: tuple[int, int, int] = (200, 30, 30)) -> bytes:
    sortie = BytesIO()
    Image.new("RGB", (320, 180), couleur).save(sortie, "JPEG")
    return sortie.getvalue()


def _dossier(app: FastAPI) -> Path:
    return Path(app.state.parametres.dossier_fichiers)


def _sur_le_disque(app: FastAPI) -> set[str]:
    return {p.name for p in _dossier(app).glob("*/*") if p.is_file()}


async def _deposer_video(
    client: AsyncClient,
    reference: str,
    octets: bytes = MP4,
    miniature: bytes | None = None,
    attendu: int = 201,
) -> Any:
    envoi: dict[str, Any] = {"fichier": ("clip.mp4", octets, "video/mp4")}
    if miniature is not None:
        envoi["miniature"] = ("vignette.jpg", miniature, "image/jpeg")
    reponse = await client.post(
        f"{API}/campagnes/{reference}/fichiers",
        headers=PROPRIETAIRE,
        files=envoi,
        data={"atteste": "true", "pour_benevoles": "true"},
    )
    return await ok(reponse, attendu)


async def _cycle(client: AsyncClient, ca: dict[str, Any], cycle: str) -> Any:
    return await ok(
        await client.post(
            f"{API}/campagnes/{ca['reference']}/cycle",
            headers=PROPRIETAIRE,
            json={"cycle": cycle, "revision_attendue": ca["revision"]},
        )
    )


async def test_une_video_se_depose_avec_sa_miniature(client: AsyncClient, app: FastAPI) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    video = await _deposer_video(client, ref, miniature=_image())
    assert video["type"] == "video/mp4" and video["taille"] == len(MP4)
    assert video["miniature"]["nom"] == "Miniature de clip.jpg"
    assert video["efface_le"] is None
    # La vidéo s'écrit entière, sans fichier partiel laissé derrière.
    noms = _sur_le_disque(app)
    assert f"{video['id']}.mp4" in noms and f"{video['miniature']['id']}.jpg" in noms
    assert not [n for n in noms if n.endswith(".partiel")]

    # La miniature n'est pas listée seule : elle suit sa vidéo, et compte dans la place prise.
    lus = await ok(await client.get(f"{API}/campagnes/{ref}/fichiers", headers=PROPRIETAIRE))
    assert [f["nom"] for f in lus["fichiers"]] == ["clip.mp4"]
    assert lus["place"]["fichiers"] == 1
    assert lus["place"]["octets"] == len(MP4) + video["miniature"]["taille"]
    assert lus["video_taille_max"] == 200 * 1024 * 1024
    assert lus["videos_jours_apres_cloture"] == 1

    # Une miniature est une image, et ne va qu'avec une vidéo.
    refus = await _deposer_video(client, ref, miniature=PDF, attendu=422)
    assert "image" in refus["detail"]
    sur_pdf = await client.post(
        f"{API}/campagnes/{ref}/fichiers",
        headers=PROPRIETAIRE,
        files={
            "fichier": ("a.pdf", PDF, "application/pdf"),
            "miniature": ("v.jpg", _image(), "image/jpeg"),
        },
        data={"atteste": "true"},
    )
    assert sur_pdf.status_code == 422

    # Remplacer la miniature : l'ancienne image quitte le disque.
    ancienne = video["miniature"]["id"]
    remplacee = await ok(
        await client.put(
            f"{API}/fichiers/{video['id']}/miniature",
            headers=PROPRIETAIRE,
            files={"miniature": ("nouvelle.png", _image((0, 90, 200)), "image/png")},
        )
    )
    assert remplacee["miniature"]["id"] != ancienne
    assert f"{ancienne}.jpg" not in _sur_le_disque(app)
    assert "fichier.miniature" in await journal(app)

    # Retirer la vidéo emporte sa miniature, dans la base et sur le disque.
    retrait = await client.delete(f"{API}/fichiers/{video['id']}", headers=PROPRIETAIRE)
    assert retrait.status_code == 204
    assert _sur_le_disque(app) == set()


async def test_une_video_plus_lourde_qu_un_document_passe(
    client: AsyncClient, app: FastAPI
) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    lourde = MP4 + b"\x00" * 200_000
    app.state.parametres.fichier_taille_max = 100_000  # un document : 100 Ko
    app.state.parametres.video_taille_max = 300_000
    video = await _deposer_video(client, ref, lourde)
    assert video["taille"] == len(lourde)
    # Au-delà du plafond des vidéos : refusée, et rien ne reste sur le disque.
    app.state.parametres.video_taille_max = 150_000
    refus = await _deposer_video(client, ref, lourde, attendu=413)
    assert refus["detail"].startswith("Fichier trop lourd")
    assert _sur_le_disque(app) == {f"{video['id']}.mp4"}
    # Place de la campagne pleine : refusée aussi, sans fichier partiel.
    app.state.parametres.video_taille_max = 300_000
    app.state.parametres.fichiers_octets_max_par_campagne = len(lourde) + 10
    await _deposer_video(client, ref, lourde, attendu=409)
    assert _sur_le_disque(app) == {f"{video['id']}.mp4"}


async def test_le_benevole_recoit_la_video_et_sa_miniature(
    client: AsyncClient, app: FastAPI
) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    await nommer_editeur(client)
    awa, _ = await benevole(client, 20, [ref])
    video = await _deposer_video(client, ref, miniature=_image())
    ca = await lancer(client, ca)

    remis = await ok(await client.get(f"{API}/espace-benevole/fichiers", headers=awa))
    recu = remis["campagnes"][0]["fichiers"][0]
    assert recu["id"] == video["id"] and recu["miniature"]["id"] == video["miniature"]["id"]
    assert recu["efface_le"] is None
    # La miniature se lit avec les droits de sa vidéo.
    image = await client.get(f"{API}/fichiers/{video['miniature']['id']}", headers=awa)
    assert image.status_code == 200 and image.headers["content-type"] == "image/jpeg"
    assert (await client.get(f"{API}/fichiers/{video['id']}", headers=awa)).content == MP4

    # Clôturée : la vidéo reste à télécharger, et le bénévole voit jusqu'à quand.
    ca = await _cycle(client, ca, "cloturee")
    remis = await ok(await client.get(f"{API}/espace-benevole/fichiers", headers=awa))
    recu = remis["campagnes"][0]["fichiers"][0]
    assert recu["efface_le"] == (MIDI + timedelta(days=1)).isoformat().replace("+00:00", "Z")
    assert (await client.get(f"{API}/fichiers/{video['id']}", headers=awa)).status_code == 200


async def test_les_videos_s_effacent_un_jour_apres_la_cloture(
    client: AsyncClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    video = await _deposer_video(client, ref, miniature=_image())
    affiche = await ok(
        await client.post(
            f"{API}/campagnes/{ref}/fichiers",
            headers=PROPRIETAIRE,
            files={"fichier": ("affiche.pdf", PDF, "application/pdf")},
            data={"atteste": "true"},
        ),
        201,
    )
    autre = await campagne(client, nom="Autre campagne")
    garde = await _deposer_video(client, autre["reference"])
    ca = await lancer(client, ca)

    # En cours : rien ne s'efface, même longtemps après.
    monkeypatch.setattr(horloge, "maintenant", lambda: MIDI + timedelta(days=30))
    assert (await effacer_les_videos(app.state.sessions, app.state.parametres)).fichiers == 0

    # Clôturée : la vidéo reste encore un jour.
    monkeypatch.setattr(horloge, "maintenant", lambda: MIDI)
    ca = await _cycle(client, ca, "cloturee")
    monkeypatch.setattr(horloge, "maintenant", lambda: MIDI + timedelta(hours=23))
    assert (await effacer_les_videos(app.state.sessions, app.state.parametres)).fichiers == 0

    # Rouverte puis clôturée de nouveau : le délai repart de la nouvelle clôture.
    ca = await _cycle(client, ca, "en_cours")
    monkeypatch.setattr(horloge, "maintenant", lambda: MIDI + timedelta(days=2))
    assert (await effacer_les_videos(app.state.sessions, app.state.parametres)).fichiers == 0
    ca = await _cycle(client, ca, "cloturee")
    monkeypatch.setattr(horloge, "maintenant", lambda: MIDI + timedelta(days=2, hours=12))
    assert (await effacer_les_videos(app.state.sessions, app.state.parametres)).fichiers == 0

    # Un jour après : la vidéo et sa miniature partent ; l'affiche et l'autre campagne restent.
    monkeypatch.setattr(horloge, "maintenant", lambda: MIDI + timedelta(days=3, minutes=1))
    bilan = await effacer_les_videos(app.state.sessions, app.state.parametres)
    assert (bilan.campagnes, bilan.fichiers) == (1, 2)
    assert _sur_le_disque(app) == {f"{affiche['id']}.pdf", f"{garde['id']}.mp4"}
    lus = await ok(await client.get(f"{API}/campagnes/{ref}/fichiers", headers=PROPRIETAIRE))
    assert [f["nom"] for f in lus["fichiers"]] == ["affiche.pdf"]
    assert (
        await client.get(f"{API}/fichiers/{video['id']}", headers=PROPRIETAIRE)
    ).status_code == 404
    assert "fichier.videos_effacees" in await journal(app)
    # Une seconde nuit ne trouve plus rien, et le ramassage n'a rien à reprendre.
    assert (await effacer_les_videos(app.state.sessions, app.state.parametres)).fichiers == 0
    assert await ramasser_les_fichiers(app.state.sessions, _dossier(app).resolve()) == 0


async def test_un_support_se_marque_pour_ses_reseaux(client: AsyncClient, app: FastAPI) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    lus = await ok(await client.get(f"{API}/campagnes/{ref}/fichiers", headers=PROPRIETAIRE))
    cles = {c["cle"] for c in lus["cibles"]}
    assert {"tiktok:video", "instagram:reel", "facebook:reel", "linkedin:video"} <= cles

    # Une vidéo verticale pour TikTok et les Reels : les cibles reviennent dans l'ordre du
    # catalogue, sans doublon.
    reponse = await client.post(
        f"{API}/campagnes/{ref}/fichiers",
        headers=PROPRIETAIRE,
        files={"fichier": ("vertical.mp4", MP4, "video/mp4")},
        data={
            "atteste": "true",
            "cibles": ["tiktok:video", "instagram:reel", "facebook:reel", "tiktok:video"],
        },
    )
    video = await ok(reponse, 201)
    assert video["cibles"] == ["facebook:reel", "instagram:reel", "tiktok:video"]
    assert video["libelles_cibles"] == [
        "Facebook · Reel", "Instagram · Reel", "TikTok · Vidéo",
    ]  # fmt: skip

    # Un réseau ou un format inconnu est refusé.
    refus = await client.post(
        f"{API}/campagnes/{ref}/fichiers",
        headers=PROPRIETAIRE,
        files={"fichier": ("a.pdf", PDF, "application/pdf")},
        data={"atteste": "true", "cibles": ["tiktok:story"]},
    )
    assert refus.status_code == 422 and "tiktok:story" in refus.json()["detail"]

    # Les réglages changent les cibles : LinkedIn seulement.
    regle = await ok(
        await client.patch(
            f"{API}/fichiers/{video['id']}",
            headers=PROPRIETAIRE,
            json={
                "nom": "vertical", "categorie": "support", "pour_benevoles": True,
                "cibles": ["linkedin:video"], "revision_attendue": video["revision"],
            },
        )
    )  # fmt: skip
    assert regle["cibles"] == ["linkedin:video"]
    assert regle["libelles_cibles"] == ["LinkedIn · Vidéo"]


def test_le_benevole_recoit_la_version_de_son_reseau() -> None:
    from campagnes.routes.espaces import pour_le_reseau

    tiktok = {"id": 1, "cibles": ["tiktok:video"]}
    reel = {"id": 2, "cibles": ["instagram:reel", "facebook:reel"]}
    partout = {"id": 3, "cibles": []}
    assert pour_le_reseau([tiktok, reel, partout], "tiktok", "video") == [tiktok, partout]
    assert pour_le_reseau([tiktok, reel], "instagram", "reel") == [reel]
    # Les autres formats du même réseau suivent : le Reel, puis la publication carrée.
    carree = {"id": 4, "cibles": ["facebook:publication", "instagram:publication"]}
    assert pour_le_reseau([carree, tiktok, reel], "facebook", "reel") == [reel, carree]
    assert pour_le_reseau([carree, tiktok], "tiktok", "video") == [tiktok]
    # Aucune version pour ce réseau : toutes, pour avoir de quoi publier.
    assert pour_le_reseau([tiktok, reel], "linkedin", "publication") == [tiktok, reel]
