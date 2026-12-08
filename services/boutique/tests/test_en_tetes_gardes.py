"""Papeterie : les en-têtes déjà commandés se retrouvent sur le compte, avec la numérotation."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from httpx import AsyncClient

from boutique.papeterie import EN_TETES_GARDES, en_tetes_gardes

from .aides import commander, fiche
from .conftest import jeton
from .test_papeterie import CABINET, ordonnanciers


def test_les_en_tetes_se_dedoublonnent() -> None:
    produit, autre_produit = uuid4(), uuid4()
    maintenant = datetime.now(UTC)
    meme = {**CABINET, "structure": "  cabinet MÉDICAL  Kabala", "numero_ordre": "ml 1234"}
    gardes = en_tetes_gardes(
        [
            (CABINET, produit, 1250, maintenant),
            (meme, produit, 1400, maintenant - timedelta(days=30)),
            (meme, autre_produit, None, maintenant - timedelta(days=40)),
            ({"structure": "Clinique Fousseyni"}, None, None, maintenant - timedelta(days=50)),
            ({"structure": ""}, produit, 10, maintenant),
        ]
    )
    assert [g.en_tete.structure for g in gardes] == ["Cabinet médical Kabala", "Clinique Fousseyni"]
    # Le plus grand numéro déjà commandé l'emporte, même sur une commande plus ancienne.
    assert gardes[0].prochains_numeros == {str(produit): 1401}
    assert gardes[0].utilise_le == maintenant

    beaucoup = [({"structure": f"Cabinet {i}"}, None, None, maintenant) for i in range(30)]
    assert len(en_tetes_gardes(beaucoup)) == EN_TETES_GARDES


async def test_mes_en_tetes(client: AsyncClient) -> None:
    moi, autre = jeton(nom="Dr Awa Coulibaly"), jeton(nom="Fanta Keïta")
    assert (await client.get("/api/v1/mes-en-tetes")).status_code == 401
    assert (await client.get("/api/v1/mes-en-tetes", headers=moi)).json() == []

    premiere = await ordonnanciers(client, 2, numero_debut=1201)
    await commander(client, [premiere], entetes=moi, telephone="76 40 00 01")
    registre = await fiche(client, "registre-de-caisse")
    clinique = {"structure": "Clinique Fousseyni", "telephone": "20 22 33 44"}
    seconde = {"produit_id": registre["id"], "quantite": 1, "en_tete": clinique}
    creee = await commander(client, [seconde], entetes=moi, telephone="76 40 00 02")

    gardes = (await client.get("/api/v1/mes-en-tetes", headers=moi)).json()
    assert [g["en_tete"]["structure"] for g in gardes] == [
        "Clinique Fousseyni",
        "Cabinet médical Kabala",
    ]
    cabinet = gardes[1]
    assert cabinet["en_tete"]["numero_ordre"] == "ML-1234"
    # Deux carnets de 50 feuillets à partir du n° 1201 : le prochain commence au 1301.
    assert cabinet["prochains_numeros"] == {premiere["produit_id"]: 1301}
    assert (await client.get("/api/v1/mes-en-tetes", headers=autre)).json() == []

    # Une commande annulée n'a rien imprimé : son en-tête ne revient pas.
    reference = creee["commande"]["reference"]
    annulee = await client.post(f"/api/v1/mes-commandes/{reference}/annulation", headers=moi)
    assert annulee.json()["statut"] == "annulee"
    gardes = (await client.get("/api/v1/mes-en-tetes", headers=moi)).json()
    assert [g["en_tete"]["structure"] for g in gardes] == ["Cabinet médical Kabala"]


async def test_oublier_son_compte_efface_ses_en_tetes(client: AsyncClient) -> None:
    moi = jeton(nom="Dr Awa Coulibaly")
    lignes = [await ordonnanciers(client, 1)]
    creee = await commander(client, lignes, entetes=moi, telephone="76 40 00 03")
    reference = creee["commande"]["reference"]
    assert len((await client.get("/api/v1/mes-en-tetes", headers=moi)).json()) == 1
    await client.post(f"/api/v1/mes-commandes/{reference}/annulation", headers=moi)
    oubli = await client.post("/api/v1/mes-donnees/oubli", headers=moi)
    assert oubli.status_code == 200, oubli.text
    assert (await client.get("/api/v1/mes-en-tetes", headers=moi)).json() == []
