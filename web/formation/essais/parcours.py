"""Parcours de contrôle de Formation, dans un vrai navigateur : la gestion crée une promotion et
écrit un exercice et un quiz ; la professionnelle de santé relit ; la gestion publie ; deux
étudiants s'inscrivent avec le code, sont acceptés, font l'exercice (corrigé à chaque question) et
le quiz (temps compté, à zéro la réponse part seule), puis lisent la correction et le classement
après la fermeture. L'équipe importe aussi des questions d'un tableau, planifie et note un exposé,
retient la question d'une étudiante, copie une série vers une autre promotion, suit la progression
et donne un rôle. Un pack se demande, se paie et s'ouvre : examen blanc, révision ; une école
abonnée suit ses classes. Chaque écran passe les règles WCAG 2.1 A et AA (axe-core, défauts
graves et critiques), n'écrit aucune erreur dans la console et tient sur un téléphone.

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
        self.muet = False

    def page(self, largeur: int = 390) -> Page:
        contexte = self.navigateur.new_context(
            viewport={"width": largeur, "height": 844}, locale="fr-FR", timezone_id="Africa/Bamako"
        )
        contexte.on("console", lambda m: self.noter(m.text) if m.type == "error" else None)
        page = contexte.new_page()
        page.on("pageerror", lambda e: self.noter(f"exception : {e}"))
        return page

    def noter(self, texte: str) -> None:
        if not self.muet and not any(i in texte for i in IGNORES):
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


def ecrire_serie(
    page: Page, titre: str, fermeture: datetime | None, minutes: int | None = None
) -> None:
    page.get_by_role("button", name="Écrire une série").click()
    if minutes:
        page.get_by_label("Type").select_option("examen")
        page.get_by_label("Durée de l'examen (minutes)").fill(str(minutes))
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


TABLEAU = (
    "question;choix 1;choix 2;bonnes;explication\r\n"
    '"Un gant sert-il ""plusieurs fois"" ?";Oui;Non;2;"Un gant,\r\nun soin."\r\n'
    "Quelle est la bonne tenue ?;Une blouse propre;;1;\r\n"
)


def importer(controle: Controle, page: Page) -> None:
    """Un tableau enregistré par Excel (Windows-1252), dont la seconde ligne est incomplète."""
    page.get_by_role("button", name="Écrire une série").click()
    page.get_by_label("Titre").fill("Révision du mois")
    page.get_by_label("Grand exercice du mois").check()
    page.get_by_label("Ajouter des questions depuis un tableau").set_input_files(
        {"name": "q.csv", "mimeType": "text/csv", "buffer": TABLEAU.encode("cp1252")}
    )
    expect(page.get_by_text("1 question ajoutée")).to_be_visible()
    expect(page.get_by_text("Ligne 3 : écrivez au moins deux choix")).to_be_visible()
    expect(page.locator("#enonce-0")).to_have_value('Un gant sert-il "plusieurs fois" ?')
    expect(page.locator("#enonce-1")).to_have_count(0)
    controle.verifier(page, "equipe-import")
    page.get_by_role("button", name="Enregistrer le brouillon").click()
    expect(carte(page, "Révision du mois").get_by_text("Grand exercice du mois")).to_be_visible()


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

    controle.etape = "expose"
    importer(controle, gestion)
    gestion.get_by_role("link", name="Exposés").click()
    gestion.get_by_role("button", name="Planifier un exposé").click()
    gestion.get_by_label("Sujet").fill("Le tri des déchets de soins")
    # Déjà commencé : il se note tout de suite.
    debut = datetime.now(UTC) - timedelta(minutes=5)
    gestion.get_by_label("Date et heure").fill(f"{debut:%Y-%m-%dT%H:%M}")
    gestion.get_by_label("Lieu").fill("Salle 3")
    gestion.get_by_label("Awa Diallo").check()
    controle.verifier(gestion, "equipe-expose")
    gestion.get_by_role("button", name="Enregistrer l'exposé").click()
    gestion.get_by_role("button", name="Noter").click()
    gestion.get_by_label("Note sur 20").fill("15")
    gestion.get_by_label("Appréciation").fill("Clair et complet.")
    gestion.get_by_role("button", name="Enregistrer la note").click()
    expect(gestion.get_by_text("15 sur 20")).to_be_visible()
    controle.verifier(gestion, "equipe-exposes")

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
    awa.wait_for_url("**/classement/**")
    expect(awa.locator("tbody tr").nth(0)).to_contain_text("Moussa")
    expect(awa.locator("tbody tr").nth(1)).to_contain_text("Awa (vous)")
    expect(awa.get_by_text("Keïta")).to_have_count(0)
    controle.verifier(awa, "classement")

    espace_complet(controle, gestion, awa, moussa, adresse, marque)
    pack_et_ecole(controle, gestion, relectrice, moussa, adresse, marque)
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


def espace_complet(
    controle: Controle, gestion: Page, awa: Page, moussa: Page, adresse: str, marque: str
) -> None:
    controle.etape = "expose-etudiant"
    aller(awa, "/espace")
    awa.get_by_role("link", name="Exposés").click()
    expect(awa.get_by_text("Votre note : 15 sur 20")).to_be_visible()
    controle.verifier(awa, "exposes")
    aller(moussa, "/espace")
    moussa.get_by_role("link", name="Exposés").click()
    expect(moussa.get_by_text("Présenté par Awa")).to_be_visible()
    expect(moussa.get_by_text("15 sur 20")).to_have_count(0)

    controle.etape = "question-proposee"
    aller(awa, "/espace")
    awa.get_by_role("link", name="Proposer une question").click()
    awa.locator("#enonce-0").fill("Où jette-t-on une aiguille ?")
    awa.get_by_label("Question 1, choix 1", exact=True).fill("Dans la boîte à aiguilles")
    awa.get_by_label("Question 1, choix 2", exact=True).fill("Dans la poubelle")
    awa.get_by_role("button", name="Envoyer la question").click()
    expect(awa.get_by_text("Cochez la bonne réponse")).to_be_visible()
    awa.get_by_label("Question 1, choix 1 : bonne réponse").check()
    awa.get_by_role("button", name="Envoyer la question").click()
    expect(awa.get_by_text("Question envoyée")).to_be_visible()
    controle.verifier(awa, "proposer")
    aller(gestion, f"{adresse}/propositions")
    controle.verifier(gestion, "equipe-questions")
    gestion.get_by_role("button", name="Retenir").click()
    expect(gestion.get_by_text("Question ajoutée au brouillon")).to_be_visible()
    awa.reload(wait_until="networkidle")
    expect(awa.get_by_text("Retenue", exact=True)).to_be_visible()

    controle.etape = "progression"
    aller(awa, "/espace")
    awa.get_by_role("link", name="Ma progression").click()
    expect(awa.get_by_text("10 sur 20")).to_be_visible()  # 1 bonne réponse sur 2
    expect(awa.get_by_text("1 sur 1")).to_have_count(2)  # l'exercice, même en le refaisant
    controle.verifier(awa, "progression")
    aller(gestion, f"{adresse}/progression")
    expect(gestion.locator("tbody tr")).to_have_count(2)
    controle.verifier(gestion, "equipe-progression")
    with gestion.expect_download() as fichier:
        gestion.get_by_role("button", name="Télécharger pour Excel").click()
    if "Awa Diallo" not in Path(fichier.value.path()).read_text("utf-8-sig"):
        controle.noter("le tableau de progression ne contient pas Awa")

    controle.etape = "copie"
    aller(gestion, "/equipe")
    gestion.get_by_role("button", name="Nouvelle promotion").click()
    gestion.get_by_label("École").fill("École d'essai")
    gestion.get_by_label("Filière").fill("Sage-femme")
    gestion.get_by_label("Classe ou groupe").fill(f"copie {marque}")
    gestion.get_by_role("button", name="Créer la promotion").click()
    gestion.locator(".code").wait_for()
    aller(gestion, adresse)
    serie = carte(gestion, "Hygiène des mains")
    serie.get_by_role("button", name="Copier").click()
    cible = serie.locator("option").filter(has_text=f"copie {marque}").get_attribute("value")
    serie.get_by_label("Copier vers").select_option(cible)
    controle.verifier(gestion, "equipe-copie")
    serie.get_by_role("button", name="Copier la série").click()
    expect(gestion.get_by_text("est copiée en brouillon")).to_be_visible()

    controle.etape = "equipe-membres"
    aller(gestion, "/equipe/membres")
    gestion.get_by_label("Son numéro de téléphone").fill(RELECTRICE)
    gestion.get_by_role("button", name="Donner ce rôle").click()
    expect(gestion.get_by_text("fait partie de l'équipe")).to_be_visible()
    controle.verifier(gestion, "equipe-membres")

    controle.etape = "telegram"
    aller(moussa, "/telegram")
    expect(moussa.get_by_text("s'ouvre depuis le bot")).to_be_visible()
    controle.verifier(moussa, "telegram")


def pack_et_ecole(
    controle: Controle, gestion: Page, relectrice: Page, moussa: Page, adresse: str, marque: str
) -> None:
    controle.etape = "pack-creation"
    nom = f"Pack examen {marque}"
    aller(gestion, "/equipe")
    gestion.get_by_role("button", name="Nouveau pack").click()
    gestion.get_by_label("Nom du pack").fill(nom)
    controle.verifier(gestion, "equipe-pack-nouveau")
    gestion.get_by_role("button", name="Créer le pack").click()
    gestion.wait_for_url("**/equipe/promotions/**")
    expect(gestion.get_by_role("heading", name="Pas encore en vente")).to_be_visible()
    pack = "/equipe/promotions/" + gestion.url.rsplit("/", 1)[1]
    ecrire_serie(gestion, "Examen blanc n° 1", None, minutes=60)
    controle.verifier(gestion, "equipe-examen")
    gestion.get_by_role("button", name="Enregistrer le brouillon").click()
    expect(carte(gestion, "Examen blanc n° 1")).to_be_visible()
    ecrire_serie(gestion, "Essai gratuit", None)
    gestion.get_by_label("Extrait gratuit").check()
    gestion.get_by_role("button", name="Enregistrer le brouillon").click()
    expect(carte(gestion, "Essai gratuit")).to_be_visible()
    aller(relectrice, pack)
    for titre in ("Examen blanc n° 1", "Essai gratuit"):
        carte(relectrice, titre).get_by_role("button", name="Lire les questions").click()
        relectrice.get_by_role("button", name="Valider ces questions").click()
        expect(relectrice.get_by_text(f"« {titre} » est relue")).to_be_visible()
    aller(gestion, pack)
    for titre in ("Examen blanc n° 1", "Essai gratuit"):
        carte(gestion, titre).get_by_role("button", name="Publier").click()
        gestion.get_by_role("button", name="Oui, publier").click()
        expect(gestion.get_by_text(f"« {titre} » est publiée")).to_be_visible()
    gestion.get_by_role("button", name="Prix et réglages").click()
    gestion.get_by_label("Comment payer").fill("Orange Money au 70 00 00 00, au nom de l'essai.")
    controle.verifier(gestion, "equipe-pack-reglages")
    gestion.get_by_role("button", name="Enregistrer", exact=True).click()
    expect(gestion.get_by_text("Réglages enregistrés")).to_be_visible()
    # Un pack payant ne se vend pas sans conditions de vente.
    aller(gestion, "/equipe/reglages")
    gestion.get_by_label("Conditions de vente").fill("Texte d'essai : remboursé sous 7 jours.")
    gestion.get_by_role("button", name="Enregistrer les réglages").click()
    expect(gestion.get_by_text("Réglages enregistrés")).to_be_visible()
    aller(gestion, pack)
    gestion.get_by_role("button", name="Mettre en vente").click()
    expect(gestion.get_by_text("Le pack est en vente")).to_be_visible()

    controle.etape = "pack-demande"
    aller(moussa, "/packs")
    controle.verifier(moussa, "packs")
    vitrine = moussa.locator("article").filter(has_text=nom)
    expect(vitrine).to_contain_text(re.compile(r"5.000 FCFA pour 90 jours"))
    expect(vitrine).to_contain_text("1 examen blanc")
    vitrine.get_by_role("link", name="Essayer gratuitement").click()
    moussa.get_by_label("Pseudonyme").fill("Moussa")
    moussa.get_by_label("les conditions de vente").check()
    moussa.get_by_label("ce que Formation garde sur moi").check()
    controle.verifier(moussa, "pack-demande")
    moussa.get_by_role("button", name="Envoyer ma demande").click()
    expect(moussa.get_by_text("Orange Money au 70 00 00 00")).to_be_visible()
    moussa.get_by_role("link", name="Ouvrir mon espace").click()
    expect(carte(moussa, "Essai gratuit").get_by_role("link", name="Commencer")).to_be_visible()
    expect(carte(moussa, "Examen blanc n° 1").get_by_role("link")).to_have_count(0)
    controle.verifier(moussa, "espace-pack-a-payer")

    controle.etape = "pack-paiement"
    aller(gestion, pack)
    gestion.get_by_role("button", name="Paiement reçu de Moussa Keïta").click()
    gestion.get_by_label("Référence").fill(f"OM{marque}")
    controle.verifier(gestion, "equipe-pack-paiement")
    gestion.get_by_role("button", name="Noter et ouvrir l'accès").click()
    expect(gestion.get_by_text("Paiement noté : l'accès de Moussa Keïta")).to_be_visible()
    gestion.get_by_text("Paiements notés (1)").click()
    controle.verifier(gestion, "equipe-pack-acces")

    examen_et_revision(controle, moussa)

    controle.etape = "ecole"
    aller(gestion, "/equipe")
    gestion.get_by_role("link", name="Écoles abonnées").click()
    gestion.get_by_role("button", name="Abonner une école").click()
    gestion.get_by_label("École", exact=True).fill(f"École {marque}")
    gestion.get_by_label("Nombre d'étudiants").fill("300")
    gestion.get_by_label("Dernier jour").fill(f"{datetime.now(UTC) + timedelta(days=200):%Y-%m-%d}")
    expect(gestion.get_by_text(re.compile(r"600.000 FCFA"))).to_be_visible()
    controle.verifier(gestion, "equipe-abonnement")
    gestion.get_by_role("button", name="Enregistrer").click()
    fiche = gestion.locator("article").filter(has_text=f"École {marque}")
    choix = fiche.get_by_label("Rattacher une classe")
    choix.select_option(adresse.rsplit("/", 1)[1])
    fiche.get_by_role("button", name="Rattacher", exact=True).click()
    expect(gestion.get_by_text("Classe rattachée")).to_be_visible()
    fiche.get_by_role("button", name="Noter un versement").click()
    fiche.get_by_label("Moyen").select_option("virement")
    fiche.get_by_label("Montant reçu (FCFA)").fill("300000")
    fiche.get_by_role("button", name="Noter le versement").click()
    expect(fiche.get_by_text(re.compile(r"300.000 FCFA reçus sur 600.000 FCFA"))).to_be_visible()
    fiche.get_by_role("button", name="Créer un code d'accès").click()
    code = fiche.locator(".code").inner_text()
    controle.verifier(gestion, "equipe-abonnements")
    directrice = controle.page()
    se_connecter(directrice, RELECTRICE, "/ecole")
    directrice.get_by_label("Code de l'école").fill(code)
    directrice.get_by_role("button", name="Suivre cette école").click()
    expect(directrice.get_by_text("Vous suivez maintenant cette école")).to_be_visible()
    controle.verifier(directrice, "ecole")
    directrice.locator("article").filter(has_text=f"École {marque}").get_by_role(
        "link", name="Progression"
    ).click()
    expect(directrice.get_by_text("Awa Diallo")).to_be_visible()
    controle.verifier(directrice, "ecole-progression")


def examen_et_revision(controle: Controle, page: Page) -> None:
    controle.etape = "examen"
    aller(page, "/espace")
    expect(page.get_by_text("Votre accès est ouvert jusqu'au")).to_be_visible()
    controle.verifier(page, "espace-pack-ouvert")
    carte(page, "Examen blanc n° 1").get_by_role("link", name="Commencer").click()
    expect(page.get_by_role("timer")).to_be_visible()
    premiere = page.locator("fieldset").first
    enonce = premiere.locator(".enonce").inner_text()
    premiere.locator("label.reponse").filter(has_text=BONNES[enonce]).click()
    expect(page.get_by_text("1 sur 2 faites")).to_be_visible()
    controle.verifier(page, "examen")
    # Sans réseau, la réponse attend puis repart seule.
    page.context.set_offline(True)
    controle.muet = True  # le navigateur note lui-même la coupure
    seconde = page.locator("fieldset").nth(1)
    seconde.locator("label.reponse").first.click()
    expect(page.get_by_text("Pas de réseau. Continuez")).to_be_visible()
    page.context.set_offline(False)
    expect(page.get_by_text("Pas de réseau. Continuez")).to_have_count(0, timeout=15_000)
    controle.muet = False
    page.reload(wait_until="networkidle")
    expect(page.get_by_text("2 sur 2 faites")).to_be_visible()
    # Changer d'avis : la seconde question devient fausse.
    enonce = seconde.locator(".enonce").inner_text()
    for option in seconde.locator("label.reponse").all():
        if option.inner_text().strip() != BONNES[enonce]:
            option.click()
    page.get_by_role("button", name="Rendre ma copie").click()
    controle.verifier(page, "examen-remise")
    page.get_by_role("button", name="Oui, rendre ma copie").click()
    expect(page.get_by_text("Votre note : 1 sur 2")).to_be_visible()
    controle.verifier(page, "examen-rendu")
    page.get_by_role("link", name="Voir la correction").click()
    expect(page.get_by_text("Juste", exact=True)).to_have_count(1)

    controle.etape = "revision"
    aller(page, "/espace")
    page.locator("section.promotion").filter(has_text="Pack examen").get_by_role(
        "link", name="Continuer ma révision"
    ).click()
    # La question ratée à l'examen vient d'abord.
    expect(page.locator("legend")).to_have_text(enonce)
    controle.verifier(page, "revision")
    repondre(page)
    expect(page.get_by_text("Cette question reviendra le")).to_be_visible()
    controle.verifier(page, "revision-correction")
    page.get_by_role("button", name="Question suivante").click()
    # Quatre questions dans le pack ; celle-ci ne revient pas tout de suite.
    expect(page.locator(".compteurs div").filter(has_text="Nouvelles")).to_contain_text("3")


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
