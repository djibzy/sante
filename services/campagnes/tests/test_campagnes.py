"""Cadrage, prérequis de lancement, cycle de vie, activités comptées sans petits nombres,
contenus validés par version, schémas fermés et conflits de révision."""

from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from campagnes.models import Activite

from .aides import (
    API,
    PROPRIETAIRE,
    activite,
    campagne,
    compte,
    contenu_valide,
    habiliter,
    journal,
    lancer,
    ok,
)


async def _cycle(client: AsyncClient, ca: dict[str, Any], cycle: str) -> Any:
    return await client.post(
        f"{API}/campagnes/{ca['reference']}/cycle",
        headers=PROPRIETAIRE,
        json={"cycle": cycle, "revision_attendue": ca["revision"]},
    )


def _cadrage(ca: dict[str, Any], **changements: Any) -> dict[str, Any]:
    champs = (
        "nom", "theme", "mode", "region", "commune", "lieux", "public", "taille_audience",
        "langues", "debut_le", "fin_le", "objectif", "changement", "canaux",
        "relecture_clinique_requise", "portail_partenaire", "objectif_partenaire",
    )  # fmt: skip
    return {**{c: ca[c] for c in champs}, "revision_attendue": ca["revision"], **changements}


async def test_cadrage_et_perimetre(app: FastAPI, client: AsyncClient) -> None:
    ca = await campagne(client)
    autre = await campagne(client, nom="Novembre bleu")
    assert (ca["reference"], autre["reference"]) == ("CA-101", "CA-102")
    # Sans date fixée : fin de campagne + 30 jours. Fixée, elle ne précède pas la fin.
    assert ca["cycle"] == "brouillon" and ca["conservation_jusqu_au"] == "2027-01-30"
    assert ca["conservation_fixee"] is None and ca["prerequis"]["pret"] is False
    trop_tot = _cadrage(ca, conservation_jusqu_au="2026-12-15")
    assert (
        await client.patch(f"{API}/campagnes/CA-101", json=trop_tot, headers=PROPRIETAIRE)
    ).status_code == 422
    ca = await ok(
        await client.patch(
            f"{API}/campagnes/CA-101",
            json=_cadrage(ca, conservation_jusqu_au="2027-03-01"),
            headers=PROPRIETAIRE,
        )
    )
    assert ca["conservation_jusqu_au"] == ca["conservation_fixee"] == "2027-03-01"

    mariam, direction = compte(2, "Mariam"), compte(3, "Direction limitée")
    await habiliter(client, mariam, "responsable_benevoles", campagnes=["CA-101"])
    await habiliter(client, direction, "direction", campagnes=["CA-101"])
    # Le responsable des bénévoles lit le cadrage, pas les accords ni le portail partenaire.
    vue = await ok(await client.get(f"{API}/campagnes/CA-101", headers=mariam))
    assert vue["objectif"] == ca["objectif"]
    assert "validation_direction" not in vue and "prerequis" not in vue
    assert [
        c["reference"] for c in await ok(await client.get(f"{API}/campagnes", headers=mariam))
    ] == ["CA-101"]
    # Hors périmètre : la campagne est « inconnue », pour tous les chemins.
    for chemin in ("", "/activites", "/affectations", "/digital"):
        reponse = await client.get(f"{API}/campagnes/CA-102{chemin}", headers=mariam)
        assert reponse.status_code == 404, chemin
    assert (await client.get(f"{API}/campagnes/CA-102/bilan", headers=direction)).status_code == 404
    # Il ne cadre pas, et une direction limitée n'ouvre pas de campagne.
    corps = _cadrage(ca, nom="Autre nom")
    assert (
        await client.patch(f"{API}/campagnes/CA-101", json=corps, headers=mariam)
    ).status_code == 403
    assert (
        await client.post(f"{API}/campagnes", json={"nom": "X2"}, headers=direction)
    ).status_code == 403

    corrigee = await ok(
        await client.patch(
            f"{API}/campagnes/CA-101",
            json=_cadrage(ca, public="Jeunes et parents"),
            headers=direction,
        )
    )
    assert corrigee["public"] == "Jeunes et parents" and corrigee["revision"] == ca["revision"] + 1
    # Une saisie faite sur une ancienne version n'écrase rien.
    perimee = await client.patch(
        f"{API}/campagnes/CA-101", json=_cadrage(ca, public="Écrasement"), headers=PROPRIETAIRE
    )
    assert (
        perimee.status_code == 409 and perimee.json()["detail"]["revision"] == corrigee["revision"]
    )
    assert (await journal(app)).count("campagne.modifiee") == 2  # la conservation, le public


async def test_schemas_fermes(client: AsyncClient) -> None:
    refus = [
        {"nom": "Campagne", "champ_inconnu": 1},
        {"nom": "Campagne", "objectif": "x" * 201},
        {"nom": "Campagne", "mode": "radio"},
        {"nom": "Campagne", "debut_le": "2026-12-10", "fin_le": "2026-12-01"},
        {"nom": "Campagne", "objectif": "ligne\x00nulle"},
        {"nom": "C"},
    ]
    for corps in refus:
        reponse = await client.post(f"{API}/campagnes", json=corps, headers=PROPRIETAIRE)
        assert reponse.status_code == 422, corps
    assert await ok(await client.get(f"{API}/campagnes", headers=PROPRIETAIRE)) == []


async def test_prerequis_et_cycle_de_vie(client: AsyncClient) -> None:
    ca = await campagne(client)
    manque = await _cycle(client, ca, "pret")
    assert manque.status_code == 409 and "Prérequis manquants" in manque.json()["detail"]
    saut = await _cycle(client, ca, "en_cours")
    assert saut.status_code == 409  # pas de saut d'état

    validations = {
        "validation_medicale": True,
        "validation_direction": True,
        "validation_structure": False,
        "relecteur_clinique": "",
        "reference_validations": "Compte rendu du 28 novembre",
        "revision_attendue": ca["revision"],
    }
    url = f"{API}/campagnes/{ca['reference']}/validations"
    sans_relecteur = await client.put(url, json=validations, headers=PROPRIETAIRE)
    assert sans_relecteur.status_code == 422  # un accord médical nomme son relecteur
    validations["relecteur_clinique"] = "Dr Keïta"
    ca = await ok(await client.put(url, json=validations, headers=PROPRIETAIRE))
    assert ca["prerequis"]["manquants"] == [
        "Lieux de terrain renseignés, au moins une activité avec son lieu"
    ]
    await activite(client, ca["reference"])
    ca = await ok(await _cycle(client, ca, "pret"))
    ca = await ok(await _cycle(client, ca, "en_cours"))
    assert ca["libelle_cycle"] == "En cours"

    # Lancée, la campagne garde ses accords et ses prérequis.
    retrait = await client.put(
        url,
        json={**validations, "validation_direction": False, "revision_attendue": ca["revision"]},
        headers=PROPRIETAIRE,
    )
    assert retrait.status_code == 409
    sans_public = await client.patch(
        f"{API}/campagnes/{ca['reference']}", json=_cadrage(ca, public=""), headers=PROPRIETAIRE
    )
    assert sans_public.status_code == 409

    ca = await ok(await _cycle(client, ca, "cloturee"))
    assert ca["ouverte"] is False
    fermee = await client.patch(
        f"{API}/campagnes/{ca['reference']}", json=_cadrage(ca, nom="Après"), headers=PROPRIETAIRE
    )
    assert fermee.status_code == 409
    nouvelle = await client.post(
        f"{API}/campagnes/{ca['reference']}/activites",
        json={"titre": "Trop tard"},
        headers=PROPRIETAIRE,
    )
    assert nouvelle.status_code == 409
    # Une campagne clôturée se rouvre, puis se clôture de nouveau ; archivée, elle ne bouge plus.
    ca = await ok(await _cycle(client, ca, "en_cours"))
    assert ca["ouverte"] is True
    ca = await ok(await _cycle(client, ca, "cloturee"))
    ca = await ok(await _cycle(client, ca, "archivee"))
    assert ca["cycle"] == "archivee"
    assert (await _cycle(client, ca, "en_cours")).status_code == 409


async def test_pause_et_reprise(client: AsyncClient) -> None:
    ca = await lancer(client, await campagne(client))
    assert (await _cycle(client, ca, "archivee")).status_code == 409
    ca = await ok(await _cycle(client, ca, "en_pause"))
    assert ca["cycle"] == "en_pause" and ca["libelle_cycle"] == "En pause"
    assert ca["ouverte"] is True  # la coordination continue de préparer
    ca = await ok(await _cycle(client, ca, "en_cours"))
    ca = await ok(await _cycle(client, ca, "en_pause"))
    assert (await ok(await _cycle(client, ca, "cloturee")))["cycle"] == "cloturee"


async def test_une_campagne_pour_une_structure_attend_son_accord(client: AsyncClient) -> None:
    structure = await ok(
        await client.post(
            f"{API}/structures", json={"nom": "Clinique Pasteur"}, headers=PROPRIETAIRE
        ),
        201,
    )
    ca = await campagne(client, structure_id=structure["id"], mode="digitale", lieux="")
    assert ca["structure"] == {"id": structure["id"], "nom": "Clinique Pasteur"}
    cles = [c["cle"] for c in ca["prerequis"]["controles"]]
    assert "structure" in cles and "lieux" not in cles and "canaux" in cles
    inconnue = await client.post(
        f"{API}/campagnes",
        json={"nom": "Autre", "structure_id": "00000000-0000-7000-8000-000000000000"},
        headers=PROPRIETAIRE,
    )
    assert inconnue.status_code == 422


async def test_activites_et_comptages(app: FastAPI, client: AsyncClient) -> None:
    ca = await campagne(client)
    url = f"{API}/campagnes/{ca['reference']}/activites"
    refus = [
        {"titre": "Sans lieu", "statut": "confirmee", "jour": "2026-12-02"},
        {"titre": "Sans date", "statut": "confirmee", "lieu": "Marché"},
        {"titre": "Une seule heure", "heure_debut": "09:00"},
        {"titre": "À l'envers", "heure_debut": "11:00", "heure_fin": "09:00"},
        {"titre": "Sans preuve", "observe": 40},
        {"titre": "Petit nombre", "observe": 3, "preuve": "Feuille"},
        {"titre": "Zéro", "observe": 0, "preuve": "Feuille"},
        {"titre": "Texte", "observe": "quelques-uns", "preuve": "Feuille"},
        {"titre": "Sans comptage", "statut": "realisee", "jour": "2026-12-02", "lieu": "Marché"},
        {"titre": "Note libre", "note": "Awa était malade"},
    ]
    for corps in refus:
        reponse = await client.post(url, json=corps, headers=PROPRIETAIRE)
        assert reponse.status_code == 422, corps
    assert "moins de 5" in (await client.post(url, json=refus[5], headers=PROPRIETAIRE)).text

    creee = await activite(client, ca["reference"])
    realisee = {
        "titre": creee["titre"],
        "jour": creee["jour"],
        "lieu": creee["lieu"],
        "prevu": 60,
        "observe": "moins de 5",
        "preuve": "Feuille de comptage n° 3",
        "statut": "realisee",
        "revision_attendue": creee["revision"],
    }
    modifiee = await ok(
        await client.patch(f"{API}/activites/{creee['id']}", json=realisee, headers=PROPRIETAIRE)
    )
    assert modifiee["observe"] == "moins de 5" and modifiee["libelle_statut"] == "Réalisée"
    async with app.state.sessions() as session:
        gardee = await session.scalar(select(Activite))
        assert (
            gardee.observe is None and gardee.observe_petit
        )  # le nombre exact n'existe nulle part
    perimee = await client.patch(
        f"{API}/activites/{creee['id']}", json=realisee, headers=PROPRIETAIRE
    )
    assert perimee.status_code == 409

    # Le responsable des bénévoles tient les activités de ses campagnes, pas celles des autres.
    mariam = compte(2, "Mariam")
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[ca["reference"]])
    stand = {"titre": "Stand au marché", "partage_partenaire": True}
    sienne = await ok(await client.post(url, json=stand, headers=mariam), 201)
    # Ce que voient les partenaires se décide au pilotage : sa case reste sans effet.
    assert sienne["partage_partenaire"] is False
    partagee = await ok(
        await client.patch(
            f"{API}/activites/{sienne['id']}",
            json={**stand, "revision_attendue": sienne["revision"]},
            headers=PROPRIETAIRE,
        )
    )
    assert partagee["partage_partenaire"] is True
    gardee_ = await ok(
        await client.patch(
            f"{API}/activites/{sienne['id']}",
            json={"titre": "Stand au grand marché", "revision_attendue": partagee["revision"]},
            headers=mariam,
        )
    )
    assert gardee_["partage_partenaire"] is True and gardee_["titre"] == "Stand au grand marché"
    autre = await campagne(client, nom="Autre campagne")
    ailleurs = await activite(client, autre["reference"])
    hors = await client.patch(
        f"{API}/activites/{ailleurs['id']}",
        json={"titre": "Intrusion", "revision_attendue": ailleurs["revision"]},
        headers=mariam,
    )
    assert hors.status_code == 404

    app.state.parametres.activites_max_par_campagne = 2
    pleine = await client.post(url, json={"titre": "Une de trop"}, headers=PROPRIETAIRE)
    assert pleine.status_code == 409


async def test_contenus_valides_par_version(client: AsyncClient) -> None:
    ca = await campagne(client)
    url = f"{API}/campagnes/{ca['reference']}/contenus"
    texte = {"titre": "Où se faire dépister", "texte_publication": "Le dépistage est gratuit."}
    pret = await client.post(url, json={**texte, "statut": "pret"}, headers=PROPRIETAIRE)
    assert pret.status_code == 422  # prêt sans accord
    contenu = await ok(await client.post(url, json=texte, headers=PROPRIETAIRE), 201)
    assert contenu["version"] == 1 and contenu["approuve"] is False

    valider = f"{API}/contenus/{contenu['id']}/validation"
    accord = {
        "valide_direction": True,
        "valide_medical": False,
        "relecteur": "",
        "reference": "Validation du 28 novembre",
        "revision_attendue": contenu["revision"],
    }
    sans_relecture = await client.post(valider, json=accord, headers=PROPRIETAIRE)
    assert sans_relecture.status_code == 422  # la campagne exige une relecture clinique
    accord |= {"valide_medical": True, "relecteur": "Dr Keïta"}
    sans_reference = await client.post(
        valider, json={**accord, "reference": ""}, headers=PROPRIETAIRE
    )
    assert sans_reference.status_code == 422
    contenu = await ok(await client.post(valider, json=accord, headers=PROPRIETAIRE))
    assert contenu["approuve"] and contenu["version_approuvee"] == 1

    modifier = f"{API}/contenus/{contenu['id']}"
    publie = {**texte, "statut": "publie", "revision_attendue": contenu["revision"]}
    sans_lien = await client.patch(modifier, json=publie, headers=PROPRIETAIRE)
    assert sans_lien.status_code == 422
    prive = await client.patch(
        modifier, json={**publie, "lien": "https://facebook.com/login"}, headers=PROPRIETAIRE
    )
    assert prive.status_code == 422
    contenu = await ok(
        await client.patch(
            modifier,
            json={**publie, "lien": "https://facebook.com/yasal/posts/1"},
            headers=PROPRIETAIRE,
        )
    )
    assert contenu["statut"] == "publie" and contenu["approuve"] and contenu["version"] == 1

    # Corriger le texte crée une version, qui n'est plus validée ; « prêt » redevient impossible.
    corrige = {**texte, "texte_publication": "Le dépistage est gratuit et confidentiel."}
    encore_pret = await client.patch(
        modifier, json={**corrige, "statut": "pret", "revision_attendue": contenu["revision"]},
        headers=PROPRIETAIRE,
    )  # fmt: skip
    assert encore_pret.status_code == 422
    contenu = await ok(
        await client.patch(
            modifier,
            json={**corrige, "statut": "a_valider", "revision_attendue": contenu["revision"]},
            headers=PROPRIETAIRE,
        )
    )
    assert contenu["version"] == 2 and not contenu["approuve"] and not contenu["valide_direction"]

    # Le responsable des bénévoles ne lit pas les contenus en préparation.
    mariam = compte(2)
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[ca["reference"]])
    assert (await client.get(url, headers=mariam)).status_code == 403
    assert len(await ok(await client.get(url, headers=PROPRIETAIRE))) == 1


async def test_lancer_reunit_les_prerequis(client: AsyncClient) -> None:
    ca = await lancer(client, await campagne(client))
    assert ca["cycle"] == "en_cours" and ca["prerequis"]["pret"]


async def test_copier_une_campagne(client: AsyncClient, app: FastAPI) -> None:
    ca = await campagne(client, portail_partenaire=True)
    ref = ca["reference"]
    await activite(client, ref, titre="Causerie", partage_partenaire=True)
    await contenu_valide(client, ref)
    copier = f"{API}/campagnes/{ref}/copie"
    mariam = compte(30, "Mariam")
    await habiliter(client, mariam, "direction", campagnes=[ref], nom="Mariam")
    assert (await client.post(copier, headers=mariam)).status_code == 403

    copie = await ok(await client.post(copier, headers=PROPRIETAIRE), 201)
    assert copie["reference"] != ref and copie["cycle"] == "brouillon"
    assert copie["nom"] == f"Copie de {ca['nom']}" and copie["public"] == ca["public"]
    # À dater, à faire valider, à ouvrir de nouveau : rien de tout cela ne se recopie.
    assert copie["debut_le"] is None and copie["fin_le"] is None
    assert copie["portail_partenaire"] is False and copie["recrutement_ouvert"] is False
    base = f"{API}/campagnes/{copie['reference']}"
    (causerie,) = await ok(await client.get(f"{base}/activites", headers=PROPRIETAIRE))
    assert causerie["titre"] == "Causerie" and causerie["jour"] is None
    assert causerie["responsable"] == "" and causerie["partage_partenaire"] is False
    (texte,) = await ok(await client.get(f"{base}/contenus", headers=PROPRIETAIRE))
    assert texte["statut"] == "idee" and texte["version_approuvee"] is None
    assert "campagne.copiee" in await journal(app)
