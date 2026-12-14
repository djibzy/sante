"""Ce que la notice promet : une demande refusée ou sans suite s'efface, les données nominatives
d'une campagne s'effacent à la fin de sa conservation, son bilan reste, en totaux."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import func, select, text

from campagnes import bilans, capacite, horloge
from campagnes.conservation import conserver
from campagnes.models import Affectation, DemandeAcces, JournalAudit, Membre, ReleveDigital

from .aides import (
    API,
    JOUR,
    PROPRIETAIRE,
    acces_donnes,
    activite,
    benevole,
    campagne,
    compte,
    contenu_valide,
    demander,
    habiliter,
    journal,
    lancer,
    nommer_editeur,
    offre,
    ok,
    plan,
    profil,
)
from .conftest import MIDI

ESPACE = f"{API}/espace-benevole/digital"


def _le(monkeypatch: pytest.MonkeyPatch, instant: datetime) -> None:
    monkeypatch.setattr(horloge, "maintenant", lambda: instant)


async def _nettoyer(app: FastAPI) -> Any:
    return await conserver(app.state.sessions, app.state.parametres)


async def _mission(
    client: AsyncClient,
    reference: str,
    fiche: dict[str, Any],
    seance: dict[str, Any],
    **autres: Any,
) -> dict[str, Any]:
    corps = {
        "profil_id": fiche["id"],
        "activite_id": seance["id"],
        "titre": "Accueil des participants",
        "jour": seance["jour"],
        "heure_debut": "08:30",
        "heure_fin": "11:30",
        "referent": "Mariam",
        **autres,
    }
    resultat: dict[str, Any] = await ok(
        await client.post(
            f"{API}/campagnes/{reference}/affectations", json=corps, headers=PROPRIETAIRE
        ),
        201,
    )
    return resultat


async def _publication(
    client: AsyncClient, entetes: dict[str, str], plan_: dict[str, Any], vues: int | str
) -> dict[str, Any]:
    await ok(
        await client.post(
            f"{ESPACE}/choix",
            json={"plan_id": plan_["id"], "offres": [plan_["offres"][0]["id"]]},
            headers=entetes,
        ),
        201,
    )
    espace = await ok(await client.get(ESPACE, headers=entetes))
    mission = next(m for c in espace["campagnes"] for m in c["missions"])
    releve: dict[str, Any] = await ok(
        await client.post(
            f"{ESPACE}/releves",
            headers=entetes,
            json={
                "affectation_id": mission["id"],
                "publie_le": f"{JOUR}T08:00:00Z",
                "observe_le": f"{JOUR}T10:00:00Z",
                "lien_publication": "",
                "mesures": {"vues": vues},
                "revision_attendue": 0,
            },
        )
    )
    return releve


async def test_une_demande_refusee_ou_sans_suite_s_efface(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ca = await campagne(client)
    refusee, attente, acceptee = (
        compte(10, "Refusée"),
        compte(11, "Sans suite"),
        compte(12, "Mariam"),
    )
    demande = await demander(client, refusee)
    await ok(
        await client.post(
            f"{API}/admin/demandes/{demande['id']}/decision",
            json={"action": "refuser", "revision_attendue": demande["revision"], "note": "Complet"},
            headers=PROPRIETAIRE,
        )
    )
    await demander(client, attente)
    await habiliter(client, acceptee, "responsable_benevoles", campagnes=[ca["reference"]])
    # Un accès retiré : il s'efface lui aussi, avec sa demande, passé le même délai.
    partie = compte(13, "Partie")
    await habiliter(client, partie, "direction", campagnes=[ca["reference"]])
    membres = await acces_donnes(client)
    retire = next(m for m in membres if m["role"] == "direction")
    await ok(await client.post(f"{API}/admin/membres/{retire['id']}/retrait", headers=PROPRIETAIRE))
    async with app.state.sessions() as session:
        await session.execute(
            text("UPDATE membres SET modifie_le = :le WHERE statut = 'retire'"), {"le": MIDI}
        )
        await session.commit()

    _le(monkeypatch, MIDI + timedelta(days=29))
    tot = await _nettoyer(app)
    assert (tot.demandes, tot.acces_retires) == (0, 0)
    _le(monkeypatch, MIDI + timedelta(days=31))
    bilan = await _nettoyer(app)
    assert (bilan.demandes, bilan.acces_retires, bilan.campagnes) == (2, 1, 0)
    restants = await acces_donnes(client)
    assert [m["libelle_role"] for m in restants] == ["Responsable bénévoles"]
    assert (await ok(await client.get(f"{API}/demande", headers=partie)))["peut_demander"]
    async with app.state.sessions() as session:
        restantes = list(await session.scalars(select(DemandeAcces.nom)))
    assert restantes == ["Awa Diallo"]  # celle qui a ouvert un accès reste, avec son accord daté
    # La personne peut refaire une demande : il ne reste rien de l'ancienne.
    relue = await ok(await client.get(f"{API}/demande", headers=refusee))
    assert relue["demande"] is None and relue["peut_demander"]
    assert (await ok(await client.get(f"{API}/moi", headers=acceptee)))["role"] is not None
    assert "demandes.effacees" in await journal(app)
    assert (await _nettoyer(app)).demandes == 0


async def test_a_l_echeance_le_nominatif_d_une_campagne_s_efface(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await nommer_editeur(client)
    finie = await lancer(client, await campagne(client, portail_partenaire=True))
    suivante = await lancer(
        client, await campagne(client, nom="Campagne suivante", fin_le="2027-03-31")
    )
    a, b = finie["reference"], suivante["reference"]
    causerie = await activite(
        client, a, titre="Causerie au marché", observe=45, preuve="Feuille n° 1", statut="realisee"
    )
    ailleurs = await activite(client, b, titre="Stand")

    awa, fiche_awa = await benevole(client, 10, [a])
    binta, fiche_binta = await benevole(client, 11, [a, b], prenom="Binta", nom="Koné")
    fiche_dede = await profil(client, prenom="Dédé", nom="Sans compte")
    fiche_libre = await profil(client, prenom="Fanta", nom="Jamais missionnée")
    faite = await _mission(client, a, fiche_awa, causerie)
    await ok(
        await client.patch(
            f"{API}/affectations/{faite['id']}",
            headers=PROPRIETAIRE,
            json={
                "profil_id": fiche_awa["id"], "activite_id": causerie["id"],
                "titre": faite["titre"], "jour": causerie["jour"],
                "heure_debut": "08:30", "heure_fin": "11:30",
                "referent": "Mariam", "statut": "realisee", "presence": "present", "heures": 3,
                "revision_attendue": faite["revision"],
            },
        )
    )  # fmt: skip
    await _mission(client, a, fiche_dede, causerie, titre="Rangement")
    await _mission(client, b, fiche_binta, ailleurs, titre="Tenir le stand")
    plan_ = await plan(client, a, [offre(await contenu_valide(client, a))])
    relu = await _publication(client, awa, plan_, 120)
    await _publication(client, binta, plan_, "moins de 5")
    await ok(
        await client.post(
            f"{API}/releves-digitaux/{relu['id']}/revue",
            headers=PROPRIETAIRE,
            json={"decision": "relu", "motif": "declaration_confirmee", "revision_attendue": 1},
        )
    )
    structure = await ok(
        await client.post(
            f"{API}/structures", json={"nom": "Fondation Santé"}, headers=PROPRIETAIRE
        ),
        201,
    )
    fondation, mariam = compte(20, "Fondation"), compte(2, "Mariam")
    await habiliter(client, fondation, "partenaire", campagnes=[a, b], structure_id=structure["id"])
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[a])
    async with app.state.sessions() as session:
        membre_mariam = await session.scalar(
            select(Membre.id).where(Membre.compte_id == UUID(int=2))
        )
    await nommer_editeur(client, str(membre_mariam))
    avant = await ok(await client.get(f"{API}/campagnes/{a}/bilan", headers=PROPRIETAIRE))
    assert avant["fige_le"] is None and avant["benevoles_mobilises"] == 3

    # Dernier jour de conservation (fin + 30 jours) : rien ne bouge. Le lendemain, tout part.
    _le(monkeypatch, datetime(2027, 1, 30, 23, 0, tzinfo=UTC))
    assert (await _nettoyer(app)).campagnes == 0
    _le(monkeypatch, datetime(2027, 1, 31, 3, 0, tzinfo=UTC))
    bilan = await _nettoyer(app)
    assert (bilan.campagnes, bilan.missions, bilan.releves) == (1, 4, 2)
    assert (bilan.acces, bilan.fiches) == (1, 2)  # l'accès d'Awa ; les fiches d'Awa et de Dédé

    async with app.state.sessions() as session:
        missions = list(await session.scalars(select(Affectation.titre)))
        releves = await session.scalar(select(func.count()).select_from(ReleveDigital))
        assert missions == ["Tenir le stand"] and releves == 0
        assert await capacite.valeur(session, "affectations") == 1
        assert await capacite.valeur(session, "profils") == 2
        details = (
            await session.execute(
                select(JournalAudit.details).where(
                    JournalAudit.action == "campagne.nominatif_efface"
                )
            )
        ).scalar_one()
    assert details == {
        "par": "conservation", "missions": 4, "releves": 2, "signalements": 0, "discussions": 0,
        "acces": 1,
        "fiches": 2, "cycle_avant": "en_cours",
    }  # fmt: skip

    # La campagne est close, son bilan figé dit ce qu'il disait la veille.
    vue = await ok(await client.get(f"{API}/campagnes/{a}", headers=PROPRIETAIRE))
    assert vue["cycle"] == "cloturee" and vue["nominatif_efface_le"].startswith("2027-01-31")
    apres = await ok(await client.get(f"{API}/campagnes/{a}/bilan", headers=PROPRIETAIRE))
    assert apres["fige_le"].startswith("2027-01-31")
    for cle in ("activites", "missions", "benevoles_mobilises", "heures_declarees", "digital"):
        assert apres[cle] == avant[cle], cle
    digital = await ok(await client.get(f"{API}/campagnes/{a}/digital", headers=PROPRIETAIRE))
    assert digital["synthese"] == avant["digital"]
    assert (await ok(await client.get(f"{API}/campagnes/{a}/affectations", headers=PROPRIETAIRE)))[
        "affectations"
    ] == []
    export = await client.get(f"{API}/campagnes/{a}/bilan.csv", headers=PROPRIETAIRE)
    assert "Facebook;Publication;Vues;;Total exact indisponible;2;120;1" in export.text
    nouvelle = await client.post(
        f"{API}/campagnes/{a}/affectations",
        json={"profil_id": fiche_binta["id"], "activite_id": causerie["id"], "titre": "Trop tard",
              "referent": "Mariam"},
        headers=PROPRIETAIRE,
    )  # fmt: skip
    assert nouvelle.status_code == 409

    # Awa n'avait que cette campagne : plus d'accès, plus de demande, plus de fiche.
    assert (await ok(await client.get(f"{API}/moi", headers=awa)))["role"] is None
    redemande = await ok(await client.get(f"{API}/demande", headers=awa))
    assert redemande["demande"] is None and redemande["peut_demander"]
    # Binta garde l'autre campagne, sa fiche et sa mission là-bas ; le partenaire lit le figé.
    moi = await ok(await client.get(f"{API}/moi", headers=binta))
    assert moi["role"] == "benevole" and moi["campagnes"] == [b]
    espace = await ok(await client.get(f"{API}/espace-benevole", headers=binta))
    assert [m["titre"] for m in espace["missions"]] == ["Tenir le stand"]
    partage = await ok(await client.get(f"{API}/espace-partenaire", headers=fondation))
    relus = {d["libelle"]: d["relu"]["affichage"] for d in partage["campagnes"][0]["digital"]}
    assert relus["Vues"] == "120"
    # La coordination garde son accès à la campagne close (elle en lit le cadrage) ; Mariam
    # tient toujours l'annuaire.
    assert (await ok(await client.get(f"{API}/moi", headers=mariam)))["campagnes"] == [a]
    assert (await client.get(f"{API}/campagnes/{a}", headers=mariam)).status_code == 200
    editeur = await ok(await client.get(f"{API}/admin/editeur-annuaire", headers=mariam))
    assert editeur["defini"] and editeur["moi"]
    annuaire = await ok(await client.get(f"{API}/profils", headers=PROPRIETAIRE))
    assert sorted(p["prenom"] for p in annuaire["profils"]) == ["Binta", "Fanta"]
    assert annuaire["total"] == 2 and fiche_libre["id"] in {p["id"] for p in annuaire["profils"]}

    # La campagne suivante n'est pas touchée ; repasser ne refait rien.
    vivante = await ok(await client.get(f"{API}/campagnes/{b}/bilan", headers=PROPRIETAIRE))
    assert vivante["fige_le"] is None and vivante["campagne"]["cycle"] == "en_cours"
    assert (await _nettoyer(app)).campagnes == 0


async def test_une_campagne_en_erreur_n_empeche_pas_les_autres(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await nommer_editeur(client)
    fiche = await profil(client)
    references = []
    for nom in ("Première", "Seconde"):
        ca = await campagne(client, nom=nom)
        await _mission(client, ca["reference"], fiche, await activite(client, ca["reference"]))
        references.append(ca["reference"])
    calculer = bilans.calculer

    async def en_panne(session: Any, ca: Any) -> Any:
        if ca.reference == references[0]:
            raise RuntimeError("panne simulée")
        return await calculer(session, ca)

    _le(monkeypatch, datetime(2027, 2, 1, 3, 0, tzinfo=UTC))
    monkeypatch.setattr(bilans, "calculer", en_panne)
    bilan = await _nettoyer(app)
    assert (bilan.campagnes, bilan.erreurs, bilan.missions) == (1, 1, 1)
    # Rien n'a bougé pour la campagne en erreur : elle est reprise la nuit suivante.
    intacte = await ok(await client.get(f"{API}/campagnes/{references[0]}", headers=PROPRIETAIRE))
    assert intacte["nominatif_efface_le"] is None and intacte["cycle"] == "brouillon"
    async with app.state.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(Affectation)) == 1
    monkeypatch.setattr(bilans, "calculer", calculer)
    reprise = await _nettoyer(app)
    assert (reprise.campagnes, reprise.erreurs, reprise.fiches) == (1, 0, 1)


async def test_une_conservation_prolongee_ou_sans_date_attend(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await nommer_editeur(client)
    prolongee = await campagne(client, conservation_jusqu_au="2027-06-30")
    sans_date = await campagne(client, nom="En préparation", debut_le=None, fin_le=None)
    fiche = await profil(client)
    seance = await activite(client, prolongee["reference"])
    await _mission(client, prolongee["reference"], fiche, seance)
    # Sans date de fin, rien ne fixerait l'effacement : la campagne ne reçoit pas de mission, et
    # une campagne qui en a ne perd pas sa date de fin.
    ailleurs = await activite(client, sans_date["reference"])
    refus = await client.post(
        f"{API}/campagnes/{sans_date['reference']}/affectations",
        headers=PROPRIETAIRE,
        json={
            "profil_id": fiche["id"],
            "activite_id": ailleurs["id"],
            "titre": "Accueil",
            "jour": ailleurs["jour"],
            "referent": "Mariam",
        },
    )
    assert refus.status_code == 409 and "dates" in refus.json()["detail"]
    cadrage = {"nom": prolongee["nom"], "fin_le": None, "revision_attendue": prolongee["revision"]}
    sans_fin = await client.patch(
        f"{API}/campagnes/{prolongee['reference']}", json=cadrage, headers=PROPRIETAIRE
    )
    assert sans_fin.status_code == 409 and "date de fin" in sans_fin.json()["detail"]

    _le(monkeypatch, datetime(2027, 6, 30, 12, 0, tzinfo=UTC))
    assert (await _nettoyer(app)).campagnes == 0
    _le(monkeypatch, datetime(2027, 7, 1, 3, 0, tzinfo=UTC))
    bilan = await _nettoyer(app)
    # La fiche n'avait que cette mission et aucun accès : elle part avec la campagne.
    assert (bilan.campagnes, bilan.missions, bilan.fiches) == (1, 1, 1)
    vue = await ok(
        await client.get(f"{API}/campagnes/{prolongee['reference']}", headers=PROPRIETAIRE)
    )
    assert vue["cycle"] == "cloturee" and vue["nominatif_efface_le"]
    autre = await ok(
        await client.get(f"{API}/campagnes/{sans_date['reference']}", headers=PROPRIETAIRE)
    )
    assert autre["cycle"] == "brouillon" and autre["nominatif_efface_le"] is None


async def test_effacer_une_fiche_a_la_demande(app: FastAPI, client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await campagne(client)
    seance = await activite(client, ca["reference"])
    awa, fiche = await benevole(client, 10, [ca["reference"]])
    libre = await profil(client, prenom="Fanta")
    missionnee = await profil(client, prenom="Dédé")
    await _mission(client, ca["reference"], missionnee, seance)
    mariam = compte(2, "Mariam")
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[ca["reference"]])

    assert (await client.delete(f"{API}/profils/{libre['id']}", headers=mariam)).status_code == 403
    avec_acces = await client.delete(f"{API}/profils/{fiche['id']}", headers=PROPRIETAIRE)
    assert avec_acces.status_code == 409 and "accès actif" in avec_acces.json()["detail"]

    assert (
        await client.delete(f"{API}/profils/{libre['id']}", headers=PROPRIETAIRE)
    ).status_code == 204
    # Son accès retiré, la fiche d'Awa s'efface aussi ; l'accès retiré en est détaché.
    membres = await acces_donnes(client)
    acces_awa = next(m for m in membres if m["profil_id"] == fiche["id"])
    await ok(
        await client.post(f"{API}/admin/membres/{acces_awa['id']}/retrait", headers=PROPRIETAIRE)
    )
    assert (
        await client.delete(f"{API}/profils/{fiche['id']}", headers=PROPRIETAIRE)
    ).status_code == 204
    assert (
        await client.get(f"{API}/profils/{fiche['id']}", headers=PROPRIETAIRE)
    ).status_code == 404
    membres = await acces_donnes(client)
    assert next(m for m in membres if m["id"] == acces_awa["id"])["profil_id"] is None
    assert (await ok(await client.get(f"{API}/moi", headers=awa)))["role"] is None
    async with app.state.sessions() as session:
        assert await capacite.valeur(session, "profils") == 1
        details = (await session.execute(text("SELECT details::text FROM journal_audit"))).scalars()
        assert not any("Fanta" in d or "Diallo" in d for d in details)
    assert (await journal(app)).count("profil.efface") == 2

    # Une fiche qui porte des missions est vidée : plus de nom ni de numéro, la mission à venir
    # est annulée, la ligne reste pour les totaux. Elle sort de l'annuaire.
    assert (
        await client.delete(f"{API}/profils/{missionnee['id']}", headers=PROPRIETAIRE)
    ).status_code == 204
    videe = await ok(await client.get(f"{API}/profils/{missionnee['id']}", headers=PROPRIETAIRE))
    assert (videe["prenom"], videe["nom"], videe["telephone"]) == ("Fiche", "effacée", "")
    assert videe["zone"] == videe["equipe"] == videe["role"] == ""
    assert videe["disponibilites"] == [] and videe["statut_demande"] == "refusee"
    annuaire = await ok(await client.get(f"{API}/profils", headers=PROPRIETAIRE))
    assert annuaire["profils"] == []
    missions = await ok(
        await client.get(f"{API}/campagnes/{ca['reference']}/affectations", headers=PROPRIETAIRE)
    )
    assert [(m["benevole"], m["statut"]) for m in missions["affectations"]] == [
        ("Fiche effacée", "annulee")
    ]
    deja = await client.delete(f"{API}/profils/{missionnee['id']}", headers=PROPRIETAIRE)
    assert deja.status_code == 409
    corrigee = await client.patch(
        f"{API}/profils/{missionnee['id']}",
        headers=PROPRIETAIRE,
        json={"prenom": "Dédé", "nom": "Diallo", "revision_attendue": videe["revision"]},
    )
    assert corrigee.status_code == 409 and "effacée" in corrigee.json()["detail"]
    async with app.state.sessions() as session:
        assert await capacite.valeur(session, "profils") == 1  # la fiche vidée compte encore


async def test_les_adresses_ip_du_journal_partent_apres_un_an(
    app: FastAPI, client: AsyncClient
) -> None:
    await campagne(client)
    await campagne(client, nom="Seconde")
    async with app.state.sessions() as session:
        await session.execute(
            text(
                "UPDATE journal_audit SET cree_le = :ancien WHERE id = "
                "(SELECT id FROM journal_audit ORDER BY id LIMIT 1)"
            ),
            {"ancien": MIDI - timedelta(days=400)},
        )
        await session.commit()
    assert (await _nettoyer(app)).adresses_ip == 1
    async with app.state.sessions() as session:
        lignes = (
            await session.execute(text("SELECT action, adresse_ip FROM journal_audit ORDER BY id"))
        ).all()
    assert [(a, ip is None) for a, ip in lignes] == [
        ("campagne.creee", True),
        ("campagne.creee", False),
    ]
