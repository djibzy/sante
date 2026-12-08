"""Papeterie : en-tête et numérotation saisis à la commande, numéro d'Ordre vérifié par l'équipe
avant d'imprimer un ordonnancier, imprimeur partenaire, « commander à nouveau »."""

from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from boutique.entretien import anonymiser
from boutique.models import Commande, JournalAudit, LigneCommande
from boutique.papeterie import PRESCRIPTEUR_REQUIS

from .aides import commander, fiche
from .conftest import jeton
from .test_equipe import FauxAnnuaire, ajouter, annuaire, jeton_de  # noqa: F401 (fixture)

ADMIN = jeton(["boutique:admin"], nom="Équipe Bibou")
CABINET = {
    "structure": "Cabinet médical Kabala",
    "adresse": "Kalaban Coura, rue 210",
    "telephone": "76 11 22 33",
    "prescripteur": "Dr Awa Coulibaly",
    "qualification": "Médecin généraliste",
    "numero_ordre": "ML-1234",
}


async def ordonnanciers(
    client: AsyncClient, quantite: int, en_tete: dict[str, Any] | None = CABINET, **autres: Any
) -> dict[str, Any]:
    produit = await fiche(client, "ordonnancier-a5")
    simple = next(v["id"] for v in produit["variantes"] if v["sku"].endswith("SIMPLE"))
    return {
        "produit_id": produit["id"],
        "variante_id": simple,
        "quantite": quantite,
        "en_tete": en_tete,
        **autres,
    }


async def chiffrer(client: AsyncClient, *lignes: dict[str, Any]) -> Any:
    reponse = await client.post("/api/v1/panier/chiffrage", json={"lignes": list(lignes)})
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


async def test_la_fiche_dit_ce_qu_il_faut_saisir(client: AsyncClient) -> None:
    ordonnancier = await fiche(client, "ordonnancier-a5")
    assert (ordonnancier["en_tete"], ordonnancier["feuillets_numerotes"]) == ("prescripteur", 50)
    registre = await fiche(client, "registre-de-caisse")
    assert (registre["en_tete"], registre["feuillets_numerotes"]) == ("structure", None)
    blouse = await fiche(client, "blouse-medicale-brodee")
    assert (blouse["en_tete"], blouse["feuillets_numerotes"]) == (None, None)


async def test_en_tete_et_numerotation_au_chiffrage(client: AsyncClient) -> None:
    sans = (await chiffrer(client, await ordonnanciers(client, 2, None)))["lignes"][0]
    assert sans["commandable"] is False
    assert sans["motif"] == "indiquez l'en-tête à imprimer (nom de la structure)"
    structure_seule = {"structure": "Cabinet médical Kabala"}
    incomplet = (await chiffrer(client, await ordonnanciers(client, 2, structure_seule)))["lignes"]
    assert incomplet[0]["motif"] == PRESCRIPTEUR_REQUIS

    complet = (await chiffrer(client, await ordonnanciers(client, 10)))["lignes"][0]
    assert complet["commandable"] is True
    assert (complet["numero_debut"], complet["numero_fin"]) == (1, 500)
    assert complet["en_tete"]["numero_ordre"] == "ML-1234"
    suite = await ordonnanciers(client, 2, numero_debut=501)
    ligne = (await chiffrer(client, suite))["lignes"][0]
    assert (ligne["numero_debut"], ligne["numero_fin"]) == (501, 600)

    # Un registre a l'en-tête de la structure : ni prescripteur ni numéro d'Ordre, pas de
    # numérotation. Les espaces de trop disparaissent.
    registre = await fiche(client, "registre-de-caisse")
    saisi = {**CABINET, "structure": "  Cabinet   médical Kabala "}
    vue = await chiffrer(client, {"produit_id": registre["id"], "quantite": 1, "en_tete": saisi})
    en_tete = vue["lignes"][0]["en_tete"]
    assert en_tete["structure"] == "Cabinet médical Kabala"
    assert en_tete["numero_ordre"] is None and en_tete["prescripteur"] is None
    assert vue["lignes"][0]["numero_debut"] is None

    # Un article sans en-tête ignore celui qu'on lui envoie.
    blouse = await fiche(client, "kit-hygiene")
    vue = await chiffrer(client, {"produit_id": blouse["id"], "quantite": 1, "en_tete": CABINET})
    assert vue["lignes"][0]["en_tete"] is None


async def test_ordonnancier_imprime_apres_verification_de_l_ordre(
    app: FastAPI, client: AsyncClient
) -> None:
    creee = await commander(client, [await ordonnanciers(client, 4)], nom="Dr Awa Coulibaly")
    reference = creee["commande"]["reference"]
    ligne = creee["commande"]["lignes"][0]
    assert (ligne["numero_debut"], ligne["numero_fin"]) == (1, 200)
    assert ligne["en_tete"]["prescripteur"] == "Dr Awa Coulibaly"

    gestion = (await client.get(f"/api/v1/admin/commandes/{reference}", headers=ADMIN)).json()
    assert gestion["ordres_a_verifier"] == [
        {"prescripteur": "Dr Awa Coulibaly", "numero_ordre": "ML-1234"}
    ]
    statut = f"/api/v1/admin/commandes/{reference}/statut"
    refus = await client.post(statut, json={"statut": "confirmee"}, headers=ADMIN)
    assert refus.status_code == 409
    assert refus.json()["detail"] == (
        "Vérifiez d'abord le numéro d'inscription à l'Ordre : Dr Awa Coulibaly (n° ML-1234)"
    )

    verifier = f"/api/v1/admin/commandes/{reference}/ordres-verifies"
    faux = {"numero_ordre": "ML-9999", "source": "Tableau de l'Ordre des médecins"}
    assert (await client.post(verifier, json=faux, headers=ADMIN)).status_code == 409
    client_seul = await client.post(
        verifier, json={**faux, "numero_ordre": "ML-1234"}, headers=jeton()
    )
    assert client_seul.status_code == 403
    # Même numéro, écrit autrement.
    bon = {"numero_ordre": "ml 1234", "source": "Tableau de l'Ordre des médecins"}
    verifie = await client.post(verifier, json=bon, headers=ADMIN)
    assert verifie.status_code == 200, verifie.text
    vue = verifie.json()
    assert vue["ordres_a_verifier"] == []
    assert vue["ordres_verifies"][0]["saisi"] == "ml 1234"
    assert vue["ordres_verifies"][0]["nom"] == "Équipe Bibou"
    assert "Numéro d'Ordre ml 1234 vérifié" in vue["historique_complet"][-1]["note"]
    assert (await client.post(verifier, json=bon, headers=ADMIN)).status_code == 409  # déjà fait

    # L'épreuve aussi doit être validée avant l'impression.
    sans_epreuve = await client.post(statut, json={"statut": "confirmee"}, headers=ADMIN)
    assert sans_epreuve.status_code == 409
    assert sans_epreuve.json()["detail"].startswith("L'épreuve n'est pas encore validée")
    valider = f"/api/v1/suivi/{reference}/epreuve/validation"
    validee = await client.post(valider, params={"cle": creee["cle_suivi"]})
    assert validee.status_code == 200, validee.text

    confirmee = await client.post(statut, json={"statut": "confirmee"}, headers=ADMIN)
    assert confirmee.status_code == 200, confirmee.text
    assert confirmee.json()["statut"] == "confirmee"  # sans acompte dans les essais

    async with app.state.sessions() as session:
        journal = await session.scalar(
            select(JournalAudit).where(JournalAudit.action == "commande.ordre_verifie")
        )
        assert journal is not None and journal.details["numero"] == "ML1234"
        commande = await session.scalar(
            select(Commande).where(Commande.numero == int(reference.removeprefix("BB-")))
        )
        assert commande is not None
        await anonymiser(session, [commande.id])
        await session.commit()
        effacee = await session.scalar(
            select(LigneCommande).where(LigneCommande.commande_id == commande.id)
        )
        assert effacee is not None and effacee.en_tete is None
        await session.refresh(commande)
        assert commande.ordres_verifies == []


async def test_devis_d_ordonnanciers(client: AsyncClient) -> None:
    demande = await client.post(
        "/api/v1/devis",
        json={
            "etablissement": "Clinique Pasteur",
            "client": {"nom": "Dr Awa Coulibaly", "telephone": "66 44 22 11"},
            "lignes": [await ordonnanciers(client, 20, numero_debut=1001)],
        },
    )
    assert demande.status_code == 201, demande.text
    reference = demande.json()["commande"]["reference"]
    # L'équipe corrige la quantité sans redonner l'en-tête : celui de la demande est repris.
    sans_en_tete = await ordonnanciers(client, 30, None)
    devis = f"/api/v1/admin/commandes/{reference}/devis"
    refus = await client.put(devis, json={"lignes": [sans_en_tete]}, headers=ADMIN)
    assert refus.status_code == 409
    assert "ML-1234" in refus.json()["detail"]

    await client.post(
        f"/api/v1/admin/commandes/{reference}/ordres-verifies",
        json={"numero_ordre": "ML-1234", "source": "Carte professionnelle vue à la boutique"},
        headers=ADMIN,
    )
    envoye = await client.put(devis, json={"lignes": [sans_en_tete]}, headers=ADMIN)
    assert envoye.status_code == 200, envoye.text
    ligne = envoye.json()["lignes"][0]
    assert ligne["en_tete"]["prescripteur"] == "Dr Awa Coulibaly"
    assert (ligne["numero_debut"], ligne["numero_fin"]) == (1001, 2500)


async def test_l_imprimeur_voit_l_en_tete_et_les_numeros(
    client: AsyncClient,
    annuaire: FauxAnnuaire,  # noqa: F811
) -> None:
    sidibe = annuaire.creer("+22376998877", "Imprimerie Sidibé")
    imprimeur = (await ajouter(client, "76 99 88 77", "partenaire", metier="impression")).json()
    creee = await commander(client, [await ordonnanciers(client, 2)], telephone="76 55 44 33")
    reference = creee["commande"]["reference"]
    await client.post(
        f"/api/v1/admin/commandes/{reference}/ordres-verifies",
        json={"numero_ordre": "ML-1234", "source": "Tableau de l'Ordre"},
        headers=ADMIN,
    )
    await client.post(
        f"/api/v1/admin/commandes/{reference}/statut",
        json={"statut": "confirmee"},
        headers=ADMIN,
    )
    await client.put(
        f"/api/v1/admin/commandes/{reference}/confiee",
        json={"membre_id": imprimeur["id"]},
        headers=ADMIN,
    )
    entetes = jeton_de(sidibe.compte_id, ["boutique:partenaire"], "Imprimerie Sidibé")
    vue = (await client.get("/api/v1/partenaire/commandes", headers=entetes)).json()[0]
    ligne = vue["lignes"][0]
    assert ligne["en_tete"]["numero_ordre"] == "ML-1234"
    assert (ligne["numero_debut"], ligne["numero_fin"]) == (1, 100)
    assert "+22376554433" not in str(vue)


async def test_commander_a_nouveau_reprend_la_numerotation(client: AsyncClient) -> None:
    creee = await commander(client, [await ordonnanciers(client, 3, numero_debut=51)])
    reference, cle = creee["commande"]["reference"], creee["cle_suivi"]
    reponse = await client.get(f"/api/v1/suivi/{reference}/a-recommander", params={"cle": cle})
    ligne = reponse.json()["lignes"][0]
    assert ligne["numero_debut"] == 201  # 51 à 200 la première fois
    assert ligne["en_tete"]["numero_ordre"] == "ML-1234"


async def test_la_gestion_regle_l_en_tete_du_produit(client: AsyncClient) -> None:
    carte = await fiche(client, "cartes-de-visite")
    adresse = f"/api/v1/admin/produits/{carte['id']}"
    reponse = await client.patch(
        adresse, json={"en_tete": "prescripteur", "feuillets_numerotes": 100}, headers=ADMIN
    )
    assert reponse.status_code == 200, reponse.text
    assert (reponse.json()["en_tete"], reponse.json()["feuillets_numerotes"]) == (
        "prescripteur",
        100,
    )
    invalide = await client.patch(adresse, json={"en_tete": "patient"}, headers=ADMIN)
    assert invalide.status_code == 422
    retire = await client.patch(
        adresse, json={"en_tete": None, "feuillets_numerotes": None}, headers=ADMIN
    )
    assert (retire.json()["en_tete"], retire.json()["feuillets_numerotes"]) == (None, None)


async def test_l_acompte_paye_attend_aussi_la_verification(
    app: FastAPI, client: AsyncClient
) -> None:
    app.state.parametres.acompte_pourcent = 50
    try:
        registre = await fiche(client, "registre-de-caisse")
        ligne_registre = {"produit_id": registre["id"], "quantite": 1, "en_tete": CABINET}
        creee = await commander(client, [ligne_registre])
        reference = creee["commande"]["reference"]
        statut = f"/api/v1/admin/commandes/{reference}/statut"
        epreuve = f"/api/v1/admin/commandes/{reference}/epreuve/validation"
        par_telephone = {"note": "Validée au téléphone"}
        assert (await client.post(epreuve, json=par_telephone, headers=ADMIN)).status_code == 200
        attente = await client.post(statut, json={"statut": "confirmee"}, headers=ADMIN)
        assert attente.json()["statut"] == "acompte_attendu"

        # Au téléphone, le client ajoute des ordonnanciers : leur numéro d'Ordre est à vérifier.
        corrigee = await client.put(
            f"/api/v1/admin/commandes/{reference}/articles",
            json={
                "lignes": [ligne_registre, await ordonnanciers(client, 2)],
                "prevenir_client": False,
            },
            headers=ADMIN,
        )
        assert corrigee.status_code == 200, corrigee.text
        acompte = corrigee.json()["acompte"]
        paye = await client.post(
            f"/api/v1/admin/commandes/{reference}/paiements",
            json={"montant": acompte, "moyen": "especes"},
            headers=ADMIN,
        )
        assert paye.json()["statut"] == "acompte_attendu"  # payé, mais pas encore vérifié

        verifie = await client.post(
            f"/api/v1/admin/commandes/{reference}/ordres-verifies",
            json={"numero_ordre": "ML-1234", "source": "Tableau de l'Ordre"},
            headers=ADMIN,
        )
        # Les ordonnanciers ajoutés changent ce qui sera imprimé : l'épreuve est à revalider.
        assert verifie.json()["statut"] == "acompte_attendu"
        revalidee = await client.post(epreuve, json=par_telephone, headers=ADMIN)
        assert revalidee.json()["statut"] == "confirmee"  # l'impression démarre
    finally:
        app.state.parametres.acompte_pourcent = 0
