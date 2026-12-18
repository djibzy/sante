"""Un dossier du jour déposé tel quel : le fichier des légendes est lu, chaque publication garde
ses fichiers et son texte, et chaque bénévole ne voit que celles de son réseau et de son format
(D53)."""

from io import BytesIO
from pathlib import Path
from typing import Any

from httpx import AsyncClient
from PIL import Image

from .aides import API, JOUR, PROPRIETAIRE, benevole, campagne, lancer, nommer_editeur, ok

DONNEES = Path(__file__).with_name("donnees")
TEXTE = (DONNEES / "legendes-relais-rouge-j16.txt").read_text(encoding="utf-8")
NOMS = (DONNEES / "legendes-relais-rouge-j16.noms").read_text(encoding="utf-8").split()
MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 64


def _image(k: int, vertical: bool) -> bytes:
    sortie = BytesIO()
    Image.new("RGB", (1080, 1920 if vertical else 1350), (10 * k, 30, 30)).save(sortie, "PNG")
    return sortie.getvalue()


async def _deposer(client: AsyncClient, ref: str) -> dict[str, str]:
    """Le kit du dossier, déposé fichier par fichier (sans les textes) : nom → identifiant."""
    ids: dict[str, str] = {}
    images = [n for n in NOMS if n.endswith(".png") and "COUVERTURE" not in n]
    for nom in [n for n in NOMS if n.endswith(".mp4")] + images:
        video = nom.endswith(".mp4")
        corps = (
            (nom, MP4, "video/mp4")
            if video
            else (nom, _image(images.index(nom), "STORY" in nom or "STATUT" in nom), "image/png")
        )
        fichier = await ok(
            await client.post(
                f"{API}/campagnes/{ref}/fichiers",
                headers=PROPRIETAIRE,
                files={"fichier": corps},
                data={"atteste": "true", "categorie": "support", "pour_benevoles": "true"},
            ),
            201,
        )
        ids[nom] = fichier["id"]
    return ids


async def test_le_benevole_ne_voit_que_les_publications_de_son_format(
    client: AsyncClient,
) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    awa, _ = await benevole(client, 10, [ref])

    # La lecture, avant l'envoi : rien n'est enregistré.
    lecture = await ok(
        await client.post(
            f"{API}/campagnes/{ref}/fichiers/legendes",
            headers=PROPRIETAIRE,
            json={"texte": TEXTE, "noms": NOMS},
        )
    )
    assert lecture["titre"] == "VIH et sida : est-ce la même chose ?"
    assert lecture["reserves"] == ["01_A-FAIRE-VALIDER_VIH-et-sida-est-ce-la-meme-chose.txt"]
    cibles = list(dict.fromkeys(p["cible"] for p in lecture["publications"]))
    assert len(cibles) == 8 and "whatsapp:statut" in cibles
    assert (
        await client.post(
            f"{API}/campagnes/{ref}/fichiers/legendes",
            headers=awa,
            json={"texte": TEXTE, "noms": NOMS},
        )
    ).status_code == 403

    ids = await _deposer(client, ref)
    corps: dict[str, Any] = {
        "titre": lecture["titre"],
        "texte_publication": lecture["titre"],
        "reseaux": [{"reseau": c.split(":")[0], "format": c.split(":")[1]} for c in cibles],
        "publications": [
            {k: p[k] for k in ("cible", "titre", "fichiers", "texte", "notes")}
            for p in lecture["publications"]
        ],
        "consignes_reseaux": lecture["consignes"],
        "fichiers": list(ids.values()),
        "jour": JOUR,
        "relu_par_professionnel": True,
        "relecteur": "Dr Keïta",
    }
    # Une publication pour un format absent de la mission est refusée.
    hors = {**corps, "reseaux": corps["reseaux"][:-1]}
    assert (
        await client.post(f"{API}/campagnes/{ref}/missions", json=hors, headers=PROPRIETAIRE)
    ).status_code == 422
    await ok(
        await client.post(f"{API}/campagnes/{ref}/missions", json=corps, headers=PROPRIETAIRE),
        201,
    )

    espace = await ok(await client.get(f"{API}/espace-benevole/digital", headers=awa))
    (plan,) = [p for c in espace["campagnes"] for p in c["plans"] if p["ouvert"]]
    par_cible = {f"{o['reseau']}:{o['format']}": o for o in plan["offres"]}
    assert len(par_cible) == 8 and plan["restants"] == 7
    # Le statut WhatsApp : ses trois statuts, dans l'ordre, chacun avec son fichier et son texte.
    statut = par_cible["whatsapp:statut"]
    assert [p["titre"] for p in statut["publications"]] == [
        "Statut 1, le matin", "Statut 2, deux à trois heures après", "Statut 3, le soir",
    ]  # fmt: skip
    assert [f["nom"] for p in statut["publications"] for f in p["fichiers"]] == [
        "WhatsApp_STATUT_1-Question_VIH-et-sida-est-ce-la-meme-chose.png",
        "WhatsApp_STATUT_2-Reponse_VIH-et-sida-est-ce-la-meme-chose.png",
        "TikTok-Reels-Facebook-WhatsApp_VIDEO_VIH-et-sida-est-ce-la-meme-chose_40s_voix-IA.mp4",
    ]
    assert statut["publications"][0]["texte"] == "Quiz du jour 🔴 Répondez OUI ou NON à ce statut."
    assert "ne répondez pas vous-même" in statut["consignes_reseau"]
    # Seulement ce qui sert à ce format : ni carrousel, ni story Instagram.
    assert not any("CARROUSEL" in s["nom"] or "STORY" in s["nom"] for s in statut["supports"])
    # Le carrousel Facebook : les six images dans l'ordre, et le texte de l'album.
    (album,) = par_cible["facebook:publication"]["publications"]
    assert [f["nom"][-12:] for f in album["fichiers"]] == [f"_{k}-sur-6.png" for k in range(1, 7)]
    assert album["texte"].startswith("VIH et sida : est-ce la même chose ?\n\nOn entend")
    # TikTok : la vidéo, sa légende, et ce qu'il faut épingler et cocher.
    (tiktok,) = par_cible["tiktok:video"]["publications"]
    assert [s["nom"][-12:] for s in par_cible["tiktok:video"]["supports"]] == ["_voix-IA.mp4"]
    assert tiktok["notes"][-1] == "À cocher avant de publier : « Contenu généré par IA »."
    assert par_cible["tiktok:video"]["consignes_reseau"] == ""
