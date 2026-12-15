"""Chaînes et Bibliothèque : un partenaire publie sur sa chaîne, avec l'accord du propriétaire ;
chacun lit et télécharge ce qui est publié sans prendre de mission ; l'auteur ou le propriétaire
retire un texte, et le propriétaire le remet."""

from io import BytesIO
from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image

from .aides import (
    API,
    JOUR,
    PROPRIETAIRE,
    benevole,
    campagne,
    compte,
    habiliter,
    journal,
    lancer,
    nommer_editeur,
    ok,
)

BIBLIOTHEQUE = f"{API}/bibliotheque"
ESPACE = f"{API}/espace-benevole/digital"


def _mission(**autres: Any) -> dict[str, Any]:
    return {
        "titre": "Le dépistage, c'est gratuit",
        "texte_publication": "Le dépistage est gratuit et confidentiel au centre de santé.",
        "reseaux": [{"reseau": "facebook", "format": "publication"}],
        "jour": JOUR,
        "relu_par_professionnel": True,
        "relecteur": "Dr Keïta",
        **autres,
    }


def _png() -> bytes:
    sortie = BytesIO()
    Image.new("RGB", (1080, 1080), (30, 30, 200)).save(sortie, "PNG")
    return sortie.getvalue()


async def _deposer(client: AsyncClient, ref: str, entetes: dict[str, str], **donnees: Any) -> Any:
    return await client.post(
        f"{API}/campagnes/{ref}/fichiers",
        headers=entetes,
        files={"fichier": ("visuel.png", _png(), "image/png")},
        data={"atteste": "true", "categorie": "support", **donnees},
    )


def _elements(vue: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Les éléments de la Bibliothèque, par titre, avec le nom de leur chaîne."""
    return {
        e["titre"]: e | {"_chaine": ch["nom"]}
        for ca in vue["campagnes"]
        for ch in ca["chaines"]
        for e in ch["elements"]
    }


async def test_la_chaine_d_un_partenaire_et_la_bibliotheque(
    app: FastAPI, client: AsyncClient
) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    awa, _ = await benevole(client, 10, [ref])
    structure = await ok(
        await client.post(f"{API}/structures", json={"nom": "Centre Kènèya"}, headers=PROPRIETAIRE),
        201,
    )
    partenaire = compte(40, "Centre Kènèya")
    await habiliter(client, partenaire, "partenaire", campagnes=[ref], structure_id=structure["id"])
    missions = f"{API}/campagnes/{ref}/missions"

    # La chaîne de YASAL : publiée par le propriétaire, dans la Bibliothèque de tous.
    yasal = await ok(
        await client.post(
            missions, json=_mission(titre="Où se faire dépister"), headers=PROPRIETAIRE
        ),
        201,
    )
    assert yasal["structure_id"] is None
    vue = _elements(await ok(await client.get(BIBLIOTHEQUE, headers=awa)))
    assert vue["Où se faire dépister"]["_chaine"] == "YASAL"
    assert not vue["Où se faire dépister"]["peut_retirer"]

    # Le partenaire dépose un support libre, rien d'autre.
    refus = await _deposer(client, ref, partenaire, contenu_id=yasal["offres"][0]["contenu_id"])
    assert refus.status_code == 422
    assert (await _deposer(client, ref, partenaire, categorie="logo")).status_code == 422
    visuel = await ok(await _deposer(client, ref, partenaire, pour_partenaires="true"), 201)
    autre = await ok(await _deposer(client, ref, PROPRIETAIRE), 201)

    # Il publie sur sa chaîne : toujours « à valider », avec son propre fichier seulement.
    avec_autre = await client.post(
        missions, json=_mission(fichiers=[autre["id"]]), headers=partenaire
    )
    assert avec_autre.status_code == 422
    reprise_yasal = await client.post(
        missions,
        json=_mission(contenu_id=yasal["offres"][0]["contenu_id"]),
        headers=partenaire,
    )
    assert reprise_yasal.status_code == 422
    sienne = await ok(
        await client.post(missions, json=_mission(fichiers=[visuel["id"]]), headers=partenaire),
        201,
    )
    assert sienne["statut"] == "a_valider" and sienne["structure_id"] == structure["id"]
    assert sienne["libelle_auteur"] == "Partenaire"

    # En attente : sa chaîne la voit, le bénévole non.
    du_partenaire = _elements(await ok(await client.get(BIBLIOTHEQUE, headers=partenaire)))
    assert du_partenaire["Le dépistage, c'est gratuit"]["en_attente"] is True
    assert "Le dépistage, c'est gratuit" not in _elements(
        await ok(await client.get(BIBLIOTHEQUE, headers=awa))
    )

    # L'accord du propriétaire la publie ; le bénévole la lit et télécharge son visuel.
    accord = {"accepte": True, "revision_attendue": sienne["revision"]}
    await ok(
        await client.post(
            f"{API}/plans-digitaux/{sienne['id']}/accord", json=accord, headers=PROPRIETAIRE
        )
    )
    vue = _elements(await ok(await client.get(BIBLIOTHEQUE, headers=awa)))
    element = vue["Le dépistage, c'est gratuit"]
    assert element["_chaine"] == "Centre Kènèya" and not element["en_attente"]
    assert [f["id"] for f in element["fichiers"]] == [visuel["id"]]
    telechargement = await client.get(f"{API}/fichiers/{visuel['id']}", headers=awa)
    assert telechargement.status_code == 200
    contenu_id = element["id"]

    # Retirer : ni le bénévole, ni un partenaire sur le texte de YASAL ; l'auteur, oui.
    retrait = f"{API}/contenus/{contenu_id}/retrait"
    assert (await client.post(retrait, headers=awa)).status_code == 404
    texte_yasal = vue["Où se faire dépister"]["id"]
    assert (
        await client.post(f"{API}/contenus/{texte_yasal}/retrait", headers=partenaire)
    ).status_code == 404
    retire = await ok(await client.post(retrait, headers=partenaire))
    assert retire["retire_le"] and not retire["approuve"]
    assert (await client.post(retrait, headers=partenaire)).status_code == 409
    apres = _elements(await ok(await client.get(BIBLIOTHEQUE, headers=awa)))
    assert "Le dépistage, c'est gratuit" not in apres
    assert (await client.get(f"{API}/fichiers/{visuel['id']}", headers=awa)).status_code == 404
    # Sa mission n'est plus proposée aux bénévoles.
    espace = await ok(await client.get(ESPACE, headers=awa))
    proposes = {p["id"] for c in espace["campagnes"] for p in c["plans"] if p["ouvert"]}
    assert sienne["id"] not in proposes and yasal["id"] in proposes

    # Le propriétaire seul remet un texte retiré.
    remise = f"{API}/contenus/{contenu_id}/remise"
    assert (await client.post(remise, headers=partenaire)).status_code == 403
    await ok(await client.post(remise, headers=PROPRIETAIRE))
    assert "Le dépistage, c'est gratuit" in _elements(
        await ok(await client.get(BIBLIOTHEQUE, headers=awa))
    )
    # Et il peut retirer n'importe quel texte.
    await ok(await client.post(f"{API}/contenus/{texte_yasal}/retrait", headers=PROPRIETAIRE))

    actions = await journal(app)
    assert "contenu.retire" in actions and "contenu.remis" in actions
