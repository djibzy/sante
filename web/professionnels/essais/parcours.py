"""Parcours de contrôle des Professionnels, dans un vrai navigateur : la gestion ouvre les demandes ;
une infirmière envoie la photo de son diplôme ; la modératrice la refuse, puis valide le second
envoi, qu'elle doit ouvrir d'abord ; l'espace s'ouvre (annonces, canal, groupe Telegram, carte).
Un passant vérifie l'identifiant. L'infirmière propose une formation et la corrige après un refus ;
tout le monde la trouve dans le catalogue et s'y inscrit ; elle est mise en avant. Un employeur
dépose une offre. Un message reçoit une réponse, un autre est signalé. Dans un
groupe anonyme, l'infirmière écrit sans son nom ; elle est exclue, puis de nouveau admise. Un nouveau diplôme change le
métier ; l'accès est suspendu puis rétabli ; le journal montre qui a ouvert le diplôme ; tout
s'efface. Chaque écran passe les règles WCAG 2.1 A et AA d'axe-core (défauts graves et critiques),
n'écrit aucune erreur dans la console et tient sur un téléphone.

Les services Comptes et Professionnels, l'interface et deux comptes de l'équipe doivent exister (voir
.github/workflows/ci.yml).

    python essais/parcours.py        # PROFESSIONNELS_ADRESSE=http://localhost:3004 par défaut
"""

import os
import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import Browser, Page, expect, sync_playwright

ADRESSE = os.environ.get("PROFESSIONNELS_ADRESSE", "http://localhost:3004")
GESTION = os.environ.get("PROFESSIONNELS_GESTION_TELEPHONE", "70 00 00 40")
MODERATRICE = os.environ.get("PROFESSIONNELS_MODERATRICE_TELEPHONE", "70 00 00 41")
MOT_DE_PASSE = os.environ.get("PROFESSIONNELS_MOT_DE_PASSE", "professionnels-equipe-2026")
CAPTURES = os.environ.get("PROFESSIONNELS_CAPTURES")  # dossier où garder une image de chaque écran
AXE = (Path(__file__).resolve().parents[1] / "node_modules" / "axe-core" / "axe.min.js").read_text()
REGLES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]
# 401 : session absente avant connexion. NUXT_E5002 : manifeste interrompu par la navigation.
IGNORES = ("401", "NUXT_E5002")
DIPLOME = """<body style="font: 28px serif; text-align: center; padding: 60px; background: #fffdf3">
<h1>SPÉCIMEN</h1><p>Diplôme d'État d'infirmière<br>décerné à <b>Awa Diallo</b></p>
<p>N° ESSAI-0000 · document fictif</p></body>"""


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
            page.evaluate("window.scrollTo(0, 0)")  # l'en-tête suit le défilement
            page.screenshot(path=f"{CAPTURES}/{self.rang:02d}-{etape}.png", full_page=True)


def aller(page: Page, chemin: str) -> None:
    page.goto(f"{ADRESSE}{chemin}", wait_until="networkidle")


def se_connecter(page: Page, telephone: str, retour: str) -> None:
    aller(page, f"/connexion?retour={retour}")
    page.get_by_label("Numéro de téléphone").fill(telephone)
    page.get_by_label("Mot de passe").fill(MOT_DE_PASSE)
    page.get_by_role("button", name="Se connecter").click()
    page.wait_for_url(f"**{retour}")


def ligne(page: Page, texte: str, choix: str = "li"):  # type: ignore[no-untyped-def]
    return page.locator(choix).filter(has_text=texte)


def fabriquer_diplome(controle: Controle) -> bytes:
    page = controle.page(1000)
    page.set_content(DIPLOME)
    image = page.screenshot()
    page.context.close()
    return image


def envoyer_diplome(page: Page, diplome: bytes) -> None:
    page.get_by_label("Ajouter une photo").set_input_files(
        {"name": "diplome.png", "mimeType": "image/png", "buffer": diplome}
    )
    expect(page.get_by_alt_text("Photo 1 de votre diplôme")).to_be_visible()
    page.get_by_role("checkbox", name="J'ai lu").check()


def ouvrir_demande(page: Page, nom: str, statut: str = "À vérifier") -> None:
    aller(page, "/equipe")
    page.get_by_role("button", name=statut, exact=True).click()
    page.get_by_role("link", name=f"Ouvrir la demande de {nom}").click()
    page.wait_for_url("**/equipe/demandes/**")


def remplir_annonce(page: Page, type_: str, titre: str, choisir: bool = True) -> None:
    if choisir:
        page.get_by_label("Type d'annonce").select_option(type_)
    page.get_by_label("Titre").fill(titre)
    page.get_by_label("Employeur" if type_ == "emploi" else "Organisateur").fill("Clinique d'essai")
    page.get_by_label("Lieu", exact=True).fill("Bamako")
    page.get_by_label("Dernier jour").fill(f"{datetime.now(UTC) + timedelta(days=20):%Y-%m-%d}")
    page.get_by_label("Description").fill("Annonce fictive, écrite par le parcours de contrôle.")
    page.get_by_label("Comment répondre").fill("70 00 00 00")
    if type_ == "formation":
        page.get_by_label("Thème").select_option("soins")
        page.get_by_label("Ville").fill("Bamako")
        page.get_by_label("Début").fill(f"{debut_formation():%Y-%m-%d}")
        expect(page.get_by_label("La montrer à tout le monde")).to_be_checked()
        page.get_by_label("Recevoir les inscriptions sur ce site").check()


def debut_formation() -> datetime:
    return datetime.now(UTC) + timedelta(days=30)


def ouvrir_photo(page: Page) -> None:
    page.get_by_role("button", name="Voir le diplôme").click()
    photo = page.get_by_alt_text("Diplôme, photo 1")
    expect(photo).to_be_visible()
    if not photo.evaluate("async i => { await i.decode(); return i.naturalWidth > 100 }"):
        raise AssertionError("la photo du diplôme ne s'affiche pas")


def creer_compte(page: Page, nom: str, mot_de_passe: str, retour: str) -> None:
    page.get_by_label("Prénom et nom").fill(nom)
    page.get_by_label("Numéro de téléphone").fill(f"6{random.randint(0, 9_999_999):07d}")
    page.get_by_label("Mot de passe").fill(mot_de_passe)
    page.get_by_role("checkbox").check()
    page.get_by_role("button", name="Créer mon compte").click()
    page.wait_for_url(f"**{retour}")


def verifier_identifiant(controle: Controle, lien: str, nom: str) -> None:
    """Le code de la carte ouvre une page qui répond seule ; un autre nom n'apprend rien."""
    controle.etape = "verifier"
    passant = controle.page()
    passant.goto(lien, wait_until="networkidle")
    expect(passant.get_by_role("heading", name="Oui, il est valable")).to_be_visible()
    expect(passant.get_by_role("status").get_by_text(nom)).to_be_visible()
    controle.verifier(passant, "verifier")
    passant.get_by_label("Prénom et nom").fill("Quelqu'un d'autre")
    passant.get_by_role("button", name="Vérifier").click()
    expect(passant.get_by_text("Nous ne pouvons pas le confirmer")).to_be_visible()
    passant.context.close()


def employeur(controle: Controle, gestion: Page) -> None:
    controle.etape = "employeurs"
    clinique = controle.page()
    aller(clinique, "/employeurs")
    controle.verifier(clinique, "employeurs")
    clinique.get_by_role("link", name="Créer mon compte").click()
    creer_compte(clinique, "Clinique Essai", "clinique-2026", "/employeurs")
    offre = f"Sage-femme de garde {random.randint(1000, 9999)}"
    remplir_annonce(clinique, "emploi", offre, choisir=False)
    controle.verifier(clinique, "employeurs-offre")
    clinique.get_by_role("button", name="Envoyer à l'équipe").click()
    expect(clinique.get_by_text("L'équipe la relit")).to_be_visible()
    aller(gestion, "/equipe/annonces")
    fiche = ligne(gestion, offre, "article")
    expect(fiche.get_by_text("employeur, sans diplôme vérifié")).to_be_visible()
    fiche.get_by_role("button", name="Publier").click()
    expect(gestion.get_by_text(f"« {offre} » : en ligne.")).to_be_visible()
    aller(clinique, "/employeurs")
    clinique.get_by_role("button", name="Le poste est pourvu").click()
    expect(clinique.get_by_text("ne se voit plus")).to_be_visible()
    clinique.context.close()


def catalogue_public(controle: Controle, titre: str) -> None:
    """Sans compte : les filtres, l'adresse qui garde les choix, la fiche."""
    for largeur, ecran in ((390, "telephone"), (1280, "ordinateur")):
        controle.etape = f"formations-{ecran}"
        passant = controle.page(largeur)
        aller(passant, "/formations")
        lien = passant.get_by_role("link", name=titre)
        expect(lien).to_be_visible()
        controle.verifier(passant, f"formations-{ecran}")
        passant.get_by_label("Prix").select_option("gratuit")
        expect(lien).to_have_count(0)
        passant.get_by_role("button", name="Tout voir").click()
        passant.get_by_label("Prix").select_option("payant")
        passant.get_by_label("Ville").select_option("bamako")
        passant.get_by_label("Thème").select_option("soins")
        passant.get_by_label("Métier").select_option("medecin")
        passant.get_by_role("button", name="Ouvert (").click()
        mois = passant.get_by_role("group", name="Mois de début").get_by_role("button")
        rang = (debut_formation().month - datetime.now(UTC).month) % 12
        mois.nth(rang).click()
        expect(mois.nth(rang)).to_have_attribute("aria-pressed", "true")
        expect(lien).to_be_visible()
        passant.goto(passant.url, wait_until="networkidle")  # l'adresse garde les choix
        expect(passant.get_by_label("Ville")).to_have_value("bamako")
        controle.verifier(passant, f"formations-filtrees-{ecran}")
        passant.get_by_role("button", name="Terminé (").click()
        expect(lien).to_have_count(0)
        passant.get_by_role("button", name="Tout voir").click()
        lien.click()
        expect(passant.get_by_role("heading", name=titre)).to_be_visible()
        expect(passant.get_by_text("70 00 00 00")).to_be_visible()
        controle.verifier(passant, f"formation-{ecran}")
        passant.get_by_label("Prénom et nom").fill("Moussa Essai")
        passant.get_by_label("Numéro de téléphone").fill(f"70 11 00 {largeur % 90 + 10}")
        passant.get_by_role("checkbox", name="J'accepte que mon nom").check()
        passant.get_by_role("button", name="Demander ma place").click()
        expect(passant.get_by_text("L'organisateur vous rappelle")).to_be_visible()
        passant.context.close()


def parcours(controle: Controle) -> None:
    nom = f"Awa Diallo {random.choice('ABCDEFGHIJ')}{random.choice('abcdefghij')}eta"
    diplome = fabriquer_diplome(controle)

    controle.etape = "reglages"
    gestion = controle.page(1100)
    se_connecter(gestion, GESTION, "/equipe/reglages")
    gestion.get_by_label("Responsable des données").fill("Yasal Santé (essai)")
    gestion.get_by_label("Son contact").fill("70 00 00 40")
    gestion.get_by_label("Lien d'invitation").fill("https://t.me/+EssaiProfessionnels")
    if not gestion.get_by_label("Recevoir des diplômes").is_checked():
        gestion.get_by_label("Recevoir des diplômes").check()
        gestion.get_by_label("La déclaration à l'APDP est faite").check()
    if not gestion.get_by_label("Laisser un employeur").is_checked():
        gestion.get_by_label("Laisser un employeur").check()
        gestion.get_by_label("nous pouvons relayer").check()
    if gestion.get_by_role("button", name="Partir du modèle").count():
        gestion.get_by_role("button", name="Partir du modèle").click()
    controle.verifier(gestion, "equipe-reglages")
    gestion.get_by_role("button", name="Enregistrer").click()
    expect(gestion.get_by_text("Réglages enregistrés")).to_be_visible()
    # La gestion ne voit pas les diplômes : l'onglet n'existe pas, l'écran mène aux annonces.
    expect(gestion.get_by_role("link", name="Diplômes")).to_have_count(0)
    aller(gestion, "/equipe")
    gestion.wait_for_url("**/equipe/annonces")

    controle.etape = "inscription"
    awa = controle.page()
    aller(awa, "/")
    controle.verifier(awa, "accueil")
    aller(awa, "/confidentialite")
    expect(awa.get_by_text("Yasal Santé (essai)")).to_be_visible()
    controle.verifier(awa, "confidentialite")
    aller(awa, "/bienvenue")
    controle.verifier(awa, "bienvenue")
    aller(awa, "/")
    awa.get_by_role("link", name="Créer mon compte").first.click()
    creer_compte(awa, nom, "infirmiere-2026", "/demande")

    controle.etape = "demande"
    awa.get_by_label("Métier", exact=True).select_option("infirmier")
    awa.get_by_label("Lieu de travail").fill("Hôpital d'essai")
    awa.get_by_label("Ville").fill("Bamako")
    awa.get_by_label("Me prévenir des offres d'emploi").check()
    envoyer_diplome(awa, diplome)
    controle.verifier(awa, "demande")
    awa.get_by_role("button", name="Envoyer ma demande").click()
    expect(awa.get_by_text("Votre demande est envoyée")).to_be_visible()
    controle.verifier(awa, "espace-en-attente")

    controle.etape = "verification"
    moderatrice = controle.page()
    se_connecter(moderatrice, MODERATRICE, "/equipe")
    expect(moderatrice.get_by_role("link", name=f"Ouvrir la demande de {nom}")).to_be_visible()
    controle.verifier(moderatrice, "equipe-demandes")
    ouvrir_demande(moderatrice, nom)
    ouvrir_photo(moderatrice)
    controle.verifier(moderatrice, "equipe-demande")
    moderatrice.get_by_role("button", name="Refuser").click()
    moderatrice.get_by_label("Pourquoi").fill("La photo est floue")
    moderatrice.get_by_role("button", name="Refuser la demande").click()
    expect(moderatrice.get_by_text("Demande refusée")).to_be_visible()

    controle.etape = "second-envoi"
    aller(awa, "/espace")
    expect(awa.get_by_text("La photo est floue")).to_be_visible()
    awa.get_by_role("link", name="Envoyer une nouvelle demande").click()
    awa.wait_for_url("**/demande")
    expect(awa.get_by_label("Lieu de travail")).to_have_value("Hôpital d'essai")
    envoyer_diplome(awa, diplome)
    awa.get_by_role("button", name="Envoyer ma demande").click()
    expect(awa.get_by_text("Votre demande est envoyée")).to_be_visible()
    ouvrir_demande(moderatrice, nom)
    expect(moderatrice.get_by_text("Décisions passées")).to_be_visible()
    valider = moderatrice.get_by_role("button", name="Valider ce diplôme")
    expect(valider).to_be_disabled()  # la photo du second envoi n'a pas été ouverte
    controle.verifier(moderatrice, "equipe-demande-avant-ouverture")
    ouvrir_photo(moderatrice)
    valider.click()
    expect(moderatrice.get_by_text("son espace est ouvert")).to_be_visible()

    controle.etape = "annonces"
    gestion.get_by_role("button", name="Nouvelle annonce").click()
    offre = f"Infirmière de nuit {random.randint(1000, 9999)}"
    remplir_annonce(gestion, "emploi", offre)
    gestion.get_by_label("Infirmier, infirmière").check()
    controle.verifier(gestion, "equipe-annonce")
    gestion.get_by_role("button", name="Publier l'annonce").click()
    expect(gestion.get_by_text("Annonce publiée")).to_be_visible()
    aller(awa, "/espace")
    expect(awa.get_by_role("link", name="Groupe Telegram")).to_be_visible()
    controle.verifier(awa, "espace")
    awa.get_by_role("button", name="Montrer ma carte").click()
    expect(awa.get_by_alt_text("Code à scanner")).to_be_visible()
    awa.get_by_role("button", name="Je cherche un poste").click()
    awa.get_by_role("button", name="J'accepte, je cherche un poste").click()
    expect(awa.get_by_text("L'équipe peut vous appeler")).to_be_visible()
    controle.verifier(awa, "espace-carte")
    numero = awa.locator(".pro .numero").inner_text()
    verifier_identifiant(controle, f"{ADRESSE}/verifier#numero={numero}&nom={quote(nom)}", nom)
    controle.etape = "annonces"
    awa.get_by_role("link", name="Offres d'emploi").click()
    expect(awa.get_by_role("heading", name=offre)).to_be_visible()
    awa.get_by_role("button", name="Garder", exact=True).first.click()
    controle.verifier(awa, "annonces")
    awa.get_by_role("button", name="Gardées").click()
    expect(awa.get_by_role("button", name="Gardée", exact=True)).to_be_visible()
    awa.get_by_role("link", name="Proposer une annonce").click()
    awa.wait_for_url("**/proposer")
    soins = f"Soins des plaies {random.randint(1000, 9999)}"
    remplir_annonce(awa, "formation", soins)
    awa.get_by_label("Coût en FCFA").fill("15000")
    awa.get_by_role("button", name="Envoyer à l'équipe").click()
    expect(awa.get_by_text("L'équipe la relit")).to_be_visible()
    controle.verifier(awa, "proposer")
    aller(gestion, "/equipe/annonces")
    controle.verifier(gestion, "equipe-annonces")
    fiche = ligne(gestion, soins, "article")
    fiche.get_by_role("button", name="Refuser").click()
    gestion.get_by_label("Pourquoi").fill("Précisez le programme")
    gestion.get_by_role("button", name="Refuser l'annonce").click()
    aller(awa, "/proposer")
    expect(awa.get_by_text("Précisez le programme")).to_be_visible()
    awa.get_by_role("button", name=f"Corriger « {soins} »").click()
    awa.get_by_label("Description").fill("Programme : pansements simples, puis complexes.")
    awa.get_by_role("button", name="Corriger et renvoyer", exact=True).click()
    expect(awa.get_by_text("Annonce corrigée et renvoyée")).to_be_visible()
    aller(gestion, "/equipe/annonces")
    fiche.get_by_role("button", name="Publier").click()
    expect(gestion.get_by_text(f"« {soins} » : en ligne.")).to_be_visible()
    aller(awa, "/annonces?type=emploi")
    awa.get_by_role("button", name="Formations", exact=True).click()
    expect(awa.get_by_role("heading", name=soins)).to_be_visible()
    catalogue_public(controle, soins)
    controle.etape = "inscrits"
    aller(awa, "/proposer")
    awa.get_by_role("button", name="Voir les 2 inscrits").click()
    expect(awa.get_by_text("Moussa Essai").first).to_be_visible()
    aller(gestion, "/equipe/annonces")
    gestion.get_by_label("Chercher").fill(soins)
    gestion.get_by_label("Chercher").press("Enter")
    expect(gestion.locator("article")).to_have_count(1)
    fiche.get_by_role("button", name="Mettre en avant").click()
    fiche.get_by_label("En tête du catalogue").fill(
        f"{datetime.now(UTC) + timedelta(days=7):%Y-%m-%d}"
    )
    fiche.get_by_role("button", name="Mettre en avant").click()
    expect(gestion.get_by_text("est en tête du catalogue")).to_be_visible()
    controle.verifier(gestion, "equipe-annonces-filtrees")
    aller(awa, "/formations")
    expect(awa.get_by_text("Annonce payée").first).to_be_visible()
    employeur(controle, gestion)

    controle.etape = "canal"
    aller(moderatrice, "/equipe/canal")
    bienvenue = f"Bienvenue à toutes et à tous ({random.randint(1000, 9999)})."
    moderatrice.get_by_label("Écrire au nom de l'équipe").fill(bienvenue)
    moderatrice.get_by_role("button", name="Envoyer").click()
    expect(ligne(moderatrice, bienvenue)).to_be_visible()
    aller(awa, "/canal")
    awa.get_by_label("Votre message").fill("Qui connaît une bonne formation sur les plaies ?")
    awa.get_by_role("button", name="Envoyer").click()
    expect(awa.locator("li").filter(has_text=nom).first).to_be_visible()
    # Répondre range la réponse sous le message, et la discussion remonte.
    ligne(awa, bienvenue).get_by_role("button", name="Répondre").click()
    awa.get_by_label("Votre réponse").fill("Merci, contente d'être ici.")
    awa.get_by_role("button", name="Répondre").and_(awa.locator("[type=submit]")).click()
    reponses = ligne(awa, bienvenue).get_by_role("list", name="Réponses")
    expect(reponses.get_by_text("contente d'être ici")).to_be_visible()
    awa.get_by_label("Votre message").fill("Quel antiseptique avez-vous en stock ?")
    awa.get_by_label("Sujet").fill("Matériel")
    awa.get_by_label("Pour qui").select_option("infirmier")
    awa.get_by_role("button", name="Envoyer").click()
    awa.get_by_label("Salon").select_option("infirmier")
    expect(ligne(awa, "Quel antiseptique")).to_be_visible()
    expect(ligne(awa, bienvenue)).to_have_count(0)
    awa.get_by_label("Salon").select_option("")
    ligne(awa, bienvenue).get_by_role("button", name="Signaler").first.click()
    awa.get_by_role("button", name="Oui").click()
    expect(awa.get_by_text("Les modérateurs sont prévenus")).to_be_visible()
    controle.verifier(awa, "canal")
    aller(moderatrice, "/equipe/canal")
    controle.verifier(moderatrice, "equipe-canal")
    signales = moderatrice.get_by_role("region", name="Messages signalés")
    ligne(signales, bienvenue).get_by_role("button", name="Le garder").click()
    expect(moderatrice.get_by_text("Message gardé")).to_be_visible()

    groupes_anonymes(controle, awa, moderatrice, nom)

    controle.etape = "nouveau-diplome"
    aller(awa, "/espace")
    awa.get_by_role("link", name="Changer de métier ou de nom").click()
    awa.wait_for_url("**/demande")
    awa.get_by_label("Métier", exact=True).select_option("sage_femme")
    envoyer_diplome(awa, diplome)
    controle.verifier(awa, "nouveau-diplome")
    awa.get_by_role("button", name="Envoyer ma demande").click()
    expect(awa.get_by_text("est en cours de vérification")).to_be_visible()
    ouvrir_demande(moderatrice, nom)
    expect(moderatrice.get_by_role("button", name="Valider ce nouveau diplôme")).to_be_disabled()
    ouvrir_photo(moderatrice)
    controle.verifier(moderatrice, "equipe-nouveau-diplome")
    moderatrice.get_by_role("button", name="Valider ce nouveau diplôme").click()
    expect(moderatrice.get_by_text("la fiche est à jour")).to_be_visible()

    controle.etape = "chiffres"
    aller(gestion, "/equipe/chiffres")
    expect(gestion.get_by_role("heading", name="Ils cherchent un poste")).to_be_visible()
    expect(gestion.get_by_text(nom)).to_be_visible()
    controle.verifier(gestion, "equipe-chiffres")

    controle.etape = "suspension"
    ouvrir_demande(moderatrice, nom, "Vérifié")
    moderatrice.get_by_role("button", name="Suspendre l'accès").click()
    moderatrice.get_by_label("Pourquoi").fill("Vérification auprès de l'école")
    moderatrice.get_by_role("button", name="Suspendre l'accès").click()
    expect(moderatrice.get_by_text("Accès suspendu")).to_be_visible()
    aller(awa, "/espace")
    expect(awa.get_by_text("Votre accès est suspendu")).to_be_visible()
    expect(awa.get_by_role("link", name="Canal privé")).to_have_count(0)
    moderatrice.get_by_role("button", name="Rétablir l'accès").click()
    expect(moderatrice.get_by_text("son espace est ouvert")).to_be_visible()

    controle.etape = "journal"
    aller(gestion, "/equipe/journal")
    controle.verifier(gestion, "equipe-journal")
    gestion.get_by_label("Seulement les diplômes ouverts").check()
    expect(ligne(gestion, nom, "tbody tr").first).to_be_visible()

    controle.etape = "equipe-membres"
    aller(gestion, "/equipe/membres")
    gestion.get_by_label("Son numéro de téléphone").fill(MODERATRICE)
    gestion.get_by_role("button", name="Donner ce rôle").click()
    expect(gestion.get_by_text("fait partie de l'équipe")).to_be_visible()
    controle.verifier(gestion, "equipe-membres")

    controle.etape = "compte"
    aller(awa, "/compte")
    controle.verifier(awa, "compte")
    awa.get_by_role("button", name="Effacer mes données").click()
    awa.get_by_role("button", name="Effacer définitivement").click()
    expect(awa.get_by_text("sont effacé")).to_be_visible()
    aller(awa, "/espace")
    expect(awa.get_by_text("Faites vérifier votre diplôme")).to_be_visible()
    aller(awa, "/equipe")
    expect(awa.get_by_text("Ce compte n'a pas accès")).to_be_visible()


def groupes_anonymes(controle: Controle, awa: Page, moderatrice: Page, nom: str) -> None:
    """La modératrice ouvre un groupe ; l'infirmière y écrit sans son nom ; un message signalé se
    cache ; son auteur est exclu sans être nommé, puis l'exclusion est levée."""
    controle.etape = "groupes"
    groupe = f"Entraide {random.randint(1000, 9999)}"
    aller(moderatrice, "/equipe/groupes")
    moderatrice.get_by_label("Nom", exact=True).fill(groupe)
    moderatrice.get_by_role("button", name="Ouvrir", exact=True).click()
    expect(moderatrice.get_by_text(f"« {groupe} » est ouvert.")).to_be_visible()
    aller(awa, "/espace")
    awa.get_by_role("link", name="Groupes anonymes").click()
    expect(awa.get_by_role("link", name=groupe)).to_be_visible()
    awa.get_by_text("Ce que « anonyme » veut dire ici").click()
    controle.verifier(awa, "groupes")
    awa.get_by_role("link", name=groupe).click()
    awa.wait_for_url("**/groupes/**")
    publier = awa.get_by_role("button", name="Publier sans mon nom")
    awa.get_by_label("Votre question en quelques mots").fill("Tenir la nuit")
    awa.get_by_label("Votre message").fill("Comment récupérez-vous après une garde ?")
    awa.get_by_role("checkbox", name="Mon message ne parle d'aucun patient").check()
    publier.click()
    discussion = ligne(awa, "Tenir la nuit", ".fil > li")
    expect(discussion.get_by_text("Membre 1, qui pose la question (vous)")).to_be_visible()
    if nom in awa.locator("main").inner_text():
        raise AssertionError("le nom de l'auteur paraît dans le groupe")
    controle.verifier(awa, "groupe")
    aller(moderatrice, "/equipe/groupes")
    ligne(moderatrice, groupe, ".ligne").get_by_role("button", name="Lire").click()
    lecture = moderatrice.get_by_role("region", name=f"Groupe {groupe}")
    question = ligne(lecture, "Tenir la nuit", ".fil > li")
    question.get_by_role("button", name="Répondre").click()
    question.get_by_label("Votre réponse").fill("Merci d'ouvrir la discussion.")
    question.get_by_role("button", name="Envoyer la réponse").click()
    expect(question.get_by_text("Merci d'ouvrir la discussion.")).to_be_visible()
    awa.reload(wait_until="networkidle")
    reponse = discussion.get_by_role("list", name="Réponses").locator("li")
    reponse.get_by_role("button", name="Signaler").click()
    reponse.get_by_label("Pourquoi le signaler").select_option("patient")
    reponse.get_by_role("button", name="Envoyer aux modérateurs").click()
    expect(reponse.get_by_text("Message caché")).to_be_visible()
    aller(moderatrice, "/equipe/groupes")
    controle.verifier(moderatrice, "equipe-groupes")
    signales = moderatrice.get_by_role("region", name="Messages signalés")
    ligne(signales, "Merci d'ouvrir").get_by_role("button", name="Le garder").click()
    expect(moderatrice.get_by_text("Message gardé")).to_be_visible()
    ligne(moderatrice, groupe, ".ligne").get_by_role("button", name="Lire").click()
    question.get_by_role("button", name="Exclure l'auteur").click()
    question.get_by_label("Motif").fill("Essai du parcours")
    controle.verifier(moderatrice, "equipe-groupes-exclure")
    question.get_by_role("button", name="Exclure et retirer le message").click()
    expect(moderatrice.get_by_text("Message retiré et auteur exclu")).to_be_visible()
    if nom in moderatrice.locator("main").inner_text():
        raise AssertionError("la modératrice voit le nom de l'auteur")
    aller(awa, "/groupes")
    expect(awa.get_by_text("Un modérateur vous a exclu des groupes")).to_be_visible()
    controle.verifier(awa, "groupes-exclu")
    aller(moderatrice, "/equipe/groupes")
    exclusion = ligne(moderatrice, "Essai du parcours", ".ligne").first
    exclusion.get_by_role("button", name="Lever l'exclusion").click()
    expect(moderatrice.get_by_text("Exclusion levée")).to_be_visible()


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
    print("Parcours des Professionnels :", "défauts" if controle.erreurs else "tout va bien")
    return 1 if controle.erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
