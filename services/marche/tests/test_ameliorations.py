"""Ce que le guide du Marché demandait : relecture, signalements, recherche, livraison par boutique,
tailles, produit manquant, notes, ventes, rappels, outils de l'équipe."""

from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image
from sqlalchemy import select, update

from marche import commandes, rappels
from marche.mannequin import adresse
from marche.models import Boutique, JournalAudit, SousCommande
from marche.referentiel import est_douteux, nomme_un_medicament

from .aides import EQUIPE, FICHE, Vendeur, appeler, commande, poser_photo, produit, vendeur
from .conftest import jeton


async def commander(
    client: AsyncClient, total: int, *lignes: tuple[dict[str, Any], int], **autres: Any
) -> tuple[dict[str, Any], dict[str, str]]:
    corps = commande(total, *lignes, **autres)
    passee = await appeler(client, "POST", "/commandes", corps, None, 201)
    return passee, {"X-Cle-Suivi": corps["cle"]}


async def statut(
    client: AsyncClient, v: Vendeur, part: str, valeur: str, attendu: int = 200
) -> Any:
    chemin = f"/vendeur/commandes/{part}/statut"
    return await appeler(client, "POST", chemin, {"statut": valeur}, v.entetes, attendu)


async def stocks(client: AsyncClient, v: Vendeur) -> dict[str, Any]:
    siens = await appeler(client, "GET", f"/vendeur/boutiques/{v.id}/produits", None, v.entetes)
    return {p["nom"]: {c["libelle"]: c["stock"] for c in p["choix"]} or p["stock"] for p in siens}


@pytest.mark.parametrize(
    "nom",
    ["Doliprane 1000", "Panadol", "Flagyl", "Bi-Profénid", "bi profenid", "Amoxicillines", "Maalox",
     "Efferalgan enfant", "Tramadol", "Viagra"],
)  # fmt: skip
def test_un_medicament_est_reconnu(nom: str) -> None:
    assert nomme_un_medicament(nom, "")


@pytest.mark.parametrize(
    "nom",
    ["Pansements stériles", "Savon au karité", "Miel d'avril", "Sérum physiologique", "Tensiomètre",
     "Moustiquaire imprégnée", "Couches taille 3", "Fauteuil roulant"],
)  # fmt: skip
def test_un_produit_permis_n_est_pas_bloque(nom: str) -> None:
    assert not nomme_un_medicament(nom, "")


async def test_un_produit_se_vend_apres_relecture(client: AsyncClient, voisins) -> None:
    v = await vendeur(client, relecture=True)
    assert "Nouvelle boutique" in voisins.equipe.pop()
    premier = await produit(client, v)
    await produit(client, v, nom="Compresses")
    # Un seul message pour les deux.
    assert len(voisins.equipe) == 1 and "à relire" in voisins.equipe[0]
    assert (await appeler(client, "GET", "/produits"))["total"] == 0
    await appeler(client, "POST", "/commandes", commande(2000, (premier, 1)), attendu=409)
    chemin = f"/equipe/produits/{premier['id']}/relecture"
    await appeler(client, "POST", chemin, None, v.entetes, 403)
    await appeler(client, "POST", chemin, None, EQUIPE)
    assert (await appeler(client, "GET", "/produits"))["total"] == 1

    # Changer le prix ne redemande rien ; changer le nom, si.
    fiche = {"nom": "Pansements", "categorie": "premiers-soins", "prix": 1200}
    article = f"/vendeur/produits/{premier['id']}"
    assert (await appeler(client, "PUT", article, fiche, v.entetes))["est_relu"]
    fiche["nom"] = "Gélules minceur"
    assert not (await appeler(client, "PUT", article, fiche, v.entetes))["est_relu"]

    # Une boutique de confiance : tout passe, sauf ce qui paraît douteux.
    assert est_douteux("Gélules minceur", "")
    controle = {"relecture": False, "rccm": "MA.BKO.2026.B.1", "visitee_le": "2026-12-20"}
    vue = await appeler(client, "PUT", f"/equipe/boutiques/{v.id}/controle", controle, EQUIPE)
    assert (vue["rccm"], vue["controlee_par"]) == ("MA.BKO.2026.B.1", "Équipe")
    page = await appeler(client, "GET", "/produits")
    assert [p["nom"] for p in page["elements"]] == ["Compresses"]
    # La trace reste à l'équipe.
    sienne = (await appeler(client, "GET", "/vendeur/boutiques", None, v.entetes))[0]
    assert "rccm" not in sienne and "rccm" not in page["elements"][0]["boutique"]


async def test_signaler_un_produit(client: AsyncClient, voisins) -> None:
    v = await vendeur(client)
    p = await produit(client, v)
    await produit(client, v, nom="Compresses")
    voisins.equipe.clear()
    chemin = f"/produits/{p['id']}/signalement"
    await appeler(client, "POST", chemin, {"motif": "autre"}, None, 422)
    for _ in range(2):
        await appeler(client, "POST", chemin, {"motif": "trompeur"}, None, 204)
    assert len(voisins.equipe) == 1
    liste = await appeler(client, "GET", "/equipe/produits", None, EQUIPE)
    assert (liste[0]["nom"], liste[0]["signalements"]) == ("Pansements", {"trompeur": 2})
    await appeler(client, "POST", f"/equipe/produits/{p['id']}/relecture", None, EQUIPE)
    liste = await appeler(client, "GET", "/equipe/produits", None, EQUIPE)
    assert not any(x["signalements"] for x in liste)


async def test_recherche_indulgente_et_filtres(client: AsyncClient) -> None:
    a = await vendeur(client, ouvre_a="00:00", ferme_a="23:59")
    b = await vendeur(client, nom="Médical Plus", type="materiel", quartier="Badalabougou")
    await produit(client, a, nom="Pansement adhésif", prix=1500)
    await produit(client, b, nom="Tensiomètre bras", categorie="mesure", prix=18000)

    async def chercher(**filtres: Any) -> dict[str, Any]:
        page: dict[str, Any] = await appeler(client, "GET", "/produits", params=filtres)
        return {**page, "noms": [p["nom"] for p in page["elements"]]}

    assert (await chercher(q="pansements"))["noms"] == ["Pansement adhésif"]
    faute = await chercher(q="tensiometr de bra")
    assert faute["noms"] == ["Tensiomètre bras"]
    faute = await chercher(q="pansmant")
    assert faute["noms"] == ["Pansement adhésif"] and faute["approchant"]
    assert (await chercher(q="voiture"))["total"] == 0
    medicament = await chercher(q="paracétamol")
    assert medicament["medicament"] and medicament["total"] == 0
    assert (await chercher(quartier="badalabougou"))["noms"] == ["Tensiomètre bras"]
    assert (await chercher(prix_max=2000))["noms"] == ["Pansement adhésif"]
    assert (await chercher(prix_min=2000))["noms"] == ["Tensiomètre bras"]
    assert (await chercher(ouverte="true"))["noms"] == ["Pansement adhésif"]
    assert (await chercher(verifiee="true"))["total"] == 2


async def test_heures_d_ouverture(monkeypatch: pytest.MonkeyPatch) -> None:
    from marche import models

    class Montre(datetime):
        @classmethod
        def now(cls, tz: Any = None) -> datetime:
            return heure

    monkeypatch.setattr(models, "datetime", Montre)

    def ouverte(ouvre: str, ferme: str, fermes: list[int]) -> bool | None:
        return Boutique(ouvre_a=ouvre, ferme_a=ferme, jours_fermes=fermes).ouverte_maintenant

    heure = datetime(2026, 12, 24, 10, 0, tzinfo=UTC)  # un jeudi (3)
    assert ouverte("", "", []) is None
    assert ouverte("08:00", "20:00", []) is True
    assert ouverte("08:00", "20:00", [3]) is False
    assert ouverte("11:00", "20:00", []) is False
    # Une pharmacie de garde, de 20 h à 8 h : la nuit du mercredi finit le jeudi.
    heure = datetime(2026, 12, 24, 2, 0, tzinfo=UTC)
    assert ouverte("20:00", "08:00", []) is True
    assert ouverte("20:00", "08:00", [2]) is False


async def test_livraison_et_retrait_par_boutique(client: AsyncClient) -> None:
    zones = [{"nom": "Rive droite", "prix": 500}, {"nom": "Rive gauche", "prix": 1500}]
    a = await vendeur(client, zones_livraison=zones, frais_livraison=9)
    b = await vendeur(client, nom="Médical Plus", type="materiel", livre=False)
    assert a.boutique["frais_livraison"] == 500  # le plus bas, affiché « dès »
    chez_a, chez_b = await produit(client, a), await produit(client, b, nom="Gants", prix=1000)
    lignes = [{"produit_id": p["id"], "quantite": 1} for p in (chez_a, chez_b)]
    panier = await appeler(client, "POST", "/panier", {"lignes": lignes})
    assert [bool(p["probleme"]) for p in panier["parts"]] == [True, True]
    reglages = {"modes": {b.id: "retrait"}, "zones": {a.id: "Rive gauche"}}
    panier = await appeler(client, "POST", "/panier", {"lignes": lignes, **reglages})
    assert panier["commandable"] and panier["total"] == 1500 + 1500 + 1000

    await appeler(
        client, "POST", "/commandes",
        commande(4000, (chez_a, 1), (chez_b, 1), adresse="", **reglages), None, 422,
    )  # fmt: skip
    passee, _ = await commander(client, 4000, (chez_a, 1), (chez_b, 1), **reglages)
    assert {(p["mode"], p["zone"]) for p in passee["parts"]} == {
        ("livraison", "Rive gauche"), ("retrait", ""),
    }  # fmt: skip
    # L'adresse ne va qu'à la boutique qui livre.
    for v, attendue in ((a, True), (b, False)):
        siennes = await appeler(
            client, "GET", f"/vendeur/boutiques/{v.id}/commandes", None, v.entetes
        )
        assert bool(siennes[0]["adresse"]) is attendue
    double = {**FICHE, "zones_livraison": [zones[0], zones[0]]}
    await appeler(client, "PUT", f"/vendeur/boutiques/{a.id}", double, a.entetes, 422)


async def test_en_livraison_et_messages_au_client(client: AsyncClient, voisins) -> None:
    v = await vendeur(client)
    p = await produit(client, v, stock=5)
    compte = "0193d2f0-0000-7000-8000-000000000002"
    corps = commande(2000, (p, 1))
    passee = await appeler(client, "POST", "/commandes", corps, jeton(compte=compte), 201)
    part = passee["parts"][0]["id"]
    voisins.sms.clear()
    await statut(client, v, part, "en_livraison", 409)  # pas avant d'être prête
    for etat in ("prete", "en_livraison", "remise"):
        await statut(client, v, part, etat)
    textes = [t for c, t in voisins.messages if c == compte]
    assert [m in t for m, t in zip(("prête", "en route", "Merci"), textes, strict=True)] == [
        True, True, True,
    ]  # fmt: skip
    assert len(voisins.sms) == 2 and all(s.isascii() and len(s) <= 160 for s in voisins.sms)
    # Rien à livrer quand le client vient chercher.
    retrait, _ = await commander(client, 1500, (p, 1), mode="retrait")
    part = retrait["parts"][0]["id"]
    await statut(client, v, part, "prete")
    await statut(client, v, part, "en_livraison", 409)


async def test_tailles_et_couleurs_du_vendeur(client: AsyncClient) -> None:
    v = await vendeur(client)
    tailles = [{"libelle": "M", "prix": 9000, "stock": 1}, {"libelle": "L", "prix": 9500}]
    p = await produit(client, v, nom="Blouse", categorie="tenues", prix=1, choix=tailles)
    assert p["prix"] == 9000 and p["stock"] is None
    vue = (await appeler(client, "GET", "/produits"))["elements"][0]
    assert not any(c.get("stock") for c in vue["choix"])  # le compte exact reste au vendeur
    m, grande = (c["cle"] for c in p["choix"])

    def ligne(cle: str, quantite: int = 1) -> dict[str, Any]:
        return {"produit_id": p["id"], "quantite": quantite, "choix": cle}

    trop = await appeler(client, "POST", "/panier", {"lignes": [ligne(m, 2)]})
    assert "reste que 1" in trop["parts"][0]["lignes"][0]["probleme"]
    corps = {**commande(9500), "lignes": [ligne(m)]}
    passee = await appeler(client, "POST", "/commandes", corps, None, 201)
    assert await stocks(client, v) == {"Blouse": {"M": 0, "L": None}}
    vue = (await appeler(client, "GET", "/produits"))["elements"][0]
    assert [c["disponible"] for c in vue["choix"]] == [False, True]
    part = passee["parts"][0]["id"]
    annulation = {"statut": "annulee", "motif": "Tissu taché"}
    await appeler(client, "POST", f"/vendeur/commandes/{part}/statut", annulation, v.entetes)
    assert await stocks(client, v) == {"Blouse": {"M": 1, "L": None}}

    # Une taille gardée garde sa clé ; une clé inventée n'est pas reprise.
    saisie = {
        "nom": "Blouse", "categorie": "tenues", "prix": 1,
        "choix": [{"cle": grande, "libelle": "L", "prix": 9900},
                  {"cle": "abcd", "libelle": "XL", "prix": 9900}],
    }  # fmt: skip
    chemin = f"/vendeur/produits/{p['id']}"
    modifie = await appeler(client, "PUT", chemin, saisie, v.entetes)
    assert modifie["choix"][0]["cle"] == grande and modifie["choix"][1]["cle"] != "abcd"
    saisie["choix"] = [{"libelle": "M", "prix": 1}, {"libelle": "m", "prix": 1}]
    await appeler(client, "PUT", chemin, saisie, v.entetes, 422)


async def test_un_produit_manque(client: AsyncClient, voisins) -> None:
    v = await vendeur(client)
    a, b = await produit(client, v, stock=5), await produit(client, v, nom="Gants", prix=1000)
    passee, cle = await commander(client, 4500, (a, 2), (b, 1))
    part = passee["parts"][0]
    par_nom = {x["nom"]: x["id"] for x in part["lignes"]}
    chemin = f"/vendeur/commandes/{part['id']}/lignes"
    await appeler(client, "POST", f"{chemin}/{par_nom['Gants']}/retrait", None, jeton(), 404)
    vue = await appeler(client, "POST", f"{chemin}/{par_nom['Gants']}/retrait", None, v.entetes)
    assert vue["total_produits"] == 3000
    await appeler(client, "POST", f"{chemin}/{par_nom['Gants']}/retrait", None, v.entetes, 409)
    # Le dernier : on annule, on ne vide pas la commande.
    await appeler(client, "POST", f"{chemin}/{par_nom['Pansements']}/retrait", None, v.entetes, 409)
    assert await stocks(client, v) == {"Pansements": 3, "Gants": 0}
    suivi = await appeler(client, "GET", f"/commandes/{passee['reference']}", None, cle)
    assert suivi["total"] == 3500
    annulation = f"/commandes/{passee['reference']}/parts/{part['id']}/annulation"
    await appeler(client, "POST", annulation, None, cle)
    assert await stocks(client, v) == {"Pansements": 5, "Gants": 0}


async def test_noter_une_boutique_une_fois_servi(client: AsyncClient) -> None:
    v = await vendeur(client)
    p = await produit(client, v)

    async def vue() -> tuple[float | None, int]:
        b = await appeler(client, "GET", f"/boutiques/{v.boutique['slug']}")
        return b["note"], b["notes_nombre"]

    for rang, note in enumerate((5, 4, 4), start=1):
        passee, cle = await commander(client, 2000, (p, 1))
        part = passee["parts"][0]["id"]
        chemin = f"/commandes/{passee['reference']}/parts/{part}/note"
        await appeler(client, "POST", chemin, {"note": 5}, cle, 409)
        await statut(client, v, part, "prete")
        await statut(client, v, part, "remise")
        await appeler(client, "POST", chemin, {"note": 5}, None, 404)
        await appeler(client, "POST", chemin, {"note": 6}, cle, 422)
        await appeler(client, "POST", chemin, {"note": 1}, cle)
        await appeler(client, "POST", chemin, {"note": note}, cle)  # changée, pas ajoutée
        await appeler(client, "POST", chemin, {"note": 5}, {**cle, **v.entetes}, 403)
        assert (await vue())[1] == rang
    assert await vue() == (4.3, 3)


async def test_les_ventes_du_mois(client: AsyncClient) -> None:
    v = await vendeur(client)
    p = await produit(client, v, nom="=Pansements")
    for n in (1, 2):
        passee, _ = await commander(client, 1500 * n + 500, (p, n))
        await statut(client, v, passee["parts"][0]["id"], "prete")
        await statut(client, v, passee["parts"][0]["id"], "remise")
    await commander(client, 2000, (p, 1))  # pas remise : pas comptée
    chemin = f"/vendeur/boutiques/{v.id}/ventes"
    bilan = await appeler(client, "GET", chemin, None, v.entetes)
    assert (bilan["total"], bilan["aujourdhui"], bilan["commandes"], bilan["livraison"]) == (
        4500, 4500, 2, 1000,
    )  # fmt: skip
    assert bilan["produits"] == [{"nom": "=Pansements", "quantite": 3, "montant": 4500}]
    passe = await appeler(client, "GET", chemin, None, v.entetes, params={"mois": "2020-01"})
    assert passe["total"] == 0 and passe["mois"] == "2020-01"
    await appeler(client, "GET", chemin, None, jeton(), 404)
    await appeler(client, "GET", chemin, None, v.entetes, 422, params={"mois": "2020-13"})
    fichier = await client.get(f"/api/v1{chemin}.csv", headers=v.entetes)
    lignes = fichier.content.decode("utf-8-sig").split("\r\n")
    assert lignes[0].startswith("date;commande;produit") and len(lignes) == 6
    assert ";'=Pansements;" in lignes[1] and "Awa" not in fichier.text


async def test_commandes_oubliees(
    app: FastAPI, client: AsyncClient, voisins, monkeypatch: pytest.MonkeyPatch
) -> None:
    heure = datetime.now(UTC).replace(hour=12, minute=0)
    monkeypatch.setattr(rappels, "maintenant", lambda: heure)
    v = await vendeur(client)
    p = await produit(client, v)
    passee, _ = await commander(client, 2000, (p, 1))

    async def vieillir(heures: int) -> None:
        async with app.state.sessions() as session:
            await session.execute(
                update(SousCommande).values(cree_le=heure - timedelta(hours=heures))
            )
            await session.commit()

    async def rappeler() -> int:
        voisins.messages.clear()
        voisins.equipe.clear()
        return await rappels.rappeler(app.state.sessions, app.state.parametres)

    await vieillir(1)
    assert await rappeler() == 0
    await vieillir(3)
    monkeypatch.setattr(rappels, "maintenant", lambda: heure.replace(hour=23))
    assert await rappeler() == 0  # pas la nuit
    monkeypatch.setattr(rappels, "maintenant", lambda: heure)
    voisins.en_panne = True
    assert await rappeler() == 0  # le bot ne répond pas : on réessaiera
    voisins.en_panne = False
    assert await rappeler() == 1
    assert voisins.messages[0][0] == v.compte and passee["reference"] in voisins.messages[0][1]
    assert await rappeler() == 0  # une seule fois
    await vieillir(25)
    assert await rappeler() == 1 and passee["reference"] in voisins.equipe[0]
    assert await rappeler() == 0
    # Une boutique qui ne reçoit rien : l'équipe le sait dès le premier rappel.
    voisins.relies = 0
    await commander(client, 2000, (p, 1))
    await vieillir(3)
    await rappeler()
    assert "ne reçoit aucun message" in voisins.equipe[0]
    assert "+22376123456" in voisins.equipe[0]


async def test_les_outils_de_l_equipe(app: FastAPI, client: AsyncClient) -> None:
    v = await vendeur(client)
    p = await produit(client, v)
    premiere, _ = await commander(client, 2000, (p, 1))
    seconde, cle = await commander(client, 3500, (p, 2))
    await statut(client, v, premiere["parts"][0]["id"], "prete")
    await statut(client, v, premiere["parts"][0]["id"], "remise")
    part = seconde["parts"][0]["id"]
    await appeler(
        client, "POST", f"/commandes/{seconde['reference']}/parts/{part}/annulation", None, cle
    )
    await commander(client, 2000, (p, 1))
    async with app.state.sessions() as session:
        await session.execute(
            update(SousCommande)
            .where(SousCommande.statut == "recue")
            .values(cree_le=commandes.maintenant() - timedelta(hours=5))
        )
        await session.commit()
    await appeler(client, "GET", "/equipe/tableau", None, v.entetes, 403)
    tableau = await appeler(client, "GET", "/equipe/tableau", None, EQUIPE)
    ligne = tableau["boutiques"][0]
    assert tableau["commandes"] == 3 and len(tableau["oubliees"]) == 1
    assert [ligne[c] for c in ("commandes", "en_cours", "remises", "annulees", "annulees_client",
                               "montant")] == [3, 1, 1, 1, 1, 1500]  # fmt: skip

    chemin = f"/equipe/commandes/{premiere['reference'].lower()}"
    await appeler(client, "GET", chemin, None, v.entetes, 403)
    trouvee = await appeler(client, "GET", chemin, None, EQUIPE)
    assert trouvee["telephone"] == "+22370112233"
    async with app.state.sessions() as session:
        traces = await session.scalars(
            select(JournalAudit).where(JournalAudit.action == "commande.consultee")
        )
        assert len(list(traces)) == 1
    await appeler(client, "GET", "/equipe/commandes/MINCONNU", None, EQUIPE, 404)


async def test_le_mannequin_porte_les_vetements_sans_photo(client: AsyncClient) -> None:
    for rayon, slug, forme in (("tuniques", "tunique-v", "tunique"),
                               ("pantalons", "pantalon-cargo", "pantalon-cargo"),
                               ("tenues-de-bloc", "tenue-verte", "tenue-de-bloc"),
                               ("chaussures", "sabots", "sabot")):  # fmt: skip
        ou = adresse(rayon, slug, "homme", "#1F3A5F")
        assert forme in ou
        reponse = await client.get(ou)
        assert reponse.status_code == 200, ou
        assert Image.open(BytesIO(reponse.content)).size == (600, 600)
    assert adresse("instruments", "stethoscope", None, "#1F3A5F") == ""
    assert adresse("tuniques", "tunique", None, None) == ""
    for faux in ("femme-robe-ffffff", "femme-tunique-rouge", "x"):
        assert (await client.get(f"/api/v1/mannequin/{faux}.webp")).status_code == 404


async def test_la_photo_changee_se_relit(client: AsyncClient, voisins) -> None:
    v = await vendeur(client, relecture=True)
    p = await produit(client, v)
    await appeler(client, "POST", f"/equipe/produits/{p['id']}/relecture", None, EQUIPE)
    assert not (await poser_photo(client, v, p["id"]))["est_relu"]
