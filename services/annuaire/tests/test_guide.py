"""Ce que le guide demandait : la recherche parlée, les pauses et les fêtes, l'historique, l'import,
les alertes, les voix, l'affichette et la fréquentation."""

import io
from datetime import UTC, date, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from openpyxl import Workbook, load_workbook
from sqlalchemy import select

from annuaire import feries
from annuaire.fichier import lire_jour
from annuaire.models import Centre, Compteur, JournalAudit
from annuaire.vues import ouvert

from .aides import (
    GESTION,
    JOUR,
    SEMAINE,
    VERIFICATRICE,
    ajouter,
    appeler,
    chercher,
    en_ligne,
    fiche,
    verifier,
)
from .conftest import Comptes, Horloge

NUIT = [{"ouvre": "20:00", "ferme": "06:00"}, *[None] * 6]
CLE = {"X-Cle-Service": "cle"}


async def test_garde_nuit_et_commune_se_comprennent(client: AsyncClient) -> None:
    await en_ligne(client, nom="Pharmacie du jour", type="pharmacie", services=["medicaments"])
    await en_ligne(client, nom="Pharmacie tardive", type="pharmacie", commune="commune-3",
                   services=["medicaments"], horaires=NUIT)  # fmt: skip
    await en_ligne(client, nom="Clinique sans arrêt", type="clinique", commune="commune-3",
                   services=["maternite"], toujours_ouvert=True, horaires=[None] * 7)  # fmt: skip
    assert await chercher(client, q="pharmacie de garde") == ["Pharmacie tardive"]
    assert await chercher(client, q="ouvert la nuit") == [
        "Clinique sans arrêt",
        "Pharmacie tardive",
    ]
    assert await chercher(client, q="clinique 24h/24") == ["Clinique sans arrêt"]
    assert await chercher(client, nuit=True) == ["Clinique sans arrêt", "Pharmacie tardive"]
    for commune in ("commune 3", "Commune III", "commune trois"):
        assert await chercher(client, q=f"Gynécologue {commune}") == ["Clinique sans arrêt"]
    assert await chercher(client, q="gynécologue commune 4") == []
    page = (await client.get("/api/v1/centres", params={"q": "Pharmacie commune 3"})).json()
    assert (page["besoins"], page["commune"], page["nuit"]) == (["medicaments"], "commune-3", False)
    assert (await appeler(client, "GET", "/referentiel"))["nuit"] == 2


async def test_test_du_vih(client: AsyncClient) -> None:
    await en_ligne(client, services=["depistage"])
    for texte in ("test VIH", "dépistage", "sida"):
        assert await chercher(client, q=texte) == ["CSCom d'essai"]


async def test_annuaire_ouvert_quand_chaque_commune_a_ses_centres(
    app: FastAPI, client: AsyncClient
) -> None:
    app.state.parametres.centres_par_commune = 1
    for numero in range(1, 7):
        assert (await appeler(client, "GET", "/referentiel"))["ouvert"] is False
        await en_ligne(client, nom=f"Centre {numero}", commune=f"commune-{numero}")
    assert (await appeler(client, "GET", "/referentiel"))["ouvert"] is True


PAUSE = {"ouvre": "08:00", "ferme": "18:00", "pause_debut": "12:00", "pause_fin": "14:00"}


@pytest.mark.parametrize(
    ("heure", "attendu"), [(11, True), (12, False), (13, False), (14, True), (18, False)]
)
def test_pause_de_midi(heure: int, attendu: bool) -> None:
    centre = Centre(toujours_ouvert=False, horaires=[PAUSE] * 7)
    assert ouvert(centre, datetime(2027, 1, 11, heure, tzinfo=UTC)) is attendu


async def test_pause_impossible_refusee(client: AsyncClient) -> None:
    for jour in (
        {**JOUR, "pause_debut": "12:00"},
        {**JOUR, "pause_debut": "14:00", "pause_fin": "12:00"},
        {**JOUR, "pause_debut": "12:00", "pause_fin": "17:00"},
    ):
        corps = fiche(horaires=[jour] * 7)
        await appeler(client, "POST", "/equipe/centres", corps, VERIFICATRICE, 422)
    assert (await ajouter(client))["horaires"] == SEMAINE  # un jour sans pause reste court


def test_fetes_fixes() -> None:
    assert feries.paques(2027) == date(2027, 3, 28)
    assert feries.paques(2024) == date(2024, 3, 31)
    assert feries.fixes(2027)[date(2027, 3, 29)] == "Lundi de Pâques"
    assert feries.fixes(2027)[date(2027, 9, 22)] == "Fête de l'indépendance"


async def test_jours_feries(client: AsyncClient, horloge: Horloge) -> None:
    ferme = await en_ligne(client, nom="Fermé aux fêtes", ferme_les_feries=True)
    reste = await en_ligne(client, nom="Ouvert aux fêtes")

    async def ouverts() -> list[bool]:
        vues = [await appeler(client, "GET", f"/centres/{c}") for c in (ferme, reste)]
        return [v["ouvert_maintenant"] for v in vues]

    assert await ouverts() == [True, True]
    saisie = {"jour": "2027-01-11", "nom": "Fête annoncée"}
    await appeler(client, "POST", "/equipe/feries", saisie, VERIFICATRICE, 403)
    cree = await appeler(client, "POST", "/equipe/feries", saisie, GESTION, 201)
    await appeler(client, "POST", "/equipe/feries", saisie, GESTION, 409)
    noel = {"jour": "2027-12-25", "nom": "Encore Noël"}
    await appeler(client, "POST", "/equipe/feries", noel, GESTION, 409)
    assert await ouverts() == [False, True]
    assert (await appeler(client, "GET", "/referentiel"))["ferie"] == "Fête annoncée"
    a_venir = await appeler(client, "GET", "/equipe/feries", entetes=GESTION)
    assert (a_venir[0]["nom"], a_venir[1]["nom"]) == ("Fête annoncée", "Fête de l'armée")
    assert a_venir[1]["id"] is None
    await appeler(client, "DELETE", f"/equipe/feries/{cree['id']}", None, GESTION, 204)
    assert await ouverts() == [True, True]


async def test_historique_dit_qui_et_quoi(client: AsyncClient, comptes: Comptes) -> None:
    centre = (await ajouter(client))["id"]
    await verifier(client, centre, telephone="20 22 00 09")
    chemin = f"/equipe/centres/{centre}/historique"
    await appeler(client, "GET", chemin, attendu=401)
    etapes = await appeler(client, "GET", chemin, entetes=VERIFICATRICE)
    assert [e["action"] for e in etapes] == ["centre.verifie", "centre.ajoute"]
    assert etapes[0]["changements"] == [
        {"champ": "telephone", "avant": "+22320220001", "apres": "+22320220009"}
    ]
    assert (etapes[0]["mode"], etapes[0]["par"]) == ("telephone", "Une personne de l'équipe")


async def test_noms_de_l_historique(app: FastAPI, client: AsyncClient, comptes: Comptes) -> None:
    centre = (await ajouter(client))["id"]
    async with app.state.sessions() as session:
        acteur = await session.scalar(select(JournalAudit.acteur_id))
    comptes.noms = {str(acteur): "Awa Traoré"}
    chemin = f"/equipe/centres/{centre}/historique"
    assert (await appeler(client, "GET", chemin, entetes=GESTION))[0]["par"] == "Awa Traoré"
    comptes.en_panne = True  # Comptes en panne : l'historique s'ouvre quand même
    assert (await appeler(client, "GET", chemin, entetes=GESTION))[0]["par"].startswith("Une")


async def test_une_erreur_signalee_previent_une_fois(client: AsyncClient, comptes: Comptes) -> None:
    centre = await en_ligne(client)
    chemin = f"/centres/{centre}/signalements"
    for _ in range(3):
        await appeler(client, "POST", chemin, {"motif": "ferme"}, attendu=204)
    [message] = comptes.messages
    assert "CSCom d'essai" in message["texte"]
    assert message["roles"] == ["annuaire:admin", "annuaire:verificateur"]
    assert message["bouton"]["url"].endswith(f"/equipe/centre/{centre}")
    comptes.en_panne = True
    await appeler(client, "POST", chemin, {"motif": "horaires"}, attendu=204)


async def test_compte_supprime_ou_change(client: AsyncClient, comptes: Comptes) -> None:
    corps = {"telephone": "70 00 00 01", "role": "annuaire:verificateur"}
    membre = await appeler(client, "POST", "/equipe/membres", corps, GESTION, 201)
    assert membre["numero_verifie"] is False
    adresse = f"/interne/v1/comptes/{comptes.compte_id}"
    identite = {"nom": "Awa Koné", "telephone": "+22370000002"}
    assert (await client.put(adresse, json=identite)).status_code == 403
    assert (await client.delete(adresse, headers={"X-Cle-Service": "non"})).status_code == 403
    assert (await client.put(adresse, json=identite, headers=CLE)).status_code == 204
    [membre] = await appeler(client, "GET", "/equipe/membres", entetes=GESTION)
    assert (membre["nom"], membre["telephone"]) == ("Awa Koné", "+22370000002")
    for _ in range(2):  # rejoué sans dommage
        assert (await client.delete(adresse, headers=CLE)).status_code == 204
    assert await appeler(client, "GET", "/equipe/membres", entetes=GESTION) == []


async def test_affichette(client: AsyncClient) -> None:
    centre = await en_ligne(client)
    vue = await appeler(client, "GET", f"/centres/{centre}/affichette")
    assert vue["adresse"].endswith(f"/centre/{centre}")
    assert vue["qr"].startswith("data:image/svg+xml")
    brouillon = (await ajouter(client, nom="Pas encore"))["id"]
    await appeler(client, "GET", f"/centres/{brouillon}/affichette", attendu=404)


async def test_voix(client: AsyncClient) -> None:
    async def envoyer(contenu: bytes, attendu: int, entetes: dict[str, str] = GESTION) -> None:
        reponse = await client.put(
            "/api/v1/equipe/voix/maternite",
            files={"fichier": ("voix.ogg", contenu)},
            headers=entetes,
        )
        assert reponse.status_code == attendu, reponse.text

    await appeler(client, "GET", "/voix/maternite", attendu=404)
    await envoyer(b"OggS" + bytes(20), 403, VERIFICATRICE)
    await envoyer(b"<svg onload=alert(1)>", 422)
    await envoyer(b"OggS" + bytes(1024 * 1024), 413)
    await envoyer(b"OggS" + bytes(20), 204)
    await envoyer(b"ID3" + bytes(20), 204)
    son = await client.get("/api/v1/voix/maternite")
    assert son.headers["content-type"] == "audio/mpeg"
    choix = (await appeler(client, "GET", "/referentiel"))["services"]
    assert [s["code"] for s in choix if s["voix"]] == ["maternite"]
    await appeler(client, "DELETE", "/equipe/voix/maternite", None, GESTION, 204)
    await appeler(client, "GET", "/voix/maternite", attendu=404)


async def test_frequentation_sans_suivre(app: FastAPI, client: AsyncClient) -> None:
    async def passer(attendu: int = 204, **corps: Any) -> None:
        await appeler(client, "POST", "/passages", corps, attendu=attendu)

    await passer(quoi="porte", cle="soin")
    await passer(quoi="porte", cle="soin", commune="commune-2")  # la commune d'une porte s'ignore
    await passer(quoi="besoin", cle="dents", commune="commune-1", trouve=False)
    await passer(quoi="besoin", cle="dents", commune="commune-1")
    await passer(quoi="besoin", cle="mon secret")  # inconnu : rien de gardé
    await passer(422, quoi="porte", cle="soin", texte="mes mots")
    await appeler(client, "GET", "/equipe/frequentation", entetes=VERIFICATRICE, attendu=403)
    vue = await appeler(client, "GET", "/equipe/frequentation", entetes=GESTION)
    assert vue["portes"] == [{"cle": "soin", "nom": "Trouver un soin", "nombre": 2}]
    [besoin] = vue["besoins"]
    assert (besoin["nombre"], besoin["sans_reponse"], besoin["commune"]) == (2, 1, "commune-1")
    # La table n'a pas de place pour une personne.
    assert {c.name for c in Compteur.__table__.columns} == {
        "id", "jour", "quoi", "cle", "commune", "nombre", "sans_reponse",
    }  # fmt: skip


@pytest.mark.parametrize(
    ("texte", "attendu"),
    [
        ("08:00-16:00", {"ouvre": "08:00", "ferme": "16:00"}),
        ("8h à 16h30", {"ouvre": "08:00", "ferme": "16:30"}),
        ("8h-12h et 14h-18h", PAUSE),
        ("Fermé", None),
        ("", None),
    ],
)
def test_lire_un_jour(texte: str, attendu: dict[str, str] | None) -> None:
    assert lire_jour(texte) == attendu


def test_jour_illisible() -> None:
    for texte in ("le matin", "8h", "08:00-12:00 sauf mardi"):
        with pytest.raises(ValueError):
            lire_jour(texte)


async def _importer(
    client: AsyncClient, contenu: bytes, attendu: int = 200, enregistrer: bool = False
) -> Any:
    reponse = await client.post(
        "/api/v1/equipe/import",
        params={"enregistrer": enregistrer},
        files={"fichier": ("centres.xlsx", contenu)},
        headers=VERIFICATRICE,
    )
    assert reponse.status_code == attendu, reponse.text
    return reponse.json()


async def test_importer_une_liste(client: AsyncClient) -> None:
    await ajouter(client, nom="Déjà connu", commune="commune-1")
    modele = await client.get("/api/v1/equipe/import/modele.xlsx", headers=VERIFICATRICE)
    classeur = load_workbook(io.BytesIO(modele.content))
    feuille = classeur["Centres"]
    titres = [c.value for c in feuille[1]]
    lignes = [
        {"Nom": "Complet", "Type": "Clinique", "Commune": "Commune IV", "Quartier": "Q1",
         "Téléphone": "20 22 00 03", "Lundi": "08:00-12:00 et 14:00-18:00",
         "Services": "Maternité, Radio, écho", "Fermé les jours fériés": "oui"},
        {"Nom": "Sans horaires", "Type": "CSCom", "Commune": 2, "Quartier": "Q2",
         "Téléphone": 20220004},
        {"Nom": "Déjà connu", "Type": "CSCom", "Commune": "Commune 1", "Quartier": "Q3",
         "Téléphone": "20 22 00 05"},
        {"Nom": "Mauvais", "Type": "Marabout", "Commune": "Sikasso", "Quartier": "Q4",
         "Téléphone": "20 22 00 06", "Mardi": "le matin"},
    ]  # fmt: skip
    for rang, ligne in enumerate(lignes, start=2):
        for titre, valeur in ligne.items():
            feuille.cell(rang, titres.index(titre) + 1).value = valeur
    tampon = io.BytesIO()
    classeur.save(tampon)

    apercu = await _importer(client, tampon.getvalue())
    assert [x["etat"] for x in apercu["lignes"]] == ["ajout", "ajout", "deja", "erreur"]
    assert apercu["lignes"][1]["a_completer"] == ["horaires", "services"]
    assert len(apercu["lignes"][3]["erreurs"]) == 3
    assert len(await appeler(client, "GET", "/equipe/centres", entetes=VERIFICATRICE)) == 1

    await _importer(client, tampon.getvalue(), enregistrer=True)
    refait = await _importer(client, tampon.getvalue(), enregistrer=True)
    assert [x["etat"] for x in refait["lignes"]] == ["deja", "deja", "deja", "erreur"]
    centres = await appeler(client, "GET", "/equipe/centres", entetes=VERIFICATRICE)
    par_nom = {c["nom"]: c for c in centres}
    assert {c["statut"] for c in centres} == {"brouillon"}
    assert par_nom["Complet"]["horaires"][0] == PAUSE
    assert par_nom["Complet"]["services"] == ["maternite", "imagerie"]
    assert par_nom["Sans horaires"]["commune"] == "commune-2"
    assert await chercher(client) == []  # rien au public
    # Sans horaires ni services, la mise en ligne est refusée.
    await verifier(client, par_nom["Sans horaires"]["id"], 422, horaires=[None] * 7)
    await verifier(client, par_nom["Sans horaires"]["id"], 422, services=[])


async def test_importer_un_csv_ou_un_fichier_refuse(client: AsyncClient) -> None:
    texte = "Nom;Type;Commune;Quartier;Téléphone\nÉtoile;Pharmacie;5;Plateau;20220007\n"
    [ligne] = (await _importer(client, texte.encode("cp1252")))["lignes"]
    assert (ligne["nom"], ligne["etat"], ligne["commune"]) == ("Étoile", "ajout", "commune-5")
    vide = io.BytesIO()
    Workbook().save(vide)
    for contenu in (b"PK\x03\x04casse", b"\x89PNG\x00", b"rien", vide.getvalue()):
        await _importer(client, contenu, 422)
    await _importer(client, bytes(2 * 1024 * 1024 + 1), 413)
