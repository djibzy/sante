"""Point d'entrée : uvicorn boutique.main:creer_app --factory"""

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from boutique import messages_vocaux, photos
from boutique.config import ParametresBoutique
from boutique.equipe.annuaire import annuaire_pour
from boutique.paiements.fournisseurs import configuration_incomplete
from boutique.routes import (
    admin,
    atelier,
    avis,
    avis_equipe,
    cartes_cadeaux,
    catalogue,
    catalogue_gestion,
    codes_promo,
    commandes,
    contact,
    contenus,
    equipe,
    explorer,
    exports,
    favoris,
    frequentation,
    gestion,
    import_catalogue,
    interne,
    logos,
    mes_donnees,
    messagerie,
    paiements,
    parrainage,
    partenaire,
    reglages,
    stock,
    tableau,
    tenues,
    vitrine,
)
from boutique.simulation import EXEMPLES
from socle.application import creer_application
from socle.simulation import SCHEMA as SIMULATION
from socle.simulation import avec_simulation


def creer_app(parametres: ParametresBoutique | None = None) -> FastAPI:
    """Bibou, et la copie d'essai où le gestionnaire devient un client ou un partenaire."""
    p = parametres or ParametresBoutique()
    application = avec_simulation(_creer(p), _creer, EXEMPLES)
    # Une photo envoyée dans la simulation se voit dans la simulation, dans son propre dossier.
    essais = Path(p.dossier_medias) / SIMULATION / photos.SOUS_DOSSIER
    application.mount(
        f"/medias/{SIMULATION}/{photos.SOUS_DOSSIER}",
        StaticFiles(directory=essais, check_dir=False),
        name="medias-simulation",
    )
    return application


def _creer(p: ParametresBoutique) -> FastAPI:
    application = creer_application(
        service="boutique",
        titre="Boutique : catalogue et commandes",
        parametres=p,
        routeurs=[
            catalogue.routeur,
            explorer.routeur,
            tenues.routeur,
            commandes.routeur,
            messagerie.routeur,
            paiements.routeur,
            avis.routeur,
            mes_donnees.routeur,
            admin.routeur,
            catalogue_gestion.routeur,
            import_catalogue.routeur,
            codes_promo.routeur,
            gestion.routeur,
            equipe.routeur,
            avis_equipe.routeur,
            partenaire.routeur,
            logos.routeur,
            reglages.routeur,
            contact.routeur,
            vitrine.routeur,
            avis.routeur_equipe,
            atelier.routeur,
            stock.routeur,
            tableau.routeur,
            exports.routeur,
            tenues.routeur_equipe,
            contenus.routeur,
            cartes_cadeaux.routeur,
            parrainage.routeur,
            favoris.routeur,
            frequentation.routeur,
            interne.routeur,
        ],
    )
    # Photos des produits envoyées par l'équipe (derrière Caddy en production : /medias/…).
    # Seuls ces sous-dossiers sont publics : les images des messages, dans le même volume, ne se
    # lisent que par l'API, avec la clé du suivi ou la session (boutique.messagerie.images).
    # Les messages vocaux de la boutique sont publics eux aussi.
    for dossier in (photos.SOUS_DOSSIER, messages_vocaux.SOUS_DOSSIER):
        publiques = Path(p.dossier_medias) / dossier
        publiques.mkdir(parents=True, exist_ok=True)
        application.mount(
            f"/medias/{dossier}", StaticFiles(directory=publiques), name=f"medias-{dossier}"
        )
    if manque := configuration_incomplete(p):
        logging.getLogger("boutique.paiements").warning(
            "Paiement mobile éteint", extra={"raison": manque}
        )
    # Ajout des membres de l'équipe et des partenaires (rôles des comptes, service Comptes).
    application.state.annuaire = annuaire_pour(p)
    return application
