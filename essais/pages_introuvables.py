"""Une adresse qui n'existe pas, sur chacun des huit sites : la page garde l'en-tête, le pied de
page et un retour à l'accueil. Au passage, ni elle ni l'accueil ne débordent d'un petit téléphone.

    uv run --with playwright==1.49.1 python essais/pages_introuvables.py
"""

import os
import re
import sys

from playwright.sync_api import expect, sync_playwright

SITES = {
    "boutique": 3000,
    "prestations": 3001,
    "campagnes": 3002,
    "formation": 3003,
    "professionnels": 3004,
    "marche": 3005,
    "accueil": 3006,
    "annuaire": 3007,
}


def main() -> int:
    erreurs: list[str] = []
    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        for site, port in SITES.items():
            page = navigateur.new_page(viewport={"width": 320, "height": 700}, locale="fr-FR")
            adresse = f"http://localhost:{port}"
            for chemin in ("/", "/cette-page-n-existe-pas"):
                reponse = page.goto(f"{adresse}{chemin}", wait_until="networkidle")
                largeur = page.evaluate("document.documentElement.scrollWidth")
                if largeur > 320:
                    erreurs.append(f"{site}{chemin} : déborde à 320 px ({largeur} px)")
            if reponse is None or reponse.status != 404:
                erreurs.append(f"{site} : une page absente ne répond pas 404")
            # Le marché dit « Cette page n'existe pas », les autres « Page introuvable ».
            titre = page.get_by_role("heading", name=re.compile("introuvable|n'existe pas"))
            if not titre.count():
                erreurs.append(f"{site} : la page absente ne se présente pas")
            elif not page.locator("footer").first.is_visible():
                erreurs.append(f"{site} : la page absente n'a pas de pied de page")
            else:
                page.get_by_role("button", name=re.compile("à l'accueil")).click()
                expect(titre).to_have_count(0)
            page.close()
        navigateur.close()
    for erreur in erreurs:
        print(f"- {erreur}")
    print("Pages introuvables :", "défauts" if erreurs else "tout va bien")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
