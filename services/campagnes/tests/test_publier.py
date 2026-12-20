"""« Publier une mission » : le texte, les réseaux, quand, en un envoi ; la longue durée ; qui
publie seul et qui attend l'accord du propriétaire."""

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from campagnes import horloge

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

ESPACE = f"{API}/espace-benevole/digital"
MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 64


def _mission(**autres: Any) -> dict[str, Any]:
    return {
        "titre": "Où se faire dépister",
        "texte_publication": "Le dépistage est gratuit et confidentiel. Parlons-en.",
        "mots_cles": "#ParlonsVIH",
        "consignes": "Publiez le texte sans le modifier.",
        "reseaux": [
            {"reseau": "facebook", "format": "publication"},
            {"reseau": "whatsapp", "format": "statut"},
        ],
        "jour": JOUR,
        "relu_par_professionnel": True,
        "relecteur": "Dr Keïta",
        **autres,
    }


async def _publier(
    client: AsyncClient, reference: str, entetes: dict[str, str], **autres: Any
) -> Any:
    return await client.post(
        f"{API}/campagnes/{reference}/missions", json=_mission(**autres), headers=entetes
    )


def _il_est(monkeypatch: pytest.MonkeyPatch, jour: int, heure: int = 10) -> None:
    instant = datetime(2026, 12, jour, heure, 0, tzinfo=UTC)
    monkeypatch.setattr(horloge, "maintenant", lambda: instant)


async def _plans_ouverts(client: AsyncClient, entetes: dict[str, str]) -> list[dict[str, Any]]:
    espace = await ok(await client.get(ESPACE, headers=entetes))
    return [p for c in espace["campagnes"] for p in c["plans"] if p["ouvert"]]


async def test_une_mission_de_longue_duree_en_un_envoi(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    awa, _ = await benevole(client, 10, [ref])

    refus = [
        {"texte_publication": ""},  # rien à publier
        {"relu_par_professionnel": False},  # la campagne exige la relecture
        {"relecteur": ""},
        {"fin": "2026-11-30"},  # finit avant de commencer
        {"fin": "2027-01-15"},  # hors des dates de la campagne
        {"reseaux": []},
        {"reseaux": [{"reseau": "myspace", "format": "publication"}]},
    ]
    for corps in refus:
        assert (await _publier(client, ref, PROPRIETAIRE, **corps)).status_code == 422, corps

    # Le propriétaire publie seul : la mission s'ouvre, son texte est validé du même geste.
    mission = await ok(await _publier(client, ref, PROPRIETAIRE, fin="2026-12-10"), 201)
    assert mission["statut"] == "publie" and mission["longue_duree"]
    assert mission["fin"] == "2026-12-10" and mission["libelle_auteur"] == "Propriétaire"
    assert mission["mode_choix"] == "multiple" and mission["max_choix"] == 2
    # Elle ne prend plus de choix à 22 h son dernier jour ; rapports jusqu'au lendemain 10 h.
    assert mission["ferme_le"] is None and mission["fermeture"].startswith("2026-12-10T22:00")
    assert mission["rapports_jusquau"].startswith("2026-12-11T10:00")
    assert all(o["contenu_valide"] for o in mission["offres"])

    # Une mission du jour peut s'ajouter le même jour : plusieurs missions par jour.
    tiktok = [{"reseau": "tiktok", "format": "video"}]
    du_jour = await ok(await _publier(client, ref, PROPRIETAIRE, reseaux=tiktok), 201)
    assert du_jour["fin"] is None and not du_jour["longue_duree"]

    # Le 5 décembre, la mission longue est toujours proposée ; celle du 1er ne l'est plus.
    _il_est(monkeypatch, 5)
    ouverts = await _plans_ouverts(client, awa)
    assert [p["id"] for p in ouverts] == [mission["id"]]
    prise = await client.post(
        f"{ESPACE}/choix",
        headers=awa,
        json={"plan_id": mission["id"], "offres": [mission["offres"][0]["id"]]},
    )
    await ok(prise, 201)
    espace = await ok(await client.get(ESPACE, headers=awa))
    (affectation,) = [m for c in espace["campagnes"] for m in c["missions"]]
    assert affectation["jour"] == "2026-12-05"  # le jour de la prise
    releve = {
        "affectation_id": affectation["id"],
        "publie_le": "2026-12-05T09:00:00Z",
        "observe_le": "2026-12-05T09:30:00Z",
        "lien_publication": "https://www.facebook.com/awa/posts/77",
        "mesures": {"vues": 40},
        "revision_attendue": 0,
    }
    await ok(await client.post(f"{ESPACE}/releves", json=releve, headers=awa))

    # Après sa fin, la mission ne se prend plus.
    _il_est(monkeypatch, 11)
    assert await _plans_ouverts(client, awa) == []
    actions = await journal(app)
    assert actions.count("digital.mission_publiee") == 2


async def test_la_direction_publie_selon_la_regle_de_son_organisation(
    app: FastAPI, client: AsyncClient
) -> None:
    await nommer_editeur(client)
    # L'organisation qui porte la campagne fixe la règle de publication de sa direction.
    structure = await ok(
        await client.post(f"{API}/structures", json={"nom": "ONG Kènèya"}, headers=PROPRIETAIRE),
        201,
    )
    ca = await lancer(client, await campagne(client, structure_id=structure["id"]))
    ref = ca["reference"]
    awa, _ = await benevole(client, 10, [ref])
    direction = compte(20, "Fatou Traoré")
    await habiliter(client, direction, "direction", campagnes=[ref])
    regle = f"{API}/structures/{structure['id']}/regle-de-publication"

    # Par défaut, la direction publie seule, comme avant.
    seule = await ok(await _publier(client, ref, direction), 201)
    assert seule["statut"] == "publie" and seule["libelle_auteur"] == "Direction"

    # Le propriétaire seul règle l'organisation : « après mon accord ».
    assert (
        await client.put(regle, json={"validation_proprietaire": True}, headers=direction)
    ).status_code == 403
    reglee = await ok(
        await client.put(regle, json={"validation_proprietaire": True}, headers=PROPRIETAIRE)
    )
    assert reglee["validation_proprietaire"] is True

    attente = await ok(await _publier(client, ref, direction, titre="Les centres ouverts"), 201)
    assert attente["statut"] == "a_valider" and attente["etat"] == "a_valider"
    assert not any(o["contenu_valide"] for o in attente["offres"])
    assert [p["id"] for p in await _plans_ouverts(client, awa)] == [seule["id"]]

    # Republier par la modification du plan ne contourne pas l'accord.
    corps = {
        "jour": JOUR,
        "statut": "publie",
        "mode_choix": attente["mode_choix"],
        "max_choix": attente["max_choix"],
        "offres": [
            {
                "id": o["id"],
                "titre": o["titre"],
                "reseau": o["reseau"],
                "format": o["format"],
                "contenu_id": o["contenu_id"],
                "contenu_version": o["contenu_version"],
            }
            for o in attente["offres"]
        ],
        "revision_attendue": attente["revision"],
    }
    url = f"{API}/plans-digitaux/{attente['id']}"
    toujours = await ok(await client.put(url, json=corps, headers=direction))
    assert toujours["statut"] == "a_valider"

    # L'accord appartient au propriétaire.
    accord = f"{url}/accord"
    demande = {"accepte": True, "revision_attendue": toujours["revision"]}
    assert (await client.post(accord, json=demande, headers=direction)).status_code == 403
    publiee = await ok(await client.post(accord, json=demande, headers=PROPRIETAIRE))
    assert publiee["statut"] == "publie" and publiee["valide_le"]
    assert all(o["contenu_valide"] for o in publiee["offres"])
    assert len(await _plans_ouverts(client, awa)) == 2
    encore = {"accepte": True, "revision_attendue": publiee["revision"]}
    assert (await client.post(accord, json=encore, headers=PROPRIETAIRE)).status_code == 409

    # Un texte déjà validé repart sans nouvel accord : on valide un message une fois, pas à
    # chaque publication.
    texte_valide = publiee["offres"][0]["contenu_id"]
    reprise = await ok(
        await _publier(
            client, ref, direction, titre="Les centres ouverts", contenu_id=texte_valide
        ),
        201,
    )
    assert reprise["statut"] == "publie" and all(o["contenu_valide"] for o in reprise["offres"])
    assert len(await _plans_ouverts(client, awa)) == 3

    # Une mission renvoyée redevient un brouillon de son auteur.
    autre = await ok(await _publier(client, ref, direction, titre="Le quiz du vendredi"), 201)
    renvoi = {"accepte": False, "revision_attendue": autre["revision"]}
    renvoyee = await ok(
        await client.post(
            f"{API}/plans-digitaux/{autre['id']}/accord", json=renvoi, headers=PROPRIETAIRE
        )
    )
    assert renvoyee["statut"] == "brouillon"

    actions = await journal(app)
    for action in (
        "digital.mission_a_valider",
        "digital.mission_validee",
        "digital.mission_refusee",
        "structure.reglee",
    ):
        assert action in actions


async def test_un_accord_apres_22_h_ne_publie_pas_une_mission_du_jour(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await nommer_editeur(client)
    structure = await ok(
        await client.post(f"{API}/structures", json={"nom": "ONG Kènèya"}, headers=PROPRIETAIRE),
        201,
    )
    ca = await lancer(client, await campagne(client, structure_id=structure["id"]))
    ref = ca["reference"]
    direction = compte(20, "Fatou Traoré")
    await habiliter(client, direction, "direction", campagnes=[ref])
    regle = f"{API}/structures/{structure['id']}/regle-de-publication"
    await ok(await client.put(regle, json={"validation_proprietaire": True}, headers=PROPRIETAIRE))
    attente = await ok(await _publier(client, ref, direction), 201)
    assert attente["statut"] == "a_valider"

    # À 22 h, la mission du jour ne prendrait plus aucun choix : l'accord est refusé, avec
    # la marche à suivre ; la renvoyer à son auteur reste possible.
    _il_est(monkeypatch, 1, 22)
    accord = f"{API}/plans-digitaux/{attente['id']}/accord"
    demande = {"accepte": True, "revision_attendue": attente["revision"]}
    trop_tard = await client.post(accord, json=demande, headers=PROPRIETAIRE)
    assert trop_tard.status_code == 409 and "plus de 22 h" in trop_tard.text
    renvoyee = await ok(
        await client.post(accord, json={**demande, "accepte": False}, headers=PROPRIETAIRE)
    )
    assert renvoyee["statut"] == "brouillon"


def _png() -> bytes:
    from io import BytesIO

    from PIL import Image

    sortie = BytesIO()
    Image.new("RGB", (1080, 1080), (200, 30, 30)).save(sortie, "PNG")
    return sortie.getvalue()


async def test_le_visuel_depose_rejoint_la_mission(client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    awa, _ = await benevole(client, 10, [ref])

    async def deposer() -> Any:
        return await ok(
            await client.post(
                f"{API}/campagnes/{ref}/fichiers",
                headers=PROPRIETAIRE,
                files={"fichier": ("visuel.png", _png(), "image/png")},
                data={"atteste": "true", "categorie": "support", "pour_benevoles": "true"},
            ),
            201,
        )

    visuel = await deposer()
    mission = await ok(await _publier(client, ref, PROPRIETAIRE, fichiers=[visuel["id"]]), 201)
    # Le fichier rejoint un texte neuf avant sa validation : la mission reste proposée.
    assert mission["statut"] == "publie" and all(o["contenu_valide"] for o in mission["offres"])
    (plan_,) = await _plans_ouverts(client, awa)
    assert [s["id"] for o in plan_["offres"] for s in o["supports"]][:1] == [visuel["id"]]
    # Un fichier déjà rattaché ne se joint pas une seconde fois.
    encore = await _publier(client, ref, PROPRIETAIRE, fichiers=[visuel["id"]])
    assert encore.status_code == 422

    # Sur un texte déjà validé, un nouveau visuel fait une nouvelle version, validée du même geste
    # par le propriétaire, et la relecture du professionnel est redemandée.
    contenu_id = mission["offres"][0]["contenu_id"]
    second = await deposer()
    sans_relecture = await _publier(
        client, ref, PROPRIETAIRE, contenu_id=contenu_id, fichiers=[second["id"]],
        relu_par_professionnel=False,
    )  # fmt: skip
    assert sans_relecture.status_code == 422
    reprise = await ok(
        await _publier(client, ref, PROPRIETAIRE, contenu_id=contenu_id, fichiers=[second["id"]]),
        201,
    )
    assert reprise["offres"][0]["contenu_version"] == 2
    assert all(o["contenu_valide"] for o in reprise["offres"])


async def test_la_mission_complete_par_reseau_avec_le_lien_de_la_page(client: AsyncClient) -> None:
    """Le bénévole voit la vidéo et sa miniature dans la mission ; chaque réseau dit s'il a un
    contenu fait pour lui ; la légende porte le lien de la page où la structure a déjà publié."""
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    awa, _ = await benevole(client, 10, [ref])
    video = await ok(
        await client.post(
            f"{API}/campagnes/{ref}/fichiers",
            headers=PROPRIETAIRE,
            files={
                "fichier": ("clip.mp4", MP4, "video/mp4"),
                "miniature": ("vignette.png", _png(), "image/png"),
            },
            data={"atteste": "true", "pour_benevoles": "true", "cibles": ["whatsapp:statut"]},
        ),
        201,
    )
    lien = "https://whatsapp.com/channel/0029VaYasal"
    await ok(await _publier(client, ref, PROPRIETAIRE, fichiers=[video["id"]], lien=lien), 201)
    (plan_,) = await _plans_ouverts(client, awa)
    par_reseau = {o["reseau"]: o for o in plan_["offres"]}
    statut, facebook = par_reseau["whatsapp"], par_reseau["facebook"]
    assert statut["fait_pour_le_reseau"] and not facebook["fait_pour_le_reseau"]
    (support,) = statut["supports"]
    assert support["miniature"]["id"] == video["miniature"]["id"]
    assert support["libelles_cibles"] == ["WhatsApp · Statut"]
    # Le lien d'une chaîne WhatsApp ne va qu'aux bénévoles WhatsApp.
    assert statut["lien_page"] == lien and facebook["lien_page"] == ""
    # Les deux réseaux d'un même texte forment une seule mission à l'écran.
    assert statut["groupe"] == facebook["groupe"] and "contenu_id" not in statut


async def test_le_kit_donne_a_chaque_reseau_sa_legende_et_ses_comptes(client: AsyncClient) -> None:
    """Une légende adaptée par réseau et les comptes à identifier : chaque bénévole reçoit ceux de
    son réseau, sans rien adapter. Ils font partie du texte validé."""
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    awa, _ = await benevole(client, 10, [ref])
    tiktok = {"reseau": "tiktok", "format": "video"}
    facebook = {"reseau": "facebook", "format": "publication"}

    refus = [
        {"legendes": {"myspace": "Bonjour"}},  # réseau inconnu
        {"legendes": {"tous": "Bonjour"}},  # la légende commune est le texte à publier
        {"comptes": {"tous": ["https://facebook.com/page"]}},  # une adresse, pas un compte
        {"comptes": {"tous": ["+223 70 00 00 00"]}},  # un numéro de téléphone
        {"comptes": {"tous": ["@a"] * 11}},  # trop de comptes
    ]
    for corps in refus:
        reponse = await _publier(client, ref, PROPRIETAIRE, reseaux=[tiktok, facebook], **corps)
        assert reponse.status_code == 422, corps

    mission = await ok(
        await _publier(
            client, ref, PROPRIETAIRE,
            reseaux=[tiktok, facebook],
            legendes={"tiktok": "Dépistage gratuit 👉 parlons-en", "instagram": "Hors mission"},
            comptes={
                "tous": ["MinSanteMali", "@MinSanteMali"],
                "tiktok": ["@parlonsvih.ml"],
                "youtube": ["@Ailleurs"],
            },
        ),
        201,
    )  # fmt: skip
    (plan_,) = await _plans_ouverts(client, awa)
    par_reseau = {o["reseau"]: o for o in plan_["offres"]}
    assert par_reseau["tiktok"]["legende"] == "Dépistage gratuit 👉 parlons-en"
    assert par_reseau["tiktok"]["comptes"] == ["@MinSanteMali", "@parlonsvih.ml"]
    # Sans légende propre, le texte à publier ; les comptes communs seulement.
    texte = "Le dépistage est gratuit et confidentiel. Parlons-en."
    assert par_reseau["facebook"]["legende"] == texte
    assert par_reseau["facebook"]["comptes"] == ["@MinSanteMali"]

    # Ce qui ne sert à aucun réseau de la mission n'est pas gardé.
    contenu_id = mission["offres"][0]["contenu_id"]
    (contenu,) = [
        c
        for c in await ok(await client.get(f"{API}/campagnes/{ref}/contenus", headers=PROPRIETAIRE))
        if c["id"] == contenu_id
    ]
    assert set(contenu["legendes"]) == {"tiktok"} and set(contenu["comptes"]) == {"tous", "tiktok"}

    # Changer un compte à identifier crée une nouvelle version, à faire valider de nouveau.
    corps = {
        k: contenu[k]
        for k in ("titre", "format", "canal", "statut", "texte_publication", "mots_cles", "lien")
    }
    corrige = await ok(
        await client.patch(
            f"{API}/contenus/{contenu_id}",
            headers=PROPRIETAIRE,
            json={
                **corps,
                "statut": "a_valider",
                "legendes": contenu["legendes"],
                "comptes": {"tous": ["@MinSanteMali", "@ONUSIDA"]},
                "revision_attendue": contenu["revision"],
            },
        )
    )
    assert corrige["version"] == contenu["version"] + 1 and not corrige["approuve"]
    assert await _plans_ouverts(client, awa) == []  # le texte attend sa nouvelle validation


async def test_le_lien_du_compte_ne_va_qu_aux_benevoles_de_son_reseau(client: AsyncClient) -> None:
    """Le lien de la page Facebook va aux bénévoles Facebook, celui de la chaîne WhatsApp à ceux de
    WhatsApp ; un réseau sans lien n'en reçoit aucun, jamais celui d'une autre appli."""
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    awa, _ = await benevole(client, 10, [ref])
    reseaux = [
        {"reseau": "facebook", "format": "publication"},
        {"reseau": "whatsapp", "format": "statut"},
        {"reseau": "tiktok", "format": "video"},
    ]
    refus = [
        {"liens_comptes": {"tiktok": "https://www.facebook.com/parlonsvih"}},  # autre réseau
        {"liens_comptes": {"tous": "https://www.facebook.com/parlonsvih"}},  # réseau par réseau
        {"liens_comptes": {"facebook": "http://www.facebook.com/parlonsvih"}},  # pas en https
        {"liens_comptes": {"myspace": "https://myspace.com/parlonsvih"}},  # réseau inconnu
    ]
    for corps in refus:
        reponse = await _publier(client, ref, PROPRIETAIRE, reseaux=reseaux, **corps)
        assert reponse.status_code == 422, corps

    mission = await ok(
        await _publier(
            client, ref, PROPRIETAIRE,
            reseaux=reseaux,
            # L'ancien lien unique : une chaîne WhatsApp, qui ne va qu'aux bénévoles WhatsApp.
            lien="https://whatsapp.com/channel/0029VaParlons",
            liens_comptes={
                "facebook": "https://www.facebook.com/parlonsvih",
                "youtube": "https://www.youtube.com/@parlonsvih",  # hors mission : pas gardé
            },
        ),
        201,
    )  # fmt: skip
    (plan_,) = await _plans_ouverts(client, awa)
    par_reseau = {o["reseau"]: o for o in plan_["offres"]}
    assert par_reseau["facebook"]["lien_page"] == "https://www.facebook.com/parlonsvih"
    assert par_reseau["whatsapp"]["lien_page"] == "https://whatsapp.com/channel/0029VaParlons"
    assert par_reseau["tiktok"]["lien_page"] == ""

    contenu_id = mission["offres"][0]["contenu_id"]
    (contenu,) = [
        c
        for c in await ok(await client.get(f"{API}/campagnes/{ref}/contenus", headers=PROPRIETAIRE))
        if c["id"] == contenu_id
    ]
    assert contenu["liens_comptes"] == {"facebook": "https://www.facebook.com/parlonsvih"}
    # Repris d'avance dans « Nouvelle publication », comme les comptes à identifier.
    digital = await ok(await client.get(f"{API}/campagnes/{ref}/digital", headers=PROPRIETAIRE))
    assert [c["liens_comptes"] for c in digital["contenus_valides"]] == [contenu["liens_comptes"]]


async def test_les_horaires_se_choisissent_avant_l_envoi(client: AsyncClient) -> None:
    """Sans rien choisir : fermeture à 22 h le dernier jour, preuves jusqu'au lendemain 10 h.
    Les deux se changent avant l'envoi."""
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    horaires = await ok(
        await _publier(
            client, ref, PROPRIETAIRE, fin="2026-12-10", ferme_le="2026-12-10T20:00:00Z",
            rapports_jusquau="2026-12-11T12:00:00Z",
        ),
        201,
    )  # fmt: skip
    assert horaires["fermeture"].startswith("2026-12-10T20:00")
    assert horaires["rapports_jusquau"].startswith("2026-12-11T12:00")
    # Une fermeture avant le jour de la mission est refusée.
    avant = await _publier(client, ref, PROPRIETAIRE, ferme_le="2026-11-30T20:00:00Z")
    assert avant.status_code == 422


async def test_le_compte_tiktok_suit_la_mission_et_le_visuel_dit_son_format(
    client: AsyncClient,
) -> None:
    """Le compte TikTok est gardé même quand TikTok n'est pas un réseau de la mission : il part sur
    le statut WhatsApp et dans les relais. Chaque support dit ses dimensions, pour que l'écran
    du bénévole conseille les réseaux qui lui conviennent le mieux."""
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    awa, _ = await benevole(client, 10, [ref])
    visuel = await ok(
        await client.post(
            f"{API}/campagnes/{ref}/fichiers",
            headers=PROPRIETAIRE,
            files={"fichier": ("visuel.png", _png(), "image/png")},
            data={"atteste": "true", "categorie": "support", "pour_benevoles": "true"},
        ),
        201,
    )
    tiktok = "https://www.tiktok.com/@parlonsvih"
    await ok(
        await _publier(
            client, ref, PROPRIETAIRE, fichiers=[visuel["id"]], liens_comptes={"tiktok": tiktok}
        ),
        201,
    )
    (plan_,) = await _plans_ouverts(client, awa)
    par_reseau = {o["reseau"]: o for o in plan_["offres"]}
    assert "tiktok" not in par_reseau
    assert par_reseau["whatsapp"]["lien_tiktok"] == tiktok
    assert par_reseau["facebook"]["lien_tiktok"] == tiktok
    (support,) = par_reseau["facebook"]["supports"]
    assert support["largeur"] and support["hauteur"]
