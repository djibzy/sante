"""Les engagements du bénévole et le travail en équipe : nature des activités, mission confiée à
une équipe, présences notées d'un coup, feuille de présence, attestation, signalement, avis."""

from datetime import timedelta
from io import BytesIO
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pypdf import PdfReader
from sqlalchemy import func, select

from campagnes import horloge
from campagnes.conservation import conserver
from campagnes.models import AvisDonne, AvisTotal, JournalAudit, Signalement

from .aides import (
    API,
    JOUR,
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
    offre,
    ok,
    plan,
    profil,
)
from .conftest import MIDI

SIGNALEMENTS = f"{API}/espace-benevole/signalements"
ENGAGEMENTS = f"{API}/espace-benevole/engagements"


def _texte(contenu: bytes) -> str:
    """Le texte d'un PDF, sur une ligne."""
    pages = PdfReader(BytesIO(contenu)).pages
    return " ".join(" ".join(page.extract_text().split()) for page in pages)


async def _equipe(
    client: AsyncClient, reference: str, seance: dict[str, Any], attendu: int = 200, **criteres: Any
) -> Any:
    corps = {
        "activite_id": seance["id"],
        "titre": "Participer à la formation",
        "referent": "Mariam",
        **criteres,
    }
    return await ok(
        await client.post(
            f"{API}/campagnes/{reference}/affectations/equipe", json=corps, headers=PROPRIETAIRE
        ),
        attendu,
    )


async def _missions(client: AsyncClient, reference: str, **filtres: Any) -> list[dict[str, Any]]:
    page = await ok(
        await client.get(
            f"{API}/campagnes/{reference}/affectations", headers=PROPRIETAIRE, params=filtres
        )
    )
    resultat: list[dict[str, Any]] = page["affectations"]
    return resultat


async def _presences(
    client: AsyncClient, seance: dict[str, Any], notees: list[dict[str, Any]], attendu: int = 200
) -> Any:
    return await ok(
        await client.post(
            f"{API}/activites/{seance['id']}/presences",
            json={"presences": notees},
            headers=PROPRIETAIRE,
        ),
        attendu,
    )


async def test_le_bilan_separe_terrain_formations_et_directs(client: AsyncClient) -> None:
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    await nommer_editeur(client)
    formation = await activite(
        client, ref, titre="Formation des relais", nature="formation", prevu=30, observe=24,
        preuve="Feuille de présence n° 1", statut="realisee",
    )  # fmt: skip
    assert formation["nature"] == "formation"
    assert formation["libelle_nature"] == "Formation des bénévoles"
    await activite(
        client, ref, titre="Direct avec le Dr Keïta", nature="direct", lieu="Page Facebook",
        prevu=200, observe=350, preuve="Statistiques de la page", statut="realisee",
    )  # fmt: skip
    # Une nature hors liste est refusée.
    refus = await client.post(
        f"{API}/campagnes/{ref}/activites",
        json={"titre": "Autre", "nature": "reunion"},
        headers=PROPRIETAIRE,
    )
    assert refus.status_code == 422

    # Deux bénévoles présents à la formation, un absent : deux formés.
    fiches = [
        await profil(client, prenom=p, telephone=f"76 00 00 {i:02d}")
        for i, p in enumerate(["Awa", "Binta", "Sira"], start=1)
    ]
    for fiche, presence in zip(fiches, ["present", "present", "absent"], strict=True):
        await mission(
            client, ref, fiche, formation, statut="realisee" if presence == "present" else
            "acceptee", presence=presence,
        )  # fmt: skip
    await contenu_valide(client, ref)

    bilan = await ok(await client.get(f"{API}/campagnes/{ref}/bilan", headers=PROPRIETAIRE))
    # Les séances avec le public restent seules dans « activités » (celle du lancement).
    assert bilan["activites"]["nombre"] == 1 and bilan["activites"]["realisees"] == 0
    assert bilan["formations"]["realisees"] == 1
    assert bilan["formations"]["benevoles_formes"] == 2
    assert bilan["formations"]["participations_observees"]["valeur"] == 24
    assert bilan["directs"]["realisees"] == 1
    assert bilan["directs"]["participations_observees"]["valeur"] == 350
    assert bilan["contenus"] == {"nombre": 1, "prets": 0, "publies": 0}
    assert bilan["avis"] == {"reponses": None, "affichage": "Aucun avis reçu", "questions": []}


async def test_une_mission_se_confie_a_une_equipe(client: AsyncClient, app: FastAPI) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    await nommer_editeur(client)
    seance = await activite(client, ref, titre="Formation des relais", nature="formation")
    for i, (prenom, equipe, zone) in enumerate(
        [
            ("Awa", "Équipe 1", "Lafiabougou"),
            ("Binta", "équipe 1", "Hamdallaye"),
            ("Sira", "Équipe 2", "Lafiabougou"),
        ],
        start=1,
    ):
        await profil(client, prenom=prenom, equipe=equipe, zone=zone, telephone=f"76 00 00 {i:02d}")
    await profil(
        client, prenom="Kadi", equipe="Équipe 1", telephone="", statut_demande="en_attente"
    )

    # Sans critère, rien n'est envoyé à tout l'annuaire par mégarde.
    await _equipe(client, ref, seance, 422)
    # L'équipe, sans égard à la casse ; la fiche en attente n'en fait pas partie.
    assert await _equipe(client, ref, seance, equipe="Équipe 1") == {"creees": 2, "deja": 0}
    missions = await _missions(client, ref, activite=seance["id"])
    assert sorted(m["benevole"] for m in missions) == ["Awa Diallo", "Binta Diallo"]
    assert {m["jour"] for m in missions} == {JOUR} and {m["statut"] for m in missions} == {
        "proposee"
    }
    assert missions[0]["heure_debut"] == "09:00:00" and missions[0]["referent"] == "Mariam"
    # Renvoyer la même demande ne double rien ; la zone ajoute celles et ceux qui manquent.
    assert await _equipe(client, ref, seance, equipe="Équipe 1") == {"creees": 0, "deja": 2}
    assert await _equipe(client, ref, seance, zone="lafiabougou") == {"creees": 1, "deja": 1}
    assert "affectation.lot" in await journal(app)

    # Une activité d'une autre campagne, ou annulée : refus.
    autre = await campagne(client, nom="Autre campagne")
    ailleurs = await activite(client, autre["reference"])
    await _equipe(client, ref, ailleurs, 422, equipe="Équipe 1")
    annulee = await activite(client, ref, titre="Séance annulée", statut="annulee")
    await _equipe(client, ref, annulee, 409, equipe="Équipe 1")


async def test_les_benevoles_habilites_sur_la_campagne(client: AsyncClient) -> None:
    """« Habilités » : celles et ceux dont l'accès nomme la campagne. Un responsable limité à
    cette campagne les voit dans l'annuaire et peut leur confier la mission."""
    ca = await campagne(client)
    ref = ca["reference"]
    autre = await campagne(client, nom="Autre campagne")
    await nommer_editeur(client)
    seance = await activite(client, ref, titre="Formation des relais", nature="formation")
    await benevole(client, 20, [ref], prenom="Awa", telephone="76 00 00 01")
    await benevole(client, 21, [autre["reference"]], prenom="Binta", telephone="76 00 00 02")
    await profil(client, prenom="Sira", telephone="76 00 00 03")  # dans l'annuaire, sans accès

    responsable = compte(30, "Mariam Coulibaly")
    await habiliter(client, responsable, "responsable_benevoles", campagnes=[ref], nom="Mariam")
    annuaire = await ok(await client.get(f"{API}/profils", headers=responsable))
    assert [p["prenom"] for p in annuaire["profils"]] == ["Awa"]

    envoi = await client.post(
        f"{API}/campagnes/{ref}/affectations/equipe",
        headers=responsable,
        json={
            "activite_id": seance["id"],
            "titre": "Participer à la formation",
            "referent": "Mariam",
            "habilites": True,
        },
    )
    assert await ok(envoi) == {"creees": 1, "deja": 0}
    assert [m["benevole"] for m in await _missions(client, ref)] == ["Awa Diallo"]


async def test_les_presences_se_notent_d_un_coup(client: AsyncClient, app: FastAPI) -> None:
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    await nommer_editeur(client)
    seance = await activite(client, ref, titre="Formation des relais", nature="formation")
    for i, prenom in enumerate(["Awa", "Binta", "Sira"], start=1):
        await profil(client, prenom=prenom, telephone=f"76 00 00 {i:02d}")
    await _equipe(client, ref, seance, equipe="Équipe 1")
    par_nom = {m["benevole"]: m for m in await _missions(client, ref, activite=seance["id"])}
    awa, binta, sira = (par_nom[f"{p} Diallo"] for p in ("Awa", "Binta", "Sira"))

    # Sira a été modifiée entre-temps : elle n'est pas touchée, les deux autres sont notées.
    resultat = await _presences(
        client,
        seance,
        [
            {"id": awa["id"], "revision_attendue": 1, "presence": "present", "heures": 2.5},
            {"id": binta["id"], "revision_attendue": 1, "presence": "absent"},
            {"id": sira["id"], "revision_attendue": 7, "presence": "present"},
        ],
    )
    assert resultat == {"enregistrees": 2, "conflits": [sira["id"]]}
    par_nom = {m["benevole"]: m for m in await _missions(client, ref, activite=seance["id"])}
    assert par_nom["Awa Diallo"]["statut"] == "realisee" and par_nom["Awa Diallo"]["heures"] == 2.5
    assert par_nom["Awa Diallo"]["presence"] == "present" and par_nom["Awa Diallo"]["revision"] == 2
    assert par_nom["Binta Diallo"]["presence"] == "absent"
    assert par_nom["Binta Diallo"]["statut"] == "proposee"
    assert par_nom["Sira Diallo"]["presence"] == "a_confirmer"
    assert "affectation.presences" in await journal(app)

    # Corriger : Awa était absente. Sa mission n'est plus « réalisée », ses heures tombent.
    await _presences(
        client, seance, [{"id": awa["id"], "revision_attendue": 2, "presence": "absent"}]
    )
    corrigee = (await _missions(client, ref, q="Awa"))[0]
    assert corrigee["statut"] == "acceptee" and corrigee["heures"] is None

    # Une mission d'une autre activité, une mission citée deux fois : rien n'est enregistré.
    autre = await activite(client, ref, titre="Causerie au marché")
    await _equipe(client, ref, autre, equipe="Équipe 1")
    etrangere = (await _missions(client, ref, activite=autre["id"]))[0]
    ligne = {"id": etrangere["id"], "revision_attendue": 1, "presence": "present"}
    await _presences(client, seance, [ligne], 422)
    await _presences(client, autre, [ligne, ligne], 422)
    # Une activité à venir ne reçoit pas de présences.
    demain = await activite(client, ref, titre="Causerie de demain", jour="2026-12-02")
    await _equipe(client, ref, demain, equipe="Équipe 1")
    future = (await _missions(client, ref, activite=demain["id"]))[0]
    await _presences(
        client,
        demain,
        [{"id": future["id"], "revision_attendue": 1, "presence": "present"}],
        409,
    )


async def test_la_feuille_de_presence_s_imprime(client: AsyncClient, app: FastAPI) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    await nommer_editeur(client)
    seance = await activite(client, ref, titre="Formation des relais", nature="formation")
    chemin = f"{API}/activites/{seance['id']}/feuille.pdf"
    assert (await client.get(chemin, headers=PROPRIETAIRE)).status_code == 409  # personne

    await profil(client, prenom="Awa", telephone="76 12 34 56")
    await profil(client, prenom="Binta", nom="Coulibaly", telephone="")
    await _equipe(client, ref, seance, equipe="Équipe 1")
    reponse = await client.get(chemin, headers=PROPRIETAIRE)
    assert reponse.status_code == 200 and reponse.headers["content-type"] == "application/pdf"
    texte = _texte(reponse.content)
    assert "Feuille de présence" in texte and "Formation des relais" in texte
    assert "Binta Coulibaly" in texte and "Awa Diallo" in texte and "76 12 34 56" in texte
    assert texte.index("Binta Coulibaly") < texte.index("Awa Diallo")  # par nom de famille
    assert "2 bénévoles attendus" in texte and "Document nominatif" in texte
    assert "feuille.exportee" in await journal(app)

    # Un bénévole ne l'obtient pas ; un responsable d'une autre campagne non plus.
    awa = compte(40, "Awa Diallo")
    assert (await client.get(chemin, headers=awa)).status_code == 403
    autre = await campagne(client, nom="Autre campagne")
    ailleurs = compte(41, "Oumou")
    await habiliter(
        client, ailleurs, "responsable_benevoles", campagnes=[autre["reference"]], nom="Oumou"
    )
    assert (await client.get(chemin, headers=ailleurs)).status_code == 404


async def test_l_attestation_de_participation(client: AsyncClient, app: FastAPI) -> None:
    ca = await lancer(client, await campagne(client, commune="Bamako"))
    ref = ca["reference"]
    await nommer_editeur(client)
    awa, fiche = await benevole(client, 20, [ref])
    binta, _ = await benevole(client, 21, [ref], prenom="Binta", telephone="76 00 00 02")
    formation = await activite(client, ref, titre="Formation des relais", nature="formation")
    causerie = await activite(client, ref, titre="Causerie au marché")
    chemin = f"{API}/espace-benevole/attestation/{ref}"

    # Rien de tenu : pas d'attestation, et l'écran le sait.
    assert (await client.get(chemin, headers=awa)).status_code == 409
    avant = await ok(await client.get(ENGAGEMENTS, headers=awa))
    progression = avant["campagnes"][0].pop("progression")
    assert progression["jours_faits"] == 0 and progression["jours_requis"] == 1
    assert progression["jours_campagne"] == 31 and progression["telechargeable"] is False
    assert avant["campagnes"] == [
        {
            "reference": ref, "nom": "Parlons VIH", "attestable": False, "participation": [],
            "avis_ouvert": False, "avis_donne": False, "terminee": False,
            "conservation_jusqu_au": "2027-01-30",
        }
    ]  # fmt: skip

    await mission(client, ref, fiche, formation, statut="realisee", presence="present", heures=2)
    for titre in ("Accueil des participants", "Rangement"):
        await mission(
            client, ref, fiche, causerie, titre=titre, statut="realisee", presence="present",
            heures=1.5,
        )  # fmt: skip
    plan_ = await plan(client, ref, [offre(await contenu_valide(client, ref))])
    await ok(
        await client.post(
            f"{API}/espace-benevole/digital/choix",
            headers=awa,
            json={"plan_id": plan_["id"], "offres": [plan_["offres"][0]["id"]]},
        ),
        201,
    )
    espace = await ok(await client.get(f"{API}/espace-benevole/digital", headers=awa))
    await ok(
        await client.post(
            f"{API}/espace-benevole/digital/releves",
            headers=awa,
            json={
                "affectation_id": espace["campagnes"][0]["missions"][0]["id"],
                "publie_le": MIDI.isoformat(),
                "observe_le": MIDI.isoformat(),
                "lien_publication": "https://www.facebook.com/awa/posts/1",
                "mesures": {"vues": 120},
                "revision_attendue": 0,
            },
        )
    )

    apres = await ok(await client.get(ENGAGEMENTS, headers=awa))
    assert apres["campagnes"][0]["attestable"] is True
    assert apres["campagnes"][0]["participation"] == [
        "Participation : 1 jour de campagne",
        "Formation des bénévoles : 1 séance suivie",
        "Activités de terrain : 2 missions tenues, 3 heures déclarées",
        "Publications de sensibilisation sur ses réseaux : 1 publication",
    ]
    reponse = await client.get(chemin, headers=awa)
    assert reponse.status_code == 200 and reponse.headers["content-type"] == "application/pdf"
    texte = _texte(reponse.content)
    assert "ATTESTATION DE PARTICIPATION" in texte and "Awa Diallo" in texte
    assert "« Parlons VIH » (CA-101), du 1er décembre 2026 au 31 décembre 2026, à Bamako" in texte
    assert "Formation des bénévoles : 1 séance suivie" in texte
    assert "2 missions tenues, 3 heures déclarées" in texte
    assert "Fait à Bamako, le 1er décembre 2026" in texte

    # Le numéro de l'attestation est au journal : l'organisation peut confirmer l'avoir émise.
    async with app.state.sessions() as session:
        numero = await session.scalar(
            select(JournalAudit.objet_id).where(JournalAudit.action == "attestation.emise")
        )
    assert numero and numero.startswith("AT-101-") and numero in texte

    # Binta n'a rien tenu ; la coordination remet celle d'Awa, pas celle d'une fiche inconnue.
    assert (await client.get(chemin, headers=binta)).status_code == 409
    remise = await client.get(
        f"{API}/campagnes/{ref}/attestations/{fiche['id']}", headers=PROPRIETAIRE
    )
    assert remise.status_code == 200 and "Awa Diallo" in _texte(remise.content)
    assert (
        await client.get(f"{API}/campagnes/{ref}/attestations/{fiche['id']}", headers=binta)
    ).status_code == 403
    # Campagne clôturée : l'écran met l'attestation en avant, avec son dernier jour.
    vue = await ok(await client.get(f"{API}/campagnes/{ref}", headers=PROPRIETAIRE))
    await ok(
        await client.post(
            f"{API}/campagnes/{ref}/cycle",
            headers=PROPRIETAIRE,
            json={"cycle": "cloturee", "revision_attendue": vue["revision"]},
        )
    )
    finie = (await ok(await client.get(ENGAGEMENTS, headers=awa)))["campagnes"][0]
    assert finie["terminee"] is True and finie["conservation_jusqu_au"] == "2027-01-30"
    # Une campagne que mon accès ne nomme pas : inconnue.
    autre = await campagne(client, nom="Autre campagne")
    ailleurs = f"{API}/espace-benevole/attestation/{autre['reference']}"
    assert (await client.get(ailleurs, headers=awa)).status_code == 404


async def test_un_benevole_signale_un_probleme(client: AsyncClient, app: FastAPI) -> None:
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    await nommer_editeur(client)
    awa, fiche = await benevole(client, 20, [ref])
    causerie = await activite(client, ref, titre="Causerie au marché")
    confiee = await mission(client, ref, fiche, causerie)

    lecture = await ok(await client.get(SIGNALEMENTS, headers=awa))
    assert lecture["signalements"] == [] and len(lecture["natures"]) == 5
    assert "secours" in lecture["urgence"] and "direction" in lecture["lecteurs"]
    assert "santé" in lecture["avertissement"]

    corps = {
        "campagne": ref,
        "nature": "securite",
        "message": "Une moto a failli renverser un bénévole devant le stand.",
        "mission_id": confiee["id"],
    }
    recu = await ok(await client.post(SIGNALEMENTS, json=corps, headers=awa), 201)
    assert recu["libelle_nature"] == "Sécurité d'une personne" and recu["statut"] == "ouvert"
    assert recu["activite"] == "Causerie au marché" and "auteur" not in recu
    # Schéma fermé : ni texte long, ni nature hors liste, ni mission d'un autre.
    for faux in ({"message": "x" * 201}, {"nature": "sante"}, {"note": "en plus"}):
        assert (
            await client.post(SIGNALEMENTS, json={**corps, **faux}, headers=awa)
        ).status_code == 422
    binta, fiche_binta = await benevole(client, 21, [ref], prenom="Binta", telephone="76 00 00 02")
    a_binta = await mission(client, ref, fiche_binta, causerie)
    assert (
        await client.post(SIGNALEMENTS, json={**corps, "mission_id": a_binta["id"]}, headers=awa)
    ).status_code == 422

    # Le pilotage le lit, avec le nom de qui signale ; ni le responsable des bénévoles, ni un
    # autre bénévole.
    liste = f"{API}/campagnes/{ref}/signalements"
    page = await ok(await client.get(liste, headers=PROPRIETAIRE))
    assert page["a_traiter"] == 1 and page["suivant"] is None
    assert [s["auteur"] for s in page["signalements"]] == ["Awa Diallo"]
    responsable = compte(30, "Mariam")
    await habiliter(client, responsable, "responsable_benevoles", campagnes=[ref], nom="Mariam")
    assert (await client.get(liste, headers=responsable)).status_code == 403
    assert (await client.get(liste, headers=binta)).status_code == 403
    assert (await ok(await client.get(SIGNALEMENTS, headers=binta)))["signalements"] == []

    # Suivi : prise en charge, puis clôture avec une réponse que la personne lit.
    suivi = f"{API}/signalements/{recu['id']}"
    pris = await ok(
        await client.patch(
            suivi, json={"statut": "en_cours", "revision_attendue": 1}, headers=PROPRIETAIRE
        )
    )
    assert pris["libelle_statut"] == "Pris en charge" and pris["revision"] == 2
    sans_reponse = await client.patch(
        suivi, json={"statut": "clos", "revision_attendue": 2}, headers=PROPRIETAIRE
    )
    assert sans_reponse.status_code == 422
    ancienne = await client.patch(
        suivi,
        json={"statut": "clos", "reponse": "Vu.", "revision_attendue": 1},
        headers=PROPRIETAIRE,
    )
    assert ancienne.status_code == 409
    reponse = "Le stand sera installé en retrait de la route dès demain."
    await ok(
        await client.patch(
            suivi,
            json={"statut": "clos", "reponse": reponse, "revision_attendue": 2},
            headers=PROPRIETAIRE,
        )
    )
    relu = (await ok(await client.get(SIGNALEMENTS, headers=awa)))["signalements"][0]
    assert relu["libelle_statut"] == "Clos" and relu["reponse"] == reponse
    assert (await ok(await client.get(liste, headers=PROPRIETAIRE)))["a_traiter"] == 0
    assert (await ok(await client.get(liste, headers=PROPRIETAIRE, params={"statut": "ouvert"})))[
        "signalements"
    ] == []

    # Le journal dit qu'un signalement a été reçu et suivi, jamais son texte.
    async with app.state.sessions() as session:
        traces = list(
            await session.scalars(
                select(JournalAudit.details).where(JournalAudit.action.like("signalement.%"))
            )
        )
    assert len(traces) == 3 and "moto" not in str(traces)


async def test_un_signalement_suit_l_effacement(
    client: AsyncClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    """La personne efface ses données : son signalement clos disparaît, celui qui est encore
    suivi reste sans auteur. À la fin de la conservation, tous s'effacent."""
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    await nommer_editeur(client)
    awa, _ = await benevole(client, 20, [ref])
    envoyes = []
    for message in ("Le mégaphone ne marche plus.", "Un passant a insulté l'équipe."):
        corps = {"campagne": ref, "nature": "materiel", "message": message}
        envoyes.append(await ok(await client.post(SIGNALEMENTS, json=corps, headers=awa), 201))
    await ok(
        await client.patch(
            f"{API}/signalements/{envoyes[0]['id']}",
            json={"statut": "clos", "reponse": "Remplacé.", "revision_attendue": 1},
            headers=PROPRIETAIRE,
        )
    )
    miennes = await ok(await client.get(f"{API}/moi/donnees", headers=awa))
    assert len(miennes["signalements"]) == 2 and miennes["avis_donnes"] == []
    etat = await ok(await client.get(f"{API}/moi/oubli", headers=awa))
    assert etat["garde"]["signalements"] == 2

    assert (await client.post(f"{API}/moi/oubli", headers=awa)).status_code == 204
    page = await ok(await client.get(f"{API}/campagnes/{ref}/signalements", headers=PROPRIETAIRE))
    assert [(s["message"], s["auteur"]) for s in page["signalements"]] == [
        ("Un passant a insulté l'équipe.", "Bénévole (fiche effacée)")
    ]
    async with app.state.sessions() as session:
        reste = (await session.execute(select(Signalement))).scalar_one()
        assert reste.auteur_compte is None and reste.profil_id is None

    # Fin de conservation (31 décembre + 30 jours) : plus aucun signalement.
    monkeypatch.setattr(horloge, "maintenant", lambda: MIDI + timedelta(days=61))
    await conserver(app.state.sessions, app.state.parametres)
    async with app.state.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(Signalement)) == 0


async def test_l_avis_des_benevoles_reste_anonyme(
    client: AsyncClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    # La campagne finit dans quatre jours : l'avis est ouvert.
    ca = await lancer(client, await campagne(client, fin_le="2026-12-05"))
    ref = ca["reference"]
    loin = await lancer(client, await campagne(client, nom="Campagne longue"))
    await nommer_editeur(client)
    comptes = []
    for i in range(5):
        entetes, _ = await benevole(
            client,
            20 + i,
            [ref, loin["reference"]],
            prenom=f"Awa{i}",
            telephone=f"76 00 00 {i:02d}",
        )
        comptes.append(entetes)
    avis = f"{API}/espace-benevole/avis"
    reponses = {"campagne": ref, "clarte": 4, "soutien": 3, "outil": 2, "suite": 4}

    lecture = await ok(await client.get(ENGAGEMENTS, headers=comptes[0]))
    assert [c["avis_ouvert"] for c in lecture["campagnes"]] == [True, False]
    assert [q["cle"] for q in lecture["questions"]] == ["clarte", "soutien", "outil", "suite"]
    assert [n["note"] for n in lecture["notes"]] == [1, 2, 3, 4]
    # Trop tôt pour la campagne longue ; une note hors de 1 à 4 ou un champ en plus : refus.
    trop_tot = await client.post(
        avis, json={**reponses, "campagne": loin["reference"]}, headers=comptes[0]
    )
    assert trop_tot.status_code == 409
    for faux in ({"clarte": 5}, {"suite": 0}, {"commentaire": "Très bien"}):
        assert (
            await client.post(avis, json={**reponses, **faux}, headers=comptes[0])
        ).status_code == 422

    for entetes in comptes[:4]:
        assert (await client.post(avis, json=reponses, headers=entetes)).status_code == 204
    # Une fois, pas deux.
    assert (await client.post(avis, json=reponses, headers=comptes[0])).status_code == 409
    assert (await ok(await client.get(ENGAGEMENTS, headers=comptes[0])))["campagnes"][0][
        "avis_donne"
    ] is True
    # Quatre réponses : le pilotage sait qu'il y en a, sans rien pouvoir en lire.
    bilan = await ok(await client.get(f"{API}/campagnes/{ref}/bilan", headers=PROPRIETAIRE))
    assert bilan["avis"] == {"reponses": None, "affichage": "moins de 5", "questions": []}

    dernier = {**reponses, "clarte": 1, "outil": 3}
    assert (await client.post(avis, json=dernier, headers=comptes[4])).status_code == 204
    bilan = await ok(await client.get(f"{API}/campagnes/{ref}/bilan", headers=PROPRIETAIRE))
    assert bilan["avis"]["reponses"] == 5 and bilan["avis"]["affichage"] == "5"
    assert {q["cle"]: q["favorables"] for q in bilan["avis"]["questions"]} == {
        "clarte": 80, "soutien": 100, "outil": 20, "suite": 100,
    }  # fmt: skip
    assert bilan["avis"]["questions"][0]["libelle"] == "J'ai su ce que j'avais à faire"

    # Rien ne relie une réponse à un compte : des totaux d'un côté, « a répondu » de l'autre.
    async with app.state.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(AvisDonne)) == 5
        assert await session.scalar(select(func.sum(AvisTotal.nombre))) == 20
    miennes = await ok(await client.get(f"{API}/moi/donnees", headers=comptes[0]))
    assert miennes["avis_donnes"] == [ref]

    # À la fin de la conservation, « a répondu » s'efface ; les totaux restent dans le bilan figé.
    monkeypatch.setattr(horloge, "maintenant", lambda: MIDI + timedelta(days=40))
    await conserver(app.state.sessions, app.state.parametres)
    async with app.state.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(AvisDonne)) == 0
    fige = await ok(await client.get(f"{API}/campagnes/{ref}/bilan", headers=PROPRIETAIRE))
    assert fige["fige_le"] and fige["avis"] == bilan["avis"]
    assert fige["formations"]["benevoles_formes"] == 0


async def _regle(client: AsyncClient, ref: str, attendu: int = 200, **regle: Any) -> Any:
    vue = await ok(await client.get(f"{API}/campagnes/{ref}", headers=PROPRIETAIRE))
    corps = {"jours_requis": 1, "revision_attendue": vue["revision"], **regle}
    return await ok(
        await client.put(
            f"{API}/campagnes/{ref}/regle-attestation", json=corps, headers=PROPRIETAIRE
        ),
        attendu,
    )


async def test_l_attestation_se_debloque_au_seuil_de_jours(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Campagne de 15 jours, attestation à 8 jours : la progression se lit, le message encourage
    à aller au bout, et l'ouverture suit la règle choisie."""
    ca = await lancer(client, await campagne(client, debut_le="2026-12-01", fin_le="2026-12-15"))
    ref = ca["reference"]
    await nommer_editeur(client)
    awa, fiche = await benevole(client, 20, [ref])
    chemin = f"{API}/espace-benevole/attestation/{ref}"

    # Le seuil ne dépasse pas la durée de la campagne.
    await _regle(client, ref, 422, jours_requis=16)
    vue = await _regle(client, ref, jours_requis=8)
    assert vue["attestation"]["jours_requis"] == 8 and vue["attestation"]["jours_campagne"] == 15

    async def tenir(jours: range) -> None:
        for n in jours:
            seance = await activite(client, ref, titre=f"Causerie {n}", jour=f"2026-12-{n:02d}")
            await mission(client, ref, fiche, seance, statut="realisee", presence="present")

    # Deux missions le même jour : un seul jour compte.
    await tenir(range(1, 6))
    seance = await activite(client, ref, titre="Causerie du soir", jour="2026-12-05")
    await mission(client, ref, fiche, seance, statut="realisee", presence="present")
    c = (await ok(await client.get(ENGAGEMENTS, headers=awa)))["campagnes"][0]
    p = c["progression"]
    assert c["attestable"] is False
    assert (p["jours_faits"], p["jours_requis"], p["jours_campagne"]) == (5, 8, 15)
    assert "Encore 3 jours de participation" in p["message"] and "(5 sur 8)" in p["message"]
    assert "prioritaires sur les campagnes rémunérées" in p["priorite"]
    assert p["points"] == 18 and p["points_cumules"] == 18
    refus = await client.get(chemin, headers=awa)
    assert refus.status_code == 409 and "8 jours de participation" in refus.json()["detail"]
    # La coordination non plus ne remet pas l'attestation avant le seuil.
    remise = f"{API}/campagnes/{ref}/attestations/{fiche['id']}"
    assert (await client.get(remise, headers=PROPRIETAIRE)).status_code == 409

    # Huit jours : débloquée, et l'écran pousse à aller jusqu'au bout.
    await tenir(range(6, 9))
    c = (await ok(await client.get(ENGAGEMENTS, headers=awa)))["campagnes"][0]
    assert c["attestable"] is True and c["progression"]["seuil_atteint"] is True
    assert (
        "Allez jusqu'au bout de la campagne : vous avez 8 jours sur 15"
        in (c["progression"]["message"])
    )
    reponse = await client.get(chemin, headers=awa)
    assert reponse.status_code == 200
    assert "Participation : 8 jours de campagne" in _texte(reponse.content)

    # Ouverture manuelle : fermée tant que la coordination n'ouvre pas, sauf pour sa remise.
    vue = await _regle(client, ref, jours_requis=8, ouverture="manuelle")
    assert vue["attestation"]["ouverte_le"] is None
    c = (await ok(await client.get(ENGAGEMENTS, headers=awa)))["campagnes"][0]
    assert c["attestable"] is False and c["progression"]["seuil_atteint"] is True
    assert "dès que la coordination ouvrira les téléchargements" in c["progression"]["message"]
    assert (await client.get(chemin, headers=awa)).status_code == 409
    assert (await client.get(remise, headers=PROPRIETAIRE)).status_code == 200
    vue = await _regle(client, ref, jours_requis=8, ouverture="manuelle", ouverte=True)
    assert vue["attestation"]["ouverte_le"] is not None
    assert (await client.get(chemin, headers=awa)).status_code == 200

    # À la fin de la campagne : fermée jusqu'au lendemain du dernier jour.
    await _regle(client, ref, jours_requis=8, ouverture="fin")
    assert (await client.get(chemin, headers=awa)).status_code == 409
    monkeypatch.setattr(horloge, "maintenant", lambda: MIDI + timedelta(days=15))
    c = (await ok(await client.get(ENGAGEMENTS, headers=awa)))["campagnes"][0]
    assert c["attestable"] is True and c["terminee"] is True
    assert (await client.get(chemin, headers=awa)).status_code == 200


async def test_une_campagne_remuneree_classe_les_benevoles_par_points(
    client: AsyncClient,
) -> None:
    premiere = await lancer(client, await campagne(client))
    await nommer_editeur(client)
    _, awa = await benevole(client, 20, [premiere["reference"]])
    _, binta = await benevole(client, 21, [premiere["reference"]], prenom="Binta",
                              telephone="76 00 00 02")  # fmt: skip
    await profil(client, prenom="Sira", telephone="76 00 00 03")  # aucune mission : absente
    seance = await activite(client, premiere["reference"], titre="Causerie")
    await mission(client, premiere["reference"], awa, seance, statut="realisee", presence="present")
    autre = await activite(client, premiere["reference"], titre="Formation", nature="formation")
    await mission(client, premiere["reference"], awa, autre, statut="realisee", presence="present")
    await mission(
        client, premiere["reference"], binta, seance, statut="realisee", presence="present"
    )

    payante = await campagne(client, nom="Campagne d'un partenaire")
    vue = await _regle(client, payante["reference"], remuneree=True)
    assert vue["remuneree"] is True
    liste = await ok(
        await client.get(
            f"{API}/campagnes/{payante['reference']}/prioritaires", headers=PROPRIETAIRE
        )
    )
    assert liste["remuneree"] is True
    assert [(b["prenom"], b["points"], b["dans_la_campagne"]) for b in liste["benevoles"]] == [
        ("Awa", 6, False),
        ("Binta", 3, False),
    ]
