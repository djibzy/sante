"""Parcours de contrôle de Formation, dans un vrai navigateur : la gestion crée une promotion et
écrit un exercice et un quiz ; la professionnelle de santé relit ; la gestion publie ; deux
étudiants s'inscrivent avec le code, sont acceptés, font l'exercice (corrigé à chaque question) et
le quiz (temps compté, à zéro la réponse part seule), puis lisent la correction et le classement
après la fermeture. Chaque écran passe les règles WCAG 2.1 A et AA d'axe-core (défauts graves et
critiques), n'écrit aucune erreur dans la console et tient sur un téléphone.

Les services Comptes et Formation, l'interface et deux comptes de l'équipe doivent exister (voir
.github/workflows/ci.yml).

    python essais/parcours.py        # FORMATION_ADRESSE=http://localhost:3003 par défaut
"""

import os
import random
import re
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from playwright.sync_api import Browser, Page, expect, sync_playwright

ADRESSE = os.environ.get("FORMATION_ADRESSE", "http://localhost:3003")
GESTION = os.environ.get("FORMATION_GESTION_TELEPHONE", "70 00 00 20")
RELECTRICE = os.environ.get("FORMATION_RELECTRICE_TELEPHONE", "70 00 00 21")
MOT_DE_PASSE = os.environ.get("FORMATION_MOT_DE_PASSE", "formation-equipe-2026")
CAPTURES = os.environ.get("FORMATION_CAPTURES")  # dossier où garder une image de chaque écran
AXE = (Path(__file__).resolve().parents[1] / "node_modules" / "axe-core" / "axe.min.js").read_text()
REGLES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]
# 401 : session absente avant connexion. NUXT_E5002 : manifeste interrompu par la navigation.
IGNORES = ("401", "NUXT_E5002")
SECONDES = 12  # par question du quiz : le temps de laisser la seconde s'écouler

QUESTIONS = [
    ("Combien de temps dure un lavage des mains à l'eau et au savon ?",
     ["10 secondes", "40 à 60 secondes"], 1, "Moins longtemps, des zones restent sales."),
    ("Avec quoi se frictionne-t-on les mains sans eau ?",
     ["Un produit hydroalcoolique", "Du talc"], 0, ""),
]  # fmt: skip
BONNES = {enonce: choix[bonne] for enonce, choix, bonne, _ in QUESTIONS}


class Controle:
    def __init__(self, navigateur: Browser) -> None:
        self.navigateur = navigateur
        self.erreurs: list[str] = []
        self.etape = ""
        self.rang = 0

    def page(self, largeur: int = 390) -> Page:
        contexte = self.navigateur.new_context(
            viewport={"width": largeur, "height": 844}, locale="fr-FR", timezone_id="Africa/Bamako"
        )
        contexte.on("console", lambda m: self.noter(m.text) if m.type == "error" else None)
        page = contexte.new_page()
        page.on("pageerror", lambda e: self.noter(f"exception : {e}"))
        return page

    def noter(self, texte: str) -> None:
        if not any(i in texte for i in IGNORES):
            self.erreurs.append(f"{self.etape} : {texte}")

    def verifier(self, page: Page, etape: str) -> None:
        """Accessibilité et largeur, sur la page telle qu'elle est affichée."""
        self.etape = etape
        self.rang += 1
        page.evaluate(AXE)
        defauts = page.evaluate(
            """async (regles) =>
              (await axe.run(document, { runOnly: { type: 'tag', values: regles } }))
              .violations.filter(v => ['serious', 'critical'].includes(v.impact))
              .map(v => `${v.id} (${v.nodes.length}) : ${v.nodes[0].target.join(' ')}`)""",
            REGLES,
        )
        self.erreurs.extend(f"{etape} : accessibilité, {d}" for d in defauts)
        largeur = page.viewport_size["width"] if page.viewport_size else 390
        if page.evaluate("document.documentElement.scrollWidth") > largeur + 1:
            self.erreurs.append(f"{etape} : la page déborde de l'écran")
        if CAPTURES:
            page.screenshot(path=f"{CAPTURES}/{self.rang:02d}-{etape}.png", full_page=True)


def aller(page: Page, chemin: str) -> None:
    page.goto(f"{ADRESSE}{chemin}", wait_until="networkidle")


def se_connecter(page: Page, telephone: str, retour: str) -> None:
    aller(page, f"/connexion?retour={retour}")
    page.get_by_label("Numéro de téléphone").fill(telephone)
    page.get_by_label("Mot de passe").fill(MOT_DE_PASSE)
    page.get_by_role("button", name="Se connecter").click()
    page.wait_for_url(f"**{retour}")


def ecrire_serie(page: Page, titre: str, fermeture: datetime | None) -> None:
    page.get_by_role("button", name="Écrire une série").click()
    if fermeture:
        page.get_by_label("Type").select_option("quiz")
        page.get_by_label("Fermeture").fill(f"{fermeture:%Y-%m-%dT%H:%M}")
        page.get_by_label("Secondes par question").fill(str(SECONDES))
    page.get_by_label("Titre").fill(titre)
    for n, (enonce, choix, bonne, explication) in enumerate(QUESTIONS):
        if n:
            page.get_by_role("button", name="Ajouter une question").click()
        page.locator(f"#enonce-{n}").fill(enonce)
        for i, texte in enumerate(choix, 1):
            page.get_by_label(f"Question {n + 1}, choix {i}", exact=True).fill(texte)
        page.get_by_label(f"Question {n + 1}, choix {bonne + 1} : bonne réponse").check()
        page.locator(f"#explication-{n}").fill(explication)


def carte(page: Page, titre: str):  # type: ignore[no-untyped-def]
    return page.locator(".serie, .series li").filter(has_text=titre)


def inscrire(controle: Controle, code: str, nom: str) -> Page:
    page = controle.page()
    aller(page, "/")
    if nom.startswith("Awa"):
        controle.verifier(page, "accueil")
    page.get_by_role("link", name="Créer mon compte").click()
    page.get_by_label("Prénom et nom").fill(nom)
    page.get_by_label("Numéro de téléphone").fill(f"6{random.randint(0, 9_999_999):07d}")
    page.get_by_label("Mot de passe").fill("etudiante-2026")
    page.get_by_role("checkbox").check()
    page.get_by_role("button", name="Créer mon compte").click()
    page.wait_for_url("**/rejoindre")
    page.get_by_label("Code de la promotion").fill(code.lower())
    page.get_by_label("Pseudonyme").fill(nom.split()[0])
    page.get_by_role("checkbox").check()
    if nom.startswith("Awa"):
        controle.verifier(page, "rejoindre")
    page.get_by_role("button", name="Envoyer ma demande").click()
    expect(page.get_by_text("Votre demande est envoyée")).to_be_visible()
    return page


def repondre(page: Page, juste: bool = True) -> None:
    enonce = page.locator("legend").inner_text()
    bonne = BONNES[enonce]
    for option in page.locator("label.reponse").all():
        if (option.inner_text().strip() == bonne) == juste:
            option.click()
            break
    page.get_by_role("button", name="Valider ma réponse").click()


def parcours(controle: Controle) -> None:
    marque = f"{random.randint(1000, 9999)}"
    gestion = controle.page(1100)
    controle.etape = "gestion"
    se_connecter(gestion, GESTION, "/equipe")
    gestion.get_by_role("button", name="Nouvelle promotion").click()
    gestion.get_by_label("École").fill("École d'essai")
    gestion.get_by_label("Filière").fill("Soins infirmiers")
    gestion.get_by_label("Classe ou groupe").fill(f"groupe {marque}")
    gestion.get_by_label("Lien du groupe Telegram").fill("https://t.me/+EssaiFormation")
    controle.verifier(gestion, "equipe-promotions")
    gestion.get_by_role("button", name="Créer la promotion").click()
    code = gestion.locator(".code").inner_text()
    adresse = "/equipe/promotions/" + gestion.url.rsplit("/", 1)[1]

    ecrire_serie(gestion, "Hygiène des mains", None)
    controle.verifier(gestion, "equipe-editeur")
    gestion.get_by_role("button", name="Enregistrer le brouillon").click()
    expect(gestion.get_by_text("Brouillon enregistré")).to_be_visible()
    # Assez loin pour deux passages, assez près pour attendre la fermeture dans l'essai.
    fermeture = (datetime.now(UTC) + timedelta(seconds=150)).replace(second=0, microsecond=0)
    ecrire_serie(gestion, "Quiz de la semaine", fermeture)
    gestion.get_by_role("button", name="Enregistrer le brouillon").click()
    expect(carte(gestion, "Quiz de la semaine")).to_be_visible()
    expect(gestion.get_by_role("button", name="Publier")).to_have_count(0)

    controle.etape = "relecture"
    relectrice = controle.page()
    se_connecter(relectrice, RELECTRICE, adresse)
    expect(relectrice.get_by_text("Code à donner")).to_have_count(0)
    for titre in ("Hygiène des mains", "Quiz de la semaine"):
        carte(relectrice, titre).get_by_role("button", name="Lire les questions").click()
        if titre.startswith("Quiz"):
            controle.verifier(relectrice, "relecture")
        relectrice.get_by_role("button", name="Valider ces questions").click()
        expect(relectrice.get_by_text(f"« {titre} » est relue")).to_be_visible()

    controle.etape = "publication"
    aller(gestion, adresse)
    for titre in ("Hygiène des mains", "Quiz de la semaine"):
        carte(gestion, titre).get_by_role("button", name="Publier").click()
        gestion.get_by_role("button", name="Oui, publier").click()
        expect(gestion.get_by_text(f"« {titre} » est publiée")).to_be_visible()

    controle.etape = "inscriptions"
    awa = inscrire(controle, code, "Awa Diallo")
    moussa = inscrire(controle, code, "Moussa Keïta")
    aller(gestion, adresse)
    controle.verifier(gestion, "equipe-demandes")
    for nom in ("Awa Diallo", "Moussa Keïta"):
        gestion.get_by_role("button", name=f"Accepter {nom}").click()
        expect(gestion.get_by_text(f"{nom} entre dans la promotion")).to_be_visible()

    controle.etape = "quiz"
    aller(awa, "/espace")
    expect(awa.get_by_role("link", name="Groupe Telegram")).to_be_visible()
    controle.verifier(awa, "espace")
    carte(awa, "Quiz de la semaine").get_by_role("link", name="Commencer").click()
    expect(awa.get_by_role("timer")).to_be_visible()
    controle.verifier(awa, "quiz")
    repondre(awa)
    expect(awa.get_by_text("Question 2 sur 2")).to_be_visible()
    # Recharger ne redonne pas de temps ; à zéro, la question se ferme seule.
    awa.reload(wait_until="networkidle")
    expect(awa.get_by_text("Question 2 sur 2")).to_be_visible()
    expect(awa.get_by_text("Vos réponses sont envoyées")).to_be_visible(timeout=20_000)
    controle.verifier(awa, "quiz-envoye")

    aller(moussa, "/espace")
    carte(moussa, "Quiz de la semaine").get_by_role("link", name="Commencer").click()
    repondre(moussa)
    expect(moussa.get_by_text("Question 2 sur 2")).to_be_visible()
    repondre(moussa)
    expect(moussa.get_by_text("Vos réponses sont envoyées")).to_be_visible()

    controle.etape = "exercice"
    aller(awa, "/espace")
    carte(awa, "Hygiène des mains").get_by_role("link", name="Commencer").click()
    repondre(awa, juste=False)
    expect(awa.get_by_text("Faux", exact=True)).to_be_visible()
    controle.verifier(awa, "exercice-correction")
    awa.get_by_role("button", name="Question suivante").click()
    repondre(awa)
    expect(awa.get_by_text("Votre note : 1 sur 2")).to_be_visible()
    controle.verifier(awa, "exercice-fini")
    awa.get_by_role("button", name="Refaire l'exercice").click()
    expect(awa.get_by_text("Question 1 sur 2")).to_be_visible()

    controle.etape = "fermeture"
    time.sleep(max(0, (fermeture - datetime.now(UTC)).total_seconds() + 1))
    aller(awa, "/espace")
    carte(awa, "Quiz de la semaine").get_by_role("link", name="Correction").click()
    expect(awa.get_by_text(re.compile("Votre note : 1 sur 2"))).to_be_visible()
    controle.verifier(awa, "correction")
    aller(awa, "/espace")
    awa.get_by_role("link", name="Classement").click()
    expect(awa.locator("tbody tr").nth(0)).to_contain_text("Moussa")
    expect(awa.locator("tbody tr").nth(1)).to_contain_text("Awa (vous)")
    expect(awa.get_by_text("Keïta")).to_have_count(0)
    controle.verifier(awa, "classement")

    controle.etape = "compte"
    aller(awa, "/confidentialite")
    controle.verifier(awa, "confidentialite")
    aller(awa, "/compte")
    controle.verifier(awa, "compte")
    awa.get_by_role("button", name="Effacer mes données").click()
    awa.get_by_role("button", name="Effacer définitivement").click()
    expect(awa.get_by_text("sont effacées")).to_be_visible()
    aller(awa, "/espace")
    expect(awa.get_by_text("Entrez dans votre promotion")).to_be_visible()
    aller(awa, "/equipe")
    expect(awa.get_by_text("Ce compte n'a pas accès")).to_be_visible()


def main() -> int:
    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        controle = Controle(navigateur)
        try:
            parcours(controle)
        finally:
            for erreur in controle.erreurs:
                print(f"- {erreur}")
        navigateur.close()
    print("Parcours de Formation :", "défauts" if controle.erreurs else "tout va bien")
    return 1 if controle.erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
