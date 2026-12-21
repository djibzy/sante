"""Le pilotage : plan d'action, risques, indicateurs par semaine, calendrier des publications,
préparation des activités, évaluation, rapport."""

from datetime import timedelta
from io import BytesIO
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pypdf import PdfReader

from campagnes import horloge
from campagnes.conservation import conserver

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
    mission,
    nommer_editeur,
    ok,
)
from .conftest import MIDI


async def _cycle(client: AsyncClient, ca: dict[str, Any], cycle: str) -> dict[str, Any]:
    resultat: dict[str, Any] = await ok(
        await client.post(
            f"{API}/campagnes/{ca['reference']}/cycle",
            headers=PROPRIETAIRE,
            json={"cycle": cycle, "revision_attendue": ca["revision"]},
        )
    )
    return resultat


async def _responsable(client: AsyncClient, reference: str) -> dict[str, str]:
    entetes = compte(30, "Mariam Coulibaly")
    await habiliter(client, entetes, "responsable_benevoles", campagnes=[reference], nom="Mariam")
    return entetes


async def test_le_plan_type_se_propose_puis_se_corrige(client: AsyncClient, app: FastAPI) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    actions = f"{API}/campagnes/{ref}/actions"
    vide = await ok(await client.get(actions, headers=PROPRIETAIRE))
    assert vide["actions"] == [] and len(vide["phases"]) == 5

    plan = await ok(await client.post(f"{actions}/plan-type", headers=PROPRIETAIRE), 201)
    proposees = plan["actions"]
    assert len(proposees) == 17
    assert [a["phase"] for a in proposees[:3]] == ["analyse", "analyse", "strategie"]
    # Datées d'après la campagne (1er au 31 décembre) : quatre semaines avant, puis après la fin.
    assert proposees[0]["echeance"] == "2026-11-03" and proposees[-1]["echeance"] == "2027-01-14"
    # Le pré-test attend les messages relus ; une action dont l'échéance est passée est en retard.
    essai = next(a for a in proposees if a["titre"].startswith("Essayer les messages"))
    assert essai["attend"].startswith("Rédiger les messages") and essai["en_retard"] is True
    assert proposees[-1]["en_retard"] is False
    # Une proposition, pas deux.
    assert (await client.post(f"{actions}/plan-type", headers=PROPRIETAIRE)).status_code == 409
    assert "action.plan_type" in await journal(app)

    # Faite : avec sa preuve. Bloquée : avec ce qui bloque.
    premiere = proposees[0]
    corps = {"titre": premiere["titre"], "phase": "analyse", "revision_attendue": 1}
    assert (
        await client.patch(
            f"{API}/actions/{premiere['id']}",
            headers=PROPRIETAIRE,
            json={**corps, "statut": "faite"},
        )
    ).status_code == 422
    faite = await ok(
        await client.patch(
            f"{API}/actions/{premiere['id']}",
            headers=PROPRIETAIRE,
            json={**corps, "statut": "faite", "preuve": "Note de cadrage du 3 novembre"},
        )
    )
    assert faite["libelle_statut"] == "Faite" and faite["en_retard"] is False
    assert (
        await client.patch(
            f"{API}/actions/{proposees[1]['id']}",
            headers=PROPRIETAIRE,
            json={"titre": "Préciser le public", "statut": "bloquee", "revision_attendue": 1},
        )
    ).status_code == 422
    # Une ancienne lecture n'écrase rien ; une action faite ne se retire pas.
    assert (
        await client.patch(
            f"{API}/actions/{premiere['id']}",
            headers=PROPRIETAIRE,
            json={**corps, "statut": "a_faire"},
        )
    ).status_code == 409
    assert (
        await client.delete(f"{API}/actions/{premiere['id']}", headers=PROPRIETAIRE)
    ).status_code == 409

    # Une action ajoutée : elle attend une action du même plan, jamais elle-même par détour.
    ajoutee = await ok(
        await client.post(
            actions,
            headers=PROPRIETAIRE,
            json={
                "titre": "Réserver la sonorisation",
                "responsable": "Mariam",
                "echeance": "2026-12-04",
                "depend_de": proposees[2]["id"],
            },
        ),
        201,
    )
    assert ajoutee["position"] == 18 and ajoutee["attend"].startswith("Choisir les canaux")
    boucle = await client.patch(
        f"{API}/actions/{proposees[2]['id']}",
        headers=PROPRIETAIRE,
        json={
            "titre": proposees[2]["titre"],
            "phase": "strategie",
            "depend_de": ajoutee["id"],
            "revision_attendue": 1,
        },
    )
    assert boucle.status_code == 422
    autre = await campagne(client, nom="Autre campagne")
    ailleurs = await ok(
        await client.post(
            f"{API}/campagnes/{autre['reference']}/actions",
            headers=PROPRIETAIRE,
            json={"titre": "Action d'une autre campagne"},
        ),
        201,
    )
    etrangere = await client.post(
        actions, headers=PROPRIETAIRE, json={"titre": "Suite", "depend_de": ailleurs["id"]}
    )
    assert etrangere.status_code == 422

    # Le responsable des bénévoles lit le plan ; il ne l'écrit pas.
    mariam = await _responsable(client, ref)
    assert len((await ok(await client.get(actions, headers=mariam)))["actions"]) == 18
    assert (
        await client.post(actions, headers=mariam, json={"titre": "Une action"})
    ).status_code == 403
    assert (
        await client.delete(f"{API}/actions/{ajoutee['id']}", headers=PROPRIETAIRE)
    ).status_code == 204


async def test_le_point_du_jour_dit_ce_qui_attend(client: AsyncClient) -> None:
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    await nommer_editeur(client)
    actions = f"{API}/campagnes/{ref}/actions"
    await ok(
        await client.post(
            actions,
            headers=PROPRIETAIRE,
            json={"titre": "Imprimer les affiches", "echeance": "2026-11-28"},
        ),
        201,
    )
    await ok(
        await client.post(
            actions,
            headers=PROPRIETAIRE,
            json={
                "titre": "Obtenir la salle",
                "statut": "bloquee",
                "blocage": "Le maire est absent jusqu'au 10 décembre",
            },
        ),
        201,
    )
    await ok(
        await client.post(
            actions,
            headers=PROPRIETAIRE,
            json={"titre": "Former les relais", "echeance": "2026-12-20"},
        ),
        201,
    )
    # Une séance dans trois jours, encore à préparer, dont l'autorisation n'est pas obtenue.
    seance = await activite(
        client, ref, titre="Causerie au marché", jour="2026-12-04", autorisation="demandee",
        materiel="Mégaphone, 200 dépliants", secours="Repli : cour de la mairie",
    )  # fmt: skip
    assert seance["libelle_autorisation"] == "Autorisation demandée"
    assert seance["materiel"] == "Mégaphone, 200 dépliants"
    await activite(client, ref, titre="Séance lointaine", jour="2026-12-25")
    await ok(
        await client.post(
            f"{API}/campagnes/{ref}/risques",
            headers=PROPRIETAIRE,
            json={"titre": "Pluie le jour de la séance", "parade": "Salle de repli"},
        ),
        201,
    )
    brouillon = await contenu_valide(client, ref, prevu_le="2026-11-29")
    assert brouillon["prevu_le"] == "2026-11-29" and brouillon["publie_le"] is None
    awa, _ = await benevole(client, 20, [ref])
    await ok(
        await client.post(
            f"{API}/espace-benevole/signalements",
            headers=awa,
            json={"campagne": ref, "nature": "materiel", "message": "Le mégaphone est cassé."},
        ),
        201,
    )

    point = await ok(await client.get(f"{API}/campagnes/{ref}/pilotage", headers=PROPRIETAIRE))
    assert point["actions"]["nombre"] == 3 and point["actions"]["faites"] == 0
    assert [a["titre"] for a in point["actions"]["en_retard"]] == ["Imprimer les affiches"]
    assert [a["blocage"] for a in point["actions"]["bloquees"]] == [
        "Le maire est absent jusqu'au 10 décembre"
    ]
    # La séance du lancement (aujourd'hui) et celle du 4 décembre sont à préparer.
    assert [a["titre"] for a in point["activites"]["a_preparer"]] == [
        "Causerie au lycée",
        "Causerie au marché",
    ]
    assert [a["titre"] for a in point["activites"]["sans_autorisation"]] == ["Causerie au marché"]
    assert point["contenus"] == {"a_valider": 0, "en_retard": 1}
    assert point["signalements"] == 1 and point["risques"] == 1 and point["releves"] == 0
    # Réservé au pilotage.
    mariam = await _responsable(client, ref)
    assert (await client.get(f"{API}/campagnes/{ref}/pilotage", headers=mariam)).status_code == 403


async def test_les_risques_se_notent_et_se_suivent(client: AsyncClient) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    risques = f"{API}/campagnes/{ref}/risques"
    cree = await ok(
        await client.post(
            risques,
            headers=PROPRIETAIRE,
            json={
                "titre": "Un message mal compris circule",
                "probabilite": "faible",
                "gravite": "forte",
                "parade": "Démenti validé par le relecteur, publié le jour même",
                "responsable": "Fatoumata",
            },
        ),
        201,
    )
    assert cree["libelle_gravite"] == "Forte" and cree["libelle_statut"] == "À traiter"
    assert (
        await client.post(risques, headers=PROPRIETAIRE, json={"titre": "x", "gravite": "extreme"})
    ).status_code == 422
    suivi = await ok(
        await client.patch(
            f"{API}/risques/{cree['id']}",
            headers=PROPRIETAIRE,
            json={"titre": cree["titre"], "statut": "surveille", "revision_attendue": 1},
        )
    )
    assert suivi["libelle_statut"] == "Sous surveillance" and suivi["revision"] == 2
    lus = await ok(await client.get(risques, headers=PROPRIETAIRE))
    assert len(lus["risques"]) == 1 and len(lus["niveaux"]) == 3
    assert (
        await client.delete(f"{API}/risques/{cree['id']}", headers=PROPRIETAIRE)
    ).status_code == 204
    assert (await ok(await client.get(risques, headers=PROPRIETAIRE)))["risques"] == []


def _par_code(tableau: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {i["code"]: i for i in tableau["indicateurs"]}


async def test_les_indicateurs_se_calculent_par_semaine(client: AsyncClient) -> None:
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    await nommer_editeur(client)
    indicateurs = f"{API}/campagnes/{ref}/indicateurs"
    tableau = await ok(await client.post(f"{indicateurs}/jeu-type", headers=PROPRIETAIRE), 201)
    assert [i["code"] for i in tableau["indicateurs"]] == [f"I{n}" for n in range(1, 8)]
    assert (await client.post(f"{indicateurs}/jeu-type", headers=PROPRIETAIRE)).status_code == 409
    # Cinq semaines de campagne (1er au 31 décembre) et quatre de plus pour les derniers chiffres.
    assert [s["libelle"] for s in tableau["semaines"]] == [f"S{n}" for n in range(1, 10)]
    assert tableau["semaines"][0]["debut"] == "2026-12-01"
    assert tableau["semaines"][0]["fin"] == "2026-12-07"
    assert tableau["semaines"][5]["apres"] is True and tableau["semaine_en_cours"] == 1
    assert "résultat" in tableau["regle"]

    # Semaine 1 : une séance de 45 participations ; semaine 2 : une séance « moins de 5 » et un
    # direct ; avant le début : une formation où deux bénévoles sur trois étaient présents.
    await activite(
        client, ref, titre="Causerie au marché", jour="2026-12-02", observe=45,
        preuve="Feuille de comptage n° 2", statut="realisee",
    )  # fmt: skip
    await activite(
        client, ref, titre="Causerie au dispensaire", jour="2026-12-09", observe="moins de 5",
        preuve="Feuille de comptage n° 3", statut="realisee",
    )  # fmt: skip
    await activite(
        client, ref, titre="Direct avec le Dr Keïta", nature="direct", lieu="Page Facebook",
        jour="2026-12-10", observe=350, preuve="Statistiques de la page", statut="realisee",
    )  # fmt: skip
    formation = await activite(
        client, ref, titre="Formation des relais", nature="formation", jour="2026-11-28",
        observe=24, preuve="Feuille de présence", statut="realisee",
    )  # fmt: skip
    for i, presence in enumerate(["present", "present", "absent"], start=1):
        _, fiche = await benevole(
            client, 20 + i, [ref], prenom=f"Awa{i}", telephone=f"76 00 00 {i:02d}"
        )
        await mission(
            client, ref, fiche, formation, presence=presence,
            statut="realisee" if presence == "present" else "acceptee",
        )  # fmt: skip
    # Un contenu publié aujourd'hui, un autre publié la semaine d'avant.
    for publie_le in (None, "2026-11-25"):
        valide = await contenu_valide(client, ref)
        await ok(
            await client.patch(
                f"{API}/contenus/{valide['id']}",
                headers=PROPRIETAIRE,
                json={
                    "titre": valide["titre"],
                    "format": valide["format"],
                    "canal": valide["canal"],
                    "texte_publication": valide["texte_publication"],
                    "statut": "publie",
                    "lien": "https://www.facebook.com/yasal/posts/1",
                    "publie_le": publie_le,
                    "revision_attendue": valide["revision"],
                },
            )
        )

    lus = _par_code(await ok(await client.get(indicateurs, headers=PROPRIETAIRE)))
    publications, directs, seances, participations, formes = (lus[f"I{n}"] for n in range(1, 6))
    assert publications["valeurs"] == {
        "0": {"valeur": 1, "affichage": "1"},
        "1": {"valeur": 1, "affichage": "1"},
    }
    assert publications["total"] == {"valeur": 2, "affichage": "2"}
    assert directs["valeurs"] == {"2": {"valeur": 1, "affichage": "1"}}
    assert {n: c["valeur"] for n, c in seances["valeurs"].items()} == {"1": 1, "2": 1}
    # Un total qui contient « moins de 5 » n'est pas donné exact.
    assert participations["valeurs"]["1"] == {"valeur": 45, "affichage": "45"}
    assert participations["valeurs"]["2"] == {"valeur": None, "affichage": "moins de 5"}
    assert participations["total"] == {"valeur": None, "affichage": "au moins 45"}
    assert formes["valeurs"] == {"0": {"valeur": 2, "affichage": "2"}}
    assert formes["total"]["valeur"] == 2 and formes["libelle_niveau"] == "Activités"
    # Un indicateur calculé ne se saisit pas.
    saisie = await client.put(
        f"{API}/indicateurs/{publications['id']}/valeurs",
        headers=PROPRIETAIRE,
        json={"valeurs": [{"semaine": 1, "valeur": 9}], "revision_attendue": 1},
    )
    assert saisie.status_code == 409


async def test_un_indicateur_se_saisit_chaque_semaine(client: AsyncClient, app: FastAPI) -> None:
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    indicateurs = f"{API}/campagnes/{ref}/indicateurs"
    corps = {
        "libelle": "Portée du compte officiel",
        "definition": "Comptes touchés dans la semaine par les publications du compte officiel.",
        "source": "Statistiques de la page, relevées chaque lundi",
        "cible": 20000,
    }
    tableau = await ok(await client.post(indicateurs, headers=PROPRIETAIRE, json=corps), 201)
    portee = tableau["indicateurs"][0]
    assert portee["code"] == "I1" and portee["total"] == {"valeur": None, "affichage": "–"}
    valeurs = f"{API}/indicateurs/{portee['id']}/valeurs"

    async def saisir(lignes: list[dict[str, Any]], revision: int, attendu: int = 200) -> Any:
        reponse = await client.put(
            valeurs, headers=PROPRIETAIRE, json={"valeurs": lignes, "revision_attendue": revision}
        )
        return await ok(reponse, attendu)

    tableau = await saisir(
        [{"semaine": 1, "valeur": 4200}, {"semaine": 2, "valeur": 6300}], revision=1
    )
    portee = tableau["indicateurs"][0]
    assert portee["total"] == {"valeur": 10500, "affichage": "10500"} and portee["atteint"] == 52
    # Corriger une semaine, en effacer une autre ; une ancienne lecture est refusée.
    await saisir([{"semaine": 1, "valeur": 5000}], revision=1, attendu=409)
    tableau = await saisir(
        [{"semaine": 1, "valeur": 5000}, {"semaine": 2, "valeur": None}], revision=2
    )
    portee = tableau["indicateurs"][0]
    assert portee["valeurs"] == {"1": {"valeur": 5000, "affichage": "5000"}}
    # Hors de la campagne, en double, ou « moins de 5 » sans compter des personnes : refus.
    await saisir([{"semaine": 10, "valeur": 1}], revision=3, attendu=422)
    await saisir(
        [{"semaine": 1, "valeur": 1}, {"semaine": 1, "valeur": 2}], revision=3, attendu=422
    )
    await saisir([{"semaine": 1, "valeur": "moins de 5"}], revision=3, attendu=422)
    # Le journal garde les semaines saisies, pas les valeurs.
    assert "indicateur.valeurs" in await journal(app)

    # Un indicateur qui compte des personnes : jamais un nombre de 0 à 4.
    tableau = await ok(
        await client.post(
            indicateurs,
            headers=PROPRIETAIRE,
            json={
                "libelle": "Personnes orientées vers un lieu d'accueil",
                "definition": "Personnes à qui un bénévole a indiqué un lieu, comptées sur place.",
                "source": "Feuilles de comptage",
                "niveau": "effets",
                "personnes": True,
                "partage_partenaire": True,
            },
        ),
        201,
    )
    orientees = _par_code(tableau)["I2"]
    valeurs = f"{API}/indicateurs/{orientees['id']}/valeurs"
    await saisir([{"semaine": 1, "valeur": 3}], revision=1, attendu=422)
    tableau = await saisir(
        [{"semaine": 1, "valeur": "moins de 5"}, {"semaine": 2, "valeur": 12}], revision=1
    )
    orientees = _par_code(tableau)["I2"]
    assert orientees["valeurs"]["1"] == {"valeur": None, "affichage": "moins de 5"}
    assert orientees["total"] == {"valeur": None, "affichage": "au moins 12"}

    # Un compteur qui ne redescend pas : son total est la dernière valeur relevée.
    tableau = await ok(
        await client.post(
            indicateurs,
            headers=PROPRIETAIRE,
            json={"libelle": "Abonnés de la page", "cumul": "dernier", "code": "AB"},
        ),
        201,
    )
    abonnes = _par_code(tableau)["AB"]
    valeurs = f"{API}/indicateurs/{abonnes['id']}/valeurs"
    tableau = await saisir(
        [{"semaine": 1, "valeur": 1200}, {"semaine": 3, "valeur": 1450}], revision=1
    )
    assert _par_code(tableau)["AB"]["total"] == {"valeur": 1450, "affichage": "1450"}

    # Jamais de résultat de test, de diagnostic ou de statut, même en total.
    for libelle in (
        "Dépistages positifs",
        "Personnes séropositives suivies",
        "Résultats des tests",
    ):
        refus = await client.post(indicateurs, headers=PROPRIETAIRE, json={"libelle": libelle})
        assert refus.status_code == 422, libelle
        assert "ni résultats de test" in refus.json()["detail"]
    # Passer à « calculé » un indicateur qui a des valeurs : refus, rien n'est perdu en silence.
    calcule = await client.patch(
        f"{API}/indicateurs/{abonnes['id']}",
        headers=PROPRIETAIRE,
        json={"libelle": "Abonnés de la page", "calcul": "directs_tenus", "revision_attendue": 2},
    )
    assert calcule.status_code == 409

    # Le partenaire voit le total de l'indicateur partagé, pas les autres ; le responsable lit.
    structure = await ok(
        await client.post(
            f"{API}/structures", headers=PROPRIETAIRE, json={"nom": "Fondation Keneya"}
        ),
        201,
    )
    ca = await ok(await client.get(f"{API}/campagnes/{ref}", headers=PROPRIETAIRE))
    cadrage = {
        cle: ca[cle]
        for cle in ("nom", "theme", "mode", "commune", "lieux", "public", "debut_le", "fin_le",
                    "objectif", "canaux")
    }  # fmt: skip
    await ok(
        await client.patch(
            f"{API}/campagnes/{ref}",
            headers=PROPRIETAIRE,
            json={**cadrage, "portail_partenaire": True, "revision_attendue": ca["revision"]},
        )
    )
    moussa = compte(40, "Moussa Keneya")
    await habiliter(
        client, moussa, "partenaire", campagnes=[ref], structure_id=structure["id"], nom="Moussa"
    )
    espace = await ok(await client.get(f"{API}/espace-partenaire", headers=moussa))
    assert espace["campagnes"][0]["indicateurs"] == [
        {
            "code": "I2",
            "libelle": "Personnes orientées vers un lieu d'accueil",
            "definition": "Personnes à qui un bénévole a indiqué un lieu, comptées sur place.",
            "cible": None,
            "total": "au moins 12",
            "atteint": None,
        }
    ]
    assert (await client.get(indicateurs, headers=moussa)).status_code == 403
    mariam = await _responsable(client, ref)
    assert len((await ok(await client.get(indicateurs, headers=mariam)))["indicateurs"]) == 3
    assert (await client.post(indicateurs, headers=mariam, json=corps)).status_code == 403

    # Retirer un indicateur retire ses valeurs.
    assert (
        await client.delete(f"{API}/indicateurs/{abonnes['id']}", headers=PROPRIETAIRE)
    ).status_code == 204
    assert len((await ok(await client.get(indicateurs, headers=PROPRIETAIRE)))["indicateurs"]) == 2


async def test_sans_dates_un_indicateur_n_a_pas_de_semaines(client: AsyncClient) -> None:
    ca = await campagne(client, debut_le=None, fin_le=None)
    indicateurs = f"{API}/campagnes/{ca['reference']}/indicateurs"
    tableau = await ok(
        await client.post(indicateurs, headers=PROPRIETAIRE, json={"libelle": "Portée"}), 201
    )
    assert tableau["semaines"] == [] and tableau["semaine_en_cours"] is None
    saisie = await client.put(
        f"{API}/indicateurs/{tableau['indicateurs'][0]['id']}/valeurs",
        headers=PROPRIETAIRE,
        json={"valeurs": [{"semaine": 1, "valeur": 10}], "revision_attendue": 1},
    )
    assert saisie.status_code == 409 and "dates" in saisie.json()["detail"]


async def test_le_calendrier_des_publications(client: AsyncClient) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    valide = await contenu_valide(
        client, ref, prevu_le="2026-12-03", pretest="Essayé le 20 novembre auprès de 8 jeunes"
    )
    assert valide["prevu_le"] == "2026-12-03" and valide["publie_le"] is None
    assert valide["pretest"] == "Essayé le 20 novembre auprès de 8 jeunes"
    corps = {
        cle: valide[cle]
        for cle in ("titre", "format", "canal", "texte_publication", "prevu_le", "pretest")
    }
    lien = "https://www.facebook.com/yasal/posts/1"

    # Noter le pré-test ou déplacer la date ne change pas la version validée.
    deplace = await ok(
        await client.patch(
            f"{API}/contenus/{valide['id']}",
            headers=PROPRIETAIRE,
            json={**corps, "prevu_le": "2026-12-05", "revision_attendue": valide["revision"]},
        )
    )
    assert deplace["version"] == valide["version"] and deplace["approuve"] is True
    # Publié : le jour de diffusion est aujourd'hui s'il n'est pas dit, jamais dans l'avenir.
    futur = await client.patch(
        f"{API}/contenus/{valide['id']}",
        headers=PROPRIETAIRE,
        json={
            **corps, "statut": "publie", "lien": lien, "publie_le": "2026-12-09",
            "revision_attendue": deplace["revision"],
        },
    )  # fmt: skip
    assert futur.status_code == 422
    publie = await ok(
        await client.patch(
            f"{API}/contenus/{valide['id']}",
            headers=PROPRIETAIRE,
            json={
                **corps,
                "statut": "publie",
                "lien": lien,
                "revision_attendue": deplace["revision"],
            },
        )
    )
    assert publie["publie_le"] == "2026-12-01"
    # Rouvert pour correction : il n'est plus diffusé, son jour de diffusion s'efface.
    rouvert = await ok(
        await client.post(
            f"{API}/contenus/{valide['id']}/validation",
            headers=PROPRIETAIRE,
            json={"valide_direction": False, "revision_attendue": publie["revision"]},
        )
    )
    assert rouvert["statut"] == "a_valider" and rouvert["publie_le"] is None


async def test_l_evaluation_s_ecrit_apres_la_cloture(client: AsyncClient) -> None:
    ca = await campagne(
        client,
        constat="Un jeune sur trois ne sait pas où se faire dépister dans la commune",
        sources_constat="Enquête de la mairie, 2025 ; entretiens avec deux centres de santé",
    )
    ref = ca["reference"]
    assert ca["constat"].startswith("Un jeune sur trois") and ca["evaluable"] is False
    evaluation = f"{API}/campagnes/{ref}/evaluation"
    corps = {"lecons": "Les causeries du soir attirent davantage", "suites": "Refaire en mars"}
    # Rien à évaluer avant le lancement.
    trop_tot = await client.put(
        evaluation, headers=PROPRIETAIRE, json={**corps, "revision_attendue": ca["revision"]}
    )
    assert trop_tot.status_code == 409

    ca = await lancer(client, ca)
    tableau = await ok(
        await client.post(
            f"{API}/campagnes/{ref}/indicateurs", headers=PROPRIETAIRE, json={"libelle": "Portée"}
        ),
        201,
    )
    indicateur = tableau["indicateurs"][0]
    ca = await _cycle(client, ca, "cloturee")
    # Clôturée : on mesure et on évalue encore ; le reste ne bouge plus.
    await ok(
        await client.put(
            f"{API}/indicateurs/{indicateur['id']}/valeurs",
            headers=PROPRIETAIRE,
            json={"valeurs": [{"semaine": 5, "valeur": 800}], "revision_attendue": 1},
        )
    )
    evaluee = await ok(
        await client.put(
            evaluation, headers=PROPRIETAIRE, json={**corps, "revision_attendue": ca["revision"]}
        )
    )
    assert evaluee["evaluee_le"].startswith("2026-12-01") and evaluee["suites"] == "Refaire en mars"
    assert (
        await client.patch(
            f"{API}/indicateurs/{indicateur['id']}",
            headers=PROPRIETAIRE,
            json={"libelle": "Portée corrigée", "revision_attendue": 2},
        )
    ).status_code == 409
    relue = await ok(await client.get(f"{API}/campagnes/{ref}", headers=PROPRIETAIRE))
    assert relue["lecons"] == corps["lecons"] and relue["evaluable"] is True

    # Archivée : plus rien.
    archivee = await _cycle(client, relue, "archivee")
    assert (
        await client.put(
            evaluation,
            headers=PROPRIETAIRE,
            json={**corps, "revision_attendue": archivee["revision"]},
        )
    ).status_code == 409
    assert (
        await client.put(
            f"{API}/indicateurs/{indicateur['id']}/valeurs",
            headers=PROPRIETAIRE,
            json={"valeurs": [{"semaine": 5, "valeur": 900}], "revision_attendue": 2},
        )
    ).status_code == 409


async def test_le_rapport_et_les_indicateurs_figes(
    client: AsyncClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    ca = await lancer(client, await campagne(client, constat="Peu de jeunes connaissent les lieux"))
    ref = ca["reference"]
    await nommer_editeur(client)
    await ok(
        await client.post(f"{API}/campagnes/{ref}/actions/plan-type", headers=PROPRIETAIRE), 201
    )
    await ok(
        await client.post(f"{API}/campagnes/{ref}/indicateurs/jeu-type", headers=PROPRIETAIRE), 201
    )
    await ok(
        await client.post(
            f"{API}/campagnes/{ref}/risques",
            headers=PROPRIETAIRE,
            json={"titre": "Pluie le jour de la séance", "parade": "Salle de repli"},
        ),
        201,
    )
    formation = await activite(
        client, ref, titre="Formation des relais", nature="formation", observe=24,
        preuve="Feuille de présence", statut="realisee",
    )  # fmt: skip
    _, fiche = await benevole(client, 20, [ref])
    await mission(client, ref, fiche, formation, statut="realisee", presence="present")
    await ok(
        await client.put(
            f"{API}/campagnes/{ref}/evaluation",
            headers=PROPRIETAIRE,
            json={
                "lecons": "Les causeries du soir attirent davantage",
                "suites": "Refaire en mars",
                "revision_attendue": ca["revision"],
            },
        )
    )

    reponse = await client.get(f"{API}/campagnes/{ref}/rapport.pdf", headers=PROPRIETAIRE)
    assert reponse.status_code == 200 and reponse.headers["content-type"] == "application/pdf"
    pages = PdfReader(BytesIO(reponse.content)).pages
    texte = " ".join(" ".join(page.extract_text().split()) for page in pages)
    for attendu in (
        "Rapport de campagne", "Parlons VIH", "Cadrage", "Peu de jeunes connaissent les lieux",
        "Ce qui a été fait", "Bénévoles formés", "Indicateurs", "Publications diffusées",
        "Plan d'action", "Former les bénévoles", "Risques", "Pluie le jour de la séance",
        "Les causeries du soir attirent davantage", "aucune fiche de bénévole",
    ):  # fmt: skip
        assert attendu in texte, attendu
    assert "Awa Diallo" not in texte and "rapport.exporte" in await journal(app)
    mariam = await _responsable(client, ref)
    assert (
        await client.get(f"{API}/campagnes/{ref}/rapport.pdf", headers=mariam)
    ).status_code == 403

    # Fin de conservation : les missions s'effacent, les indicateurs calculés restent, figés.
    avant = await ok(await client.get(f"{API}/campagnes/{ref}/indicateurs", headers=PROPRIETAIRE))
    assert _par_code(avant)["I5"]["total"]["valeur"] == 1 and avant["fige"] is False
    monkeypatch.setattr(horloge, "maintenant", lambda: MIDI + timedelta(days=61))
    await conserver(app.state.sessions, app.state.parametres)
    apres = await ok(await client.get(f"{API}/campagnes/{ref}/indicateurs", headers=PROPRIETAIRE))
    assert apres["fige"] is True and _par_code(apres)["I5"]["total"]["valeur"] == 1
    assert apres["indicateurs"] == avant["indicateurs"]
    fige = await client.get(f"{API}/campagnes/{ref}/rapport.pdf", headers=PROPRIETAIRE)
    assert fige.status_code == 200


async def test_le_repertoire_des_journees_mondiales(client: AsyncClient) -> None:
    repertoire = await ok(await client.get(f"{API}/reference/journees", headers=PROPRIETAIRE))
    sida = next(j for j in repertoire["journees"] if j["cle"] == "sida")
    # Aujourd'hui (conftest.MIDI) est le 1er décembre 2026 : la journée tombe aujourd'hui.
    assert sida == {
        "cle": "sida", "mois": 12, "nom_mois": "décembre", "jour": 1, "date": "1er décembre",
        "nom": "Journée mondiale de lutte contre le sida", "theme": "Maladies",
        "prochaine": "2026-12-01", "dans_jours": 0, "retenue": False, "campagnes": [],
    }  # fmt: skip
    # Dans l'ordre du calendrier ; une date passée revient l'année suivante.
    mois = [j["mois"] for j in repertoire["journees"]]
    assert mois == sorted(mois) and len(mois) >= 35 and "OMS" in repertoire["note"]
    tb = next(j for j in repertoire["journees"] if j["cle"] == "tuberculose")
    assert tb["prochaine"] == "2027-03-24" and tb["dans_jours"] == 113
    semaine = next(j for j in repertoire["journees"] if j["cle"] == "vaccination")
    assert semaine["jour"] is None and semaine["prochaine"] == "2027-04-24"
    assert {j["theme"] for j in repertoire["journees"]} == set(repertoire["themes"])
    assert len({j["cle"] for j in repertoire["journees"]}) == len(mois)
    assert (await client.get(f"{API}/reference/journees", headers=compte(50))).status_code == 403


async def test_les_campagnes_qui_couvraient_une_journee(client: AsyncClient) -> None:
    vih = await campagne(client)  # du 1er au 31 décembre 2026
    await campagne(client, nom="Sans dates", debut_le=None, fin_le=None)
    palu = await campagne(client, nom="Palu", debut_le="2026-04-20", fin_le="2026-04-30")
    repertoire = await ok(await client.get(f"{API}/reference/journees", headers=PROPRIETAIRE))
    par_cle = {j["cle"]: j for j in repertoire["journees"]}
    assert par_cle["sida"]["campagnes"] == [
        {"reference": vih["reference"], "nom": "Parlons VIH", "annee": 2026}
    ]
    assert [c["reference"] for c in par_cle["csu"]["campagnes"]] == [vih["reference"]]
    # Du 20 au 30 avril : le paludisme (25) et la semaine de la vaccination (à partir du 24).
    couvertes = {j["cle"] for j in repertoire["journees"] if palu["reference"] in str(j)}
    assert couvertes == {"paludisme", "vaccination"}
    assert par_cle["tuberculose"]["campagnes"] == []
    # Une direction limitée à une campagne ne voit que celle-là.
    direction = compte(60)
    await habiliter(client, direction, "direction", campagnes=[palu["reference"]])
    vue = await ok(await client.get(f"{API}/reference/journees", headers=direction))
    liees = {j["cle"]: [c["nom"] for c in j["campagnes"]] for j in vue["journees"]}
    liees = {cle: noms for cle, noms in liees.items() if noms}
    assert liees == {"paludisme": ["Palu"], "vaccination": ["Palu"]}


async def test_retenir_une_journee_pour_l_equipe(client: AsyncClient, app: FastAPI) -> None:
    url = f"{API}/reference/journees/paludisme/retenue"
    await ok(await client.put(url, json={"retenue": True}, headers=PROPRIETAIRE), 204)
    await ok(await client.put(url, json={"retenue": True}, headers=PROPRIETAIRE), 204)
    repertoire = await ok(await client.get(f"{API}/reference/journees", headers=PROPRIETAIRE))
    assert [j["cle"] for j in repertoire["journees"] if j["retenue"]] == ["paludisme"]
    await ok(await client.put(url, json={"retenue": False}, headers=PROPRIETAIRE), 204)
    repertoire = await ok(await client.get(f"{API}/reference/journees", headers=PROPRIETAIRE))
    assert not any(j["retenue"] for j in repertoire["journees"])
    # Une écriture qui ne change rien ne laisse pas de ligne.
    assert [a for a in await journal(app) if a.startswith("journee.")] == [
        "journee.retenue", "journee.ecartee",
    ]  # fmt: skip
    inconnue = f"{API}/reference/journees/inconnue/retenue"
    reponse = await client.put(inconnue, json={"retenue": True}, headers=PROPRIETAIRE)
    assert reponse.status_code == 404
    # Le responsable des bénévoles lit le répertoire, sans choisir pour l'équipe ; une direction
    # limitée à une campagne non plus.
    vih = await campagne(client)
    responsable, direction = compte(61), compte(62)
    await habiliter(client, responsable, "responsable_benevoles", toutes=True)
    await habiliter(client, direction, "direction", campagnes=[vih["reference"]])
    await ok(await client.get(f"{API}/reference/journees", headers=responsable))
    for entetes in (responsable, direction):
        reponse = await client.put(url, json={"retenue": True}, headers=entetes)
        assert reponse.status_code == 403
