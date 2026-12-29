"""Les exemples de la simulation (socle.simulation) : le catalogue de démonstration, les articles
des outils de création, et des commandes à chaque étape. Tout est inventé, y compris les prix."""

from typing import Any

from sqlalchemy import select

from boutique import articles_du_kit
from boutique.donnees_demo import remplir_catalogue
from boutique.equipe.etats import Metier, RoleMembre
from boutique.models import Base, Livreur, MembreEquipe, PosteAtelier, Produit
from socle.personnages import identifiant, personnage
from socle.simulation import Exemples, Graine, numero_fictif

# Les mêmes postes que ceux créés par les migrations 0003 et 0034.
POSTES = (
    ("broderie", "Broderie", 30),
    ("impression", "Impression", 80),
    ("assemblage", "Assemblage des kits", 40),
    ("couture", "Couture", 10),
)
TASSE = {
    "outil": "mockups",
    "modele": "mockups:tasse",
    "resume": ["Tasse", "Couleurs : #ffffff, #1f3fc4", "« Fatou Exemple », impression"],
    "etat": {
        "produit": "tasse",
        "nom": "Fatou Exemple",
        "metier": "",
        "P": {"tasse": {"el": [{"type": "texte", "lien": "nom"}], "c": ["#ffffff", "#1f3fc4"]}},
    },
}


async def _catalogue(graine: Graine) -> dict[str, str]:
    """Le catalogue et l'équipe ; renvoie l'identifiant du partenaire, puis de chaque article."""
    async with graine.session() as session:
        session.add_all(PosteAtelier(code=c, nom=n, capacite_jour=q) for c, n, q in POSTES)
        await remplir_catalogue(session)
        await articles_du_kit.preparer(session)
        # En vente ici pour que chaque outil s'essaie comme un client. Ce qui attend un regard
        # extérieur reste à publier : la gestion de la simulation voit ainsi les deux cas.
        for produit in await session.scalars(
            select(Produit).where(Produit.a_publier, Produit.a_verifier.is_(None))
        ):
            produit.est_actif, produit.a_publier = True, False
        for cle, role, metier in (
            ("partenaire", RoleMembre.PARTENAIRE, Metier.COUTURE),
            ("atelier", RoleMembre.ATELIER, None),
        ):
            p = personnage("boutique", cle)
            assert p is not None
            session.add(
                MembreEquipe(
                    id=identifiant("boutique", "membre", cle),
                    compte_id=p.id,
                    nom=p.nom,
                    telephone=p.telephone,
                    role=role,
                    metier=metier,
                )
            )
        session.add(Livreur(nom="Livreur Exemple", telephone=numero_fictif(1)))
        await session.flush()
        lus = await session.execute(select(Produit.slug, Produit.id))
        return {slug: str(id_) for slug, id_ in lus}


async def remplir(graine: Graine) -> None:
    articles = await _catalogue(graine)
    client = personnage("boutique", "client")
    assert client is not None

    async def ligne(slug: str, quantite: int, **autres: Any) -> dict[str, Any]:
        fiche = await graine.appeler("client", "GET", f"/api/v1/produits/{slug}")
        variante = next((v["id"] for v in fiche["variantes"] if v["taille"] in ("M", None)), None)
        return {
            "produit_id": articles[slug],
            "variante_id": variante,
            "quantite": quantite,
            **autres,
        }

    async def demander(chemin: str, *lignes: dict[str, Any], **autres: Any) -> str:
        corps = {
            "client": {"nom": client.nom, "telephone": client.telephone},
            "livraison": {"mode": "retrait"},
            "lignes": list(lignes),
            **autres,
        }
        faite = await graine.appeler("client", "POST", f"/api/v1/{chemin}", json=corps)
        return str(faite["commande"]["reference"])

    async def gerer(reference: str, geste: str, methode: str = "POST", **corps: Any) -> Any:
        chemin = f"/api/v1/admin/commandes/{reference}/{geste}"
        return await graine.appeler("gestion", methode, chemin, json=corps)

    async def payer_et_lancer(reference: str) -> None:
        """L'acompte des articles faits à la demande lance la fabrication."""
        vue = await gerer(reference, "statut", statut="confirmee")
        if vue["acompte"]:
            await gerer(reference, "paiements", montant=vue["acompte"], moyen="especes")

    blouse = "blouse-medicale-brodee"
    # Livrée : elle se note, et se recommande.
    livree = await demander("commandes", await ligne(blouse, 2))
    await payer_et_lancer(livree)
    for statut in ("en_preparation", "prete", "livree"):
        await gerer(livree, "statut", statut=statut)
    # Chez le partenaire : à fabriquer.
    confiee = await demander(
        "commandes", await ligne(blouse, 3, personnalisation="Fatou Exemple, Infirmière")
    )
    await payer_et_lancer(confiee)
    partenaire = str(identifiant("boutique", "membre", "partenaire"))
    await gerer(confiee, "confiee", "PUT", membre_id=partenaire)
    # Reçues : le client valide l'épreuve de son carnet, la gestion répond au devis.
    await demander("commandes", await ligne("carnet-de-recus", 2, en_tete=EN_TETE))
    await demander(
        "devis",
        await ligne("tasse-a-votre-nom", 20, personnalisation="Fatou Exemple", creation=TASSE),
        etablissement="Cabinet Exemple",
    )


EN_TETE = {
    "structure": "Cabinet Exemple",
    "adresse": "Rue Exemple, Bamako",
    "telephone": numero_fictif(2),
}

EXEMPLES = Exemples(
    outil="boutique",
    metadata=Base.metadata,
    remplir=remplir,
    prealables=(
        "CREATE FUNCTION immutable_unaccent(text) RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE"
        " STRICT AS $$ SELECT public.unaccent('public.unaccent'::regdictionary, $1) $$",
    ),
    # Ni numéro de l'équipe, ni paiement en ligne ; assez de demandes pour essayer longtemps.
    reglages={
        "telephones_equipe": [],
        "paiement_mobile": "aucun",
        "demandes_max_par_telephone": 100,
    },
    dossiers=("dossier_medias",),
)
