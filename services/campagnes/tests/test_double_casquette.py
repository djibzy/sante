"""Double casquette : la direction ou le responsable des bénévoles, lié à sa propre fiche de
l'annuaire, publie et rend ses missions comme un bénévole, sans perdre son rôle d'équipe."""

from typing import Any

from httpx import AsyncClient

from .aides import (
    API,
    PROPRIETAIRE,
    activite,
    benevole,
    campagne,
    compte,
    contenu_valide,
    habiliter,
    lancer,
    mission,
    nommer_editeur,
    offre,
    ok,
    plan,
    profil,
)
from .test_digital import _choisir, _declarer, _missions, _releve

ESPACE = f"{API}/espace-benevole"


async def _decor(client: AsyncClient) -> tuple[dict[str, Any], dict[str, Any]]:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    return ca, await contenu_valide(client, ca["reference"])


async def test_sans_fiche_la_direction_prend_des_missions(client: AsyncClient) -> None:
    """Sans passer par un accès de bénévole : sa fiche se crée au premier passage, à son nom,
    et reste la même ensuite."""
    ca, contenu = await _decor(client)
    reference = ca["reference"]
    direction = compte(20, "Mariam Diarra")
    await habiliter(client, direction, "direction", campagnes=[reference], nom="Mariam Diarra")
    moi = await ok(await client.get(f"{API}/moi", headers=direction))
    assert moi["role"] == "direction" and moi["casquette_benevole"] is True

    espace = await ok(await client.get(ESPACE, headers=direction))
    assert (espace["profil"]["prenom"], espace["profil"]["nom"]) == ("Mariam", "Diarra")
    assert [c["reference"] for c in espace["campagnes"]] == [reference]
    plan_ = await plan(client, reference, [offre(contenu)])
    await ok(await _choisir(client, direction, plan_, 0), 201)
    (sienne,) = await _missions(client, direction)
    assert sienne["titre"]
    # Une seule fiche, liée une fois pour toutes ; elle garde son rôle d'équipe.
    profils = await ok(await client.get(f"{API}/profils", headers=PROPRIETAIRE))
    assert sum(1 for p in profils["profils"] if p["nom"] == "Diarra") == 1
    await ok(await client.get(f"{API}/profils", headers=direction))


async def test_la_fiche_de_l_annuaire_qui_porte_son_numero_est_reprise(client: AsyncClient) -> None:
    ca, _ = await _decor(client)
    direction = compte(22, "Mariam Diarra")
    await profil(
        client, prenom="Mariam", nom="Diarra", telephone="76 00 00 22", zone="Badalabougou"
    )
    await habiliter(
        client, direction, "direction", campagnes=[ca["reference"]], nom="Mariam Diarra"
    )
    espace = await ok(await client.get(ESPACE, headers=direction))
    # La fiche qui porte son numéro, avec ce que l'annuaire en savait.
    assert espace["profil"]["zone"] == "Badalabougou"
    profils = await ok(await client.get(f"{API}/profils", headers=PROPRIETAIRE))
    assert sum(1 for p in profils["profils"] if p["nom"] == "Diarra") == 1


async def test_la_direction_publie_comme_un_benevole(client: AsyncClient) -> None:
    ca, contenu = await _decor(client)
    reference = ca["reference"]
    fiche = await profil(client, prenom="Mariam", nom="Traoré", telephone="76 55 44 33")
    direction = compte(21, "Mariam Traoré")
    await habiliter(client, direction, "direction", toutes=True, profil_id=fiche["id"])

    moi = await ok(await client.get(f"{API}/moi", headers=direction))
    assert moi["role"] == "direction" and moi["casquette_benevole"] is True
    # Elle garde son rôle d'équipe : l'annuaire et le pilotage lui restent ouverts.
    await ok(await client.get(f"{API}/profils", headers=direction))
    await ok(
        await client.get(f"{API}/campagnes/{reference}/publications-du-jour", headers=direction)
    )

    # Sous sa casquette de bénévole : sa fiche, et les campagnes de son accès (toutes).
    espace = await ok(await client.get(ESPACE, headers=direction))
    assert espace["profil"]["prenom"] == "Mariam"
    assert reference in {c["reference"] for c in espace["campagnes"]}

    # Elle choisit une publication du jour et la déclare, comme les autres.
    plan_ = await plan(client, reference, [offre(contenu)])
    await ok(await _choisir(client, direction, plan_, 0), 201)
    (sienne,) = await _missions(client, direction)
    releve = await ok(await _declarer(client, direction, _releve(sienne)))
    assert releve["statut"] == "soumis"

    # L'équipe la voit dans l'écran du jour, parmi ceux qui ont publié.
    jour = await ok(
        await client.get(f"{API}/campagnes/{reference}/publications-du-jour", headers=PROPRIETAIRE)
    )
    assert [b["etat"] for b in jour["benevoles"] if b["nom"] == "Mariam Traoré"] == ["publie"]

    # Une mission de terrain lui est confiée : elle y répond depuis son espace.
    seance = await activite(client, reference, titre="Causerie au marché")
    confiee = await mission(client, reference, fiche, seance)
    reponse = await ok(
        await client.post(
            f"{ESPACE}/missions/{confiee['id']}/reponse",
            headers=direction,
            json={"reponse": "accepter", "revision_attendue": confiee["revision"]},
        )
    )
    assert reponse["reponse"] == "acceptee"


async def test_le_responsable_aussi_et_une_fiche_n_a_qu_un_compte(client: AsyncClient) -> None:
    ca, _ = await _decor(client)
    reference = ca["reference"]
    awa, fiche_awa = await benevole(client, 30, [reference])
    responsable = compte(31, "Oumar, responsable")
    # La fiche d'une bénévole déjà liée à son compte ne se lie pas à un autre.
    await habiliter(
        client,
        responsable,
        "responsable_benevoles",
        campagnes=[reference],
        profil_id=fiche_awa["id"],
        attendu=409,
    )
    fiche = await profil(client, prenom="Oumar", nom="Coulibaly", telephone="76 11 22 33")
    autre = compte(32, "Oumar Coulibaly")
    await habiliter(
        client, autre, "responsable_benevoles", campagnes=[reference], profil_id=fiche["id"]
    )
    espace = await ok(await client.get(ESPACE, headers=autre))
    assert [c["reference"] for c in espace["campagnes"]] == [reference]
    # La bénévole, elle, ne change pas.
    await ok(await client.get(ESPACE, headers=awa))


async def test_un_partenaire_n_a_jamais_de_fiche(client: AsyncClient) -> None:
    ca, _ = await _decor(client)
    fiche = await profil(client, prenom="Kadi", nom="Sangaré", telephone="76 99 88 77")
    partenaire = compte(40, "Kadi")
    reponse = await client.post(
        f"{API}/structures", headers=PROPRIETAIRE, json={"nom": "ONG Santé"}
    )
    structure = await ok(reponse, 201)
    await habiliter(
        client,
        partenaire,
        "partenaire",
        campagnes=[ca["reference"]],
        structure_id=structure["id"],
        profil_id=fiche["id"],
        attendu=422,
    )
