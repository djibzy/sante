"""Le journal d'audit se lit par son propriétaire, et par lui seul."""

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import update

import campagnes
from campagnes.models import JournalAudit
from campagnes.referentiel import (
    FAMILLES_JOURNAL,
    LIBELLES_JOURNAL,
    StatutDemande,
    StatutProposition,
    StatutReleve,
)

from .aides import API, PROPRIETAIRE, benevole, campagne, compte, habiliter, nommer_editeur, ok

JOURNAL = f"{API}/journal"
CADRAGE = (
    "nom", "theme", "mode", "region", "commune", "lieux", "public", "taille_audience",
    "langues", "debut_le", "fin_le", "objectif", "changement", "canaux",
    "relecture_clinique_requise", "portail_partenaire", "objectif_partenaire",
)  # fmt: skip


async def _modifier(client: AsyncClient, ca: dict[str, Any], **changements: Any) -> dict[str, Any]:
    corps = {**{c: ca[c] for c in CADRAGE}, "revision_attendue": ca["revision"], **changements}
    resultat: dict[str, Any] = await ok(
        await client.patch(f"{API}/campagnes/{ca['reference']}", json=corps, headers=PROPRIETAIRE)
    )
    return resultat


async def test_le_proprietaire_lit_qui_a_fait_quoi(client: AsyncClient, app: FastAPI) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    await _modifier(client, ca, commune="Kati")
    direction = compte(20, "Mariam Coulibaly")
    await habiliter(client, direction, "direction", toutes=True, nom="Mariam Coulibaly")
    await nommer_editeur(client)
    await benevole(client, 21, [ref])

    page = await ok(await client.get(JOURNAL, headers=PROPRIETAIRE))
    actions = [e["action"] for e in page["entrees"]]
    # Du plus récent au plus ancien.
    assert actions[-2:] == ["campagne.modifiee", "campagne.creee"]
    assert page["suivant"] is None
    familles = {f["cle"]: f["libelle"] for f in page["familles"]}
    assert {"campagne", "demande", "profil", "annuaire"} <= set(familles)
    assert familles["profil"] == "Fiches de bénévoles"

    creee = page["entrees"][-1]
    assert creee == {
        "id": creee["id"],
        "le": creee["le"],
        "action": "campagne.creee",
        "libelle": "Campagne créée",
        "objet_type": "campagne",
        "objet": ref,
        "campagne": ref,
        "nom_objet": "Parlons VIH",
        "nom_campagne": "Parlons VIH",
        "qui": "Fatoumata, propriétaire",
        "role": "proprietaire",
        "libelle_role": "Propriétaire",
        "details": [],
    }
    # La fiche citée se lit sous son nom, pas sous un identifiant.
    fiche = next(e for e in page["entrees"] if e["objet_type"] == "profil")
    assert fiche["nom_objet"] == "Awa Diallo"
    # Ni adresse IP, ni contenu de fiche : le journal dit qu'une fiche a bougé, pas ce qu'elle dit.
    texte = (await client.get(JOURNAL, headers=PROPRIETAIRE)).text
    assert "adresse_ip" not in texte and "127.0.0.1" not in texte
    # (le nom de qui agit, lui, y est : c'est l'objet du journal)
    assert "76 12 34 56" not in texte and "+223" not in texte and "Lafiabougou" not in texte

    # Qui : le nom de l'accès donné dans Campagnes ; la demande, elle, vient d'un compte sans rôle.
    approuvee = next(e for e in page["entrees"] if e["action"] == "demande.approuvee")
    assert {"cle": "role_donne", "valeur": "benevole"} in approuvee["details"]
    assert {"cle": "campagnes", "valeur": ref} in approuvee["details"]
    envoyees = [e for e in page["entrees"] if e["action"] == "demande.envoyee"]
    assert {e["qui"] for e in envoyees} == {"Mariam Coulibaly", "Awa Diallo"}
    assert {e["role"] for e in envoyees} == {""}


async def test_le_journal_se_filtre_et_se_feuillette(client: AsyncClient, app: FastAPI) -> None:
    premiere = await campagne(client)
    seconde = await campagne(client, nom="Lavage des mains")
    for ca in (premiere, seconde):
        for commune in ("Kati", "Bamako"):
            ca = await _modifier(client, ca, commune=commune)
    await ok(
        await client.post(
            f"{API}/structures", headers=PROPRIETAIRE, json={"nom": "ONG Kénéya", "type": "ong"}
        ),
        201,
    )

    async def lire(**filtres: Any) -> dict[str, Any]:
        resultat: dict[str, Any] = await ok(
            await client.get(JOURNAL, headers=PROPRIETAIRE, params=filtres)
        )
        return resultat

    # Par famille d'actions.
    structures = await lire(famille="structure")
    assert [e["action"] for e in structures["entrees"]] == ["structure.creee"]
    # Par campagne, quelle que soit l'écriture de la référence.
    for saisie in (seconde["reference"], seconde["reference"].lower().replace("-", " ")):
        lignes = (await lire(campagne=saisie))["entrees"]
        assert [e["action"] for e in lignes] == [
            "campagne.modifiee",
            "campagne.modifiee",
            "campagne.creee",
        ]
        assert {e["campagne"] for e in lignes} == {seconde["reference"]}

    # Page par page : rien n'est sauté, rien ne revient deux fois.
    tout = (await lire())["entrees"]
    assert len(tout) == 7
    vues: list[str] = []
    apres = None
    while True:
        page = await lire(limite=3, **({"apres": apres} if apres else {}))
        vues += [e["id"] for e in page["entrees"]]
        # La liste des familles ne se relit pas à chaque page.
        assert ("familles" in page) is (apres is None)
        apres = page["suivant"]
        if apres is None:
            break
    assert vues == [e["id"] for e in tout]

    # Par période : une ligne d'avant-hier ne sort que si la période la couvre.
    aujourd_hui = datetime.now(UTC).date()
    ancienne = tout[-1]["id"]
    async with app.state.sessions() as session:
        await session.execute(
            update(JournalAudit)
            .where(JournalAudit.id == ancienne)
            .values(cree_le=datetime.now(UTC) - timedelta(days=2))
        )
        await session.commit()
    recentes = (await lire(du=str(aujourd_hui - timedelta(days=1))))["entrees"]
    assert len(recentes) == 6 and ancienne not in {e["id"] for e in recentes}
    anciennes = (await lire(au=str(aujourd_hui - timedelta(days=1))))["entrees"]
    assert [e["id"] for e in anciennes] == [ancienne]

    # Une période à l'envers ou une famille mal écrite sont refusées.
    for filtres in (
        {"du": "2026-12-02", "au": "2026-12-01"},
        {"famille": "campagne.creee"},
        {"famille": "x' OR 1=1"},
    ):
        refus = await client.get(JOURNAL, headers=PROPRIETAIRE, params=filtres)
        assert refus.status_code == 422, refus.text
    inconnue = await client.get(JOURNAL, headers=PROPRIETAIRE, params={"campagne": "abc"})
    assert inconnue.status_code == 404


async def test_le_journal_n_est_lu_que_par_le_proprietaire(client: AsyncClient) -> None:
    ca = await campagne(client)
    direction = compte(30, "Mariam Coulibaly")
    await habiliter(client, direction, "direction", toutes=True, nom="Mariam Coulibaly")
    responsable = compte(31, "Oumar Traoré")
    await habiliter(client, responsable, "responsable_benevoles", toutes=True, nom="Oumar Traoré")
    await nommer_editeur(client)
    awa, _ = await benevole(client, 32, [ca["reference"]])
    sans_role = compte(33)

    for entetes in (direction, responsable, awa, sans_role):
        assert (await client.get(JOURNAL, headers=entetes)).status_code == 403
    assert (await client.get(JOURNAL)).status_code == 401

    # Le journal se lit, il ne se corrige pas.
    for methode in ("post", "put", "patch", "delete"):
        reponse = await getattr(client, methode)(JOURNAL, headers=PROPRIETAIRE)
        assert reponse.status_code == 405


def test_chaque_action_du_journal_a_son_libelle() -> None:
    """Le code du service est relu : une action journalisée sans libellé s'afficherait en code."""
    # Les autres textes « mot.mot » du code : noms de fichiers d'un export, clés étrangères,
    # adresses des réseaux sociaux.
    autres = {"csv", "json", "pdf", "zip", "id", "com", "be", "me", "watch"}
    trouvees: set[str] = set()
    for fichier in Path(campagnes.__file__).parent.rglob("*.py"):
        if fichier.name == "referentiel.py":  # les libellés eux-mêmes
            continue
        for texte in re.findall(r'"([a-z_]+\.[a-z_]+)"', fichier.read_text(encoding="utf-8")):
            if texte.rsplit(".", 1)[1] not in autres:
                trouvees.add(texte)
    assert len(trouvees) > 60  # la lecture du code a bien trouvé les actions
    assert trouvees - set(LIBELLES_JOURNAL) == set()
    # Des actions portent un état dans leur nom.
    for action in (
        f"digital.{StatutReleve.RELU}",
        f"digital.{StatutReleve.REJETE}",
        f"demande.{StatutDemande.APPROUVEE}",
        f"demande.{StatutDemande.REFUSEE}",
        f"proposition.{StatutProposition.ACCEPTEE}",
        f"proposition.{StatutProposition.DECLINEE}",
    ):
        assert action in LIBELLES_JOURNAL
    # Chaque famille a son nom dans le filtre de l'écran.
    assert {a.split(".")[0] for a in LIBELLES_JOURNAL} == set(FAMILLES_JOURNAL)
    # Aucun libellé qui ne servirait plus.
    assert {a for a in LIBELLES_JOURNAL if a not in trouvees} == {
        "digital.relu", "digital.rejete", "demande.refusee",
        "proposition.acceptee", "proposition.declinee",
    }  # fmt: skip
