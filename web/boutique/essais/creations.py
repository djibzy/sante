"""Les outils de création, de l'atelier de dessin à la gestion : fiches préparées et cachées,
publiées une par une, tasse dessinée puis demandée en devis, carte de visite mise au panier,
document médical refusé, et mode aperçu où rien ne part.

    python essais/creations.py   # mêmes services et même compte que balayage.py
"""

import os
import sys
import time

from balayage import ADRESSE, IGNORES, MOT_DE_PASSE, TELEPHONE, accessibilite
from playwright.sync_api import Page, expect, sync_playwright

CAPTURES = os.environ.get("BIBOU_CAPTURES")
TASSE, GOURDE = "tasse-a-votre-nom", "gourde-a-votre-nom"


def main() -> int:
    erreurs: list[str] = []
    # Un numéro neuf à chaque passage : les demandes en attente sont limitées par téléphone.
    m = int(time.time())
    telephone = f"76 {m // 10_000 % 100:02d} {m // 100 % 100:02d} {m % 100:02d}"

    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=os.environ.get("CHROME") or None)

        def ouvrir(largeur: int = 390) -> Page:
            page = navigateur.new_context(viewport={"width": largeur, "height": 900}).new_page()
            page.set_default_timeout(15_000)
            page.on("pageerror", lambda e: erreurs.append(f"{page.url} : exception : {e}"))
            page.on(
                "console",
                lambda m: (
                    erreurs.append(f"{page.url} : {m.text}")
                    if m.type == "error"
                    and "404" not in m.text
                    and not any(i in m.text for i in IGNORES)
                    else None
                ),
            )
            return page

        def controler(page: Page, nom: str) -> None:
            largeur = page.viewport_size["width"] if page.viewport_size else 390
            large = page.evaluate("document.documentElement.scrollWidth")
            if large > largeur + 1:
                erreurs.append(f"{nom} : {large} px de large dans un écran de {largeur}")
            erreurs.extend(f"{nom} : {d}" for d in accessibilite(page))
            if CAPTURES:
                page.screenshot(path=f"{CAPTURES}/{nom}.png", full_page=True)

        def aller(page: Page, chemin: str) -> None:
            page.goto(f"{ADRESSE}{chemin}", wait_until="networkidle")

        def dessiner_objet(page: Page, slug: str) -> None:
            """Depuis la fiche : l'outil s'ouvre sur l'objet, qui revient jusqu'au panier."""
            aller(page, f"/produits/{slug}")
            page.get_by_role("link", name="Personnaliser").first.click()
            page.wait_for_url("**/outils/mockups/**")
            page.wait_for_load_state("networkidle")
            page.get_by_label("Quantité").fill("12")
            page.get_by_role("button", name="Mettre au panier").click()
            page.wait_for_url("**/reprise-outil?outil=mockups")
            expect(page.get_by_text("Quantité : 12")).to_be_visible()

        gestion = ouvrir(1280)
        aller(gestion, "/connexion?retour=/gestion")
        gestion.get_by_label("Numéro de téléphone").fill(TELEPHONE)
        gestion.get_by_label("Mot de passe").fill(MOT_DE_PASSE)
        gestion.get_by_role("button", name="Se connecter").click()
        gestion.wait_for_url(f"{ADRESSE}/gestion")

        # Les fiches se préparent d'un geste ; aucune ne paraît.
        aller(gestion, "/gestion/reglages")
        kit = gestion.locator("#articles-du-kit")
        expect(
            kit.get_by_role("link", name="Voir les fiches").or_(kit.get_by_role("button"))
        ).to_have_count(1)
        if kit.get_by_role("button", name="Préparer").count():
            kit.get_by_role("button", name="Préparer").click()
        kit.get_by_role("link", name="Voir les fiches à publier").click()
        gestion.wait_for_url("**/gestion/catalogue?etat=a_publier")
        expect(gestion.get_by_role("button", name="Mettre en ligne : Gourde")).to_be_visible()
        controler(gestion, "gestion-a-publier")
        # Un contenu médical ne se publie pas d'un geste : il s'ouvre pour dire qui l'a vérifié.
        if gestion.get_by_role("button", name="Mettre en ligne : Certificat").count():
            erreurs.append("un certificat médical se publie sans relecture")

        client = ouvrir()
        if client.request.get(f"{ADRESSE}/produits/{GOURDE}").status != 404:
            erreurs.append("une fiche à publier se voit sans être le propriétaire")

        # La tasse est mise en ligne, sans prix.
        bouton = gestion.get_by_role("button", name="Mettre en ligne : Tasse")
        if bouton.count():
            bouton.click()
            expect(bouton).to_have_count(0)

        # Le client la dessine, puis demande son prix.
        aller(client, "/offrir")
        expect(client.get_by_role("heading", name="Un objet à son nom")).to_be_visible()
        dessiner_objet(client, TASSE)
        controler(client, "reprise-tasse")
        client.get_by_role("button", name="Mettre au panier").click()
        client.wait_for_url(f"{ADRESSE}/panier")
        expect(client.get_by_text("À donner").first).to_be_visible()
        controler(client, "panier-tasse")
        client.get_by_role("link", name="Demander le prix").click()
        client.wait_for_url(f"{ADRESSE}/devis")
        client.get_by_label("Structure, ou votre nom").fill("Cabinet Essai Créations")
        client.get_by_label("Personne à contacter").fill("Awa Essai")
        client.get_by_label("Téléphone").fill(telephone)
        client.get_by_role("button", name="Envoyer la demande de devis").click()
        client.wait_for_url("**/suivi/**")
        reference = client.url.split("/suivi/")[1].split("?")[0]
        controler(client, "suivi-tasse")

        # L'équipe lit le dessin demandé.
        aller(gestion, f"/gestion/commandes/{reference}")
        expect(gestion.get_by_text("Tasse").first).to_be_visible()
        expect(gestion.get_by_text("Dr Awa Traoré").first).to_be_visible()
        controler(gestion, "gestion-devis-tasse")

        # Une carte de visite, commandée dans l'outil de papeterie.
        carte = ouvrir()
        aller(carte, "/produits/cartes-de-visite")
        carte.get_by_role("link", name="Personnaliser").first.click()
        carte.wait_for_url("**/outils/papeterie/**")
        carte.get_by_role("button", name="Voir l’exemple").click()
        carte.get_by_role("button", name="Commander", exact=True).click()
        carte.locator("#k-nom").fill("Awa Essai")
        carte.locator("#k-tel").fill("76 11 22 33")
        carte.locator("#k-relu").check()
        carte.get_by_role("button", name="Continuer vers le panier").click()
        carte.wait_for_url("**/reprise-outil?outil=papeterie**")
        choix = carte.locator("#variante-0")
        if choix.count():
            choix.select_option(index=1)
        controler(carte, "reprise-carte")
        carte.get_by_role("button", name="Mettre au panier").click()
        carte.wait_for_url(f"{ADRESSE}/panier")
        controler(carte, "panier-carte")

        # Un document à faire relire n'a pas d'article en ligne : la page le dit, sans rien vendre.
        aller(carte, "/outils/papeterie/index.html?doc=certificat")
        # Déjà venu : l'outil s'ouvre sur ce document, avec son logo et ses coordonnées.
        expect(carte.locator("#doc")).to_have_value("certificat")
        # Sur une tablette, l'aperçu est plus haut : « Commander » reste touchable.
        carte.set_viewport_size({"width": 768, "height": 900})
        carte.get_by_role("button", name="Commander", exact=True).click()
        carte.locator("#k-nom").fill("Awa Essai")
        carte.locator("#k-tel").fill("76 11 22 33")
        carte.locator("#k-relu").check()
        carte.locator("#k-ok").click()
        carte.wait_for_url("**/reprise-outil?outil=papeterie**")
        expect(carte.get_by_role("heading", name="Votre création")).to_be_visible()
        carte.wait_for_load_state("networkidle")
        if carte.get_by_role("button", name="Mettre au panier").count():
            erreurs.append("un certificat médical se met au panier sans relecture")
        controler(carte, "reprise-certificat")

        # En aperçu, le propriétaire essaie la gourde cachée jusqu'au bout : rien ne part.
        gestion.context.add_cookies([{"name": "bibou_apercu", "value": "1", "url": ADRESSE}])
        dessiner_objet(gestion, GOURDE)
        gestion.get_by_role("button", name="Mettre au panier").click()
        gestion.wait_for_url(f"{ADRESSE}/panier")
        gestion.get_by_role("link", name="Demander le prix").click()
        gestion.wait_for_url(f"{ADRESSE}/devis")
        gestion.get_by_label("Structure, ou votre nom").fill("Essai du propriétaire")
        gestion.get_by_label("Personne à contacter").fill("Propriétaire")
        gestion.get_by_label("Téléphone").fill("76 11 22 34")
        partis: list[str] = []
        gestion.on(
            "request",
            lambda r: (
                partis.append(r.url)
                if r.method == "POST" and r.url.rstrip("/").endswith(("/commandes", "/devis"))
                else None
            ),
        )
        gestion.get_by_role("button", name="Simuler la demande").click()
        expect(gestion.locator(".alerte-succes")).to_be_visible()
        controler(gestion, "devis-apercu")
        if partis:
            erreurs.append(f"en aperçu, une demande est partie : {partis}")

        # Les blouses en photo : la classique et vingt modèles ; le numéro suit au panier.
        for largeur, numero, nom in (
            (390, 10, "Kimono à nouer"),
            (1280, 18, "Tunique droite col V"),
        ):
            gestion.set_viewport_size({"width": largeur, "height": 900})
            aller(gestion, "/outils/mockups/index.html?produit=photo")
            choix = gestion.locator("#modeles .grilleM button")
            expect(choix).to_have_count(21)
            choix.filter(has_text=nom).click()
            gestion.wait_for_load_state("networkidle")
            expect(choix.filter(has_text=nom)).to_have_attribute("aria-pressed", "true")
            large = gestion.evaluate("document.documentElement.scrollWidth")
            if large > largeur + 1:
                erreurs.append(f"modèle {numero} : {large} px de large dans un écran de {largeur}")
            if CAPTURES:
                gestion.screenshot(path=f"{CAPTURES}/blouse-{numero}.png", full_page=True)
            gestion.get_by_role("button", name="Mettre au panier").click()
            gestion.wait_for_url("**/reprise-outil?outil=mockups")
            expect(gestion.locator("main")).to_contain_text(f"n° {numero}")
            controler(gestion, f"reprise-blouse-{numero}")
            gestion.get_by_role("button", name="Mettre au panier").click()
            gestion.wait_for_url(f"{ADRESSE}/panier")
            expect(gestion.locator("main")).to_contain_text(f"n° {numero}")
        navigateur.close()

    for erreur in erreurs:
        print("ERREUR", erreur)
    print("Créations :", "à corriger" if erreurs else "tout est bon")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
