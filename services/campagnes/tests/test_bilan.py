"""Le bilan : prévu, déclaré, relu — des totaux, jamais un petit nombre, pour le pilotage seul."""

from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient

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
    nommer_editeur,
    offre,
    ok,
    plan,
)

ESPACE = f"{API}/espace-benevole/digital"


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
        "jour": JOUR,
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
    """Le bénévole choisit l'offre du jour puis déclare ses vues."""
    await ok(
        await client.post(
            f"{ESPACE}/choix",
            json={"plan_id": plan_["id"], "offres": [plan_["offres"][0]["id"]]},
            headers=entetes,
        ),
        201,
    )
    espace = await ok(await client.get(ESPACE, headers=entetes))
    (mission,) = espace["campagnes"][0]["missions"]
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


async def test_le_bilan_additionne_sans_petit_nombre(app: FastAPI, client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))  # une causerie prévue pour 60 personnes
    reference = ca["reference"]
    tenue = await activite(
        client, reference, titre="Causerie au marché", prevu=40, observe=45,
        preuve="Feuille de comptage n° 1", statut="realisee",
    )  # fmt: skip
    await activite(
        client, reference, titre="Permanence", prevu=10, observe="moins de 5",
        preuve="Feuille de comptage n° 2", statut="realisee",
    )  # fmt: skip
    await activite(client, reference, titre="Match de gala", prevu=100, statut="annulee")

    awa, fiche_awa = await benevole(client, 10, [reference])
    binta, fiche_binta = await benevole(client, 11, [reference], prenom="Binta", nom="Koné")
    faite = await _mission(client, reference, fiche_awa, tenue)
    await ok(
        await client.patch(
            f"{API}/affectations/{faite['id']}",
            headers=PROPRIETAIRE,
            json={
                "profil_id": fiche_awa["id"], "activite_id": tenue["id"], "titre": faite["titre"],
                "jour": JOUR, "heure_debut": "08:30", "heure_fin": "11:30", "referent": "Mariam",
                "statut": "realisee", "presence": "present", "heures": 3,
                "revision_attendue": faite["revision"],
            },
        )
    )  # fmt: skip
    await _mission(client, reference, fiche_binta, tenue, titre="Animation")
    annulee = await _mission(client, reference, fiche_binta, tenue, titre="Rangement")
    await ok(
        await client.post(
            f"{API}/affectations/{annulee['id']}/annulation",
            json={"revision_attendue": annulee["revision"]},
            headers=PROPRIETAIRE,
        )
    )

    plan_ = await plan(client, reference, [offre(await contenu_valide(client, reference))])
    releve_awa = await _publication(client, awa, plan_, 120)
    await _publication(client, binta, plan_, "moins de 5")
    await ok(
        await client.post(
            f"{API}/releves-digitaux/{releve_awa['id']}/revue",
            headers=PROPRIETAIRE,
            json={"decision": "relu", "motif": "declaration_confirmee", "revision_attendue": 1},
        )
    )

    bilan = await ok(await client.get(f"{API}/campagnes/{reference}/bilan", headers=PROPRIETAIRE))
    assert bilan["campagne"]["reference"] == reference
    activites = bilan["activites"]
    assert (activites["nombre"], activites["realisees"], activites["annulees"]) == (3, 2, 1)
    assert activites["participations_prevues"] == 110  # l'activité annulée ne compte plus
    # 45 + « moins de 5 » : on connaît un minimum, pas un total.
    assert activites["participations_observees"] == {
        "valeur": None, "minimum_connu": 45, "petits": 1, "non_mesures": 0, "parts": 2,
        "exact": False, "affichage": "Total exact indisponible",
    }  # fmt: skip

    def nombres(genre: str) -> dict[str, int]:
        return {m["statut"]: m["nombre"] for m in bilan["missions"][genre]}

    assert nombres("physique") == {
        "proposee": 1, "acceptee": 0, "briefee": 0, "realisee": 1, "annulee": 1,
    }  # fmt: skip
    assert nombres("digitale")["acceptee"] == 2
    assert bilan["missions"]["physique"][3]["libelle"] == "Réalisée"
    assert bilan["benevoles_mobilises"] == 2 and bilan["heures_declarees"] == 3.0
    vues_ = next(x for x in bilan["digital"]["lignes"] if x["mesure"] == "vues")
    assert vues_["declare"]["affichage"] == "Total exact indisponible"
    assert vues_["declare"]["minimum_connu"] == 120 and vues_["relu"]["affichage"] == "120"
    # Ni nom, ni téléphone, ni lien : le bilan ne contient que des totaux.
    texte = str(bilan)
    for interdit in ("Diallo", "Koné", "Awa", "76123456", fiche_awa["id"], "Mariam"):
        assert interdit not in texte, interdit

    export = await client.get(f"{API}/campagnes/{reference}/bilan.csv", headers=PROPRIETAIRE)
    assert export.status_code == 200
    assert export.headers["content-type"].startswith("text/csv")
    assert f"bilan-{reference}.csv" in export.headers["content-disposition"]
    assert export.headers["cache-control"] == "no-store"
    lignes = export.content.decode("utf-8-sig").splitlines()
    assert lignes[0] == "Réseau;Format;Compteur;Cible;Déclaré;Relevés;Relu;Relevés relus"
    assert "Facebook;Publication;Vues;;Total exact indisponible;2;120;1" in lignes
    assert not any("Diallo" in ligne for ligne in lignes)
    assert (await journal(app)).count("bilan.exporte") == 1


async def test_le_bilan_est_reserve_au_pilotage(client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca, autre = await campagne(client), await campagne(client, nom="Autre campagne")
    mariam, direction = compte(2, "Mariam"), compte(3, "Direction")
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[ca["reference"]])
    await habiliter(client, direction, "direction", campagnes=[ca["reference"]])
    for chemin in ("bilan", "bilan.csv"):
        url = f"{API}/campagnes/{ca['reference']}/{chemin}"
        assert (await client.get(url, headers=mariam)).status_code == 403
        assert (await client.get(url, headers=direction)).status_code == 200
        ailleurs = f"{API}/campagnes/{autre['reference']}/{chemin}"
        assert (await client.get(ailleurs, headers=direction)).status_code == 404
        assert (await client.get(url)).status_code == 401

    # Une campagne vide a un bilan vide, pas une erreur.
    vide = await ok(await client.get(f"{API}/campagnes/{ca['reference']}/bilan", headers=direction))
    assert vide["activites"]["participations_observees"]["affichage"] == "Non mesuré"
    assert vide["benevoles_mobilises"] == 0 and vide["digital"]["lignes"] == []
