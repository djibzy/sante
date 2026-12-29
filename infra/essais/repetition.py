"""Répétition du déploiement : ce que seul l'assemblage complet peut montrer.

Après `infra/installer.sh`, les services tournent derrière Caddy comme sur le serveur : une
adresse par produit, en HTTPS, un seul compte pour tous les sites. Ce contrôle ouvre un
navigateur et vérifie ce que les essais de chaque service ne voient pas :

- chaque site répond en HTTPS par son nom, avec ses en-têtes de sécurité, et le HTTP y mène ;
- aucune page d'entrée ne déclenche d'erreur (la politique de sécurité du contenu laisse passer
  les appels vers les autres sous-domaines, et rien d'autre) ;
- le bandeau « site d'essai » est là, et les moteurs de recherche sont priés de passer ;
- une seule connexion vaut pour tous les sites (cookie de session partagé entre sous-domaines),
  les rôles donnés par `--equipe` ouvrent les écrans d'équipe de chaque produit, et se
  déconnecter d'un site ferme la session de tous ;
- « Voir comme » ouvre chaque outil avec ses exemples, sans rien ajouter aux vraies données ;
- le catalogue de démonstration de Bibou est chargé.

    REPETITION_DOMAINE=essai.localhost python infra/essais/repetition.py

Le parcours complet de Campagnes (web/campagnes/essais/parcours.py) se rejoue à côté, sur la
même installation. Sort en erreur au premier écart.
"""

import os
import sys

from playwright.sync_api import expect, sync_playwright

DOMAINE = os.environ.get("REPETITION_DOMAINE", "essai.localhost")
TELEPHONE = os.environ.get("REPETITION_TELEPHONE", "70 00 00 10")
MOT_DE_PASSE = os.environ.get("REPETITION_MOT_DE_PASSE", "campagnes-equipe-2026")
ESSAI = os.environ.get("REPETITION_SITE_ESSAI", "true") == "true"
SITES = (
    "boutique",
    "prestations",
    "campagnes",
    "formation",
    "professionnels",
    "marche",
    "annuaire",
)
# Les sites qui s'ouvrent aussi dans Telegram (mini-app).
MINI_APPS = ("boutique", "formation", "marche")
INTERNE = DOMAINE.endswith("localhost")  # Caddy signe lui-même : certificats inconnus du navigateur
# 401 : session absente avant la connexion. NUXT_E5002 : manifeste interrompu par la navigation.
IGNORES: tuple[str, ...] = ("401", "NUXT_E5002")
if INTERNE:
    # Le travail hors ligne de Bibou (service worker) ne s'installe jamais sous un certificat que
    # le navigateur ne connaît pas, même toléré pour l'essai. Sur un serveur, il est public.
    IGNORES += ("SSL certificate error occurred when fetching the script",)

NUMERO_INCONNU = "équipe de Formation, numéro inconnu"


ACCUEIL = "accueil"  # à l'adresse principale, sans nom devant


def adresse(site: str, chemin: str = "/") -> str:
    hote = DOMAINE if site == ACCUEIL else f"{site}.{DOMAINE}"
    return f"https://{hote}{chemin}"


def main() -> int:
    erreurs: list[str] = []
    with sync_playwright() as p:
        navigateur = p.chromium.launch()
        contexte = navigateur.new_context(
            ignore_https_errors=INTERNE,
            locale="fr-FR",
            timezone_id="Africa/Bamako",
            viewport={"width": 390, "height": 844},
        )
        etape = "ouverture"

        def noter(texte: str) -> None:
            if etape == NUMERO_INCONNU and "404" in texte:
                return  # le refus attendu : le navigateur l'écrit aussi dans la console
            if not any(i in texte for i in IGNORES):
                erreurs.append(f"{etape} : {texte[:300]}")

        contexte.on("console", lambda m: noter(m.text) if m.type == "error" else None)
        contexte.on("page", lambda pg: pg.on("pageerror", lambda e: noter(f"exception : {e}")))
        page = contexte.new_page()

        # 1. Les services répondent, chacun à son adresse.
        for service in ("comptes", ACCUEIL, *SITES):
            etape = f"état de {service}"
            reponse = page.request.get(adresse(service, "/sante"))
            if not reponse.ok:
                erreurs.append(f"{etape} : réponse {reponse.status}")

        # Une adresse en HTTP mène au HTTPS ; une photo envoyée par l'équipe est servie par le
        # service de la boutique (ici absente : le refus vient de lui, pas du site).
        etape = "HTTP vers HTTPS"
        reponse = page.request.get(f"http://campagnes.{DOMAINE}/", max_redirects=0)
        if reponse.status not in (301, 308) or not reponse.headers.get("location", "").startswith(
            "https://"
        ):
            erreurs.append(f"{etape} : réponse {reponse.status}")
        etape = "photos des produits"
        for site in ("boutique", "marche"):
            reponse = page.request.get(adresse(site, "/medias/absente.webp"))
            if reponse.status != 404 or "json" not in reponse.headers.get("content-type", ""):
                erreurs.append(f"{etape} : /medias ne mène pas au service de {site}")

        # 2. Les pages d'entrée : en-têtes, bandeau d'essai, aucune erreur dans le navigateur.
        for site in (ACCUEIL, *SITES):
            etape = f"accueil de {site}"
            reponse = page.goto(adresse(site), wait_until="networkidle")
            if reponse is None or not reponse.ok:
                erreurs.append(f"{etape} : la page ne répond pas")
                continue
            entetes = reponse.headers
            attendu = "noindex, nofollow" if ESSAI else "all"
            if entetes.get("x-robots-tag") != attendu:
                erreurs.append(f"{etape} : consigne aux moteurs « {entetes.get('x-robots-tag')} »")
            for nom in ("strict-transport-security", "content-security-policy"):
                if nom not in entetes:
                    erreurs.append(f"{etape} : en-tête {nom} absent")
            # Qui peut afficher la page dans un cadre : personne, sauf Telegram sur le web pour
            # les mini-apps (MINI_APPS) ; la politique de contenu le dit, X-Frame-Options aussi
            # pour les autres sites.
            cadres = (
                "frame-ancestors https://web.telegram.org"
                if site in MINI_APPS
                else ("frame-ancestors 'none'")
            )
            if cadres not in entetes.get("content-security-policy", ""):
                erreurs.append(f"{etape} : la politique de contenu ne dit pas « {cadres} »")
            if site not in MINI_APPS and entetes.get("x-frame-options") != "DENY":
                erreurs.append(f"{etape} : en-tête x-frame-options absent")
            if site in MINI_APPS and "x-frame-options" in entetes:
                erreurs.append(f"{etape} : x-frame-options empêcherait la mini-app Telegram")
            if f"https://comptes.{DOMAINE}" not in entetes.get("content-security-policy", ""):
                erreurs.append(f"{etape} : la politique de contenu ne cite pas le service Comptes")
            bandeau = page.locator(".bandeau-essai")
            if ESSAI:
                expect(bandeau).to_contain_text("Site d'essai")
            elif bandeau.count():
                erreurs.append(f"{etape} : bandeau d'essai sur un site qui n'en est pas un")

        # La page d'accueil mène aux espaces par leur vraie adresse.
        etape = "liens de l'accueil"
        page.goto(adresse(ACCUEIL), wait_until="networkidle")
        page.get_by_role("link", name="Entrer dans la boutique").click()
        page.wait_for_url(adresse("boutique"))

        # 3. Le catalogue de démonstration est chargé.
        etape = "catalogue de démonstration"
        page.goto(adresse("boutique", "/explorer"), wait_until="networkidle")
        if page.locator("a[href^='/produits/']").count() == 0:
            erreurs.append(f"{etape} : aucun produit sur la page « Explorer »")

        # 4. Une connexion sur Campagnes…
        etape = "connexion sur Campagnes"
        page.goto(adresse("campagnes", "/connexion"), wait_until="networkidle")
        page.get_by_label("Numéro de téléphone").fill(TELEPHONE)
        page.get_by_label("Mot de passe").fill(MOT_DE_PASSE)
        page.get_by_role("button", name="Se connecter").click()
        page.wait_for_url(adresse("campagnes"))
        page.wait_for_load_state("networkidle")
        # Sur un téléphone, les pages de gestion sont dans « Mon compte ».
        page.get_by_role("link", name="Mon compte").click()
        expect(page.get_by_role("link", name="Journal")).to_be_visible()  # propriétaire

        # … vaut pour Bibou et pour Prestations, avec les écrans de leur équipe.
        etape = "même session sur Bibou"
        page.goto(adresse("boutique", "/mon-compte"), wait_until="networkidle")
        expect(page.get_by_role("button", name="Se déconnecter")).to_be_visible()
        etape = "équipe de Bibou"
        page.goto(adresse("boutique", "/gestion"), wait_until="networkidle")
        expect(page.get_by_role("heading", name="Commandes", exact=True)).to_be_visible()
        etape = "équipe de Prestations"
        page.goto(adresse("prestations", "/equipe"), wait_until="networkidle")
        expect(page.get_by_role("heading", name="Bonjour")).to_be_visible()
        etape = "équipe de Formation"
        page.goto(adresse("formation", "/equipe"), wait_until="networkidle")
        expect(page.get_by_role("heading", name="Promotions")).to_be_visible()
        # Formation joint Comptes par le réseau interne : le numéro inconnu est dit par lui.
        page.goto(adresse("formation", "/equipe/membres"), wait_until="networkidle")
        page.get_by_label("Son numéro de téléphone").fill("79 99 99 99")
        etape = NUMERO_INCONNU
        page.get_by_role("button", name="Donner ce rôle").click()
        expect(page.get_by_role("alert")).to_contain_text("ucun compte")

        etape = "équipe des Professionnels"
        page.goto(adresse("professionnels", "/equipe/reglages"), wait_until="networkidle")
        expect(page.get_by_label("Recevoir des diplômes")).not_to_be_checked()  # fermé par défaut
        # Le marché joint Bibou par le réseau interne : son catalogue arrive.
        etape = "équipe du marché"
        page.goto(adresse("marche", "/equipe"), wait_until="networkidle")
        page.get_by_role("button", name="Relire le catalogue de Bibou").click()
        expect(page.locator(".alerte-succes")).to_contain_text("articles repris")
        expect(page.get_by_role("heading", name="Bibou")).to_be_visible()

        # Aucune fiche d'essai : le public lit que l'annuaire se remplit, l'équipe que tout va.
        etape = "équipe de l'annuaire"
        page.goto(adresse("annuaire"), wait_until="networkidle")
        expect(page.get_by_role("heading", name="L'annuaire se remplit")).to_be_visible()
        page.goto(adresse("annuaire", "/equipe"), wait_until="networkidle")
        expect(page.get_by_text("Tout est à jour")).to_be_visible()

        # 5. « Voir comme » : le personnage voit les exemples, et l'annuaire vide reste vide.
        etape = "simulation"
        page.goto(adresse(ACCUEIL, "/simulation"), wait_until="networkidle")
        expect(page.get_by_role("heading", name="Le marché")).to_be_visible()
        onglet = contexte.new_page()
        for site, chemin, attendu in (
            ("boutique", "/partenaire?simulation=partenaire", "Fatou Exemple, Infirmière"),
            ("marche", "/vendeur?simulation=vendeur", "Pharmacie Exemple"),
            ("annuaire", "/equipe?simulation=gestion", "CSCom Exemple 1"),
            ("campagnes", "/partenaire?simulation=partenaire", "Mains propres (exemple)"),
            ("formation", "/espace?simulation=etudiant", "École Exemple"),
            ("professionnels", "/espace?simulation=membre", "Canal privé"),
            ("prestations", "/equipe/tournee?simulation=agent", "Clinique Exemple"),
        ):
            etape = f"simulation de {site}"
            onglet.goto(adresse(site, chemin), wait_until="networkidle")
            expect(onglet.get_by_role("region", name="Simulation")).to_contain_text("inventé")
            expect(onglet.get_by_text(attendu).first).to_be_visible()
        onglet.close()
        etape = "annuaire après la simulation"
        page.goto(adresse("annuaire", "/equipe"), wait_until="networkidle")
        expect(page.get_by_text("Tout est à jour")).to_be_visible()

        # 6. Se déconnecter de Bibou ferme la session partout.
        etape = "déconnexion partagée"
        page.goto(adresse("boutique", "/mon-compte"), wait_until="networkidle")
        # La déconnexion se confirme : le premier appui pose seulement la question.
        page.get_by_role("button", name="Se déconnecter").click()
        with page.expect_response(lambda r: "/auth/deconnexion" in r.url):
            page.get_by_role("button", name="Oui, me déconnecter").click()
        page.wait_for_load_state("networkidle")
        if any(c["name"].startswith("sante") for c in contexte.cookies()):
            erreurs.append(f"{etape} : le cookie de session reste après la déconnexion")
        page.goto(adresse("campagnes"), wait_until="networkidle")
        expect(page.get_by_role("link", name="Se connecter").first).to_be_visible()
        navigateur.close()

    for erreur in erreurs:
        print(f"✗ {erreur}")
    if not erreurs:
        print(
            f"Répétition du déploiement ({DOMAINE}) : cinq services en HTTPS, quatre sites "
            "sans erreur, une session pour tous, écrans d'équipe ouverts, déconnexion partagée."
        )
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
