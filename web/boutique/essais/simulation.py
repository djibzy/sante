"""« Voir comme » dans Bibou (docs/simulation.md) : chaque personnage ouvre son écran, un client
dessine une tasse et demande son prix, la gestion de la simulation la reçoit. Le vrai panier, les
vraies commandes et le catalogue gardé hors ligne ne bougent pas.

    python essais/simulation.py   # mêmes services et même compte que balayage.py
"""

import os
import sys

from balayage import ADRESSE, IGNORES, MOT_DE_PASSE, TELEPHONE, accessibilite
from playwright.sync_api import Page, expect, sync_playwright

CAPTURES = os.environ.get("BIBOU_CAPTURES")
CACHES = """(async () => {
  for (const nom of await caches.keys())
    for (const q of await (await caches.open(nom)).keys()) {
      if (q.url.includes('simulation')) return q.url
      const r = await (await caches.open(nom)).match(q)
      if ((r.headers.get('x-simulation'))) return q.url
      if (q.url.includes('/api/') && (await r.text()).includes('tunique-a-votre-nom')) return q.url
    }
  return ''
})()"""


def main() -> int:
    erreurs: list[str] = []
    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=os.environ.get("CHROME") or None)
        contexte = navigateur.new_context(viewport={"width": 1280, "height": 900})
        contexte.set_default_timeout(20_000)

        def ouvrir() -> Page:
            page = contexte.new_page()
            page.on("pageerror", lambda e: erreurs.append(f"{page.url} : exception : {e}"))
            page.on(
                "console",
                lambda m: (
                    erreurs.append(f"{page.url} : {m.text}")
                    if m.type == "error" and not any(i in m.text for i in IGNORES)
                    else None
                ),
            )
            return page

        def controler(page: Page, nom: str) -> None:
            for largeur in (390, 1280):
                page.set_viewport_size({"width": largeur, "height": 900})
                page.wait_for_timeout(600)  # les couleurs changent en douceur avec la largeur
                large = page.evaluate("document.documentElement.scrollWidth")
                if large > largeur + 1:
                    erreurs.append(f"{nom} : {large} px de large dans un écran de {largeur}")
                erreurs.extend(f"{nom} ({largeur} px) : {d}" for d in accessibilite(page))
                if CAPTURES:
                    page.screenshot(path=f"{CAPTURES}/simulation-{nom}-{largeur}.png")

        vraie = ouvrir()
        vraie.goto(f"{ADRESSE}/connexion?retour=/gestion", wait_until="networkidle")
        vraie.get_by_label("Numéro de téléphone").fill(TELEPHONE)
        vraie.get_by_label("Mot de passe").fill(MOT_DE_PASSE)
        vraie.get_by_role("button", name="Se connecter").click()
        vraie.wait_for_url(f"{ADRESSE}/gestion")
        vraie.goto(ADRESSE, wait_until="networkidle")
        avant = vraie.evaluate("JSON.stringify({...localStorage})")

        essai = ouvrir()
        for cle, chemin, attendu in (
            ("visiteur", "/", "Bibou"),
            ("client", "/mes-commandes", "BB-1001"),
            ("professionnel", "/tenues-medicales", "Tenues"),
            ("partenaire", "/partenaire", "Fatou Exemple, Infirmière"),
            ("atelier", "/atelier", "Fatou Exemple"),
            ("gestion", "/gestion", "Cabinet Exemple"),
        ):
            essai.goto(f"{ADRESSE}{chemin}?simulation={cle}", wait_until="networkidle")
            expect(essai.get_by_role("region", name="Simulation")).to_contain_text("inventé")
            if cle == "gestion":
                essai.get_by_role("link", name="Toutes").click()
            expect(essai.get_by_text(attendu).first).to_be_visible()
            controler(essai, cle)

        # Un client dessine une tasse ; l'outil reste dans la simulation.
        essai.goto(
            f"{ADRESSE}/produits/tasse-a-votre-nom?simulation=client", wait_until="networkidle"
        )
        essai.get_by_role("link", name="Personnaliser").first.click()
        essai.wait_for_url("**/outils/mockups/**")
        essai.wait_for_load_state("networkidle")
        expect(essai.get_by_text("Tout est inventé, rien n’est envoyé.")).to_be_visible()
        essai.get_by_label("Quantité").fill("7")
        essai.get_by_role("button", name="Mettre au panier").click()
        essai.wait_for_url("**/reprise-outil?**simulation=client**")
        expect(essai.get_by_text("Quantité : 7")).to_be_visible()
        essai.get_by_role("button", name="Mettre au panier").click()
        essai.wait_for_url("**/panier?**")
        essai.get_by_role("link", name="Demander le prix").click()
        essai.wait_for_url("**/devis?**")
        essai.get_by_label("Structure, ou votre nom").fill("Structure Simulée")
        essai.get_by_label("Personne à contacter").fill("Fatou Exemple")
        essai.get_by_label("Téléphone").fill("76 11 22 33")
        essai.get_by_role("button", name="Envoyer la demande de devis").click()
        essai.wait_for_url("**/suivi/**")
        expect(essai.locator("main")).to_contain_text("Tasse à votre nom")

        # La gestion de la simulation la reçoit ; la vraie gestion, non.
        essai.goto(f"{ADRESSE}/gestion?simulation=gestion", wait_until="networkidle")
        essai.get_by_role("link", name="Toutes").click()
        expect(essai.get_by_text("Structure Simulée").first).to_be_visible()
        vraie.goto(f"{ADRESSE}/gestion", wait_until="networkidle")
        vraie.get_by_role("link", name="Toutes").click()
        vraie.wait_for_load_state("networkidle")
        expect(vraie.get_by_text("BB-").first).to_be_visible()  # la liste est bien là
        if vraie.get_by_text("Structure Simulée").count():
            erreurs.append("une commande simulée arrive dans la vraie gestion")
        if vraie.get_by_role("region", name="Simulation").count():
            erreurs.append("le bandeau de simulation gagne le vrai onglet")
        if vraie.evaluate("localStorage.getItem('bibou-pont-tenue')") or avant != vraie.evaluate(
            "JSON.stringify({...localStorage})"
        ):
            erreurs.append("la simulation a changé ce que l'appareil garde (panier, créations)")
        if garde := vraie.evaluate(CACHES):
            erreurs.append(f"un exemple est gardé avec le vrai catalogue : {garde}")
        navigateur.close()

    for erreur in erreurs:
        print("ERREUR", erreur)
    print("Simulation :", "à corriger" if erreurs else "tout est bon")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
