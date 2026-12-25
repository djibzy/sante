"""Parcours de ce que l'équipe règle elle-même et de ce que le client en voit : zones en région,
carte cadeau vendue puis dépensée, questions et coffrets, message en bambara, coût et marge,
parrainage, message WhatsApp de suivi, commande annulée. Chaque écran est aussi vérifié sur
téléphone (390 px) et ordinateur (1280 px) : débordement et accessibilité.

    python essais/reglages_et_offres.py   # mêmes services et même compte que balayage.py

BIBOU_CAPTURES=/un/dossier garde une image de chaque écran.
"""

import os
import re
import sys
import time
from pathlib import Path

from balayage import ADRESSE, IGNORES, MOT_DE_PASSE, TELEPHONE, accessibilite
from playwright.sync_api import Page, expect, sync_playwright

CAPTURES = os.environ.get("BIBOU_CAPTURES")
MESSAGE_VOCAL = b"ID3\x04\x00" + b"\x00" * 400
TELEPHONE_LARGEUR, ORDINATEUR_LARGEUR = 390, 1280


def main() -> int:
    erreurs: list[str] = []
    moment = int(time.time())
    client = f"76 {moment // 10_000 % 100:02d} {moment // 100 % 100:02d} {moment % 100:02d}"

    def controler(page: Page, nom: str) -> None:
        """Débordement et accessibilité aux deux largeurs, avec une image si on la demande."""
        for largeur, hauteur in ((TELEPHONE_LARGEUR, 844), (ORDINATEUR_LARGEUR, 900)):
            page.set_viewport_size({"width": largeur, "height": hauteur})
            page.evaluate("Promise.allSettled(document.getAnimations().map(a => a.finished))")
            large = page.evaluate("document.documentElement.scrollWidth")
            if large > largeur + 1:
                erreurs.append(f"{nom} : {large} px de large dans un écran de {largeur}")
            erreurs.extend(f"{nom} ({largeur} px) : {d}" for d in accessibilite(page))
            if CAPTURES:
                chemin = Path(CAPTURES) / f"{nom}-{largeur}.png"
                page.evaluate("scrollTo(0, 0)")
                page.screenshot(path=chemin, full_page=True)

    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=os.environ.get("CHROME") or None)

        def ouvrir() -> Page:
            page = navigateur.new_context(viewport={"width": 1280, "height": 900}).new_page()
            page.set_default_timeout(10_000)
            page.on("pageerror", lambda e: erreurs.append(f"{page.url} : exception : {e}"))
            page.on(
                "console",
                lambda m: (
                    erreurs.append(f"{page.url} : {m.text}")
                    if m.type in ("error", "warning") and not any(i in m.text for i in IGNORES)
                    else None
                ),
            )
            return page

        def aller(page: Page, chemin: str) -> None:
            page.goto(f"{ADRESSE}{chemin}", wait_until="networkidle")

        equipe = ouvrir()
        aller(equipe, "/connexion?retour=/gestion")
        equipe.get_by_label("Numéro de téléphone").fill(TELEPHONE)
        equipe.get_by_label("Mot de passe").fill(MOT_DE_PASSE)
        equipe.get_by_role("button", name="Se connecter").click()
        equipe.wait_for_url(f"{ADRESSE}/gestion")
        expect(equipe.get_by_role("link", name="Activer le second code")).to_be_visible()
        statut = equipe.get_by_role("status")

        # Une région : tout est prérempli, sauf les frais.
        aller(equipe, "/gestion/zones")
        ville = equipe.get_by_role("group", name="Régions à ajouter").get_by_role("button").first
        region = ville.inner_text()
        ville.click()
        expect(equipe.get_by_label("Frais (FCFA)")).to_have_value("")
        equipe.get_by_label("Frais (FCFA)").fill("4000")
        equipe.get_by_role("button", name="Ajouter la zone").click()
        expect(statut).to_contain_text(f"{region} : proposé au panier")
        controler(equipe, "zones")

        # Une carte cadeau vendue.
        aller(equipe, "/gestion/cartes-cadeaux")
        equipe.get_by_label("Montant reçu (FCFA)").fill("5000")
        equipe.get_by_label("Acheteur").fill("Moussa Keïta")
        equipe.get_by_role("button", name="Créer la carte").click()
        code = statut.locator("strong").inner_text()
        controler(equipe, "cartes-cadeaux")

        # Une question ajoutée et un coffret corrigé se lisent aussitôt sur le site.
        aller(equipe, "/gestion/contenus")
        question = f"Brodez-vous les casquettes ? ({moment})"
        equipe.get_by_role("button", name="Ajouter une question").click()
        equipe.get_by_label("Question", exact=True).fill(question)
        equipe.get_by_label("Réponse", exact=True).fill("Oui, sur demande.")
        equipe.get_by_role("button", name="Enregistrer").click()
        expect(statut).to_contain_text("Question enregistrée")
        controler(equipe, "textes-questions")
        aller(equipe, "/gestion/contenus?partie=coffrets")
        equipe.get_by_role("button", name="Corriger La petite attention").click()
        equipe.get_by_label("Une phrase pour le présenter").fill("Un merci qui se porte, essai.")
        controler(equipe, "textes-coffrets")
        equipe.get_by_role("button", name="Enregistrer").click()
        expect(statut).to_contain_text("Coffret enregistré")
        aller(equipe, "/gestion/contenus?partie=voix")
        equipe.locator("input[type=file]").first.set_input_files(
            {"name": "accueil.mp3", "mimeType": "audio/mpeg", "buffer": MESSAGE_VOCAL}
        )
        expect(statut).to_contain_text("Message enregistré")
        controler(equipe, "textes-bambara")

        # Le coût d'une pièce, et ce qu'elle rapporte.
        aller(equipe, "/gestion/catalogue")
        equipe.locator("tr", has_text="blouse-medicale-brodee").get_by_role("link").first.click()
        equipe.wait_for_url(re.compile(r"/gestion/catalogue/.+"))
        expect(equipe.locator("#prix")).not_to_have_value("")
        equipe.get_by_label("Coût de la pièce (FCFA)").fill("6000")
        expect(equipe.get_by_text("Vous gagnez")).to_be_visible()
        equipe.get_by_role("button", name="Enregistrer", exact=True).click()
        expect(statut.first).to_be_visible()
        controler(equipe, "produit-cout")

        aller(equipe, "/gestion/reglages")
        parrainage = equipe.locator(".reglage-parrainage")
        parrainage.get_by_label("Proposer le parrainage").check()
        expect(parrainage.get_by_label("Réduction pour chacun (%)")).to_have_value("10")
        parrainage.get_by_role("button", name="Enregistrer le parrainage").click()
        expect(parrainage.get_by_role("status")).to_contain_text("Parrainage enregistré")

        aller(equipe, "/gestion/codes-promo")
        equipe.get_by_role("button", name=re.compile("sages-femmes$")).click()
        expect(equipe.get_by_label("Code", exact=True)).to_have_value(re.compile("^SAGEFEMME"))
        controler(equipe, "codes-promo")

        # Côté client : la voix, la question, le coffret, la carte au montant libre.
        cliente = ouvrir()
        aller(cliente, "/")
        expect(cliente.get_by_role("button", name="Écouter en bambara")).to_be_visible()
        aller(cliente, "/questions-frequentes")
        expect(cliente.get_by_text(question)).to_be_visible()
        aller(cliente, "/offrir")
        expect(cliente.get_by_text("Un merci qui se porte, essai.").first).to_be_visible()
        expect(
            cliente.get_by_role("link", name="Demander cette carte sur WhatsApp")
        ).to_be_visible()
        controler(cliente, "offrir")

        # Nom, fonction, fil et écriture, jusqu'au panier.
        aller(cliente, "/produits/blouse-medicale-brodee")
        cliente.get_by_label("Nom à broder").fill("Aminata Traoré")
        cliente.get_by_label("Fonction, sur la ligne du dessous").fill("Sage-femme")
        cliente.get_by_role("radio", name="Bordeaux").check(force=True)
        cliente.get_by_role("radiogroup", name="Écriture").get_by_text("Cursive").click()
        cliente.locator(".tailles label, .tailles button").filter(has_text="M").first.click()
        controler(cliente, "fiche-broderie")
        cliente.get_by_role("button", name="Ajouter au panier").first.click()
        cliente.get_by_role("link", name="Voir le panier et commander").click()
        cliente.wait_for_url(f"{ADRESSE}/panier")
        expect(cliente.locator(".ligne")).to_contain_text("Aminata Traoré")
        cliente.locator(".option").get_by_text("Livraison", exact=True).click()
        zone = cliente.get_by_label("Zone")
        zone.select_option(
            value=zone.locator("option", has_text=region).first.get_attribute("value")
        )
        expect(cliente.get_by_text("Le colis part une fois la commande payée")).to_be_visible()
        cliente.get_by_role("button", name="Vous avez une carte cadeau ?").click()
        cliente.get_by_label("Code de la carte cadeau").fill(code)
        cliente.get_by_role("button", name="Utiliser", exact=True).click()
        expect(cliente.locator(".carte-a-utiliser .acceptee")).to_contain_text("5 000 FCFA")
        controler(cliente, "panier")
        cliente.get_by_role("link", name="Commander", exact=True).click()
        cliente.wait_for_url(f"{ADRESSE}/commande")
        cliente.get_by_label("Prénom et nom").fill("Aminata Traoré")
        cliente.get_by_label("Téléphone").fill(client)
        if cliente.get_by_label("Adresse", exact=True).count():
            cliente.get_by_label("Adresse", exact=True).fill("Gare routière")
        cliente.get_by_label("J'ai compris").check()  # brodée à la demande : acompte
        controler(cliente, "commande")
        cliente.get_by_role("button", name="Confirmer la commande").click()
        cliente.wait_for_url(re.compile(r"/suivi/"))
        suivi = cliente.url
        reference = suivi.split("/suivi/")[1].split("?")[0]
        controler(cliente, "suivi")

        # L'équipe confirme, prévient sur WhatsApp, encaisse, puis annule : la cliente lit son dû.
        aller(equipe, f"/gestion/commandes/{reference}")
        expect(equipe.get_by_text("fil bordeaux").first).to_be_visible()
        equipe.get_by_role("button", name="Confirmer la commande").click()
        expect(equipe.get_by_role("button", name="Confirmer la commande")).to_have_count(0)
        equipe.get_by_role("button", name="Préparer un message de suivi").click()
        texte = equipe.get_by_label("Message pour WhatsApp, avec le lien de suivi")
        expect(texte).to_have_value(re.compile(rf"{reference}[\s\S]*/suivi/"))
        expect(equipe.get_by_role("link", name="Ouvrir dans WhatsApp")).to_have_attribute(
            "href", re.compile(r"^https://wa\.me/223\d+\?text=")
        )
        controler(equipe, "commande-equipe-whatsapp")
        equipe.get_by_role("button", name="Enregistrer l'encaissement").click()
        expect(equipe.locator(".paiements li")).to_have_count(2)  # la carte, puis l'encaissement
        if equipe.get_by_label("Par la boutique", exact=False).count():
            equipe.get_by_label("Par la boutique", exact=False).check()
        equipe.get_by_role("button", name="Annuler", exact=True).click()
        expect(equipe.locator(".remboursement")).to_be_visible()
        cliente.goto(suivi, wait_until="networkidle")
        expect(cliente.locator("main")).to_contain_text(re.compile(r"Nous vous devons [\d\s]+FCFA"))
        controler(cliente, "suivi-annulee")

        # Une équipe : sur ordinateur, chaque nom se lit en entier.
        aller(cliente, "/commande-equipe?produit=blouse-medicale-brodee")
        cliente.set_viewport_size({"width": ORDINATEUR_LARGEUR, "height": 900})
        nom = cliente.get_by_label("Nom, ligne 1", exact=True)
        nom.fill("Fatoumata Coulibaly Diallo")
        if nom.evaluate("e => e.scrollWidth > e.clientWidth"):
            erreurs.append("/commande-equipe : le nom est coupé sur ordinateur")
        cliente.get_by_label("Fonction, ligne 1", exact=True).fill("Sage-femme")
        controler(cliente, "commande-d-equipe")

        aller(equipe, "/gestion/tableau-de-bord")
        expect(equipe.get_by_text("Où les visites s'arrêtent")).to_be_visible()
        controler(equipe, "tableau-de-bord")

        # Tout est remis comme avant.
        aller(equipe, "/gestion/reglages")
        parrainage.get_by_label("Proposer le parrainage").uncheck()
        parrainage.get_by_role("button", name="Enregistrer le parrainage").click()
        expect(parrainage.get_by_role("status")).to_contain_text("Parrainage arrêté")
        aller(equipe, "/gestion/zones")
        equipe.get_by_role("button", name=f"Arrêter {region}").click()
        expect(statut).to_contain_text("n'est plus proposé")
        # Renommée, pour que la région soit de nouveau proposée au prochain passage.
        equipe.get_by_role("button", name=f"Corriger {region}").click()
        equipe.get_by_label("Nom montré au client").fill(f"Zone d'essai {moment}")
        equipe.get_by_role("button", name="Enregistrer").click()
        expect(statut).to_contain_text("corrigé")
        aller(equipe, "/gestion/contenus")
        equipe.get_by_role("button", name=f"Retirer : {question}").click()
        expect(statut).to_contain_text("Question retirée")
        aller(equipe, "/gestion/contenus?partie=coffrets")
        equipe.get_by_role("button", name="Remettre le coffret du site : La petite").click()
        expect(statut).to_contain_text("Le coffret du site est revenu")
        aller(equipe, "/gestion/contenus?partie=voix")
        equipe.get_by_role("button", name="Retirer").click()
        expect(statut).to_contain_text("Message retiré")
        navigateur.close()

    print("Réglages et offres parcourus.")
    for erreur in erreurs:
        print("ERREUR", erreur)
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
