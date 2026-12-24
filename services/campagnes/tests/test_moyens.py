"""Les moyens d'une campagne : ses fichiers, son budget, ses partenariats, son export."""

import hashlib
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image
from pypdf import PdfReader

from campagnes import fichiers as depot
from campagnes.entretien import ramasser_les_fichiers

from .aides import (
    API,
    PROPRIETAIRE,
    activite,
    benevole,
    campagne,
    compte,
    contenu_valide,
    habiliter,
    journal,
    lancer,
    nommer_editeur,
    ok,
)

PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"
MP3 = b"ID3\x03\x00\x00\x00\x00\x00\x0a" + b"\x00" * 64
MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 64


def _photo() -> bytes:
    """Une photo de téléphone, avec sa position GPS et le nom de l'appareil."""
    image = Image.new("RGB", (640, 480), (23, 122, 74))
    exif = Image.Exif()
    exif[0x010F] = "Fabricant"  # Make
    exif[0x0110] = "Téléphone de Mariam"  # Model
    exif[0x8825] = {1: "N", 2: (12.0, 38.0, 21.0), 3: "W", 4: (8.0, 0.0, 10.0)}  # GPS
    sortie = BytesIO()
    image.save(sortie, "JPEG", exif=exif)
    return sortie.getvalue()


def _dossier(app: FastAPI) -> Path:
    return Path(app.state.parametres.dossier_fichiers)


def _range(app: FastAPI, fichier: dict[str, Any], extension: str = "pdf") -> Path:
    """Où le fichier est rangé : un dossier par campagne, un nom tiré de son identifiant."""
    return next(_dossier(app).glob(f"*/{fichier['id']}.{extension}"))


async def _deposer(
    client: AsyncClient,
    reference: str,
    nom: str,
    octets: bytes,
    attendu: int = 201,
    entetes: dict[str, str] = PROPRIETAIRE,
    **champs: Any,
) -> Any:
    donnees = {"atteste": "true", **{cle: str(valeur) for cle, valeur in champs.items()}}
    reponse = await client.post(
        f"{API}/campagnes/{reference}/fichiers",
        headers=entetes,
        files={"fichier": (nom, octets, "application/octet-stream")},
        data=donnees,
    )
    return await ok(reponse, attendu)


async def _partenaire(client: AsyncClient, ca: dict[str, Any]) -> tuple[dict[str, str], Any]:
    """Une structure, son compte partenaire sur la campagne, et l'espace partenaire ouvert."""
    structure = await ok(
        await client.post(
            f"{API}/structures", headers=PROPRIETAIRE, json={"nom": "Fondation Keneya"}
        ),
        201,
    )
    cadrage = {
        cle: ca[cle]
        for cle in ("nom", "theme", "mode", "commune", "lieux", "public", "debut_le", "fin_le",
                    "objectif", "canaux")
    }  # fmt: skip
    await ok(
        await client.patch(
            f"{API}/campagnes/{ca['reference']}",
            headers=PROPRIETAIRE,
            json={**cadrage, "portail_partenaire": True, "revision_attendue": ca["revision"]},
        )
    )
    moussa = compte(40, "Moussa Keneya")
    await habiliter(
        client, moussa, "partenaire", campagnes=[ca["reference"]], structure_id=structure["id"],
        nom="Moussa",
    )  # fmt: skip
    return moussa, structure


async def test_un_fichier_se_depose_nettoye_et_se_range(client: AsyncClient, app: FastAPI) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    liste = f"{API}/campagnes/{ref}/fichiers"
    vide = await ok(await client.get(liste, headers=PROPRIETAIRE))
    assert vide["fichiers"] == [] and len(vide["categories"]) == 9
    assert vide["taille_max"] == 20 * 1024 * 1024 and "santé" in vide["attestation"]
    # Une vidéo tournée avec des intervenants qui ont accepté d'apparaître est admise.
    assert "accepté d'y apparaître" in vide["attestation"]

    # Une photo de téléphone : son nom est assaini, sa position et son appareil sont retirés.
    photo = _photo()
    assert b"Mariam" in photo
    depose = await _deposer(
        client, ref, "../../Affiche  finale.JPEG", photo, categorie="support", pour_benevoles=True
    )
    assert depose["nom"] == "Affiche finale.jpg" and depose["type"] == "image/jpeg"
    assert depose["libelle_categorie"].startswith("Support à diffuser")
    assert depose["pour_benevoles"] is True and depose["pour_partenaires"] is False
    stocke = _range(app, depose, "jpg").read_bytes()
    assert b"Mariam" not in stocke and not Image.open(BytesIO(stocke)).getexif()
    assert depose["empreinte"] == hashlib.sha256(stocke).hexdigest()[:16]
    assert depose["taille"] == len(stocke)

    # Le type se lit dans le contenu, pas dans le nom ; les autres types sont refusés.
    assert (await _deposer(client, ref, "script.pdf", PDF, categorie="script"))["type"] == (
        "application/pdf"
    )
    assert (await _deposer(client, ref, "message.bin", MP3))["nom"] == "message.mp3"
    assert (await _deposer(client, ref, "clip", MP4))["type"] == "video/mp4"
    for nom, octets in (
        ("page.html", b"<!doctype html><script>alert(1)</script>"),
        ("archive.zip", b"PK\x03\x04" + b"\x00" * 40),
        ("document.docx", b"PK\x03\x04[Content_Types].xml"),
        ("faux.png", b"\x89PNG\r\n\x1a\n" + b"pas une image"),
        ("vide.pdf", b""),
    ):
        refus = await _deposer(client, ref, nom, octets, 422)
        assert refus["detail"], nom
    # Sans l'attestation, rien n'entre.
    sans = await client.post(
        liste, headers=PROPRIETAIRE, files={"fichier": ("a.pdf", PDF, "application/pdf")}
    )
    assert sans.status_code == 422 and "attestez" in sans.json()["detail"]

    lus = await ok(await client.get(liste, headers=PROPRIETAIRE))
    assert [f["nom"] for f in lus["fichiers"]] == [
        "clip.mp4", "message.mp3", "script.pdf", "Affiche finale.jpg",
    ]  # fmt: skip
    assert lus["place"]["fichiers"] == 4 and lus["place"]["octets"] == sum(
        f["taille"] for f in lus["fichiers"]
    )
    assert "fichier.depose" in await journal(app)

    # Trop lourd, puis trop nombreux.
    app.state.parametres.fichier_taille_max = 50
    assert (await _deposer(client, ref, "lourd.pdf", PDF, 413))["detail"].startswith("Fichier trop")
    app.state.parametres.fichier_taille_max = 20 * 1024 * 1024
    app.state.parametres.fichiers_max_par_campagne = 4
    await _deposer(client, ref, "de-trop.pdf", PDF, 409)
    app.state.parametres.fichiers_max_par_campagne = 200
    app.state.parametres.fichiers_octets_max_par_campagne = lus["place"]["octets"] + 10
    await _deposer(client, ref, "plus-de-place.pdf", PDF, 409)


async def test_un_fichier_n_est_remis_qu_a_qui_il_est_destine(
    client: AsyncClient, app: FastAPI
) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    await nommer_editeur(client)
    awa, _ = await benevole(client, 20, [ref])
    kit = await _deposer(client, ref, "kit.pdf", PDF, pour_benevoles=True)
    interne = await _deposer(client, ref, "budget-detaille.pdf", PDF, categorie="autre")
    pour_partenaire = await _deposer(
        client, ref, "logo.pdf", PDF, categorie="identite", pour_partenaires=True
    )
    chemin = f"{API}/fichiers"

    # Le pilotage télécharge tout : un téléchargement, jamais un affichage.
    lu = await client.get(f"{chemin}/{interne['id']}", headers=PROPRIETAIRE)
    assert lu.status_code == 200 and lu.content == PDF
    assert lu.headers["content-disposition"] == "attachment; filename*=UTF-8''budget-detaille.pdf"
    assert lu.headers["x-content-type-options"] == "nosniff"
    assert lu.headers["cache-control"] == "no-store"

    # En brouillon, rien n'est remis aux bénévoles. Lancée : le kit, pas le reste.
    assert (await client.get(f"{chemin}/{kit['id']}", headers=awa)).status_code == 404
    ca = await lancer(client, ca)
    assert (await client.get(f"{chemin}/{kit['id']}", headers=awa)).status_code == 200
    assert (await client.get(f"{chemin}/{interne['id']}", headers=awa)).status_code == 404
    assert (await client.get(f"{chemin}/{pour_partenaire['id']}", headers=awa)).status_code == 404
    remis = await ok(await client.get(f"{API}/espace-benevole/fichiers", headers=awa))
    assert remis["campagnes"] == [
        {
            "reference": ref,
            "nom": "Parlons VIH",
            "fichiers": [
                {
                    "id": kit["id"], "nom": "kit.pdf", "categorie": "support",
                    "libelle_categorie": "Support à diffuser (visuel, audio, vidéo)",
                    "type": "application/pdf", "taille": len(PDF), "contenu": "",
                    "cibles": [], "libelles_cibles": [], "jour": None, "miniature": None,
                    "efface_le": None,
                }
            ],
        }
    ]  # fmt: skip
    # Ni la liste de la coordination, ni le dépôt.
    assert (await client.get(f"{API}/campagnes/{ref}/fichiers", headers=awa)).status_code == 403
    await _deposer(client, ref, "a.pdf", PDF, 403, entetes=awa)

    # Le partenaire : seulement ce qui lui est remis, dans son espace.
    moussa, _ = await _partenaire(client, ca)
    assert (
        await client.get(f"{chemin}/{pour_partenaire['id']}", headers=moussa)
    ).status_code == 200
    assert (await client.get(f"{chemin}/{kit['id']}", headers=moussa)).status_code == 404
    espace = await ok(await client.get(f"{API}/espace-partenaire", headers=moussa))
    assert [f["nom"] for f in espace["campagnes"][0]["fichiers"]] == ["logo.pdf"]

    # Le responsable des bénévoles lit tout ; il ne dépose pas. Hors de sa campagne : inconnu.
    mariam = compte(30, "Mariam")
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[ref], nom="Mariam")
    assert (await client.get(f"{chemin}/{interne['id']}", headers=mariam)).status_code == 200
    await _deposer(client, ref, "a.pdf", PDF, 403, entetes=mariam)
    autre = await campagne(client, nom="Autre campagne")
    ailleurs = await _deposer(client, autre["reference"], "ailleurs.pdf", PDF)
    assert (await client.get(f"{chemin}/{ailleurs['id']}", headers=mariam)).status_code == 404
    assert (await client.get(f"{chemin}/{kit['id']}", headers=compte(50))).status_code == 403

    # Régler : renommer, ranger, remettre. Une ancienne lecture est refusée.
    regle = await ok(
        await client.patch(
            f"{chemin}/{interne['id']}",
            headers=PROPRIETAIRE,
            json={
                "nom": "Budget détaillé.exe", "categorie": "rapport", "pour_benevoles": True,
                "revision_attendue": 1,
            },
        )
    )  # fmt: skip
    assert regle["nom"] == "Budget détaillé.pdf" and regle["revision"] == 2
    assert (await client.get(f"{chemin}/{interne['id']}", headers=awa)).status_code == 200
    ancienne = await client.patch(
        f"{chemin}/{interne['id']}",
        headers=PROPRIETAIRE,
        json={"nom": "x", "categorie": "autre", "revision_attendue": 1},
    )
    assert ancienne.status_code == 409

    # Retirer : la ligne et le fichier disparaissent.
    range_ = _range(app, kit)
    assert range_.is_file()
    assert (await client.delete(f"{chemin}/{kit['id']}", headers=PROPRIETAIRE)).status_code == 204
    assert not range_.exists()
    assert (await client.get(f"{chemin}/{kit['id']}", headers=PROPRIETAIRE)).status_code == 404


async def test_un_fichier_fait_partie_de_la_version_du_contenu(
    client: AsyncClient, app: FastAPI
) -> None:
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    await nommer_editeur(client)
    awa, _ = await benevole(client, 20, [ref])
    valide = await contenu_valide(client, ref)
    assert valide["approuve"] is True and valide["version"] == 1

    # Joindre un visuel à un contenu validé : c'est une nouvelle version, à valider.
    visuel = await _deposer(
        client, ref, "visuel.jpg", _photo(), contenu_id=valide["id"], pour_benevoles=True
    )
    assert visuel["contenu"] == "Où se faire dépister" and visuel["contenu_id"] == valide["id"]
    contenus = await ok(await client.get(f"{API}/campagnes/{ref}/contenus", headers=PROPRIETAIRE))
    assert contenus[0]["version"] == 2 and contenus[0]["approuve"] is False
    # Tant que la version n'est pas validée, le fichier n'est pas remis.
    assert (await client.get(f"{API}/fichiers/{visuel['id']}", headers=awa)).status_code == 404
    assert (await ok(await client.get(f"{API}/espace-benevole/fichiers", headers=awa)))[
        "campagnes"
    ][0]["fichiers"] == []
    await ok(
        await client.post(
            f"{API}/contenus/{valide['id']}/validation",
            headers=PROPRIETAIRE,
            json={
                "valide_direction": True, "valide_medical": True, "relecteur": "Dr Keïta",
                "reference": "Validation du 1er décembre",
                "revision_attendue": contenus[0]["revision"],
            },
        )
    )  # fmt: skip
    assert (await client.get(f"{API}/fichiers/{visuel['id']}", headers=awa)).status_code == 200
    remis = await ok(await client.get(f"{API}/espace-benevole/fichiers", headers=awa))
    assert [f["contenu"] for f in remis["campagnes"][0]["fichiers"]] == ["Où se faire dépister"]

    # La miniature d'une vidéo d'un texte validé se voit aussi : la changer demande une
    # nouvelle validation, et la vidéo n'est plus remise d'ici là.
    video = await _deposer(
        client, ref, "clip.mp4", MP4, contenu_id=valide["id"], pour_benevoles=True
    )
    contenus = await ok(await client.get(f"{API}/campagnes/{ref}/contenus", headers=PROPRIETAIRE))
    await ok(
        await client.post(
            f"{API}/contenus/{valide['id']}/validation",
            headers=PROPRIETAIRE,
            json={
                "valide_direction": True, "valide_medical": True, "relecteur": "Dr Keïta",
                "reference": "Validation du 2 décembre",
                "revision_attendue": contenus[0]["revision"],
            },
        )
    )  # fmt: skip
    assert (await client.get(f"{API}/fichiers/{video['id']}", headers=awa)).status_code == 200
    await ok(
        await client.put(
            f"{API}/fichiers/{video['id']}/miniature",
            headers=PROPRIETAIRE,
            files={"miniature": ("vignette.jpg", _photo(), "image/jpeg")},
        )
    )
    contenus = await ok(await client.get(f"{API}/campagnes/{ref}/contenus", headers=PROPRIETAIRE))
    assert contenus[0]["approuve"] is False
    assert (await client.get(f"{API}/fichiers/{video['id']}", headers=awa)).status_code == 404
    assert (
        await client.delete(f"{API}/fichiers/{video['id']}", headers=PROPRIETAIRE)
    ).status_code == 204
    version = contenus[0]["version"] + 1

    # Le retirer change encore la version. Un contenu d'une autre campagne est refusé.
    assert (
        await client.delete(f"{API}/fichiers/{visuel['id']}", headers=PROPRIETAIRE)
    ).status_code == 204
    contenus = await ok(await client.get(f"{API}/campagnes/{ref}/contenus", headers=PROPRIETAIRE))
    assert contenus[0]["version"] == version + 1 and contenus[0]["approuve"] is False
    autre = await campagne(client, nom="Autre campagne")
    await _deposer(client, autre["reference"], "v.jpg", _photo(), 422, contenu_id=valide["id"])

    # Supprimer un brouillon emporte ses fichiers ; l'entretien ramasse ce qui traîne.
    garde = await _deposer(client, ref, "garde.pdf", PDF)
    perdu = await _deposer(client, autre["reference"], "perdu.pdf", PDF)
    range_perdu = _range(app, perdu)
    assert range_perdu.is_file()
    assert (
        await client.delete(f"{API}/campagnes/{autre['reference']}", headers=PROPRIETAIRE)
    ).status_code == 204
    assert not range_perdu.exists()
    range_garde = _range(app, garde)
    orphelin = range_garde.parent / "0198a2b4-7c3d-7e5f-8a1b-2c3d4e5f6a7b.pdf"
    orphelin.write_bytes(PDF)
    etranger = range_garde.parent / "notes.txt"
    etranger.write_text("pas à nous")
    ramasses = await ramasser_les_fichiers(app.state.sessions, depot.dossier(app.state.parametres))
    assert ramasses == 1 and not orphelin.exists() and etranger.exists()
    assert range_garde.is_file()


async def test_le_budget_et_les_partenariats(client: AsyncClient, app: FastAPI) -> None:
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    moyens = f"{API}/campagnes/{ref}/moyens"
    vide = await ok(await client.get(moyens, headers=PROPRIETAIRE))
    assert vide["budget"]["lignes"] == [] and vide["financement"]["solde"] == 0
    assert len(vide["budget"]["categories"]) == 10 and "FCFA" in vide["note"]

    impression = await ok(
        await client.post(
            f"{API}/campagnes/{ref}/budget",
            headers=PROPRIETAIRE,
            json={
                "poste": "Affiches et dépliants", "categorie": "impression", "prevu": 150000,
                "engage": 180000, "paye": 100000,
            },
        ),
        201,
    )  # fmt: skip
    assert impression["depasse"] is True and impression["reste_a_payer"] == 80000
    sono = await ok(
        await client.post(
            f"{API}/campagnes/{ref}/budget",
            headers=PROPRIETAIRE,
            json={"poste": "Sonorisation", "categorie": "materiel", "prevu": 50000},
        ),
        201,
    )
    # Montant négatif ou catégorie hors liste : refus.
    for faux in ({"prevu": -1}, {"categorie": "cadeaux"}, {"paye": 1.5}):
        assert (
            await client.post(
                f"{API}/campagnes/{ref}/budget", headers=PROPRIETAIRE, json={"poste": "x", **faux}
            )
        ).status_code == 422
    corrige = await ok(
        await client.patch(
            f"{API}/budget/{sono['id']}",
            headers=PROPRIETAIRE,
            json={"poste": "Sonorisation", "categorie": "materiel", "prevu": 50000,
                  "engage": 45000, "revision_attendue": 1},
        )
    )  # fmt: skip
    assert corrige["revision"] == 2 and corrige["depasse"] is False
    # Un poste déjà payé ne se retire pas ; un poste sans paiement, oui.
    assert (
        await client.delete(f"{API}/budget/{impression['id']}", headers=PROPRIETAIRE)
    ).status_code == 409

    # Les partenariats : une structure, ce qui est demandé, promis, reçu, et ce qui lui est dû.
    moussa, structure = await _partenaire(
        client, await ok(await client.get(f"{API}/campagnes/{ref}", headers=PROPRIETAIRE))
    )
    mairie = await ok(
        await client.post(f"{API}/structures", headers=PROPRIETAIRE, json={"nom": "Mairie"}), 201
    )
    partenariats = f"{API}/campagnes/{ref}/partenariats"
    financement = await ok(
        await client.post(
            partenariats,
            headers=PROPRIETAIRE,
            json={
                "structure_id": structure["id"], "nature": "financier",
                "objet": "Impression des affiches", "montant_demande": 200000,
                "montant_promis": 150000, "montant_recu": 120000, "statut": "recu",
                "contrepartie": "Logo sur les affiches et rapport de fin de campagne",
            },
        ),
        201,
    )  # fmt: skip
    assert financement["structure"] == "Fondation Keneya" and financement["a_relancer"] is False
    salle = await ok(
        await client.post(
            partenariats,
            headers=PROPRIETAIRE,
            json={
                "structure_id": mairie["id"], "nature": "lieu", "objet": "Salle des fêtes",
                "statut": "demande", "prochaine_action": "Rappeler le secrétaire général",
                "echeance": "2026-11-25",
            },
        ),
        201,
    )  # fmt: skip
    assert salle["a_relancer"] is True and salle["libelle_nature"].startswith("Mise à disposition")
    refuse = await ok(
        await client.post(
            partenariats,
            headers=PROPRIETAIRE,
            json={
                "structure_id": mairie["id"], "objet": "Subvention", "montant_demande": 500000,
                "statut": "refuse",
            },
        ),
        201,
    )  # fmt: skip
    inconnue = await client.post(
        partenariats,
        headers=PROPRIETAIRE,
        json={"structure_id": "00000000-0000-0000-0000-000000000009", "objet": "x y"},
    )
    assert inconnue.status_code == 422

    tableau = await ok(await client.get(moyens, headers=PROPRIETAIRE))
    assert tableau["budget"]["totaux"] == {
        "prevu": 200000, "engage": 225000, "paye": 100000, "reste_a_engager": 0,
        "reste_a_payer": 125000, "depassement": 25000,
    }  # fmt: skip
    # Un soutien refusé ne compte plus.
    assert tableau["partenariats"]["totaux"] == {
        "demande": 200000, "promis": 150000, "recu": 120000,
    }  # fmt: skip
    assert tableau["financement"] == {
        "prevu": 200000, "couvert": 150000, "a_trouver": 50000, "recu": 120000, "paye": 100000,
        "solde": 20000, "cout_par_participation": {"valeur": None, "exact": False},
    }  # fmt: skip
    assert [p["structure"] for p in tableau["partenariats"]["lignes"]] == [
        "Fondation Keneya", "Mairie", "Mairie",
    ]  # fmt: skip

    # Le point du jour : une relance en retard, une contrepartie due, un poste dépassé.
    point = await ok(await client.get(f"{API}/campagnes/{ref}/pilotage", headers=PROPRIETAIRE))
    assert point["moyens"] == {
        "partenaires_a_relancer": 1, "contreparties_dues": 1, "postes_depasses": 1,
    }  # fmt: skip

    # Le partenaire lit sa ligne, pas celle de la mairie ni le budget.
    espace = await ok(await client.get(f"{API}/espace-partenaire", headers=moussa))
    assert espace["campagnes"][0]["partenariats"] == [
        {
            "id": financement["id"], "revision": 1, "reponse_attendue": False,
            "montant_demande": None,
            "libelle_nature": "Financement", "objet": "Impression des affiches",
            "montant_promis": 150000, "montant_recu": 120000, "libelle_statut": "Reçu",
            "contrepartie": "Logo sur les affiches et rapport de fin de campagne",
            "contrepartie_rendue": False,
        }
    ]  # fmt: skip
    assert (await client.get(moyens, headers=moussa)).status_code == 403
    mariam = compte(30, "Mariam")
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[ref], nom="Mariam")
    assert (await client.get(moyens, headers=mariam)).status_code == 403

    # Un soutien reçu reste noté ; une structure liée à un partenariat ne se supprime pas.
    assert (
        await client.delete(f"{API}/partenariats/{financement['id']}", headers=PROPRIETAIRE)
    ).status_code == 409
    assert (
        await client.delete(f"{API}/structures/{mairie['id']}", headers=PROPRIETAIRE)
    ).status_code == 409
    for sans_suite in (salle, refuse):
        assert (
            await client.delete(f"{API}/partenariats/{sans_suite['id']}", headers=PROPRIETAIRE)
        ).status_code == 204
    assert (
        await client.delete(f"{API}/structures/{mairie['id']}", headers=PROPRIETAIRE)
    ).status_code == 204
    rendu = await ok(
        await client.patch(
            f"{API}/partenariats/{financement['id']}",
            headers=PROPRIETAIRE,
            json={
                "structure_id": structure["id"], "objet": "Impression des affiches",
                "montant_recu": 150000, "statut": "clos", "contrepartie": "Logo et rapport",
                "contrepartie_rendue": True, "revision_attendue": 1,
            },
        )
    )  # fmt: skip
    assert rendu["libelle_statut"] == "Clos" and rendu["contrepartie_rendue"] is True
    traces = await journal(app)
    assert "budget.cree" in traces and "partenariat.modifie" in traces


async def test_l_export_ne_contient_rien_de_nominatif(client: AsyncClient, app: FastAPI) -> None:
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    await nommer_editeur(client)
    await benevole(client, 20, [ref])
    await contenu_valide(client, ref)
    await ok(
        await client.post(f"{API}/campagnes/{ref}/actions/plan-type", headers=PROPRIETAIRE), 201
    )
    await ok(
        await client.post(f"{API}/campagnes/{ref}/indicateurs/jeu-type", headers=PROPRIETAIRE), 201
    )
    await ok(
        await client.post(
            f"{API}/campagnes/{ref}/budget",
            headers=PROPRIETAIRE,
            json={"poste": "Affiches et dépliants", "categorie": "impression", "prevu": 150000},
        ),
        201,
    )
    structure = await ok(
        await client.post(f"{API}/structures", headers=PROPRIETAIRE, json={"nom": "Mairie"}), 201
    )
    await ok(
        await client.post(
            f"{API}/campagnes/{ref}/partenariats",
            headers=PROPRIETAIRE,
            json={"structure_id": structure["id"], "nature": "lieu", "objet": "Salle des fêtes"},
        ),
        201,
    )
    depose = await _deposer(client, ref, "kit.pdf", PDF, pour_benevoles=True)

    sans = await client.get(f"{API}/campagnes/{ref}/export.zip", headers=PROPRIETAIRE)
    assert sans.status_code == 200 and sans.headers["content-type"] == "application/zip"
    assert sans.headers["content-disposition"] == f'attachment; filename="campagne-{ref}.zip"'
    archive = zipfile.ZipFile(BytesIO(sans.content))
    assert sorted(archive.namelist()) == [
        "LISEZ-MOI.txt", "actions.csv", "activites.csv", "bilan.json", "budget.csv",
        "campagne.json", "contenus.csv", "fichiers.csv", "indicateurs.csv", "partenariats.csv",
        "plans-digitaux.json", "rapport.pdf", "risques.csv",
    ]  # fmt: skip
    textes = {
        nom: archive.read(nom).decode("utf-8-sig")
        for nom in archive.namelist()
        if not nom.endswith(".pdf")
    }
    assert "Former les bénévoles" in textes["actions.csv"]
    assert "Affiches et dépliants;Impression;150000" in textes["budget.csv"]
    assert "Mairie;Mise à disposition d'un lieu;Salle des fêtes" in textes["partenariats.csv"]
    assert "Publications diffusées" in textes["indicateurs.csv"]
    assert (
        "kit.pdf" in textes["fichiers.csv"]
        and hashlib.sha256(PDF).hexdigest() in (textes["fichiers.csv"])
    )
    assert (
        "non demandés" in textes["LISEZ-MOI.txt"]
        and "aucune fiche de bénévole" in (textes["LISEZ-MOI.txt"])
    )
    # Ni le nom, ni le numéro de la bénévole, nulle part.
    for nom, texte in textes.items():
        assert "Diallo" not in texte and "76 12 34 56" not in texte and "+223" not in texte, nom
    rapport = " ".join(
        " ".join(page.extract_text().split())
        for page in PdfReader(BytesIO(archive.read("rapport.pdf"))).pages
    )
    assert "Budget (FCFA)" in rapport and "Partenariats (FCFA)" in rapport
    assert "150 000" in rapport and "Diallo" not in rapport

    # Avec les fichiers, s'ils ne pèsent pas trop.
    avec = await client.get(
        f"{API}/campagnes/{ref}/export.zip", headers=PROPRIETAIRE, params={"fichiers": "true"}
    )
    archive = zipfile.ZipFile(BytesIO(avec.content))
    joint = f"fichiers/{depose['id'][-6:]}-kit.pdf"
    assert joint in archive.namelist() and archive.read(joint) == PDF
    app.state.parametres.export_fichiers_octets_max = 10
    lourd = await client.get(
        f"{API}/campagnes/{ref}/export.zip", headers=PROPRIETAIRE, params={"fichiers": "true"}
    )
    archive = zipfile.ZipFile(BytesIO(lourd.content))
    assert joint not in archive.namelist()
    assert "trop lourds" in archive.read("LISEZ-MOI.txt").decode()

    assert "campagne.exportee" in await journal(app)
    mariam = compte(30, "Mariam")
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[ref], nom="Mariam")
    assert (
        await client.get(f"{API}/campagnes/{ref}/export.zip", headers=mariam)
    ).status_code == 403


async def test_le_partenaire_repond_a_une_demande(client: AsyncClient, app: FastAPI) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    moussa, structure = await _partenaire(client, ca)
    mairie = await ok(
        await client.post(f"{API}/structures", headers=PROPRIETAIRE, json={"nom": "Mairie"}), 201
    )

    async def demander_a(structure_id: str, **champs: Any) -> dict[str, Any]:
        corps = {"structure_id": structure_id, "objet": "Affiches", "statut": "demande", **champs}
        reponse = await client.post(
            f"{API}/campagnes/{ref}/partenariats", headers=PROPRIETAIRE, json=corps
        )
        ligne: dict[str, Any] = await ok(reponse, 201)
        return ligne

    async def repondre(ligne: dict[str, Any], reponse: str, attendu: int, **qui: Any) -> Any:
        return await ok(
            await client.post(
                f"{API}/espace-partenaire/partenariats/{ligne['id']}/reponse",
                headers=qui.get("entetes", moussa),
                json={"reponse": reponse, "revision_attendue": ligne["revision"]},
            ),
            attendu,
        )

    affiches = await demander_a(structure["id"], montant_demande=80000)
    salle = await demander_a(structure["id"], objet="Une salle")
    future = await demander_a(structure["id"], objet="Un repas", statut="a_contacter")
    ailleurs = await demander_a(mairie["id"])

    espace = await ok(await client.get(f"{API}/espace-partenaire", headers=moussa))
    vues = {p["objet"]: p for p in espace["campagnes"][0]["partenariats"]}
    assert vues["Affiches"]["reponse_attendue"] and vues["Affiches"]["montant_demande"] == 80000
    assert vues["Un repas"]["reponse_attendue"] is False

    await repondre(affiches, "accepter", 403, entetes=PROPRIETAIRE)
    await repondre(ailleurs, "accepter", 404)  # la demande faite à une autre structure
    await repondre(future, "accepter", 409)  # rien ne lui est encore demandé
    pris = await repondre(affiches, "accepter", 200)
    assert pris["libelle_statut"] == "Promis" and pris["montant_promis"] == 80000
    await repondre({**affiches, "revision": 2}, "decliner", 409)  # une seule réponse
    assert (await repondre(salle, "decliner", 200))["libelle_statut"] == "Refusé"

    lignes = (await ok(await client.get(f"{API}/campagnes/{ref}/moyens", headers=PROPRIETAIRE)))[
        "partenariats"
    ]["lignes"]
    assert [bool(p["repondu_le"]) for p in lignes] == [True, True, False, False]
    assert (await journal(app)).count("partenariat.reponse") == 2


async def test_le_cout_par_participation(client: AsyncClient) -> None:
    ref = (await lancer(client, await campagne(client)))["reference"]
    adresse = f"{API}/campagnes/{ref}/moyens"

    async def cout() -> dict[str, Any]:
        lu = await ok(await client.get(adresse, headers=PROPRIETAIRE))
        valeur: dict[str, Any] = lu["financement"]["cout_par_participation"]
        return valeur

    poste = {"poste": "Transport", "categorie": "deplacements", "prevu": 20000, "paye": 10000}
    await ok(
        await client.post(f"{API}/campagnes/{ref}/budget", json=poste, headers=PROPRIETAIRE), 201
    )
    assert await cout() == {"valeur": None, "exact": False}  # personne n'a encore été compté
    tenue = {"statut": "realisee", "preuve": "Feuille n° 1"}
    await activite(client, ref, observe=30, **tenue)
    assert await cout() == {"valeur": 334, "exact": True}  # 333,3 arrondi au franc supérieur
    # Un « moins de 5 » : le total est un minimum, le coût un maximum.
    await activite(client, ref, observe="moins de 5", **tenue)
    assert await cout() == {"valeur": 334, "exact": False}
