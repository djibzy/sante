"""Outils de création : les articles du kit attendent, cachés, que le propriétaire les publie ;
un article sans prix se demande en devis ; le dessin du client suit sa commande."""

from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import func, select

from boutique.articles_du_kit import FICHES
from boutique.creations import Creation, cles
from boutique.models import Commande, JournalAudit, LigneCommande

from .conftest import jeton
from .test_equipe import GERANT

KIT = "/api/v1/admin/articles-du-kit"
APERCU = {"apercu": "1"}
CLIENT = {"nom": "Awa Traoré", "telephone": "76 12 34 56"}
TASSE = {
    "outil": "mockups",
    "modele": "mockups:tasse",
    "resume": ["Tasse, couleur Blanc", "Nom : « Awa »"],
    "etat": {"produit": "tasse", "P": {"tasse": {"el": [{"type": "texte", "lien": "nom"}]}}},
}


async def _article(client: AsyncClient, modele: str, **autres: Any) -> dict[str, Any]:
    reponse = await client.get("/api/v1/creations/article", params={"modele": modele}, **autres)
    assert reponse.status_code == 200, reponse.text
    return dict(reponse.json())


async def _en_apercu(client: AsyncClient, modele: str) -> dict[str, Any]:
    reponse = await client.get(
        "/api/v1/creations/article", params={"modele": modele, **APERCU}, headers=GERANT
    )
    return dict(reponse.json()["produit"])


async def _publier(client: AsyncClient, modele: str, **champs: Any) -> dict[str, Any]:
    produit = await _en_apercu(client, modele)
    reponse = await client.patch(
        f"/api/v1/admin/produits/{produit['id']}",
        json={"est_actif": True, **champs},
        headers=GERANT,
    )
    assert reponse.status_code == 200, reponse.text
    return dict(reponse.json())


def test_fiches_sans_doublon_ni_prix() -> None:
    assert len({f.slug for f in FICHES}) == len(FICHES)
    modeles = [m for f in FICHES for m in f.modeles]
    assert len(set(modeles)) == len(modeles)
    for fiche in FICHES:
        Creation(outil=fiche.modeles[0].split(":")[0], modele=fiche.modeles[0])  # type: ignore[arg-type]
        assert len(fiche.resume) <= 300 and len(fiche.nom) <= 200


def test_modele_du_plus_precis_au_plus_general() -> None:
    assert cles("mockups:photo:4") == ["mockups:photo:4", "mockups:photo"]
    assert cles("mockups:tasse") == ["mockups:tasse"]


def test_creation_sans_image_ni_numero_deja_verifie() -> None:
    ordonnance = Creation(
        outil="papeterie", modele="papeterie:ordonnance:generale", etat={"S": {"verifie": True}}
    )
    assert ordonnance.etat["S"]["verifie"] is False
    for etat in ({"src": "data:image/png;base64,AAAA"}, {"x": "a" * 30_000}, {"x": "\x00"}):
        with pytest.raises(ValueError):
            Creation(outil="papeterie", modele="papeterie:visite", etat=etat)


def test_deux_logos_ou_un_texte_ajoute_sont_hors_tarif() -> None:
    def tenue(*elements: dict[str, Any]) -> Creation:
        etat = {"produit": "photo", "P": {"photo": {"el": list(elements)}}}
        return Creation(outil="mockups", modele="mockups:photo", etat=etat)

    nom, logo = {"type": "texte", "lien": "nom"}, {"type": "logo", "lien": "logo"}
    assert not tenue(nom, logo).hors_tarif()
    assert tenue(nom, logo, logo).hors_tarif()
    assert tenue(nom, {"type": "texte", "txt": "Service"}).hors_tarif()
    assert Creation(outil="mockups", modele="mockups:photo").hors_tarif()


async def test_le_proprietaire_seul_voit_les_articles_prepares(client: AsyncClient) -> None:
    for methode in ("GET", "POST"):
        assert (await client.request(methode, KIT)).status_code == 401
        assert (await client.request(methode, KIT, headers=jeton())).status_code == 403
    avant = {r["slug"] for r in (await client.get("/api/v1/rayons")).json()}
    prepare = (await client.post(KIT, headers=GERANT)).json()
    assert prepare["a_preparer"] == 0 and prepare["a_publier"] > 40
    assert 0 < prepare["a_verifier"] < prepare["a_publier"]
    assert (await client.post(KIT, headers=GERANT)).json() == prepare  # pas de doublon

    slug = "tasse-a-votre-nom"
    for entetes in ({}, jeton(), jeton(["boutique:pro"])):
        fiche = await client.get(f"/api/v1/produits/{slug}", params=APERCU, headers=entetes)
        assert fiche.status_code == 404
        article = await client.get(
            "/api/v1/creations/article",
            params={"modele": "mockups:tasse", **APERCU},
            headers=entetes,
        )
        assert article.json()["produit"] is None and article.json()["motif"]
    # Un rayon dont rien n'est publié ne change pas le menu du public.
    assert {r["slug"] for r in (await client.get("/api/v1/rayons")).json()} == avant
    en_apercu = await client.get("/api/v1/rayons", params=APERCU, headers=GERANT)
    assert "objets-a-offrir" in {r["slug"] for r in en_apercu.json()}
    fiche = await client.get(f"/api/v1/produits/{slug}", params=APERCU, headers=GERANT)
    assert fiche.json()["a_publier"] is True and fiche.json()["prix_sur_demande"] is True


async def test_article_publie_un_par_un(client: AsyncClient) -> None:
    await client.post(KIT, headers=GERANT)
    await _publier(client, "mockups:tasse")
    tasse = (await _article(client, "mockups:tasse"))["produit"]
    assert tasse["prix_public"] is None and tasse["prix_sur_demande"] and not tasse["a_publier"]
    assert (await _article(client, "mockups:gourde"))["produit"] is None
    # Le propriétaire donne un prix : l'article se commande comme un autre.
    await _publier(client, "mockups:tasse", prix_public=4_000)
    assert (await _article(client, "mockups:tasse"))["produit"]["prix_sur_demande"] is False


async def test_un_contenu_medical_attend_sa_relecture(app: FastAPI, client: AsyncClient) -> None:
    await client.post(KIT, headers=GERANT)
    certificat = await _en_apercu(client, "papeterie:certificat:repos")
    adresse = f"/api/v1/admin/produits/{certificat['id']}"
    refus = await client.patch(adresse, json={"est_actif": True}, headers=GERANT)
    assert refus.status_code == 422 and "soignant" in refus.json()["detail"]
    corps = {"est_actif": True, "verifie_par": "Dr Aminata Keïta"}
    assert (await client.patch(adresse, json=corps, headers=GERANT)).status_code == 200
    async with app.state.sessions() as session:
        details = await session.scalars(
            select(JournalAudit.details).where(JournalAudit.action == "produit.modifie")
        )
        assert any(d.get("verifie_par") == "Dr Aminata Keïta" for d in details)


async def test_un_modele_cache_ne_se_vend_pas_sous_un_autre_nom(client: AsyncClient) -> None:
    await client.post(KIT, headers=GERANT)
    await _publier(client, "papeterie:affiche")
    assert (await _article(client, "papeterie:affiche:tarifs"))["produit"] is not None
    assert (await _article(client, "papeterie:affiche:mains"))["produit"] is None
    # La blouse n° 4 passe par la fiche générale tant qu'aucun produit ne lui est lié.
    await _publier(client, "mockups:photo")
    generale = (await _article(client, "mockups:photo:4"))["produit"]
    assert generale["slug"] == "blouse-a-votre-nom"
    fiche = (await client.get("/api/v1/produits/blouse-medicale-brodee")).json()
    await client.patch(
        f"/api/v1/admin/produits/{fiche['id']}",
        json={"modeles_outil": ["mockups:photo:4"]},
        headers=GERANT,
    )
    liee = (await _article(client, "mockups:photo:4"))["produit"]
    assert liee["slug"] == "blouse-medicale-brodee"


async def test_sans_prix_un_devis_mais_jamais_une_commande(
    app: FastAPI, client: AsyncClient
) -> None:
    await client.post(KIT, headers=GERANT)
    cachee = await _en_apercu(client, "mockups:tasse")
    lignes = [{"produit_id": cachee["id"], "quantite": 12, "creation": TASSE}]
    retrait = {"mode": "retrait"}
    devis = {"client": CLIENT, "livraison": retrait, "lignes": lignes, "etablissement": "CSCom"}

    # Tant qu'elle n'est pas publiée : simulée pour le propriétaire, refusée partout ailleurs.
    essai = await client.post(
        "/api/v1/panier/chiffrage", params=APERCU, json={"lignes": lignes}, headers=GERANT
    )
    assert essai.json()["essai"] is True and essai.json()["devis_possible"] is True
    for entetes in ({}, GERANT):
        refus = await client.post("/api/v1/devis", params=APERCU, json=devis, headers=entetes)
        assert refus.status_code == 422
    async with app.state.sessions() as session:
        assert await session.scalar(select(func.count(Commande.id))) == 0

    await _publier(client, "mockups:tasse")
    chiffrage = (await client.post("/api/v1/panier/chiffrage", json={"lignes": lignes})).json()
    assert chiffrage["a_chiffrer"] and chiffrage["devis_possible"]
    assert chiffrage["commandable"] is False and chiffrage["essai"] is False
    commande = {"client": CLIENT, "livraison": retrait, "lignes": lignes}
    refus = await client.post("/api/v1/commandes", json=commande)
    assert refus.status_code == 422 and "devis" in refus.json()["detail"]

    recu = await client.post("/api/v1/devis", json=devis)
    assert recu.status_code == 201, recu.text
    reference = recu.json()["commande"]["reference"]
    gestion = f"/api/v1/admin/commandes/{reference}"
    ligne = (await client.get(gestion, headers=GERANT)).json()["lignes"][0]
    assert ligne["a_chiffrer"] is True and ligne["creation"]["resume"] == TASSE["resume"]

    # L'équipe donne le prix ; un devis à zéro ne part pas, et le dessin est gardé.
    corps = {"produit_id": cachee["id"], "quantite": 12, "ligne_id": ligne["id"]}
    for prix in (None, 0):
        sans_prix = {"lignes": [{**corps, "prix_unitaire": prix}]}
        reponse = await client.put(f"{gestion}/devis", json=sans_prix, headers=GERANT)
        assert reponse.status_code == 422 and "prix" in reponse.json()["detail"]
    emis = await client.put(
        f"{gestion}/devis", json={"lignes": [{**corps, "prix_unitaire": 3_500}]}, headers=GERANT
    )
    assert emis.status_code == 200, emis.text
    finale = emis.json()["lignes"][0]
    assert finale["montant"] == 42_000 and finale["a_chiffrer"] is False
    assert finale["creation"]["modele"] == "mockups:tasse"
    async with app.state.sessions() as session:
        assert await session.scalar(select(func.count(LigneCommande.id))) == 1


async def test_deux_logos_sur_un_article_a_prix_passent_en_devis(client: AsyncClient) -> None:
    fiche = (await client.get("/api/v1/produits/blouse-medicale-brodee")).json()
    logo = {"type": "logo", "lien": "logo"}
    creation = {
        "outil": "mockups",
        "modele": "mockups:photo:4",
        "etat": {"produit": "photo", "P": {"photo": {"el": [logo, logo]}}},
    }
    ligne = {"produit_id": fiche["id"], "variante_id": fiche["variantes"][0]["id"], "quantite": 1}
    for champs, attendu in (
        ({}, False),
        ({"creation": creation}, True),
        ({"sur_devis": True}, True),
    ):
        reponse = await client.post(
            "/api/v1/panier/chiffrage", json={"lignes": [{**ligne, **champs}]}
        )
        assert reponse.json()["a_chiffrer"] is attendu
