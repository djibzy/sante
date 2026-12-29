"""Les exemples de la simulation (socle.simulation) : trois boutiques, leurs produits, des
commandes à chaque étape. Tout est inventé ; aucun prix n'est un vrai prix."""

from datetime import UTC, datetime, timedelta
from io import BytesIO

from PIL import Image, ImageDraw
from sqlalchemy import select

from marche import photos
from marche.commandes import empreinte
from marche.models import (
    Base,
    Boutique,
    Commande,
    Ligne,
    ModeRemise,
    Produit,
    Signalement,
    SousCommande,
    StatutBoutique,
    StatutCommande,
)
from socle.personnages import identifiant, personnage
from socle.simulation import Exemples, Graine, numero_fictif

COULEURS = ("#cfe3d6", "#d6dcf0", "#f3e2c4", "#efd3d3", "#d9e8ee")


def _image(rang: int) -> bytes:
    """Une vignette unie avec une forme : elle ne se prend pas pour la photo d'un vrai produit."""
    image = Image.new("RGB", (600, 600), COULEURS[rang % len(COULEURS)])
    dessin = ImageDraw.Draw(image)
    cadre = (170, 170, 430, 430)
    if rang % 3 == 0:
        dessin.ellipse(cadre, fill="#ffffff")
    elif rang % 3 == 1:
        dessin.rounded_rectangle(cadre, 40, fill="#ffffff")
    else:
        dessin.polygon([(300, 150), (450, 430), (150, 430)], fill="#ffffff")
    tampon = BytesIO()
    image.save(tampon, "PNG")
    return tampon.getvalue()


async def remplir(graine: Graine) -> None:
    p = graine.app.state.parametres
    acheteur, vendeur = personnage("marche", "acheteur"), personnage("marche", "vendeur")
    assert acheteur is not None and vendeur is not None
    maintenant = datetime.now(UTC)

    pharmacie = Boutique(
        id=identifiant("marche", "pharmacie"),
        slug="pharmacie-exemple",
        nom="Pharmacie Exemple",
        type="pharmacie",
        description="Boutique inventée pour la simulation.",
        quartier="Kalaban Coura",
        adresse="Rue Exemple, près du marché",
        telephone=numero_fictif(1),
        horaires="Tous les jours, jour et nuit",
        ouvre_a="00:00",
        ferme_a="00:00",
        frais_livraison=500,
        delai_livraison="25 min",
        statut=StatutBoutique.OUVERTE,
        est_verifiee=True,
        relecture=False,
        proprietaire_id=vendeur.id,
        notes_somme=22,
        notes_nombre=5,
    )
    materiel = Boutique(
        id=identifiant("marche", "materiel"),
        slug="materiel-exemple",
        nom="Matériel Médical Exemple",
        type="materiel",
        description="Boutique inventée pour la simulation.",
        quartier="ACI 2000",
        telephone=numero_fictif(2),
        horaires="Du lundi au samedi, 8 h à 18 h",
        frais_livraison=1000,
        delai_livraison="Le lendemain",
        statut=StatutBoutique.OUVERTE,
        est_verifiee=True,
        relecture=True,
    )
    attente = Boutique(
        id=identifiant("marche", "attente"),
        slug="nature-exemple",
        nom="Nature Exemple",
        type="nature",
        description="Une demande que l'équipe doit examiner.",
        quartier="Badalabougou",
        telephone=numero_fictif(3),
        statut=StatutBoutique.EN_ATTENTE,
    )
    fiches: list[tuple[str, Boutique, str, str, int, int | None, str]] = [
        ("pansements", pharmacie, "Pansements assortis", "premiers-soins", 1500, 40, ""),
        ("thermometre", pharmacie, "Thermomètre électronique", "mesure", 3500, 12, ""),
        ("couches", pharmacie, "Couches bébé, taille 3", "bebe", 6000, 20, ""),
        ("savon", pharmacie, "Savon doux", "hygiene", 750, 60, ""),
        ("coton", pharmacie, "Coton hydrophile", "premiers-soins", 1000, 0, ""),
        ("tensiometre", materiel, "Tensiomètre au bras", "mesure", 22000, 6, ""),
        ("gants", materiel, "Gants d'examen, boîte de 100", "materiel-pro", 5000, 30, ""),
        ("blouse", materiel, "Blouse blanche", "tenues", 9000, None, "choix"),
        ("fauteuil", materiel, "Fauteuil roulant pliant", "materiel-pro", 95000, 2, "a_relire"),
    ]
    produits: dict[str, Produit] = {}
    for rang, (cle, boutique, nom, categorie, prix, stock, particularite) in enumerate(fiches):
        produits[cle] = Produit(
            id=identifiant("marche", "produit", cle),
            boutique_id=boutique.id,
            nom=nom,
            description="Produit d'exemple : il n'est pas à vendre.",
            categorie=categorie,
            prix=prix,
            stock=stock,
            photo=photos.enregistrer(_image(rang), p),
            est_relu=particularite != "a_relire",
            choix=[
                {"cle": t.lower(), "libelle": f"Taille {t}", "prix": prix, "disponible": True}
                for t in ("S", "M", "L")
            ]
            if particularite == "choix"
            else [],
        )

    def commande(
        cle: str, statut: StatutCommande, heures: int, *articles: tuple[str, int]
    ) -> Commande:
        lignes = [(produits[nom], quantite) for nom, quantite in articles]
        boutique = next(b for b in (pharmacie, materiel) if b.id == lignes[0][0].boutique_id)
        quand = maintenant - timedelta(hours=heures)
        assert acheteur is not None
        faite = Commande(
            id=identifiant("marche", "commande", cle),
            reference=f"SIM{cle.upper()}",
            cle_empreinte=empreinte(f"simulation-{cle}"),
            compte_id=acheteur.id,
            nom=acheteur.nom,
            telephone=acheteur.telephone,
            mode=ModeRemise.LIVRAISON,
            adresse="Kalaban Coura, rue Exemple",
            paiement="especes",
            cree_le=quand,
        )
        faite.parts = [
            SousCommande(
                boutique_id=boutique.id,
                statut=statut,
                mode=ModeRemise.LIVRAISON,
                frais_livraison=boutique.frais_livraison,
                total_produits=sum(x.prix * n for x, n in lignes),
                cree_le=quand,
                prete_le=None if statut == StatutCommande.RECUE else quand + timedelta(hours=1),
                close_le=quand + timedelta(hours=2) if statut == StatutCommande.REMISE else None,
                lignes=[
                    Ligne(produit_id=x.id, nom=x.nom, prix_unitaire=x.prix, quantite=n)
                    for x, n in lignes
                ],
            )
        ]
        return faite

    async with graine.session() as session:
        session.add_all([pharmacie, materiel, attente])
        await session.flush()
        session.add_all(produits.values())
        await session.flush()
        session.add_all(
            [
                commande("A1", StatutCommande.RECUE, 1, ("pansements", 2), ("savon", 3)),
                commande("B2", StatutCommande.PRETE, 5, ("couches", 1)),
                commande("C3", StatutCommande.REMISE, 48, ("thermometre", 1)),
                commande("D4", StatutCommande.EN_LIVRAISON, 20, ("gants", 2)),
                Signalement(produit_id=produits["gants"].id, motif="trompeur"),
            ]
        )
        await session.flush()
        assert await session.scalar(select(Commande.id).limit(1))


EXEMPLES = Exemples(
    outil="marche",
    metadata=Base.metadata,
    remplir=remplir,
    prealables=(
        "CREATE FUNCTION immutable_unaccent(text) RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE"
        " STRICT AS $$ SELECT public.unaccent('public.unaccent'::regdictionary, $1) $$",
        "CREATE FUNCTION similarity(text, text) RETURNS real LANGUAGE sql IMMUTABLE PARALLEL SAFE"
        " STRICT AS $$ SELECT public.similarity($1, $2) $$",
    ),
    reglages={"adresse_medias": "/medias/simulation"},
    dossiers=("dossier_medias",),
)
