"""Faire entrer des bénévoles en nombre : la demande nomme sa campagne et propose sa fiche, le
numéro du compte se voit à l'examen, une liste importée se retrouve par son numéro, plusieurs
demandes s'acceptent d'un coup."""

from datetime import timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import text

from campagnes import capacite, horloge
from campagnes.conservation import conserver

from .aides import (
    API,
    PROPRIETAIRE,
    activite,
    campagne,
    compte,
    corps_demande,
    demander,
    habiliter,
    journal,
    mission,
    nommer_editeur,
    numero_de,
    ok,
)
from .conftest import MIDI

DEMANDES = f"{API}/admin/demandes"


async def _a_examiner(client: AsyncClient, **filtres: Any) -> list[dict[str, Any]]:
    page = await ok(
        await client.get(DEMANDES, headers=PROPRIETAIRE, params={"statut": "en_attente", **filtres})
    )
    resultat: list[dict[str, Any]] = page["demandes"]
    return resultat


async def test_la_demande_nomme_sa_campagne_et_propose_sa_fiche(
    app: FastAPI, client: AsyncClient
) -> None:
    await nommer_editeur(client)
    ouverte = await campagne(client, recrutement_ouvert=True)
    fermee = await campagne(client, nom="Sans recrutement")
    awa = compte(10, "Awa")
    lecture = await ok(await client.get(f"{API}/demande", headers=awa))
    assert [c["reference"] for c in lecture["campagnes_ouvertes"]] == [ouverte["reference"]]
    assert lecture["telephone"] == numero_de(10)
    charte = lecture["charte"]
    assert len(charte["engagements"]) == 8 and charte["a_valider"] is True
    notice = " ".join(lecture["notice"]["paragraphes"])
    assert "numéro de téléphone de votre compte" in notice and "sauvegarde" in notice
    assert "« Mon compte »" in notice

    corps = corps_demande(lecture, campagne=ouverte["reference"])
    url = f"{API}/demande"
    for refuse, attendu in (
        ({**corps, "fiche": None}, 422),  # un bénévole propose sa fiche
        ({**corps, "majeur": False}, 422),  # à partir de 18 ans
        ({**corps, "charte_empreinte": "0" * 64}, 409),  # la charte lue n'est pas l'actuelle
        ({**corps, "charte_version": "", "charte_empreinte": ""}, 409),
        ({**corps, "campagne": fermee["reference"]}, 409),  # elle ne recrute pas
        ({**corps, "campagne": "CA-999"}, 409),
        ({**corps, "fiche": {**corps["fiche"], "telephone": "76 00 00 00"}}, 422),  # champ en trop
        ({**corps, "fiche": {**corps["fiche"], "disponibilites": ["matin", "matin"]}}, 422),
        ({**corps, "type": "equipe"}, 422),  # seul un bénévole propose une fiche
    ):
        reponse = await client.post(url, json=refuse, headers=awa)
        assert reponse.status_code == attendu, (refuse, reponse.text)

    envoyee = await ok(await client.post(url, json=corps, headers=awa))
    assert envoyee["campagne"] == {"reference": ouverte["reference"], "nom": ouverte["nom"]}
    assert envoyee["fiche"]["prenom"] == "Awa" and envoyee["majorite_declaree"] is True
    assert envoyee["charte_version"] == charte["version"]
    assert "telephone" not in envoyee and "fiche_trouvee" not in envoyee

    # À l'examen : le numéro du compte (lu dans son jeton, jamais saisi), pour rappeler Awa.
    (vue,) = await _a_examiner(client, campagne=ouverte["reference"], type="benevole")
    assert vue["telephone"] == numero_de(10) and vue["fiche_trouvee"] is None
    assert await _a_examiner(client, campagne=fermee["reference"]) == []
    assert await _a_examiner(client, type="equipe") == []

    # Accepter crée sa fiche à partir de sa demande, d'un seul geste et dans la même transaction.
    decision = {
        "action": "approuver",
        "revision_attendue": vue["revision"],
        "habilitation": {"role": "benevole", "campagnes": [ouverte["reference"]]},
    }
    sans_fiche = await client.post(
        f"{DEMANDES}/{vue['id']}/decision", json=decision, headers=PROPRIETAIRE
    )
    assert sans_fiche.status_code == 422
    await ok(
        await client.post(
            f"{DEMANDES}/{vue['id']}/decision",
            json={**decision, "creer_fiche": True},
            headers=PROPRIETAIRE,
        )
    )
    espace = await ok(await client.get(f"{API}/espace-benevole", headers=awa))
    assert espace["profil"]["telephone"] == numero_de(10)
    assert (espace["profil"]["prenom"], espace["profil"]["nom"]) == ("Awa", "Diallo")
    assert espace["profil"]["zone"] == "Lafiabougou"
    assert [d["cle"] for d in espace["profil"]["disponibilites"]] == ["matin", "week_end"]
    actions = await journal(app)
    assert actions.count("profil.cree") == 1 and "demande.approuvee" in actions


async def test_creer_une_fiche_reste_l_acte_du_responsable_de_l_annuaire(
    client: AsyncClient,
) -> None:
    ca = await campagne(client, recrutement_ouvert=True)
    direction = compte(5, "Direction")
    await habiliter(client, direction, "direction", toutes=True, nom="Direction")
    await nommer_editeur(client)  # le propriétaire tient l'annuaire, pas la direction
    demande = await demander(client, compte(10), campagne=ca["reference"])
    decision = {
        "action": "approuver",
        "revision_attendue": demande["revision"],
        "habilitation": {"role": "benevole", "campagnes": [ca["reference"]]},
        "creer_fiche": True,
    }
    url = f"{DEMANDES}/{demande['id']}/decision"
    refus = await client.post(url, json=decision, headers=direction)
    assert refus.status_code == 403 and "responsable nommé" in refus.json()["detail"]
    annuaire = await ok(await client.get(f"{API}/profils", headers=PROPRIETAIRE))
    assert annuaire["profils"] == []  # rien n'a été créé à moitié
    await ok(await client.post(url, json=decision, headers=PROPRIETAIRE))


LISTE = [
    {"prenom": "Awa", "nom": "Diallo", "telephone": "76 00 00 40", "zone": "Lafiabougou",
     "equipe": "Équipe 1", "disponibilites": "Matin, week-end", "role": "Animation"},
    {"prenom": "Binta", "nom": "Traoré", "telephone": "", "disponibilites": "soir / après-midi"},
    {"prenom": "Cheick", "nom": "Koné", "telephone": "12"},
    {"prenom": "Awa", "nom": "Bis", "telephone": "+223 76 00 00 40"},
    {"prenom": "", "nom": "Sans prénom"},
    {"prenom": "Dédé", "nom": "Sidibé", "disponibilites": "la nuit"},
]  # fmt: skip


async def test_importer_une_liste_ligne_par_ligne(app: FastAPI, client: AsyncClient) -> None:
    await nommer_editeur(client)
    url = f"{API}/profils/import"
    corps = {"lignes": LISTE, "statut_demande": "en_attente"}
    bilan = await ok(await client.post(url, json=corps, headers=PROPRIETAIRE))
    assert bilan["creees"] == 2 and bilan["doublons"] == [] and bilan["total"] == 2
    assert [e["ligne"] for e in bilan["erreurs"]] == [3, 4, 5, 6]
    assert "ligne 1" in bilan["erreurs"][1]["message"]  # même numéro que la ligne 1
    assert "la nuit" in bilan["erreurs"][3]["message"]
    annuaire = await ok(await client.get(f"{API}/profils", headers=PROPRIETAIRE))
    awa, binta = sorted(annuaire["profils"], key=lambda p: p["prenom"])
    assert awa["telephone"] == "+22376000040" and awa["disponibilites"] == ["matin", "week_end"]
    assert awa["statut_demande"] == "en_attente" and awa["equipe"] == "Équipe 1"
    assert binta["disponibilites"] == ["soir", "apres_midi"] and binta["telephone"] == ""

    # La même liste, renvoyée : le numéro déjà présent n'est pas recréé.
    encore = await ok(await client.post(url, json={"lignes": LISTE[:1]}, headers=PROPRIETAIRE))
    assert encore["creees"] == 0 and encore["doublons"] == [1] and encore["total"] == 2
    assert (
        await client.post(url, json={"lignes": [LISTE[0]] * 501}, headers=PROPRIETAIRE)
    ).status_code == 422
    assert (
        await client.post(url, json={"lignes": [{**LISTE[0], "sante": "x"}]}, headers=PROPRIETAIRE)
    ).status_code == 422
    # Seul le responsable de l'annuaire importe ; le plafond de l'annuaire tient.
    direction = compte(5, "Direction")
    await habiliter(client, direction, "direction", toutes=True, nom="Direction")
    assert (await client.post(url, json=corps, headers=direction)).status_code == 403
    app.state.parametres.profils_max = 2
    plein = await client.post(
        url, json={"lignes": [{"prenom": "Fanta", "nom": "Keïta"}]}, headers=PROPRIETAIRE
    )
    assert plein.status_code == 409 and "nombre maximal" in plein.json()["detail"]
    assert (await journal(app)).count("profil.import") == 1


async def test_accepter_plusieurs_benevoles_d_un_coup(app: FastAPI, client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await campagne(client, recrutement_ouvert=True)
    autre = await campagne(client, nom="Autre campagne")
    await ok(
        await client.post(
            f"{API}/profils/import",
            headers=PROPRIETAIRE,
            json={"lignes": LISTE[:1], "statut_demande": "en_attente"},
        )
    )
    connue = await demander(client, compte(40, "Awa"), campagne=ca["reference"])
    nouvelle = await demander(
        client, compte(41, "Binta"), nom="Binta Traoré", campagne=ca["reference"]
    )
    sans_campagne = await demander(client, compte(42, "Cheick"), nom="Cheick Koné")
    equipe = await demander(client, compte(43, "Dédé"), "equipe", "Dédé Sidibé")

    # À l'examen, la fiche importée est reconnue par le numéro du compte.
    vues = {d["nom"]: d for d in await _a_examiner(client)}
    trouvee = vues["Awa Diallo"]["fiche_trouvee"]
    assert trouvee["prenom"] == "Awa" and trouvee["statut_demande"] == "en_attente"
    assert vues["Binta Traoré"]["fiche_trouvee"] is None

    choisies = [
        {"id": d["id"], "revision_attendue": d["revision"]}
        for d in (connue, nouvelle, sans_campagne, equipe)
    ]
    perimee = {"id": connue["id"], "revision_attendue": 9}
    inconnue = {"id": "00000000-0000-7000-8000-000000000000", "revision_attendue": 1}
    resultat = await ok(
        await client.post(
            f"{DEMANDES}/decisions",
            headers=PROPRIETAIRE,
            json={"demandes": [*choisies[1:], perimee, inconnue]},
        )
    )
    assert resultat["acceptees"] == [nouvelle["id"]]
    motifs = {r["nom"] or "inconnue": r["motif"] for r in resultat["refus"]}
    assert "ne nomme pas de campagne" in motifs["Cheick Koné"]
    assert "bénévoles" in motifs["Dédé Sidibé"]
    assert "changé depuis votre lecture" in motifs["Awa Diallo"]
    assert motifs["inconnue"] == "Demande inconnue"

    # Avec des campagnes nommées, la demande sans campagne passe aussi. Celle d'Awa, dont le
    # numéro (non vérifié) est déjà dans l'annuaire, n'est jamais liée d'office : elle est
    # rendue, pour être examinée seule.
    suite = await ok(
        await client.post(
            f"{DEMANDES}/decisions",
            headers=PROPRIETAIRE,
            json={"demandes": choisies[:1] + choisies[2:3], "campagnes": [autre["reference"]]},
        )
    )
    assert suite["acceptees"] == [sans_campagne["id"]]
    (rendue,) = suite["refus"]
    assert rendue["id"] == connue["id"] and "porte déjà le numéro" in rendue["motif"]

    # Seule, et en nommant la fiche après l'avoir comparée à la demande, elle passe.
    await ok(
        await client.post(
            f"{DEMANDES}/{connue['id']}/decision",
            headers=PROPRIETAIRE,
            json={
                "action": "approuver",
                "revision_attendue": connue["revision"],
                "habilitation": {
                    "role": "benevole",
                    "campagnes": [autre["reference"]],
                    "profil_id": trouvee["id"],
                },
            },
        )
    )
    assert (await ok(await client.get(f"{API}/moi", headers=compte(40))))["campagnes"] == [
        autre["reference"]
    ]
    assert (await ok(await client.get(f"{API}/moi", headers=compte(41))))["campagnes"] == [
        ca["reference"]
    ]
    annuaire = await ok(await client.get(f"{API}/profils", headers=PROPRIETAIRE))
    # Trois fiches, pas quatre : celle d'Awa est la fiche importée, retenue par l'acceptation.
    assert sorted((p["prenom"], p["statut_demande"]) for p in annuaire["profils"]) == [
        ("Awa", "approuvee"),
        ("Binta", "approuvee"),
        ("Cheick", "approuvee"),
    ]
    restantes = await _a_examiner(client)
    assert [d["nom"] for d in restantes] == ["Dédé Sidibé"]
    assert (await journal(app)).count("demande.approuvee") == 3
    trop = [{"id": connue["id"], "revision_attendue": 1}] * 51
    assert (
        await client.post(f"{DEMANDES}/decisions", headers=PROPRIETAIRE, json={"demandes": trop})
    ).status_code == 422


async def test_en_lot_sans_tenir_l_annuaire(client: AsyncClient) -> None:
    """Qui gère les accès sans tenir l'annuaire n'accepte personne en lot : une fiche existante
    se lie seulement à l'examen d'une demande seule, une fiche nouvelle attend le responsable
    de l'annuaire."""
    await nommer_editeur(client)
    ca = await campagne(client, recrutement_ouvert=True)
    direction = compte(5, "Direction")
    await habiliter(client, direction, "direction", toutes=True, nom="Direction")
    await ok(
        await client.post(f"{API}/profils/import", headers=PROPRIETAIRE, json={"lignes": LISTE[:1]})
    )
    connue = await demander(client, compte(40, "Awa"), campagne=ca["reference"])
    nouvelle = await demander(client, compte(41), nom="Binta Traoré", campagne=ca["reference"])
    resultat = await ok(
        await client.post(
            f"{DEMANDES}/decisions",
            headers=direction,
            json={
                "demandes": [
                    {"id": d["id"], "revision_attendue": d["revision"]} for d in (connue, nouvelle)
                ]
            },
        )
    )
    assert resultat["acceptees"] == []
    motifs = {r["id"]: r["motif"] for r in resultat["refus"]}
    assert "porte déjà le numéro" in motifs[connue["id"]]
    assert "responsable nommé de l'annuaire" in motifs[nouvelle["id"]]
    # Les demandes refusées par le lot sont restées en attente, intactes.
    restantes = {d["id"]: d["revision"] for d in await _a_examiner(client)}
    assert restantes == {connue["id"]: connue["revision"], nouvelle["id"]: nouvelle["revision"]}


async def test_une_fiche_sans_suite_ne_reste_pas(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await nommer_editeur(client)
    ca = await campagne(client, fin_le="2027-06-30")  # sa propre échéance est plus tard
    await ok(
        await client.post(f"{API}/profils/import", headers=PROPRIETAIRE, json={"lignes": LISTE[:2]})
    )
    annuaire = await ok(await client.get(f"{API}/profils", headers=PROPRIETAIRE))
    awa, _binta = sorted(annuaire["profils"], key=lambda p: p["prenom"])
    await mission(client, ca["reference"], awa, await activite(client, ca["reference"]))
    async with app.state.sessions() as session:
        await session.execute(text("UPDATE profils SET modifie_le = :le"), {"le": MIDI})
        await session.commit()

    async def nettoyer(jours: int) -> int:
        monkeypatch.setattr(horloge, "maintenant", lambda: MIDI + timedelta(days=jours))
        return (await conserver(app.state.sessions, app.state.parametres)).fiches_sans_suite

    assert await nettoyer(89) == 0
    # Binta n'a ni mission ni accès : sa fiche part. Celle d'Awa suit sa campagne.
    assert await nettoyer(91) == 1
    async with app.state.sessions() as session:
        assert await capacite.valeur(session, "profils") == 1
        prenoms = (await session.execute(text("SELECT prenom FROM profils"))).scalars().all()
    assert prenoms == ["Awa"]


async def test_le_proprietaire_regle_le_responsable_de_la_notice(
    app: FastAPI, client: AsyncClient
) -> None:
    url = f"{API}/admin/notice"
    awa = compte(70, "Awa")
    avant = await ok(await client.get(f"{API}/demande", headers=awa))
    assert avant["notice"]["a_valider"] is True
    assert (await ok(await client.get(url, headers=PROPRIETAIRE)))["a_valider"] is True

    # Seul le propriétaire règle ces coordonnées.
    mariam = compte(71, "Mariam")
    await habiliter(client, mariam, "direction", toutes=True, nom="Mariam")
    coordonnees = {"responsable": "Yasal Santé, Bamako", "contact": "yasal@exemple.org"}
    assert (await client.put(url, json=coordonnees, headers=mariam)).status_code == 403
    assert (await client.get(url, headers=mariam)).status_code == 403
    assert (await client.put(url, json=coordonnees, headers=awa)).status_code == 403

    reglees = await ok(await client.put(url, json=coordonnees, headers=PROPRIETAIRE))
    assert reglees == {**coordonnees, "a_valider": False}
    apres = (await ok(await client.get(f"{API}/demande", headers=awa)))["notice"]
    assert apres["a_valider"] is False and apres["responsable"] == "Yasal Santé, Bamako"
    assert "yasal@exemple.org" in apres["paragraphes"][-2]
    assert apres["paragraphes"][-1] == "Responsable de ces données : Yasal Santé, Bamako."
    assert not any("Projet de notice" in p for p in apres["paragraphes"])
    # La notice a changé : une demande faite sur l'ancienne lecture doit la relire.
    assert apres["empreinte"] != avant["notice"]["empreinte"]
    perimee = await client.post(f"{API}/demande", json=corps_demande(avant), headers=awa)
    assert perimee.status_code == 409
    await demander(client, awa)

    # Effacées, les coordonnées reviennent à celles du serveur (vides ici) : notice en projet.
    videes = await ok(
        await client.put(url, json={"responsable": "", "contact": ""}, headers=PROPRIETAIRE)
    )
    assert videes["a_valider"] is True
    illisible = await client.put(url, json={"contact": "a\x07b"}, headers=PROPRIETAIRE)
    assert illisible.status_code == 422
    assert (await journal(app)).count("notice.coordonnees") == 2
