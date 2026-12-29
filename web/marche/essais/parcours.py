"""Parcours de contrôle du marché, dans un vrai navigateur : une vendeuse crée son compte, demande
sa boutique, ajoute deux produits avec leur photo, dont un par tailles, se voit refuser un médicament
et importe un tableau ; l'équipe ouvre la boutique, relit ses produits et reprend le catalogue de
Bibou ; un client sans compte cherche, signale un produit, commande à deux boutiques (l'une livre,
l'autre non) et suit sa commande ; la vendeuse retire un produit qui manque, livre, puis lit ses
ventes ; le client la note ; l'équipe retrouve la commande ; la
mini-app Telegram s'ouvre avec des données signées. Chaque écran passe les règles WCAG 2.1 A et AA
d'axe-core (défauts graves et critiques), n'écrit aucune erreur dans la console et tient sur un
téléphone et sur un ordinateur.

Les services Comptes, Boutique (catalogue de démonstration) et Marché, l'interface et un compte
« marche:admin » doivent exister (voir .github/workflows/ci.yml).

    python essais/parcours.py        # MARCHE_ADRESSE=http://localhost:3005 par défaut
"""

import hashlib
import hmac
import json
import os
import random
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote, urlencode

from playwright.sync_api import Browser, Page, expect, sync_playwright

ADRESSE = os.environ.get("MARCHE_ADRESSE", "http://localhost:3005")
EQUIPE = os.environ.get("MARCHE_EQUIPE_TELEPHONE", "70 00 00 30")
MOT_DE_PASSE = os.environ.get("MARCHE_MOT_DE_PASSE", "marche-equipe-2026")
CAPTURES = os.environ.get("MARCHE_CAPTURES")  # dossier où garder une image de chaque écran
JETON_BOT = os.environ.get("COMPTES_TELEGRAM_JETON", "")  # sans bot, la mini-app n'est pas essayée
WEB = Path(__file__).resolve().parents[2]
AXE = (WEB / "marche" / "node_modules" / "axe-core" / "axe.min.js").read_text()
PHOTO = str(WEB / "charte" / "public" / "marque" / "yasal-sante-icone.png")
REGLES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]
# 401 : session absente avant connexion. NUXT_E5002 : manifeste interrompu par la navigation.
IGNORES = ("401", "NUXT_E5002")
SUITE = f"{random.randrange(10**6):06d}"  # le parcours se rejoue sur la même base
BOUTIQUE = f"Pharmacie du Fleuve {SUITE}"
PRODUIT = f"Pansements {SUITE}"
BLOUSE = f"Blouse {SUITE}"
TABLEAU = (
    "nom;prix;stock;rayon;description\r\n"
    f"Savon doux {SUITE};700;;Hygiène;\r\n"
    f"Biberon {SUITE};2 250 F;4;Bébé;\r\n"
    "Paracétamol 500;300;10;Premiers soins;\r\n"
)


class Controle:
    def __init__(self, navigateur: Browser) -> None:
        self.navigateur = navigateur
        self.erreurs: list[str] = []
        self.etape = ""
        self.attendues: tuple[str, ...] = ()  # refus voulus : le navigateur les écrit aussi
        self.rang = 0

    def page(self, largeur: int = 390) -> Page:
        contexte = self.navigateur.new_context(
            viewport={"width": largeur, "height": 844},
            locale="fr-FR",
            timezone_id="Africa/Bamako",
            geolocation={"latitude": 12.6, "longitude": -7.98},
            permissions=["geolocation"],
        )
        contexte.on("console", lambda m: self.noter(m.text) if m.type == "error" else None)
        page = contexte.new_page()
        page.on("pageerror", lambda e: self.noter(f"exception : {e}"))
        return page

    def noter(self, texte: str) -> None:
        if not any(i in texte for i in IGNORES + self.attendues):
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


def remplir_produit(page: Page, nom: str, prix: str) -> None:
    page.get_by_role("button", name="Ajouter un produit").click()
    page.get_by_label("Nom du produit").fill(nom)
    page.get_by_label("Rayon").select_option("premiers-soins")
    page.get_by_label("Prix (F)").fill(prix)
    page.get_by_label("Stock").fill("5")


def ouvrir_boutique(c: Controle, page: Page) -> None:
    aller(page, "/inscription?retour=/vendeur")
    c.verifier(page, "inscription")
    page.get_by_label("Prénom et nom").fill("Awa Vendeuse")
    page.get_by_label("Numéro de téléphone").fill(f"76{SUITE}")
    page.get_by_label("Mot de passe").fill("vendeuse-2026")
    page.get_by_role("checkbox").check()
    page.get_by_role("button", name="Créer mon compte").click()
    page.wait_for_url("**/vendeur")
    page.get_by_label("Nom de la boutique").fill(BOUTIQUE)
    page.get_by_label("Type").select_option("pharmacie")
    page.get_by_label("Quartier, ville").fill("Kalaban Coura, Bamako")
    page.get_by_label("Ouvre à").fill("00:00")
    page.get_by_label("Ferme à").fill("23:59")
    for rang, (zone, prix) in enumerate((("Rive droite", "500"), ("Rive gauche", "1500")), 1):
        page.get_by_role("button", name="Ajouter une zone").click()
        page.get_by_label(f"Zone {rang}", exact=True).fill(zone)
        page.get_by_label(f"Prix de la zone {rang}").fill(prix)
    page.get_by_role("button", name=re.compile("noter sa position")).click()
    expect(page.get_by_text("Position notée")).to_be_visible()
    page.get_by_label("Livré en").fill("25 min")
    page.get_by_label(re.compile("règles de vente")).check()
    c.verifier(page, "demande-de-boutique")
    page.get_by_role("button", name="Envoyer ma demande").click()
    expect(page.get_by_text("L'équipe regarde votre demande")).to_be_visible()

    c.etape, c.attendues = "médicament refusé", ("422",)
    remplir_produit(page, "Doliprane 1000", "500")
    page.get_by_role("button", name="Enregistrer").click()
    expect(page.get_by_text("Les médicaments ne se vendent pas en ligne").first).to_be_visible()
    page.get_by_role("button", name="Fermer").click()
    c.attendues = ()

    remplir_produit(page, PRODUIT, "1500")
    page.locator("form input[type=file]").set_input_files(PHOTO)
    c.verifier(page, "ajout-de-produit")
    page.get_by_role("button", name="Enregistrer").click()
    expect(page.get_by_text(f"{PRODUIT} : enregistré.")).to_be_visible()
    expect(page.get_by_text("En attente de relecture")).to_be_visible()
    page.get_by_role("button", name="Ajouter un produit").click()
    page.get_by_label("Nom du produit").fill(BLOUSE)
    page.get_by_label("Rayon").select_option("tenues")
    for rang, taille in enumerate(("Taille M", "Taille L"), 1):
        page.get_by_role("button", name="Ajouter une taille").click()
        page.get_by_label(f"Taille ou couleur {rang}", exact=True).fill(taille)
        page.get_by_label(f"Prix {rang} (F)").fill("9000")
        page.get_by_label(f"Stock {rang}").fill("2")
    page.locator("form input[type=file]").set_input_files(PHOTO)
    c.verifier(page, "produit-par-tailles")
    page.get_by_role("button", name="Enregistrer").click()
    expect(page.get_by_text(f"{BLOUSE} : enregistré.")).to_be_visible()
    expect(page.locator("ul.produits img")).to_have_count(2)
    page.locator("input[type=file][accept*=csv]").set_input_files(
        {"name": "produits.csv", "mimeType": "text/csv", "buffer": TABLEAU.encode()}
    )
    expect(page.get_by_text("2 produits en plus")).to_be_visible()
    expect(page.get_by_text("Ligne 4 : un médicament")).to_be_visible()
    c.verifier(page, "mes-produits")


def equipe(c: Controle, page: Page) -> None:
    aller(page, "/connexion?retour=/equipe")
    c.verifier(page, "connexion")
    page.get_by_label("Numéro de téléphone").fill(EQUIPE)
    page.get_by_label("Mot de passe").fill(MOT_DE_PASSE)
    page.get_by_role("button", name="Se connecter").click()
    page.wait_for_url("**/equipe")
    fiche = page.locator("li", has=page.get_by_role("heading", name=re.compile(BOUTIQUE)))
    fiche.get_by_text("Ce que nous avons vérifié").click()
    fiche.get_by_label("Numéro RCCM").fill("MA.BKO.2026.B.1234")
    fiche.get_by_label("Visite le").fill("2026-12-20")
    c.verifier(page, "equipe-verification")
    fiche.get_by_role("button", name="Enregistrer la vérification").click()
    expect(fiche.get_by_text("visite du 20 décembre 2026")).to_be_visible()
    fiche.get_by_label(re.compile("Boutique vérifiée")).check()
    fiche.get_by_role("button", name="Ouvrir", exact=True).click()
    expect(page.get_by_text(f"{BOUTIQUE} : ouverte.")).to_be_visible()
    page.get_by_role("button", name=re.compile("^Produits")).click()
    c.verifier(page, "equipe-produits")
    for nom in (PRODUIT, BLOUSE):
        produit = page.locator("li", has=page.get_by_text(nom, exact=True))
        produit.get_by_role("button", name="Accepter").click()
        expect(page.get_by_text(f"{nom} peut se vendre.")).to_be_visible()
    page.get_by_role("button", name=re.compile("^Boutiques")).click()

    page.get_by_role("button", name="Relire le catalogue de Bibou").click()
    expect(page.get_by_text(re.compile(r"Bibou : [1-9]\d* articles repris"))).to_be_visible()
    # L'équipe donne à Bibou son numéro, puis l'ouvre.
    bibou = page.locator("li", has=page.get_by_role("heading", name=re.compile("^Bibou")))
    bibou.get_by_role("link", name="Ouvrir son espace vendeur").click()
    page.get_by_role("button", name="Ma boutique", exact=True).click()
    page.get_by_label("Téléphone de la boutique").fill("70 00 00 01")
    page.get_by_role("button", name="Enregistrer").click()
    expect(page.get_by_text("Fiche enregistrée.")).to_be_visible()
    aller(page, "/equipe")
    c.verifier(page, "equipe")
    bibou.get_by_role("button", name=re.compile("^(Ouvrir|Enregistrer)$")).click()
    expect(page.get_by_text("Bibou : ouverte.")).to_be_visible()


def commander(c: Controle, page: Page) -> str:
    aller(page, "/")
    expect(page.get_by_role("heading", name="Que cherchez-vous ?")).to_be_visible()
    page.get_by_role("button", name="Voir ce qui est près de moi").click()
    expect(page.get_by_role("heading", name="Boutiques près de vous")).to_be_visible()
    c.verifier(page, "accueil")
    aller(page, "/recherche?q=paracetamol")
    expect(page.get_by_text("Les médicaments ne se vendent pas en ligne")).to_be_visible()
    aller(page, "/recherche?q=pansmant")
    expect(page.get_by_text("Voici ce qui s'en approche")).to_be_visible()
    page.locator("summary", has_text="Filtrer").click()
    page.get_by_label("Boutiques ouvertes").check()
    page.get_by_label("Prix jusqu'à (F)").fill("2000")
    page.get_by_role("button", name="Voir les produits").click()
    page.wait_for_url(re.compile("prix_max=2000"))
    expect(page.get_by_role("link", name=PRODUIT, exact=True)).to_be_visible()
    c.verifier(page, "filtres")
    page.get_by_label("Rechercher un produit").fill(PRODUIT)
    page.get_by_label("Rechercher un produit").press("Enter")
    page.wait_for_url("**/recherche?q=*")
    page.get_by_role("button", name=f"Ajouter au panier : {PRODUIT}").click()
    expect(page.get_by_text("ajouté au panier")).to_be_visible()
    c.verifier(page, "recherche")
    page.get_by_role("link", name=PRODUIT, exact=True).click()
    expect(page.get_by_role("heading", name=PRODUIT, level=1, exact=True)).to_be_visible()
    page.get_by_role("button", name="Un de plus").click()
    page.get_by_role("button", name="Ajouter au panier", exact=True).click()
    page.get_by_text("Signaler ce produit").click()
    page.get_by_label("Qu'est-ce qui ne va pas ?").select_option("trompeur")
    c.verifier(page, "produit")
    page.get_by_role("button", name="Envoyer à l'équipe").click()
    expect(page.get_by_text("va regarder ce produit")).to_be_visible()
    page.get_by_role("button", name="Partager").click()
    fenetre = page.get_by_role("dialog", name="Partager")
    partage = fenetre.get_by_role("link", name="Envoyer sur WhatsApp").get_attribute("href") or ""
    assert partage.startswith("https://wa.me/?text=") and "produits" in partage
    expect(fenetre.get_by_role("button", name="Mettre en statut")).to_be_enabled()
    c.verifier(page, "partager un produit")
    fenetre.get_by_role("button", name="Fermer").click()
    page.get_by_role("link", name=BOUTIQUE).click()
    expect(page.get_by_text("Boutique vérifiée")).to_be_visible()
    c.verifier(page, "boutique")
    page.get_by_role("link", name=BLOUSE, exact=True).click()
    page.wait_for_url("**/produits/*")
    page.get_by_role("button", name="Taille M").click()
    page.get_by_role("button", name="Ajouter au panier", exact=True).click()
    expect(page.get_by_text("ajouté au panier")).to_be_visible()

    # Un article de Bibou, avec sa taille.
    aller(page, "/boutiques/bibou")
    page.get_by_role("link", name=re.compile("^Choisir")).first.click()
    page.wait_for_url("**/produits/*")
    page.get_by_role("button", name="Ajouter au panier", exact=True).click()
    expect(page.get_by_text("Choisissez d'abord")).to_be_visible()
    page.locator("fieldset button:not([disabled])").first.click()
    page.get_by_role("button", name="Ajouter au panier", exact=True).click()
    c.verifier(page, "produit-de-bibou")

    page.get_by_role("link", name="Voir le panier").click()
    # Bibou ne livre pas encore d'ici : on y va soi-même, l'autre boutique livre dans sa zone.
    expect(page.get_by_text("Cette boutique ne livre pas")).to_be_visible()
    expect(page.get_by_role("button", name="Commander", exact=True)).to_be_disabled()
    page.get_by_label("Bibou", exact=True).get_by_role("button", name="Aller chercher").click()
    page.get_by_label("Zone de livraison").select_option("Rive droite")
    page.get_by_label("Où livrer ?").fill("Kalaban Coura, rue 210, près de la mosquée")
    page.get_by_label("Votre nom").fill("Moussa Client")
    page.get_by_label("Votre numéro").fill("66 12 34 56")
    page.get_by_role("button", name="Moov Money").click()
    expect(page.get_by_role("button", name="Commander", exact=True)).to_be_enabled()
    c.verifier(page, "panier")
    page.get_by_role("button", name="Commander", exact=True).click()
    page.wait_for_url("**/suivi/*")
    expect(page.get_by_text("Votre commande est envoyée")).to_be_visible()
    c.verifier(page, "suivi")
    return page.url.split("/suivi/")[1].split("?")[0]


def preparer(c: Controle, page: Page, client: Page, reference: str) -> None:
    aller(page, "/vendeur")
    expect(page.get_by_role("heading", name=reference)).to_be_visible()
    c.verifier(page, "commandes-a-preparer")
    page.get_by_role("button", name="Un produit manque").click()
    page.get_by_role("button", name=f"Il manque : {BLOUSE}").click()
    expect(page.get_by_text(f"{BLOUSE} est retiré de {reference}")).to_be_visible()
    page.get_by_role("button", name="Marquer comme prête").click()
    expect(page.get_by_text(f"{reference} est prête")).to_be_visible()
    lien = page.get_by_role("link", name="Prévenir sur WhatsApp").get_attribute("href") or ""
    assert lien.startswith("https://wa.me/22366123456?text=") and "Il%20manque" in lien, lien
    page.get_by_role("button", name="Partie en livraison").click()
    expect(page.get_by_text(f"{reference} est en route")).to_be_visible()
    c.verifier(page, "commande-en-route")
    aller(client, f"/suivi/{reference}")
    sienne = client.get_by_label(BOUTIQUE, exact=True)
    expect(sienne.locator("[aria-current=step]")).to_have_text("En route")
    expect(sienne.get_by_text("Manquait : vous ne le payez pas")).to_be_visible()
    page.get_by_role("button", name="Remise au client").click()
    expect(page.get_by_text(f"{reference} est remise")).to_be_visible()
    page.get_by_role("button", name="Mes ventes").click()
    expect(page.get_by_text(re.compile(f"3 × {PRODUIT}"))).to_be_visible()
    c.verifier(page, "mes-ventes")
    with page.expect_download() as fichier:
        page.get_by_role("button", name="Télécharger pour Excel").click()
    assert PRODUIT in Path(fichier.value.path()).read_text("utf-8-sig")

    client.get_by_role("button", name="Actualiser").click()
    sienne.get_by_role("button", name="4 sur 5").click()
    expect(client.get_by_text("Merci ! Votre note aide")).to_be_visible()
    c.verifier(client, "suivi-servi")

    # Le client annule l'article de Bibou, pas encore préparé.
    part = client.get_by_label("Bibou", exact=True)
    part.get_by_role("button", name="Annuler").click()
    part.get_by_role("button", name="Oui, annuler").click()
    expect(part.get_by_text("Annulée par le client")).to_be_visible()
    aller(client, "/commandes")
    expect(client.get_by_text(reference)).to_be_visible()
    c.verifier(client, "mes-commandes")

    # Sans la clé du téléphone ni le compte, la commande ne s'ouvre pas.
    c.etape, c.attendues = "suivi par un autre", ("404",)
    autre = c.page()
    aller(autre, f"/suivi/{reference}")
    expect(autre.get_by_text("Elle s'ouvre sur le téléphone qui a commandé")).to_be_visible()
    c.attendues = ()


def suivre_l_activite(c: Controle, page: Page, reference: str) -> None:
    aller(page, "/equipe")
    page.get_by_role("button", name=re.compile("^Produits")).click()
    produit = page.locator("li", has=page.get_by_text(PRODUIT, exact=True))
    expect(produit.get_by_text("Signalé : Photo ou prix trompeur (1)")).to_be_visible()
    produit.get_by_role("button", name="Rien à reprocher").click()
    expect(page.get_by_text("signalement traité")).to_be_visible()
    page.get_by_role("button", name="Commandes et activité").click()
    page.get_by_label("Référence donnée par le client").fill(reference.lower())
    page.get_by_role("button", name="Chercher").click()
    expect(page.get_by_text("Moussa Client")).to_be_visible()
    expect(page.get_by_role("heading", name=BOUTIQUE)).to_be_visible()
    c.verifier(page, "equipe-activite")


def donnees_signees() -> str:
    champs = {
        "auth_date": str(int(time.time())),
        "query_id": f"essai{SUITE}",
        "user": json.dumps(
            {"id": 700_000_000 + int(SUITE), "first_name": "Awa & Moussa"}, separators=(",", ":")
        ),
    }
    texte = "\n".join(f"{k}={v}" for k, v in sorted(champs.items()))
    cle = hmac.new(b"WebAppData", JETON_BOT.encode(), hashlib.sha256).digest()
    champs["hash"] = hmac.new(cle, texte.encode(), hashlib.sha256).hexdigest()
    return urlencode(champs, quote_via=quote)


def mini_app(c: Controle) -> None:
    page = c.page()
    c.etape, c.attendues = "mini-app", ("404", "409", "403")  # Telegram pas encore relié
    ouverture = f"/telegram#tgWebAppData={quote(donnees_signees(), safe='')}&tgWebAppVersion=8.0"
    aller(page, ouverture)
    expect(page.get_by_text("Vous pouvez commander tout de suite")).to_be_visible()
    c.verifier(page, "mini-app")
    page.get_by_role("link", name="J'ai déjà un compte").click()
    page.get_by_label("Numéro de téléphone").fill(f"76{SUITE}")
    page.get_by_label("Mot de passe").fill("vendeuse-2026")
    page.get_by_role("button", name="Se connecter").click()
    expect(page.get_by_text("Ce Telegram est relié à votre compte")).to_be_visible()
    c.attendues = ()
    # La fois suivante, Telegram suffit.
    suivante = c.page()
    aller(suivante, ouverture)
    suivante.wait_for_url(f"{ADRESSE}/")
    aller(suivante, "/vendeur")
    expect(suivante.get_by_role("heading", name=BOUTIQUE)).to_be_visible()


def pages_simples(c: Controle) -> None:
    for largeur in (390, 1280):
        page = c.page(largeur)
        for chemin in ("/", "/recherche", "/boutiques", "/boutiques/bibou", "/regles", "/panier",
                       "/confidentialite", "/telegram", "/vendeur", "/compte"):  # fmt: skip
            aller(page, chemin)
            c.verifier(page, f"{largeur}{chemin.replace('/', '-')}")
    c.etape, c.attendues = "page absente", ("404",)
    page = c.page()
    aller(page, "/boutiques/inconnue")
    expect(page.get_by_role("heading", name="Cette page n'existe pas")).to_be_visible()


def main() -> int:
    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        c = Controle(navigateur)
        vendeuse, client = c.page(), c.page()
        for page in (vendeuse, client):
            page.set_default_timeout(15_000)
        ouvrir_boutique(c, vendeuse)
        bureau = c.page(1280)
        equipe(c, bureau)
        reference = commander(c, client)
        preparer(c, vendeuse, client, reference)
        suivre_l_activite(c, bureau, reference)
        aller(vendeuse, "/compte")
        c.verifier(vendeuse, "compte")
        if JETON_BOT:
            mini_app(c)
        pages_simples(c)
        navigateur.close()
    for erreur in c.erreurs:
        print(f"ÉCHEC {erreur}")
    print(f"{c.rang} écrans contrôlés, {len(c.erreurs)} défaut(s)")
    return 1 if c.erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
