"""Contrôle de la page d'accueil de Yasal Santé, dans un vrai navigateur, sur téléphone et sur
ordinateur : le menu, les trois portes, les affiches, les règles WCAG 2.1 A et AA (axe-core, défauts
graves et critiques), la largeur de l'écran, aucune erreur dans la console. Chaque lien doit mener
à une page qui existe : la page ne vaut que par les espaces qu'elle ouvre.

Les autres interfaces doivent tourner (voir .github/workflows/ci.yml) ; ACCUEIL_SANS_LIENS=1 essaie
la page seule. L'annuaire décide lui-même de sa porte : ouverte quand il a assez de centres.

Puis l'écran « Aider une personne » : second code activé sur place, compte trouvé, code donné et
utilisé pour de bon. Enfin « Écrire à l'équipe » : un visiteur sans compte écrit, l'équipe répond, il
lit la réponse et efface tout.

    python essais/parcours.py        # ACCUEIL_ADRESSE=http://localhost:3006 par défaut
"""

import base64
import hashlib
import hmac
import os
import re
import struct
import sys
import time
from pathlib import Path

from playwright.sync_api import Browser, Page, expect, sync_playwright

ADRESSE = os.environ.get("ACCUEIL_ADRESSE", "http://localhost:3006")
SANS_LIENS = os.environ.get("ACCUEIL_SANS_LIENS") == "1"
CAPTURES = os.environ.get("ACCUEIL_CAPTURES")  # dossier où garder une image de la page
AXE = (Path(__file__).resolve().parents[1] / "node_modules" / "axe-core" / "axe.min.js").read_text()
REGLES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]
AIDE = os.environ.get("ACCUEIL_AIDE_TELEPHONE", "70 00 00 60")
MOT_DE_PASSE_AIDE = os.environ.get("ACCUEIL_AIDE_MOT_DE_PASSE", "comptes-equipe-2026")
BLOQUEE = os.environ.get("ACCUEIL_BLOQUEE_TELEPHONE", "70 00 00 61")
API_COMPTES = os.environ.get("ACCUEIL_API_COMPTES", "http://localhost:8001")


def portes(annuaire_ouvert: bool) -> dict[str, tuple[bool, str]]:
    soin = (False, "Chercher un centre") if annuaire_ouvert else (True, "Inscrire mon centre")
    return {
        "Trouver un soin": soin,
        "Se former": (False, "Commencer à réviser"),
        "S'informer": (True, "Voir nos affiches"),
    }


def code_du_moment(cle: str) -> str:
    """Ce qu'afficherait l'application d'authentification (RFC 6238)."""
    secret = base64.b32decode(cle + "=" * (-len(cle) % 8))
    empreinte = hmac.new(secret, struct.pack(">Q", int(time.time()) // 30), hashlib.sha1).digest()
    debut = empreinte[-1] & 0x0F
    nombre = struct.unpack(">I", empreinte[debut : debut + 4])[0] & 0x7FFFFFFF
    return f"{nombre % 1_000_000:06d}"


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


def aider(navigateur: Browser, erreurs: list[str]) -> None:
    contexte = navigateur.new_context(viewport={"width": 390, "height": 844}, locale="fr-FR")
    page = contexte.new_page()
    page.on("pageerror", lambda x: erreurs.append(f"aide aux comptes : exception {x}"))
    page.goto(f"{ADRESSE}/aide-comptes", wait_until="networkidle")
    controler(page, "aide aux comptes, connexion", erreurs)
    page.get_by_label("Votre numéro de téléphone").fill(AIDE)
    page.get_by_label("Votre mot de passe").fill(MOT_DE_PASSE_AIDE)
    page.get_by_role("button", name="Se connecter").click()
    # Sans second code, l'écran ne s'ouvre pas : il propose de l'activer.
    expect(page.get_by_role("heading", name="Second code de connexion").first).to_be_visible()
    page.get_by_label("Votre mot de passe").fill(MOT_DE_PASSE_AIDE)
    page.get_by_role("button", name="Préparer le second code").click()
    cle = re.sub(r"\s", "", page.locator(".cle").inner_text())
    page.get_by_label("Code de votre application").fill(code_du_moment(cle))
    page.get_by_role("button", name="Activer le second code").click()

    page.get_by_label("Numéro du compte").fill(BLOQUEE)
    page.get_by_role("button", name="Chercher").click()
    fiche = page.get_by_role("region", name="Personne Bloquée")
    donner = fiche.get_by_role("button", name="Donner un code de secours")
    expect(donner).to_be_disabled()
    fiche.get_by_label("Je l'ai rappelée à son numéro").check()
    donner.click()
    code = re.sub(r"\s", "", fiche.locator(".code").inner_text())
    controler(page, "aide aux comptes, code donné", erreurs)
    if CAPTURES:
        page.screenshot(path=f"{CAPTURES}/aide-comptes.png", full_page=True)
    # Un contexte à part : la réponse ouvre une session, qui remplacerait celle de l'équipe.
    ailleurs = navigateur.new_context()
    reponse = ailleurs.request.post(
        f"{API_COMPTES}/api/v1/auth/reinitialisation",
        data={"telephone": BLOQUEE, "code": code, "mot_de_passe": "retrouvee-2026-ok"},
    )
    if not reponse.ok:
        erreurs.append(f"aide aux comptes : le code donné est refusé ({reponse.status})")
    ailleurs.close()
    ecrire(navigateur, page, erreurs)
    contexte.close()


def ecrire(navigateur: Browser, equipe: Page, erreurs: list[str]) -> None:
    contexte = navigateur.new_context(viewport={"width": 390, "height": 844}, locale="fr-FR")
    page = contexte.new_page()
    page.on("pageerror", lambda x: erreurs.append(f"écrire à l'équipe : exception {x}"))
    adresses: list[str] = []
    page.on("request", lambda r: adresses.append(r.url))
    page.goto(ADRESSE, wait_until="networkidle")
    page.get_by_role("link", name="Écrire à l'équipe", exact=True).click()
    page.wait_for_url("**/ecrire")
    controler(page, "écrire à l'équipe", erreurs)
    if CAPTURES:
        page.screenshot(path=f"{CAPTURES}/ecrire.png", full_page=True)
    page.get_by_label("Votre nom").fill("Visiteur Essai")
    page.get_by_label("De quoi s'agit-il ?").select_option("question")
    page.get_by_label("Votre message").fill("Livrez-vous à Kati ?")
    page.get_by_role("button", name="Envoyer mon message").click()
    expect(page.get_by_text("Votre message est arrivé")).to_be_visible()

    equipe.goto(f"{ADRESSE}/messages-visiteurs", wait_until="networkidle")
    controler(equipe, "messages des visiteurs", erreurs)
    equipe.get_by_role("button", name="Visiteur Essai").first.click()
    equipe.get_by_label("Votre réponse").fill("Oui, le samedi.")
    equipe.get_by_role("button", name="Répondre", exact=True).click()
    expect(equipe.get_by_text("Réponse envoyée")).to_be_visible()
    controler(equipe, "messages des visiteurs, réponse", erreurs)
    if CAPTURES:
        equipe.screenshot(path=f"{CAPTURES}/messages-visiteurs.png", full_page=True)

    # La page fermée puis rouverte retrouve la conversation ; la clé n'est dans aucune adresse.
    page.reload(wait_until="networkidle")
    expect(page.get_by_text("Oui, le samedi.")).to_be_visible()
    controler(page, "écrire à l'équipe, réponse lue", erreurs)
    if CAPTURES:
        page.screenshot(path=f"{CAPTURES}/ecrire-reponse.png", full_page=True)
    cle = page.evaluate("localStorage.getItem('yasal-conversation')")
    if not cle or any(cle in adresse for adresse in adresses):
        erreurs.append("écrire à l'équipe : la clé manque, ou passe dans une adresse")
    page.get_by_role("button", name="Effacer cette conversation").click()
    page.get_by_role("button", name="Oui, effacer").click()
    expect(page.get_by_role("button", name="Envoyer mon message")).to_be_visible()
    contexte.close()


def main() -> int:
    erreurs: list[str] = []
    adresses: set[str] = set()
    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        ouvert = p.request.new_context().get(f"{ADRESSE}/_yasal/annuaire").json()["ouvert"]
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

            for nom, (bientot, action) in portes(ouvert).items():
                porte = page.locator(".porte").filter(has=page.get_by_role("heading", name=nom))
                expect(porte.get_by_role("link", name=action)).to_be_visible()
                # Une porte qui ne mène pas encore à son espace le dit, et elle seule.
                expect(porte.get_by_text("Bientôt")).to_have_count(1 if bientot else 0)
            # La bulle montre les vrais boutons du bot ; un soin, seulement si l'annuaire est ouvert.
            boutons_du_bot = page.locator(".touches a")
            expect(boutons_du_bot.filter(has_text="Tenues et broderie")).to_have_count(1)
            soin = boutons_du_bot.filter(has_text="Trouver un soin")
            expect(soin).to_have_count(1 if ouvert else 0)

            page.get_by_role("button", name="Voir les affiches").click()
            affiches = page.locator("#affiches img")
            expect(affiches).to_have_count(4)
            for affiche in affiches.all():
                affiche.scroll_into_view_if_needed()
                expect(affiche).to_be_visible()
                assert affiche.get_attribute("alt")
            expect(page.get_by_role("button", name="Partager : ")).to_have_count(4)
            controler(page, f"{etape}, affiches ouvertes", erreurs)
            page.get_by_role("button", name="Replier les affiches").click()
            expect(affiches.first).to_be_hidden()
            adresses |= liens(page)
            page.close()

        if not SANS_LIENS:
            aider(navigateur, erreurs)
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
