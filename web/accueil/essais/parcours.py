"""Contrôle de la page d'accueil de Yasal Santé, dans un vrai navigateur, sur téléphone et sur
ordinateur : le menu, les trois portes, les affiches, les règles WCAG 2.1 A et AA (axe-core, défauts
graves et critiques), la largeur de l'écran, aucune erreur dans la console. Chaque lien doit mener
à une page qui existe : la page ne vaut que par les espaces qu'elle ouvre.

Les autres interfaces doivent tourner (voir .github/workflows/ci.yml) ; ACCUEIL_SANS_LIENS=1 essaie
la page seule.

    python essais/parcours.py        # ACCUEIL_ADRESSE=http://localhost:3006 par défaut
"""

import os
import sys
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

ADRESSE = os.environ.get("ACCUEIL_ADRESSE", "http://localhost:3006")
SANS_LIENS = os.environ.get("ACCUEIL_SANS_LIENS") == "1"
CAPTURES = os.environ.get("ACCUEIL_CAPTURES")  # dossier où garder une image de la page
AXE = (Path(__file__).resolve().parents[1] / "node_modules" / "axe-core" / "axe.min.js").read_text()
REGLES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]
PORTES = {
    "Trouver un soin": (True, "Inscrire mon centre"),
    "Se former": (False, "Commencer à réviser"),
    "S'informer": (True, "Voir nos affiches"),
}


def controler(page: Page, etape: str, erreurs: list[str]) -> None:
    page.evaluate(AXE)
    defauts = page.evaluate(
        """async (regles) =>
          (await axe.run(document, { runOnly: { type: 'tag', values: regles } }))
          .violations.filter(v => ['serious', 'critical'].includes(v.impact))
          .map(v => `${v.id} (${v.nodes.length}) : ${v.nodes[0].target.join(' ')}`)""",
        REGLES,
    )
    erreurs.extend(f"{etape} : accessibilité, {d}" for d in defauts)
    largeur = page.viewport_size["width"] if page.viewport_size else 0
    if page.evaluate("document.documentElement.scrollWidth") > largeur:
        erreurs.append(f"{etape} : la page déborde de l'écran")


def liens(page: Page) -> set[str]:
    return set(page.eval_on_selector_all("a[href]", "tous => tous.map(a => a.href)"))


def main() -> int:
    erreurs: list[str] = []
    adresses: set[str] = set()
    with sync_playwright() as p:
        navigateur = p.chromium.launch()
        for etape, largeur in (("petit téléphone", 340), ("téléphone", 390), ("ordinateur", 1280)):
            page = navigateur.new_page(viewport={"width": largeur, "height": 844}, locale="fr-FR")
            page.on(
                "console",
                lambda m, e=etape: erreurs.append(f"{e} : {m.text}") if m.type == "error" else None,
            )
            page.on("pageerror", lambda x, e=etape: erreurs.append(f"{e} : exception {x}"))
            page.goto(ADRESSE, wait_until="networkidle")
            expect(page.get_by_role("heading", level=1)).to_contain_text("Trouver un soin")
            # Les images sous l'écran se chargent en descendant.
            for image in page.locator("img:visible").all():
                image.scroll_into_view_if_needed()
                expect(image).to_have_js_property("complete", True)
                if not image.evaluate("i => i.naturalWidth"):
                    erreurs.append(f"{etape} : image absente, {image.get_attribute('src')}")
            controler(page, etape, erreurs)
            if CAPTURES:
                page.screenshot(path=f"{CAPTURES}/{largeur}.png", full_page=True)

            menu = page.get_by_role("navigation", name="Navigation principale")
            if largeur < 820:
                expect(menu).to_be_hidden()
                page.get_by_role("button", name="Ouvrir le menu").click()
                expect(menu).to_be_visible()
                controler(page, f"{etape}, menu ouvert", erreurs)
                if CAPTURES:
                    page.evaluate("scrollTo(0, 0)")
                    page.screenshot(path=f"{CAPTURES}/{largeur}-menu.png")
                menu.get_by_role("link", name="Nos services").click()
                expect(menu).to_be_hidden()
            else:
                menu.get_by_role("link", name="Nos services").click()
            expect(page).to_have_url(f"{ADRESSE}/#services")

            for nom, (bientot, action) in PORTES.items():
                porte = page.locator(".porte").filter(has=page.get_by_role("heading", name=nom))
                expect(porte.get_by_role("link", name=action)).to_be_visible()
                # Une porte qui ne mène pas encore à son espace le dit, et elle seule.
                expect(porte.get_by_text("Bientôt")).to_have_count(1 if bientot else 0)
            # Pas de recherche tant que l'annuaire est vide : elle ne trouverait rien.
            expect(page.get_by_role("searchbox")).to_have_count(0)

            page.get_by_role("button", name="Voir les affiches").click()
            affiches = page.locator("#affiches img")
            expect(affiches).to_have_count(4)
            for affiche in affiches.all():
                affiche.scroll_into_view_if_needed()
                expect(affiche).to_be_visible()
                assert affiche.get_attribute("alt")
            controler(page, f"{etape}, affiches ouvertes", erreurs)
            page.get_by_role("button", name="Replier les affiches").click()
            expect(affiches.first).to_be_hidden()
            adresses |= liens(page)
            page.close()

        if not SANS_LIENS:
            requetes = p.request.new_context()
            # Les contacts (WhatsApp, Telegram) sont hors de nos sites : on ne les appelle pas.
            for adresse in sorted(a for a in adresses if "wa.me" not in a and "t.me/" not in a):
                reponse = requetes.get(adresse)
                if not reponse.ok:
                    erreurs.append(f"lien vers {adresse} : réponse {reponse.status}")
        navigateur.close()

    for erreur in erreurs:
        print(f"✗ {erreur}")
    if not erreurs:
        print(f"Accueil : page juste sur trois écrans, {len(adresses)} liens relevés.")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
