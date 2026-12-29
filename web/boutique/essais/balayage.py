"""Parcours de contrôle dans un vrai navigateur : chaque page s'affiche et s'hydrate sans erreur
(exception, hydratation, politique de sécurité du contenu), passe les règles d'accessibilité
WCAG 2.1 A et AA vérifiées par axe-core (défauts graves et critiques), et les gestes essentiels
marchent (choisir une taille, ajouter au panier, commander, filtrer par couleur, corriger les
articles d'une commande, faire payer un proche, encaisser, annuler, rembourser, commander à
nouveau, habiller une structure à ses couleurs). Les services, la boutique et un
compte de l'équipe doivent tourner (voir .github/workflows/ci.yml).

    python essais/balayage.py            # BIBOU_ADRESSE=http://localhost:3000 par défaut
"""

import os
import re
import struct
import sys
import time
import zlib
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Browser, Page, Response, expect, sync_playwright

ADRESSE = os.environ.get("BIBOU_ADRESSE", "http://localhost:3000")
TELEPHONE = os.environ.get("BIBOU_EQUIPE_TELEPHONE", "70 00 00 01")
MOT_DE_PASSE = os.environ.get("BIBOU_EQUIPE_MOT_DE_PASSE", "bibou-equipe-2026")
PUBLIQUES = [
    "/",
    "/tenues-medicales",
    "/rayons/blouses-medicales",
    "/rayons/chaussures",
    "/metiers/infirmier",
    "/produits/kit-hygiene",
    "/produits/blouse-medicale-brodee",
    "/produits/tunique-col-v?couleur=Bordeaux",
    "/produits/baskets-soignant",
    "/produits/gants-steriles",
    "/univers/papeterie",
    "/produits/ordonnancier-a5",
    "/panier",
    "/commande",
    "/devis",
    "/recherche?q=blouse",
    "/favoris",
    "/guide-des-tailles",
    "/questions-frequentes",
    "/contact",
    "/notre-histoire",
    "/plan-du-site",
    "/conseils",
    "/broderie",
    "/services",
    "/hors-ligne",
    "/conditions",
    "/confidentialite",
    "/mentions-legales",
    "/connexion",
    "/inscription",
    "/mot-de-passe-oublie",
    "/nouveautes",
    "/promotions",
    "/explorer",
    "/explorer?famille=bleu",
    "/explorer?proche=1f4fa8",
    "/composer",
    "/composer?vide=1",
    "/commande-equipe",
    "/a-vos-couleurs",
    "/a-vos-couleurs?p=1f4fa8,e07b1f&mur=9001&nom=Clinique%20du%20Fleuve",
    "/commande-equipe?produit=blouse-medicale-brodee",
    "/collection",
    "/collection/Wax",
    "/ma-photo",
    "/univers/equipement",
    "/offrir",
]
TEXTES_JURIDIQUES = ("/conditions", "/confidentialite", "/mentions-legales")
EQUIPE = [
    "/gestion/tableau-de-bord",
    "/gestion",
    "/gestion/livraisons",
    "/gestion/zones",
    "/gestion/cartes-cadeaux",
    "/gestion/contenus",
    "/gestion/contenus?partie=coffrets",
    "/gestion/contenus?partie=voix",
    "/gestion/stock",
    "/gestion/catalogue",
    "/gestion/catalogue/importer",
    "/gestion/avis",
    "/gestion/contact",
    "/gestion/vitrine",
    "/gestion/conseils",
    "/gestion/tenues",
    "/gestion/codes-promo",
    "/gestion/equipe",
    "/gestion/reglages",
    "/gestion?onglet=a-rembourser",
    "/atelier",
    "/mon-compte",
    "/mes-commandes",
    "/composer",
]
# Bruit sans conséquence : session absente (401), préchargements servis par le service worker.
# 401 : pages de l'équipe avant connexion. NUXT_E5002 : le manifeste de l'application, demandé
# en arrière-plan, interrompu quand le test passe aussitôt à la page suivante (sans effet).
IGNORES = ("401", "cross-world service worker", "NUXT_E5002")
AXE = (Path(__file__).resolve().parents[1] / "node_modules" / "axe-core" / "axe.min.js").read_text()
REGLES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]


def png(largeur: int, hauteur: int, pixel: Callable[[int, int], tuple[int, ...]]) -> bytes:
    """Image PNG d'essai (rouge, vert, bleu, opacité), sans bibliothèque d'images."""

    def bloc(nature: bytes, donnees: bytes) -> bytes:
        corps = nature + donnees
        return struct.pack(">I", len(donnees)) + corps + struct.pack(">I", zlib.crc32(corps))

    lignes = b"".join(
        b"\x00" + b"".join(bytes(pixel(x, y)) for x in range(largeur)) for y in range(hauteur)
    )
    entete = struct.pack(">IIBBBBB", largeur, hauteur, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + bloc(b"IHDR", entete)
        + bloc(b"IDAT", zlib.compress(lignes))
        + bloc(b"IEND", b"")
    )


def logo_png(cote: int = 64) -> bytes:
    """Petit logo d'essai : carré vert sur fond transparent."""
    dedans = range(cote // 4, cote - cote // 4)
    return png(
        cote, cote, lambda x, y: (0, 122, 94, 255) if x in dedans and y in dedans else (0,) * 4
    )


def personne_png() -> bytes:
    """Silhouette d'essai devant un mur clair : tunique turquoise, pantalon et chaussures."""
    mur, tete, haut, bas, pieds = (
        (225, 222, 216),
        (90, 58, 40),
        (31, 166, 160),
        (29, 42, 84),
        (20, 20, 24),
    )

    def couleur(x: int, y: int) -> tuple[int, int, int]:
        if 10 <= y < 40 and 52 <= x < 68:
            return tete
        if 40 <= y < 120 and 38 <= x < 82:
            return haut
        if 120 <= y < 215 and (40 <= x < 58 or 62 <= x < 80):
            return bas
        if 215 <= y < 230 and (38 <= x < 58 or 62 <= x < 82):
            return pieds
        return mur

    return png(120, 240, lambda x, y: (*couleur(x, y), 255))


def accessibilite(page: Page) -> list[str]:
    """Défauts graves ou critiques relevés par axe-core sur la page affichée."""
    page.evaluate(AXE)
    defauts = page.evaluate(
        """async (regles) => (await axe.run(document, { runOnly: { type: 'tag', values: regles } }))
          .violations.filter(v => ['serious', 'critical'].includes(v.impact))
          .map(v => `${v.id} (${v.nodes.length}) : ${v.nodes[0].target.join(' ')}`)""",
        REGLES,
    )
    return list(defauts)


# Premier chargement (cache vide) des pages d'entrée, en octets non compressés : sur un forfait
# mobile, chaque centaine de kilo-octets compte. Aujourd'hui entre 330 et 490 Ko.
BUDGET_OCTETS = 600_000
PAGES_D_ENTREE = ("/", "/produits/blouse-medicale-brodee", "/explorer", "/panier")


def poids(navigateur: Browser, chemin: str) -> int:
    contexte = navigateur.new_context(viewport={"width": 390, "height": 844})
    page = contexte.new_page()
    total = 0

    def compter(reponse: Response) -> None:
        nonlocal total
        with suppress(Exception):  # redirection, réponse sans corps
            total += len(reponse.body())

    page.on("response", compter)
    page.goto(f"{ADRESSE}{chemin}", wait_until="networkidle")
    contexte.close()
    return total


# Pages où un lien mène à un outil (public/outils/), quand le serveur les ouvre (OUTILS_OUVERTS).
OUTILS_OUVERTS = os.environ.get("BIBOU_OUTILS_OUVERTS", "") == "true"
PAPETERIE = "/outils/papeterie/index.html"
MOCKUPS = "/outils/mockups/index.html"
LIENS_OUTILS = {
    "/univers/papeterie": PAPETERIE,
    "/produits/ordonnancier-a5": f"{PAPETERIE}?doc=ordonnance&type=generale",
    "/services": PAPETERIE,
    "/broderie": MOCKUPS,
    "/tenues-medicales": MOCKUPS,
    "/a-vos-couleurs": MOCKUPS,
    "/rayons/blouses-medicales": MOCKUPS,
    "/rayons/tuniques": MOCKUPS,
    "/produits/blouse-medicale-brodee": MOCKUPS,
    "/plan-du-site": MOCKUPS,
}


def outils_de_creation(navigateur: Browser, noter: Callable[[str], None]) -> list[str]:
    """Les outils s'ouvrent sans erreur ni appel extérieur, ne pèsent pas sur l'installation hors
    ligne, et leurs liens ne se montrent que si le serveur le demande."""
    erreurs: list[str] = []
    contexte = navigateur.new_context(viewport={"width": 390, "height": 844})
    contexte.on("console", lambda m: noter(m.text) if m.type == "error" else None)
    page = contexte.new_page()
    page.on("pageerror", lambda e: noter(f"exception : {e}"))

    def appel(adresse: str) -> None:
        if adresse.startswith("http") and not adresse.startswith(ADRESSE):
            noter(f"appel extérieur : {adresse}")

    if "/outils/papeterie" in page.request.get(f"{ADRESSE}/sw.js").text():
        erreurs.append("sw.js : les outils seraient téléchargés par chaque visiteur")
    for chemin, vers in LIENS_OUTILS.items():
        page.goto(f"{ADRESSE}{chemin}", wait_until="networkidle")
        liens = page.locator(f'main a[href="{vers}"]').count()
        # La fiche d'un article lié à un modèle montre toujours son outil.
        attendu = OUTILS_OUVERTS or "?doc=" in vers
        if bool(liens) != attendu:
            erreurs.append(f"{chemin} : {liens} lien(s) vers {vers}, attendu : {attendu}")

    # Un onglet neuf : en quittant une page du site, l'autre envoie sa mesure de visite à l'API.
    page = contexte.new_page()
    page.on("pageerror", lambda e: noter(f"exception : {e}"))
    page.on("request", lambda r: appel(r.url))
    for outil, retour in (
        (PAPETERIE, "/univers/papeterie"),
        (MOCKUPS, "/"),
    ):
        reponse = page.goto(f"{ADRESSE}{outil}", wait_until="networkidle")
        if reponse is None or not reponse.ok:
            erreurs.append(f"{outil} : la page ne répond pas")
            continue
        if reponse.headers.get("cache-control") != "no-cache":
            erreurs.append(f"{outil} : cache-control {reponse.headers.get('cache-control')}")
        if page.evaluate("document.documentElement.scrollWidth") > 391:
            erreurs.append(f"{outil} : la page déborde de l'écran du téléphone")
        lien = page.get_by_role("link", name="Retour à la boutique")
        expect(lien).to_have_attribute("href", retour)
        if outil == MOCKUPS:
            # Une case vide de la liste des modèles s'écrivait « null » (MODIFICATIONS-SITE.md).
            expect(page.locator("#modeles .grilleM button").first).to_be_visible()
            if "null" in page.locator("body").inner_text():
                erreurs.append(f"{outil} : « null » se lit dans la page")
    # Le client ne peut pas déclarer lui-même son numéro d'Ordre vérifié.
    page.goto(f"{ADRESSE}{PAPETERIE}?doc=ordonnance", wait_until="networkidle")
    page.get_by_role("button", name="Voir l’exemple").click()
    page.locator("summary", has_text="Prescripteur").click()
    expect(page.locator("#numeroOrdre")).to_be_visible()
    expect(page.locator("#verifie")).to_be_hidden()
    contexte.close()
    return erreurs


def main() -> int:
    erreurs: list[str] = []
    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=os.environ.get("CHROME") or None)
        page = navigateur.new_context(viewport={"width": 390, "height": 844}).new_page()
        courante = {"chemin": ""}

        def noter(texte: str) -> None:
            if not any(i in texte for i in IGNORES):
                erreurs.append(f"{courante['chemin']} : {texte}")

        page.on("pageerror", lambda e: noter(f"exception : {e}"))
        page.on("console", lambda m: noter(m.text) if m.type in ("error", "warning") else None)

        for chemin in PAGES_D_ENTREE:
            octets = poids(navigateur, chemin)
            if octets > BUDGET_OCTETS:
                erreurs.append(f"{chemin} : {octets // 1000} Ko au premier chargement (budget 600)")

        for chemin in PUBLIQUES:
            courante["chemin"] = chemin
            page.goto(f"{ADRESSE}{chemin}", wait_until="networkidle")
            if page.evaluate("document.documentElement.scrollWidth") > 391:
                erreurs.append(f"{chemin} : la page déborde de l'écran du téléphone")
            erreurs.extend(f"{chemin} : accessibilité, {d}" for d in accessibilite(page))

        # Textes juridiques : ni crochets ni « juriste » pour le public ; le suivi est interne.
        for chemin in TEXTES_JURIDIQUES:
            courante["chemin"] = chemin
            page.goto(f"{ADRESSE}{chemin}", wait_until="networkidle")
            texte_juridique = page.locator("main").inner_text()
            erreurs.extend(
                f"{chemin} : « {mot} » se lit sans compte"
                for mot in ("[", "juriste", "Projet de texte", "compléter")
                if mot in texte_juridique
            )

        # Téléphone : barre d'onglets en bas de l'accueil, remplacée sur la fiche d'un produit par
        # la barre d'achat, qui ramène au choix de la taille tant qu'il n'est pas fait.
        courante["chemin"] = "menus de l'ordinateur"
        bureau = navigateur.new_context(viewport={"width": 1280, "height": 800}).new_page()
        bureau.goto(f"{ADRESSE}/", wait_until="networkidle")
        rayons = bureau.get_by_role("navigation", name="Rayons")
        # Sept entrées, dont trois sous-menus ; un clic ouvre le sous-menu même après le survol.
        expect(rayons.locator(".entree")).to_have_count(7)
        for entree, lien in (
            ("Tenues médicales", "Toutes les tenues"),
            ("Kits et matériel", "Kits de soins"),
            ("Structures", "Habiller toute l'équipe"),
        ):
            rayons.get_by_role("button", name=entree).click()
            expect(rayons.get_by_role("link", name=lien)).to_be_visible()
        bureau.get_by_role("button", name="Mon espace").click()
        espace = bureau.get_by_role("navigation", name="Mon espace")
        expect(espace.get_by_role("link", name="Mes commandes")).to_be_visible()
        erreurs.extend(f"menus : accessibilité, {d}" for d in accessibilite(bureau))
        pied = bureau.locator("footer")
        for colonne in ("La boutique", "Pour les structures", "Aide", "Bibou"):
            expect(pied.get_by_role("navigation", name=colonne)).to_be_visible()
        expect(
            pied.get_by_role("navigation", name="Informations légales").get_by_role(
                "link", name="Plan du site"
            )
        ).to_be_visible()
        bureau.context.close()

        courante["chemin"] = "outils de création"
        erreurs.extend(outils_de_creation(navigateur, noter))

        # Le nom écrit à l'accueil se brode sur la tenue, puis suit le client jusqu'à la fiche.
        courante["chemin"] = "nom brodé à l'accueil"
        brodeur = navigateur.new_context(viewport={"width": 390, "height": 844}).new_page()
        brodeur.goto(f"{ADRESSE}/", wait_until="networkidle")
        atelier = brodeur.get_by_role("region", name="Écrivez votre nom, nous le brodons")
        expect(atelier.get_by_role("img", name="Aminata Traoré, Sage-femme")).to_be_visible()
        atelier.get_by_label("Votre nom").fill("Moussa Keïta")
        atelier.get_by_label("Votre fonction").fill("infirmier")
        atelier.get_by_role("button", name="Tunique").click()
        atelier.get_by_role("button", name="Bordeaux").click()
        expect(
            atelier.get_by_role("img", name="Tunique brodée : Moussa Keïta, infirmier")
        ).to_be_visible()
        erreurs.extend(f"nom brodé : accessibilité, {d}" for d in accessibilite(brodeur))
        atelier.get_by_role("link", name="Choisir ma taille").click()
        brodeur.wait_for_url(re.compile(r"/produits/[^?]+\?couleur=Bordeaux$"))
        texte = brodeur.get_by_label("Nom à broder")
        fonction = brodeur.get_by_label("Fonction, sur la ligne du dessous")
        expect(texte).to_have_value("Moussa Keïta")
        expect(fonction).to_have_value("infirmier")
        # Gardé si la page est rechargée ; sans rien écrire, l'exemple n'est jamais repris.
        brodeur.reload(wait_until="networkidle")
        expect(texte).to_have_value("Moussa Keïta")
        expect(fonction).to_have_value("infirmier")
        brodeur.evaluate("sessionStorage.clear()")
        brodeur.goto(f"{ADRESSE}/", wait_until="networkidle")
        brodeur.get_by_role("link", name="Choisir ma taille").click()
        brodeur.wait_for_url(re.compile(r"/produits/"))
        expect(brodeur.get_by_label("Nom à broder")).to_have_value("")
        brodeur.context.close()

        # Un coffret offert : deux articles au panier, nom et carte gardés jusqu'à la commande,
        # la carte à imprimer dans la gestion.
        courante["chemin"] = "offrir un coffret"
        offrant = navigateur.new_context(viewport={"width": 390, "height": 844}).new_page()
        offrant.on("pageerror", lambda e: noter(f"exception : {e}"))
        offrant.goto(f"{ADRESSE}/offrir", wait_until="networkidle")
        offrant.get_by_role("button", name="Offrir : La petite attention").click()
        offrant.get_by_label("Le nom à broder ou à graver").fill("Awa Sidibé")
        offrant.get_by_role("combobox", name="Calot en tissu wax").select_option("Wax orange")
        offrant.get_by_role("button", name="Mettre au panier : La petite attention").click()
        tiroir = offrant.get_by_role("dialog", name="Ajouté au panier")
        expect(tiroir).to_contain_text("La petite attention")
        tiroir.get_by_role("link", name="Voir le panier et commander").click()
        offrant.wait_for_url(f"{ADRESSE}/panier")
        expect(tiroir).to_have_count(0)  # refermé, sa disparition en fondu terminée
        expect(offrant.locator(".ligne")).to_have_count(2)
        expect(offrant.locator(".lignes")).to_contain_text("Awa Sidibé")
        expect(offrant.locator(".lignes")).to_contain_text("Wax orange")
        expect(offrant.get_by_label("C'est un cadeau")).to_be_checked()
        erreurs.extend(f"/panier (cadeau) : accessibilité, {d}" for d in accessibilite(offrant))
        offrant.locator(".option").get_by_text("Livraison", exact=True).click()
        offrant.get_by_role("link", name="Commander", exact=True).click()
        offrant.wait_for_url(f"{ADRESSE}/commande")
        recoit = offrant.get_by_label("Prénom et nom de la personne qui reçoit")
        expect(recoit).to_have_value("Awa Sidibé")
        offrant.get_by_role("radio", name="Bravo").check(force=True)
        offrant.get_by_label("Votre message").fill("Bravo pour ton diplôme !")
        offrant.reload(wait_until="networkidle")  # gardé sur l'appareil
        expect(offrant.get_by_label("Votre message")).to_have_value("Bravo pour ton diplôme !")
        offrant.get_by_label("Prénom et nom", exact=True).fill("Moussa Keïta")
        offrant.get_by_label("Téléphone", exact=True).fill("76 22 33 44")
        offrant.locator(".option").get_by_text("Livraison", exact=True).click()
        offrant.get_by_label("Adresse où remettre le cadeau").fill("Hôpital du Point G, pédiatrie")
        if offrant.evaluate("document.documentElement.scrollWidth") > 391:
            erreurs.append("/commande (cadeau) : la page déborde de l'écran du téléphone")
        erreurs.extend(f"/commande (cadeau) : accessibilité, {d}" for d in accessibilite(offrant))
        # Livré, le cadeau se règle avant son départ : rien « à la livraison ».
        expect(offrant.locator("aside")).to_contain_text("avant la livraison")
        expect(offrant.locator("aside")).not_to_contain_text("à la livraison")
        if offrant.locator(".case input").count():  # acompte des articles faits à la demande
            offrant.locator(".case input").check()
        offrant.get_by_role("button", name="Confirmer la commande").click()
        offrant.wait_for_url(re.compile(r"/suivi/"))
        expect(offrant.get_by_role("heading", name="Votre cadeau pour Awa Sidibé")).to_be_visible()
        erreurs.extend(f"/suivi (cadeau) : accessibilité, {d}" for d in accessibilite(offrant))
        for largeur in (1280, 390):
            offrant.set_viewport_size({"width": largeur, "height": 844})
            if offrant.evaluate("document.documentElement.scrollWidth") > largeur + 1:
                erreurs.append(f"/suivi (cadeau) : la page déborde d'un écran de {largeur} px")
        cadeau = offrant.url.split("/suivi/")[1].split("?")[0]
        # Envoyé : le prochain achat n'est plus un cadeau.
        assert offrant.evaluate("localStorage.getItem('bibou-cadeau') ?? '\"actif\":false'").count(
            '"actif":false'
        )
        offrant.context.close()

        courante["chemin"] = "suggestions de recherche"
        page.goto(f"{ADRESSE}/", wait_until="networkidle")
        champ = page.get_by_role("combobox", name="Rechercher un produit").first
        champ.fill("blou")
        suggestions = page.get_by_role("listbox", name="Suggestions")
        expect(suggestions.get_by_role("option").first).to_be_visible()
        expect(suggestions).to_contain_text("Blouses médicales")
        erreurs.extend(f"suggestions : accessibilité, {d}" for d in accessibilite(page))
        champ.press("ArrowDown")
        champ.press("ArrowDown")
        champ.press("Enter")
        page.wait_for_url(re.compile(r"/produits/"))

        courante["chemin"] = "ajout rapide depuis la liste"
        page.goto(f"{ADRESSE}/rayons/pantalons", wait_until="networkidle")
        page.get_by_role("button", name="Ajout rapide : Pantalon médical unisexe").click()
        fenetre = page.get_by_role("dialog", name="Ajout rapide")
        fenetre.get_by_role("combobox").select_option(label="Taille S · Blanc")
        erreurs.extend(f"ajout rapide : accessibilité, {d}" for d in accessibilite(page))
        fenetre.get_by_role("button", name=re.compile("^Ajouter")).click()
        expect(page.get_by_role("dialog", name="Ajouté au panier")).to_contain_text("Taille S")
        page.keyboard.press("Escape")
        page.evaluate("localStorage.removeItem('bibou-panier')")

        courante["chemin"] = "navigation du téléphone"
        page.goto(f"{ADRESSE}/", wait_until="networkidle")
        onglets = page.get_by_role("navigation", name="Navigation principale")
        expect(onglets.get_by_role("link", name="Panier")).to_be_visible()
        page.goto(f"{ADRESSE}/produits/tunique-col-v", wait_until="networkidle")
        expect(onglets).to_have_count(0)
        achat = page.get_by_role("region", name="Achat rapide")
        achat.get_by_role("button", name="Ajouter", exact=True).click()
        expect(achat).to_contain_text("Choisissez votre taille.")
        page.get_by_label("Nom à broder").fill("Awa Sidibé")
        page.get_by_label("Fonction, sur la ligne du dessous").fill("infirmière")
        # Le nom, puis le logo envoyé, se posent sur la poitrine du mannequin photographié.
        porte = page.locator(".mannequin").first
        expect(porte.locator(".nom")).to_contain_text("Awa Sidibé")
        page.locator(".choix-logo input[type=file]").set_input_files(
            {"name": "logo.png", "mimeType": "image/png", "buffer": logo_png()}
        )
        expect(porte.locator("img.logo")).to_be_visible()
        logo, corps = (porte.locator(c).bounding_box() for c in ("img.logo", ".corps"))
        assert logo and corps
        x = (logo["x"] + logo["width"] / 2 - corps["x"]) / corps["width"]
        y = (logo["y"] + logo["height"] / 2 - corps["y"]) / corps["height"]
        if not (0.55 < x < 0.66 and 0.22 < y < 0.29):
            erreurs.append(f"fiche avec logo : hors de la poitrine ({x:.2f}, {y:.2f})")
        page.locator(".choix-logo").get_by_text("Dos", exact=True).click()
        expect(porte.locator("img").first).to_have_attribute(
            "src", "/mannequin/femme-dos/base.webp"
        )
        expect(porte.locator(".nom")).to_have_count(0)
        # Femme ou homme : le choix est gardé d'une page à l'autre.
        page.locator(".choix-genre").first.get_by_text("Homme", exact=True).click()
        expect(porte.locator("img").first).to_have_attribute(
            "src", "/mannequin/homme-dos/base.webp"
        )
        erreurs.extend(f"fiche avec logo : accessibilité, {d}" for d in accessibilite(page))

        # Gestes essentiels : taille conseillée, ajout au panier, filtre par couleur.
        courante["chemin"] = "parcours d'achat"
        page.goto(f"{ADRESSE}/produits/tunique-col-v", wait_until="networkidle")
        page.get_by_text("Quelle taille choisir ?").click()
        page.get_by_label("Tour de poitrine (cm)").fill("93")
        page.get_by_role("button", name="Choisir M", exact=True).click()
        page.get_by_role("button", name="Ajouter au panier").click()
        # Le panier s'ouvre sur le côté, avec de quoi compléter la tenue.
        tiroir = page.get_by_role("dialog", name="Ajouté au panier")
        expect(tiroir).to_be_visible()
        expect(tiroir).to_contain_text("Votre panier : 1 article")
        expect(tiroir.get_by_role("heading", name="Complétez la tenue")).to_be_visible()
        # Contrastes mesurés une fois le tiroir entré (fondu de 0,2 s). La classe est posée dès
        # l'ouverture : à la première image, le fondu n'est pas encore dans getAnimations().
        expect(page.locator(".tiroir-enter-active")).to_have_count(0)
        erreurs.extend(f"panier sur le côté : accessibilité, {d}" for d in accessibilite(page))
        page.keyboard.press("Escape")
        expect(tiroir).to_have_count(0)
        expect(page.get_by_role("heading", name="Souvent pris ensemble")).to_be_visible()
        # Vu récemment : la tunique regardée revient sur une autre fiche.
        page.goto(f"{ADRESSE}/produits/pantalon-unisexe", wait_until="networkidle")
        vus = page.get_by_role("region", name="Vus récemment")
        expect(vus.get_by_role("link", name=re.compile("Tunique col V"))).to_be_visible()
        page.goto(f"{ADRESSE}/panier", wait_until="networkidle")
        expect(page.locator(".ligne")).to_have_count(1)
        expect(page.locator(".ligne")).to_contain_text("M")
        page.goto(f"{ADRESSE}/commande", wait_until="networkidle")
        page.get_by_label("Prénom et nom").fill("Awa Sidibé")
        page.get_by_label("Téléphone").fill(os.environ.get("BIBOU_CLIENT_TELEPHONE", "76 45 12 50"))
        if page.get_by_label("J'ai compris").count():  # article fait à la demande : acompte
            page.get_by_label("J'ai compris").check()
        page.get_by_role("button", name="Confirmer la commande").click()
        page.wait_for_url(re.compile(r"/suivi/"))
        reference = page.url.split("/suivi/")[1].split("?")[0]
        suivi = page.url
        page.goto(f"{ADRESSE}/explorer", wait_until="networkidle")
        page.get_by_role("button", name=re.compile("Bleus")).click()
        page.wait_for_url(re.compile(r"famille=bleu"))
        expect(page.locator(".compte")).to_contain_text("bleus")

        # « À vos couleurs » : le logo d'exemple donne sa palette, ses murs, son équipe habillée.
        courante["chemin"] = "/a-vos-couleurs (exemple)"
        page.goto(f"{ADRESSE}/a-vos-couleurs", wait_until="networkidle")
        page.get_by_role("button", name="Essayer avec un exemple").click()
        expect(page.locator(".palette li")).to_have_count(2)
        expect(page.locator(".tenue")).to_have_count(3)
        if page.evaluate("document.documentElement.scrollWidth") > 391:
            erreurs.append("/a-vos-couleurs : le rendu déborde de l'écran du téléphone")
        erreurs.extend(
            f"/a-vos-couleurs (exemple) : accessibilité, {d}" for d in accessibilite(page)
        )

        # Une tenue vue en photo : les pièces de la boutique et leur prix, sans envoyer la photo.
        courante["chemin"] = "/ma-photo (photo)"
        page.goto(f"{ADRESSE}/ma-photo", wait_until="networkidle")
        envois: list[str] = []
        page.on("request", lambda r: envois.append(r.url) if r.method == "POST" else None)
        personne = {"name": "tenue.png", "mimeType": "image/png", "buffer": personne_png()}
        page.locator(".depart input[type=file]").set_input_files(personne)
        resultat = page.locator(".resultat")
        expect(resultat).to_contain_text("Tunique stretch femme")
        expect(resultat).to_contain_text("Turquoise, même couleur")
        expect(resultat).to_contain_text(re.compile(r"Total en boutique : [\d\s]+FCFA"))
        repere = page.get_by_role("button", name=re.compile("^Repère Haut"))
        repere.press("ArrowDown")
        if envois:
            erreurs.append(f"/ma-photo : envoi sans accord ({envois})")
        if page.evaluate("document.documentElement.scrollWidth") > 391:
            erreurs.append("/ma-photo : le résultat déborde de l'écran du téléphone")
        erreurs.extend(f"/ma-photo (photo) : accessibilité, {d}" for d in accessibilite(page))
        # La demande, avec la photo : l'équipe la retrouve dans la gestion.
        nom_tenue = f"Fanta Essai {int(time.time())}"
        page.get_by_label("Nom", exact=True).fill(nom_tenue)
        page.get_by_label("Téléphone (pour vous répondre)").fill("76 00 00 08")
        page.get_by_label("Envoyer aussi ma photo").check()
        page.get_by_role("button", name="Demander cette tenue").click()
        expect(page.get_by_role("status")).to_contain_text("Demande bien reçue")

        # Habiller le mannequin avec la photo d'un vêtement.
        courante["chemin"] = "/composer (ma photo)"
        page.goto(f"{ADRESSE}/composer", wait_until="networkidle")
        vetement = png(
            90, 90, lambda x, y: (31, 166, 160, 255) if 15 < x < 75 > y > 15 else (255,) * 4
        )
        page.get_by_label("Ma photo : Haut").set_input_files(
            {"name": "tunique.png", "mimeType": "image/png", "buffer": vetement}
        )
        expect(page.locator(".mannequin .haut")).to_have_attribute(
            "style", re.compile("data:image/png")
        )
        erreurs.extend(f"/composer (ma photo) : accessibilité, {d}" for d in accessibilite(page))
        page.get_by_role("button", name=re.compile("Tunique stretch femme.*Prendre")).press("Enter")
        page.wait_for_url(re.compile("haut=tunique-stretch"))

        # Filtre par métier : visible en haut des listes, sans rien ouvrir.
        courante["chemin"] = "/tenues-medicales (métier)"
        page.goto(f"{ADRESSE}/tenues-medicales", wait_until="networkidle")
        page.get_by_text(re.compile("^Sages-femmes")).first.click()
        page.wait_for_url(re.compile("metier=sage-femme"))

        # Nous contacter : un message laissé sur le site, retrouvé ensuite dans la gestion.
        courante["chemin"] = "/contact (message)"
        page.goto(f"{ADRESSE}/contact", wait_until="networkidle")
        nom_contact = f"Awa Essai {int(time.time())}"
        page.get_by_label("Nom", exact=True).fill(nom_contact)
        page.get_by_label("Téléphone (pour vous répondre)").fill("76 00 00 09")
        page.get_by_label("C'est à propos de").select_option("commande")
        page.get_by_label("Numéro de commande (si vous l'avez)").fill("BB-2026-0001")
        page.get_by_label("Votre message").fill("Bonjour, où en est ma commande ?")
        erreurs.extend(f"/contact (rempli) : accessibilité, {d}" for d in accessibilite(page))
        page.get_by_role("button", name="Envoyer le message").click()
        expect(page.get_by_role("status")).to_contain_text("Message bien reçu")

        courante["chemin"] = "/connexion (équipe)"
        page.goto(f"{ADRESSE}/connexion?retour=/gestion", wait_until="networkidle")
        page.get_by_label("Numéro de téléphone").fill(TELEPHONE)
        page.get_by_label("Mot de passe").fill(MOT_DE_PASSE)
        page.get_by_role("button", name="Se connecter").click()
        page.wait_for_url(f"{ADRESSE}/gestion")
        # La gestion en trois parties ; celle des commandes ouverte, avec ses rubriques.
        equipe = page.get_by_role("navigation", name="Espace de l'équipe")
        for partie in ("Aujourd'hui", "Commandes", "Catalogue"):
            expect(equipe.get_by_role("link", name=partie, exact=True)).to_be_visible()
        expect(
            page.get_by_role("navigation", name="Commandes").get_by_role("link", name="Livraisons")
        ).to_be_visible()
        for chemin in EQUIPE:
            courante["chemin"] = chemin
            page.goto(f"{ADRESSE}{chemin}", wait_until="networkidle")
            erreurs.extend(f"{chemin} : accessibilité, {d}" for d in accessibilite(page))

        # Ce qui manque aux textes juridiques : l'équipe le voit, sur chaque texte et aux réglages.
        for chemin in (*TEXTES_JURIDIQUES, "/gestion/reglages"):
            courante["chemin"] = f"{chemin} (équipe)"
            page.goto(f"{ADRESSE}{chemin}", wait_until="networkidle")
            expect(page.locator(".rappel-juridique")).to_contain_text("relire par un juriste")
            erreurs.extend(f"{chemin} (équipe) : {d}" for d in accessibilite(page))

        # Livraison offerte et échanges : réglés par le propriétaire, repris dans les conditions.
        courante["chemin"] = "/gestion/reglages (livraison offerte, échanges)"
        page.goto(f"{ADRESSE}/gestion/reglages", wait_until="networkidle")
        regles = page.locator(".regles-vente")
        regles.get_by_label("Offrir la livraison à partir d'un montant d'articles").check()
        regles.get_by_label("À partir de (FCFA, articles après le code promo)").fill("25000")
        regles.get_by_label("Nombre de jours").fill("10")
        regles.get_by_role("button", name="Enregistrer ces règles").click()
        expect(regles.get_by_role("status")).to_contain_text("Règles enregistrées")
        page.goto(f"{ADRESSE}/conditions", wait_until="networkidle")
        expect(page.get_by_text("dans les 10 jours suivant sa remise")).to_be_visible()
        expect(
            page.get_by_text("La livraison est offerte quand les articles atteignent")
        ).to_be_visible()
        page.goto(f"{ADRESSE}/gestion/reglages", wait_until="networkidle")
        regles.get_by_label("Offrir la livraison à partir d'un montant d'articles").uncheck()
        regles.get_by_label("Pas encore décidé : le client nous écrit sur WhatsApp").check()
        regles.get_by_role("button", name="Enregistrer ces règles").click()
        expect(regles.get_by_role("status")).to_contain_text("Règles enregistrées")

        # Le message laissé plus haut, puis traité.
        courante["chemin"] = "/gestion/contact (traiter)"
        page.goto(f"{ADRESSE}/gestion/contact", wait_until="networkidle")
        message = page.locator(".un-message", has_text=nom_contact)
        expect(message).to_contain_text("Ma commande")
        demande = page.locator(".un-message", has_text=nom_tenue)
        demande.get_by_role("button", name="Voir la photo").click()
        expect(demande.get_by_role("img", name=re.compile("^Tenue demandée"))).to_be_visible()
        message.get_by_role("button", name="Marquer traité").click()
        expect(message).to_have_count(0)

        # Réseaux sociaux : un lien réglé apparaît en bas de page, puis on l'efface.
        courante["chemin"] = "/gestion/reglages (réseaux sociaux)"
        page.goto(f"{ADRESSE}/gestion/reglages", wait_until="networkidle")
        reseaux = page.locator(".reseaux-sociaux")
        reseaux.get_by_label("Instagram").fill("instagram.com/bibou.essai")
        reseaux.get_by_role("button", name="Enregistrer les liens").click()
        expect(reseaux.get_by_role("status")).to_contain_text("Liens enregistrés")
        expect(reseaux.get_by_label("Instagram")).to_have_value("https://instagram.com/bibou.essai")
        page.goto(f"{ADRESSE}/contact", wait_until="networkidle")
        expect(page.get_by_role("link", name="Bibou sur Instagram").first).to_have_attribute(
            "href", "https://instagram.com/bibou.essai"
        )
        # Tout en haut du site, sans WhatsApp.
        haut = page.get_by_role("navigation", name="Bibou sur les réseaux sociaux")
        expect(haut.get_by_role("link", name="Bibou sur Instagram")).to_be_visible()
        expect(haut.get_by_role("link", name="WhatsApp")).to_have_count(0)
        page.goto(f"{ADRESSE}/gestion/reglages", wait_until="networkidle")
        reseaux.get_by_label("Instagram").fill("")
        reseaux.get_by_role("button", name="Enregistrer les liens").click()
        expect(reseaux.get_by_role("status")).to_contain_text("Liens enregistrés")

        # Adresse et itinéraire, réglés puis remis à vide.
        courante["chemin"] = "/gestion/reglages (adresse)"
        page.goto(f"{ADRESSE}/gestion/reglages", wait_until="networkidle")
        lieu = page.locator(".adresse-boutique")
        lieu.get_by_label("Adresse").fill("Hamdallaye ACI 2000, Bamako")
        lieu.get_by_label("Lien d'itinéraire (Google Maps)").fill("maps.app.goo.gl/Essai")
        lieu.get_by_role("button", name="Enregistrer l'adresse").click()
        expect(lieu.get_by_role("status")).to_contain_text("Adresse enregistrée")
        page.goto(f"{ADRESSE}/contact", wait_until="networkidle")
        expect(page.get_by_role("link", name="Itinéraire", exact=True)).to_have_attribute(
            "href", "https://maps.app.goo.gl/Essai"
        )
        page.goto(f"{ADRESSE}/gestion/reglages", wait_until="networkidle")
        lieu.get_by_label("Adresse").fill("")
        lieu.get_by_label("Lien d'itinéraire (Google Maps)").fill("")
        lieu.get_by_role("button", name="Enregistrer l'adresse").click()
        expect(lieu.get_by_role("status")).to_contain_text("Adresse enregistrée")

        # Un fichier importé : un article prêt, une erreur dite, une photo citée par son nom.
        courante["chemin"] = "/gestion/catalogue/importer (fichier)"
        page.goto(f"{ADRESSE}/gestion/catalogue/importer", wait_until="networkidle")
        with page.expect_download() as modele:
            page.get_by_role("button", name="Télécharger le modèle Excel").click()
        assert modele.value.suggested_filename == "articles-bibou.xlsx"
        page.locator("input[accept='.xlsx,.csv']").set_input_files(
            {
                "name": "articles.csv",
                "mimeType": "text/csv",
                "buffer": (
                    "Nom;Rayon;Prix;Couleur;Tailles;Photos;En ligne\r\n"
                    "Tunique d'essai importée;Tuniques médicales;15 000;Bleu roi;S, M;essai.png;non\r\n"
                    "Article sans rayon;;5000;;;;\r\n"
                ).encode(),
            }
        )
        expect(page.get_by_text("Ligne 3 : il manque le rayon")).to_be_visible()
        page.locator(".photos-attendues input").set_input_files(
            {"name": "essai.png", "mimeType": "image/png", "buffer": logo_png(240)}
        )
        expect(page.get_by_text("Toutes les photos sont là")).to_be_visible()
        erreurs.extend(
            f"/gestion/catalogue/importer (aperçu) : accessibilité, {d}"
            for d in accessibilite(page)
        )
        page.locator(".valider").get_by_role("button").click()
        expect(page.locator(".fin")).to_contain_text(re.compile("[01] photo ajoutée"))
        expect(page.locator(".fin")).to_contain_text("C'est enregistré")

        # Une promotion avec son dernier jour, une photo agrandie, puis tout est remis.
        courante["chemin"] = "/gestion/catalogue (promotion et photo)"
        page.goto(f"{ADRESSE}/gestion/catalogue", wait_until="networkidle")
        page.locator("tr", has_text="pantalon-unisexe").get_by_role("link").first.click()
        page.wait_for_load_state("networkidle")
        expect(page.locator("#prix")).not_to_have_value("")  # fiche chargée dans le navigateur
        prix = int(page.locator("#prix").input_value())
        page.locator("#fichier-photo").set_input_files(
            {"name": "essai.png", "mimeType": "image/png", "buffer": logo_png(240)}
        )
        page.get_by_label("Ce qu'on voit sur la photo").fill("Pantalon, photo d'essai")
        page.get_by_role("button", name="Envoyer la photo").click()
        expect(page.get_by_role("status")).to_contain_text("Photo ajoutée")
        page.locator("#prix-barre").fill(str(prix + 1_000))
        page.get_by_label("Dernier jour de la promotion").fill(
            time.strftime("%Y-%m-%d", time.gmtime(time.time() + 4 * 86_400))
        )
        page.get_by_role("button", name="Enregistrer", exact=True).click()
        expect(page.get_by_role("status")).to_be_visible()
        page.goto(f"{ADRESSE}/produits/pantalon-unisexe", wait_until="networkidle")
        expect(page.locator(".fin-promo")).to_contain_text("Promotion jusqu'au")
        page.get_by_role("button", name="Agrandir la photo").click()
        visionneuse = page.get_by_role("dialog", name="Photos de l'article")
        expect(visionneuse).to_be_visible()
        visionneuse.get_by_role("button", name="Zoomer sur la photo").click()
        expect(visionneuse.get_by_role("button", name="Revenir à la photo entière")).to_be_visible()
        erreurs.extend(
            f"/produits (photo agrandie) : accessibilité, {d}" for d in accessibilite(page)
        )
        page.keyboard.press("Escape")
        expect(visionneuse).to_be_hidden()
        page.goto(f"{ADRESSE}/gestion/catalogue", wait_until="networkidle")
        page.locator("tr", has_text="pantalon-unisexe").get_by_role("link").first.click()
        page.wait_for_load_state("networkidle")
        page.locator("#prix-barre").fill("")
        page.get_by_role("button", name="Enregistrer", exact=True).click()
        expect(page.get_by_role("status")).to_be_visible()
        page.locator(".photo").last.get_by_role("button", name="Retirer").click()
        page.get_by_role("button", name="Enregistrer les photos").click()
        expect(page.get_by_role("status")).to_be_visible()

        # Vitrine : bannière en haut et sur le côté, avant / après la broderie, structures.
        courante["chemin"] = "/gestion/vitrine"
        image = {"name": "banniere.png", "mimeType": "image/png", "buffer": logo_png(240)}
        page.goto(f"{ADRESSE}/gestion/vitrine", wait_until="networkidle")
        for titre, emplacement in (("Kits de campagne essai", "haut"), ("Formation essai", "cote")):
            page.get_by_label("Ce que dit la bannière").fill(titre)
            page.get_by_label("Lien : une page de la boutique").fill("/rayons/campagnes")
            page.get_by_label("Emplacement").select_option(emplacement)
            page.get_by_role("button", name="Créer la bannière").click()
            expect(page.get_by_role("status")).to_contain_text("Bannière créée")
            page.get_by_label(f"Image de « {titre} »").set_input_files(image)
            page.locator(".une-banniere", has_text=titre).get_by_role(
                "button", name="Envoyer l'image"
            ).click()
            expect(page.locator(".une-banniere", has_text=titre)).to_contain_text(
                "Sur le site aujourd'hui"
            )
        for cote in ("Avant (sans broderie)", "Après (brodée)"):
            page.get_by_label(cote).set_input_files(image)
            page.get_by_label(cote).locator("xpath=..").get_by_role(
                "button", name="Envoyer"
            ).click()
            expect(page.get_by_role("status")).to_contain_text("Photo enregistrée")
        page.get_by_label("Nom de la structure").fill("Clinique Essai")
        page.get_by_label("Ville (facultatif)").fill("Bamako")
        page.get_by_label("Cette structure a accepté d'être citée sur le site").check()
        page.get_by_role("button", name="Ajouter", exact=True).click()
        expect(page.get_by_role("status")).to_contain_text("Structure ajoutée")
        erreurs.extend(
            f"/gestion/vitrine (rempli) : accessibilité, {d}" for d in accessibilite(page)
        )

        page.goto(f"{ADRESSE}/", wait_until="networkidle")
        expect(page.get_by_role("img", name="Kits de campagne essai")).to_be_visible()
        expect(page.get_by_role("img", name="Formation essai")).to_be_attached()
        expect(page.get_by_role("heading", name="Ils nous font confiance")).to_be_visible()
        erreurs.extend(f"/ (bannières) : accessibilité, {d}" for d in accessibilite(page))
        page.goto(f"{ADRESSE}/broderie", wait_until="networkidle")
        expect(page.get_by_label("Comparer avant et après la broderie")).to_be_visible()
        erreurs.extend(
            f"/broderie (avant, après) : accessibilité, {d}" for d in accessibilite(page)
        )

        page.goto(f"{ADRESSE}/gestion/vitrine", wait_until="networkidle")
        for titre in ("Kits de campagne essai", "Formation essai"):
            page.locator(".une-banniere", has_text=titre).get_by_role(
                "button", name="Supprimer"
            ).click()
            expect(page.locator(".une-banniere", has_text=titre)).to_have_count(0)
        page.get_by_role("button", name="Retirer les deux photos").click()
        expect(page.get_by_role("status")).to_contain_text("Photos retirées")
        page.locator(".liste-structures li", has_text="Clinique Essai").get_by_role(
            "button", name="Retirer"
        ).click()
        expect(page.get_by_role("status")).to_contain_text("Structure retirée")

        # Un conseil, écrit puis publié, lu sur le site, puis supprimé.
        courante["chemin"] = "/gestion/conseils"
        page.goto(f"{ADRESSE}/gestion/conseils", wait_until="networkidle")
        titre_conseil = f"Entretenir sa blouse {int(time.time())}"
        page.get_by_label("Titre").fill(titre_conseil)
        page.get_by_label("Résumé").fill("Trois gestes pour qu'une blouse reste blanche.")
        page.get_by_label("Texte", exact=True).fill(
            "## Le lavage\n\nÀ 60 °C, sur l'envers.\n\n- Pas de javel sur la broderie"
        )
        page.get_by_label("Publié sur le site").check()
        page.get_by_role("button", name="Enregistrer").click()
        expect(page.get_by_role("status")).to_contain_text("publié")
        page.goto(f"{ADRESSE}/conseils", wait_until="networkidle")
        page.get_by_role("link", name=titre_conseil).click()
        expect(page.get_by_role("heading", name="Le lavage")).to_be_visible()
        erreurs.extend(f"/conseils (article) : accessibilité, {d}" for d in accessibilite(page))
        page.goto(f"{ADRESSE}/gestion/conseils", wait_until="networkidle")
        page.get_by_role("button", name=titre_conseil).click()
        page.get_by_role("button", name="Supprimer").click()
        expect(page.get_by_role("status")).to_contain_text("Conseil supprimé")

        # La tuile « Habiller toute l'équipe ? » dans un rayon de tenues.
        page.goto(f"{ADRESSE}/rayons/blouses-medicales", wait_until="networkidle")
        expect(page.get_by_role("link", name="Habiller toute l'équipe ?")).to_be_visible()

        # Le cadeau commandé plus haut : à qui, et la carte à imprimer.
        courante["chemin"] = f"/gestion/commandes/{cadeau}"
        page.goto(f"{ADRESSE}/gestion/commandes/{cadeau}", wait_until="networkidle")
        expect(page.get_by_role("heading", name="Cadeau pour Awa Sidibé")).to_be_visible()
        with page.expect_download() as carte:
            page.get_by_role("button", name="Imprimer la carte (PDF)").click()
        assert carte.value.suggested_filename == f"carte-{cadeau}.pdf"
        erreurs.extend(f"{courante['chemin']} : accessibilité, {d}" for d in accessibilite(page))

        # Un poste de l'équipe, créé avec ses autorisations cochées.
        courante["chemin"] = "/gestion/equipe (nouveau poste)"
        page.goto(f"{ADRESSE}/gestion/equipe", wait_until="networkidle")
        page.get_by_role("button", name="Créer un poste").click()
        page.get_by_label("Nom du poste").fill(f"Vente {int(time.time())}")
        page.get_by_label("Voir les commandes et les demandes de devis").check()
        page.get_by_label("Donner son avis sur une commande ou un devis").check()
        if page.evaluate("document.documentElement.scrollWidth") > 391:
            erreurs.append("/gestion/equipe : le nouveau poste déborde de l'écran du téléphone")
        erreurs.extend(
            f"/gestion/equipe (nouveau poste) : accessibilité, {d}" for d in accessibilite(page)
        )
        page.get_by_role("button", name="Créer le poste").click()
        expect(page.get_by_role("button", name="Créer un poste")).to_be_visible()

        # La commande passée plus haut, ouverte par l'équipe : l'avis de l'équipe, puis les
        # articles en cours de correction.
        chemin = f"/gestion/commandes/{reference}"
        courante["chemin"] = chemin
        page.goto(f"{ADRESSE}{chemin}", wait_until="networkidle")
        page.get_by_label("À revoir").check()
        page.get_by_label("Pourquoi (facultatif)").fill("Taille à confirmer avec la clinique")
        page.get_by_role("button", name="Donner mon avis").click()
        expect(page.locator(".avis-equipe .sens-a_revoir")).to_be_visible()
        page.get_by_role("button", name="Corriger les articles").click()
        expect(page.locator(".ligne-article")).to_have_count(1)
        if page.evaluate("document.documentElement.scrollWidth") > 391:
            erreurs.append(f"{chemin} : la correction des articles déborde de l'écran du téléphone")
        erreurs.extend(f"{chemin} : accessibilité, {d}" for d in accessibilite(page))

        # Confirmée : le client envoie un lien de paiement à un proche, qui ouvre sa page.
        page.get_by_role("button", name="Abandonner").click()
        page.get_by_role("button", name="Confirmer la commande").click()
        expect(page.get_by_role("button", name="Confirmer la commande")).to_have_count(0)
        proche = navigateur.new_context(viewport={"width": 390, "height": 844}).new_page()
        proche.on("pageerror", lambda e: noter(f"exception : {e}"))
        proche.goto(suivi, wait_until="networkidle")
        proche.get_by_role("button", name="Faire payer par un proche").click()
        envoi = proche.locator(".paiement").get_by_role("link", name="Envoyer sur WhatsApp")
        expect(envoi).to_be_visible()
        texte = envoi.get_attribute("href")
        lien = parse_qs(urlsplit(texte or "").query)["text"][0].split("Lien sécurisé : ")[1]
        courante["chemin"] = f"/payer/{reference}"
        proche.goto(lien, wait_until="networkidle")
        expect(proche.locator(".reste")).to_be_visible()
        if proche.evaluate("document.documentElement.scrollWidth") > 391:
            erreurs.append(f"/payer/{reference} : la page déborde de l'écran du téléphone")
        erreurs.extend(f"/payer/{reference} : accessibilité, {d}" for d in accessibilite(proche))
        proche.context.close()
        courante["chemin"] = chemin

        # Encaissée puis annulée par la boutique : tout est à rendre, le formulaire apparaît.
        page.get_by_role("button", name="Enregistrer l'encaissement").click()
        expect(page.locator(".paiements li")).to_have_count(1)
        if page.get_by_label("Par la boutique", exact=False).count():  # acompte payé
            page.get_by_label("Par la boutique", exact=False).check()
        page.get_by_role("button", name="Annuler", exact=True).click()
        expect(page.locator(".remboursement")).to_be_visible()
        if page.evaluate("document.documentElement.scrollWidth") > 391:
            erreurs.append(f"{chemin} : le remboursement déborde de l'écran du téléphone")
        erreurs.extend(
            f"{chemin} (remboursement) : accessibilité, {d}" for d in accessibilite(page)
        )
        page.get_by_role("button", name="Enregistrer le remboursement").click()
        expect(page.locator(".remboursement")).to_have_count(0)
        expect(page.locator(".rendus li")).to_have_count(1)

        # Annulée : le client remet les mêmes articles dans son panier.
        cliente = navigateur.new_context(viewport={"width": 390, "height": 844}).new_page()
        cliente.on("pageerror", lambda e: noter(f"exception : {e}"))
        cliente.goto(suivi, wait_until="networkidle")
        cliente.get_by_role("button", name="Commander à nouveau").click()
        cliente.wait_for_url(f"{ADRESSE}/panier")
        expect(cliente.locator(".reprise")).to_contain_text(reference)
        expect(cliente.locator(".ligne")).to_have_count(1)
        courante["chemin"] = "/panier (commander à nouveau)"
        erreurs.extend(f"/panier (reprise) : accessibilité, {d}" for d in accessibilite(cliente))
        navigateur.close()

    print(f"{len(PUBLIQUES) + len(EQUIPE) + 2} pages parcourues.")
    for erreur in erreurs:
        print("ERREUR", erreur)
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
