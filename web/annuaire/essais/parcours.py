"""Parcours de contrôle de l'annuaire, dans un vrai navigateur : la gestion donne le rôle à une
vérificatrice, qui ajoute un centre fictif, le vérifie et le met en ligne ; une personne le trouve
par besoin, par la nuit, près d'elle et sur la carte, ouvre sa fiche et signale une erreur ; la fiche revient en tête de la file ; la gestion
la retire. Chaque écran passe les règles WCAG 2.1 A et AA d'axe-core (défauts graves et critiques),
n'écrit aucune erreur dans la console et tient sur un téléphone.

Les services Comptes et Annuaire, l'interface et deux comptes de l'équipe doivent exister (voir
.github/workflows/ci.yml).

    python essais/parcours.py
        ANNUAIRE_ADRESSE    : http://localhost:3007, lancé avec NUXT_PUBLIC_CARTE_ANNUAIRE=true
        ANNUAIRE_SANS_CARTE : http://localhost:3017, le même site sans ce réglage
"""

import csv
import io
import os
import random
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Browser, Page, expect, sync_playwright

ADRESSE = os.environ.get("ANNUAIRE_ADRESSE", "http://localhost:3007")
SANS_CARTE = os.environ.get("ANNUAIRE_SANS_CARTE", "http://localhost:3017")  # carte éteinte
GESTION = os.environ.get("ANNUAIRE_GESTION_TELEPHONE", "70 00 00 50")
VERIFICATRICE = os.environ.get("ANNUAIRE_VERIFICATRICE_TELEPHONE", "70 00 00 51")
MOT_DE_PASSE = os.environ.get("ANNUAIRE_MOT_DE_PASSE", "annuaire-equipe-2026")
CAPTURES = os.environ.get("ANNUAIRE_CAPTURES")  # dossier où garder une image de chaque écran
AXE = (Path(__file__).resolve().parents[1] / "node_modules" / "axe-core" / "axe.min.js").read_text()
REGLES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]
# 401 : session absente avant connexion. NUXT_E5002 : manifeste interrompu par la navigation.
IGNORES = ("401", "NUXT_E5002")


class Controle:
    def __init__(self, navigateur: Browser) -> None:
        self.navigateur = navigateur
        self.erreurs: list[str] = []
        self.etape = ""
        self.rang = 0
        self.ailleurs: set[str] = set()  # ce qu'une page demande à un autre serveur que les nôtres

    def page(self, largeur: int = 390) -> Page:
        contexte = self.navigateur.new_context(
            viewport={"width": largeur, "height": 844}, locale="fr-FR", timezone_id="Africa/Bamako"
        )
        contexte.on("console", lambda m: self.noter(m.text) if m.type == "error" else None)
        page = contexte.new_page()
        page.on("request", lambda q: self.suivre(q.url))
        page.on("pageerror", lambda e: self.noter(f"exception : {e}"))
        return page

    def suivre(self, adresse: str) -> None:
        hote = urlsplit(adresse).hostname
        if hote and hote != urlsplit(ADRESSE).hostname:
            self.ailleurs.add(hote)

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


def remplir(page: Page, nom: str) -> None:
    page.get_by_label("Nom du centre").fill(nom)
    page.get_by_label("Type de centre").select_option("cscom")
    page.get_by_label("Numéro du centre").fill("20 22 00 01")
    page.get_by_label("Commune").select_option("commune-4")
    page.get_by_label("Quartier").fill("Quartier d'essai")
    page.get_by_label("Repère").fill("Centre fictif, face à la mairie")
    page.get_by_role("checkbox", name="Lundi").check()
    page.get_by_role("button", name="Mardi à vendredi comme lundi").click()
    page.get_by_role("checkbox", name="Maternité").check()
    page.get_by_role("checkbox", name="Dépistage VIH").check()


def parcours(controle: Controle) -> None:
    nom = f"CSCom d'essai {random.randint(0, 999_999):06d}"

    controle.etape = "membres"
    gestion = controle.page(1100)
    se_connecter(gestion, GESTION, "/equipe/membres")
    gestion.get_by_label("Son numéro de téléphone").fill(VERIFICATRICE)
    controle.verifier(gestion, "equipe-membres")
    gestion.get_by_role("button", name="Donner ce rôle").click()
    expect(gestion.locator(".alerte-succes")).to_be_visible()

    controle.etape = "ajout"
    equipe = controle.page()
    se_connecter(equipe, VERIFICATRICE, "/equipe")
    # Un seul lien « Équipe », celui du haut : l'onglet du même nom est réservé à la gestion.
    expect(equipe.get_by_role("link", name="Équipe", exact=True)).to_have_count(1)
    controle.verifier(equipe, "equipe-file")
    equipe.get_by_role("link", name="Ajouter un centre").first.click()
    equipe.wait_for_url("**/equipe/ajouter")
    remplir(equipe, nom)
    controle.verifier(equipe, "equipe-ajouter")
    equipe.get_by_role("button", name="Ajouter, puis vérifier").click()
    equipe.wait_for_url("**/equipe/centre/**")
    expect(equipe.get_by_text("Jamais vérifiée")).to_be_visible()

    controle.etape = "import"
    importe = f"Cabinet importé {random.randint(0, 999_999):06d}"
    texte = io.StringIO()
    csv.writer(texte, delimiter=";").writerows(
        [
            ["Nom", "Type", "Commune", "Quartier", "Téléphone"],
            [importe, "Pharmacie", "Commune II", "Quartier d'essai", "20 22 00 02"],
            ["", "Pharmacie", "Commune II", "Quartier d'essai", "20 22 00 03"],
        ]
    )
    aller(gestion, "/equipe/importer")
    gestion.locator("input[type=file]").set_input_files(
        {"name": "centres.csv", "mimeType": "text/csv", "buffer": texte.getvalue().encode()}
    )
    expect(gestion.get_by_role("heading", name="1 centre à ajouter")).to_be_visible()
    controle.verifier(gestion, "equipe-importer")
    gestion.get_by_role("button", name="Ajouter 1 centre").click()
    expect(gestion.get_by_text("1 centre ajouté, à vérifier maintenant")).to_be_visible()
    aller(gestion, "/equipe/reglages")
    expect(gestion.get_by_text("Fête de l'Indépendance")).not_to_have_count(0)
    son = b"OggS" + bytes(2000)  # assez pour être reconnu ; il ne se joue pas
    gestion.locator("input[type=file]").first.set_input_files(
        {"name": "voix.ogg", "mimeType": "audio/ogg", "buffer": son}
    )
    expect(gestion.get_by_text("Enregistrement gardé")).to_be_visible()
    controle.verifier(gestion, "equipe-fetes-et-voix")
    gestion.get_by_role("button", name="Retirer la voix").first.click()
    expect(gestion.get_by_text("Enregistrement retiré")).to_be_visible()

    controle.etape = "public avant vérification"
    public = controle.page()
    aller(public, f"/?q={nom}")
    expect(public.get_by_role("link", name=nom)).to_have_count(0)
    controle.verifier(public, "accueil-avant")

    controle.etape = "verification"
    equipe.get_by_role("button", name="Pas de réponse").click()
    expect(equipe.get_by_text("sans réponse 1 fois")).to_be_visible()
    # Sa place : un lien illisible, une ville trop loin, puis le bon lien, puis un doigt sur la carte.
    lien = equipe.get_by_label("Ou coller un lien Google Maps")
    for faux, reponse in (
        ("https://maps.app.goo.gl/abc", "Ce lien court"),
        ("14.4900, -4.1900", "pas à Bamako"),
        ("face à la mairie", "Position illisible"),
    ):
        lien.fill(faux)
        lien.press("Enter")
        expect(equipe.get_by_text(reponse)).to_be_visible()
    lien.fill(
        "https://www.google.com/maps/place/X/@12.60,-8.05,17z/data=!3m1!4b1!3d12.6392!4d-8.0029"
    )
    lien.press("Enter")
    expect(equipe.get_by_text("Position : 12.6392, -8.0029")).to_be_visible()
    expect(equipe.locator(".carte-bamako canvas").first).to_be_visible()
    equipe.locator(".carte-bamako .cadre").click(position={"x": 120, "y": 200})
    expect(equipe.get_by_text("Position : 12.6392, -8.0029")).to_have_count(0)
    controle.verifier(equipe, "equipe-placer")
    lien.fill("12.6392, -8.0029")
    lien.press("Enter")
    expect(equipe.get_by_text("Position : 12.6392, -8.0029")).to_be_visible()
    for point in ("Nom", "Type", "Téléphone", "Lieu", "Horaires", "Services"):
        equipe.get_by_role("checkbox", name=f"{point} confirmé").check()
    controle.verifier(equipe, "equipe-verifier")
    equipe.get_by_role("button", name="Mettre en ligne, vérifié").click()
    expect(equipe.get_by_text("Fiche en ligne")).to_be_visible()

    controle.etape = "recherche"
    aller(public, "/")
    public.get_by_role("button", name="Maternité").click()
    public.wait_for_url(re.compile("service=maternite"))
    public.get_by_label("Que cherchez-vous").fill(nom.upper())
    public.get_by_label("Commune").select_option("commune-4")
    public.get_by_role("button", name="Chercher").click()
    expect(public.get_by_role("heading", name="1 centre")).to_be_visible()
    controle.verifier(public, "recherche")
    ordinateur = controle.page(1280)
    aller(ordinateur, "/?service=maternite")
    expect(ordinateur.get_by_role("link", name=nom, exact=True)).to_be_visible()
    controle.verifier(ordinateur, "recherche-ordinateur")
    public.get_by_role("button", name="Dents").click()
    expect(public.get_by_role("heading", name="Aucun centre trouvé")).to_be_visible()
    public.go_back()

    controle.etape = "nuit et proximité"
    aller(public, f"/?q={nom}")
    public.get_by_role("button", name="Ouvert la nuit").click()
    expect(public.get_by_role("heading", name="Aucun centre")).to_be_visible()
    public.go_back()
    expect(public.get_by_role("link", name=nom, exact=True)).to_be_visible()
    public.context.grant_permissions(["geolocation"])
    public.context.set_geolocation({"latitude": 12.6392, "longitude": -8.0029})
    public.get_by_role("button", name="Près de moi").click()
    expect(public.get_by_text("Votre position reste dans votre téléphone")).to_be_visible()
    expect(public.get_by_role("link", name=nom, exact=True)).to_be_visible()
    controle.verifier(public, "pres-de-moi")

    controle.etape = "carte"
    itineraire = "https://www.google.com/maps/dir/?api=1&destination=12.6392,-8.0029"
    expect(public.get_by_role("link", name=f"Itinéraire, {nom}")).to_have_attribute(
        "href", itineraire
    )
    with public.expect_response(lambda r: "/carte/" in r.url and r.ok):
        public.get_by_role("button", name="Carte", exact=True).click()
    public.wait_for_url(re.compile("vue=carte"))
    public.locator(".carte-bamako .cadre").get_by_role("button", name=nom).click()
    choisi = public.locator(".choisis")
    expect(choisi.get_by_role("link", name=nom)).to_be_visible()
    expect(choisi.get_by_role("link", name="Itinéraire")).to_have_attribute("href", itineraire)
    controle.verifier(public, "carte")
    aller(ordinateur, "/?vue=carte")
    expect(ordinateur.locator(".carte-bamako canvas").first).to_be_visible()
    controle.verifier(ordinateur, "carte-ordinateur")
    choisi.get_by_role("button", name="Fermer").click()
    public.get_by_role("button", name="Carte", exact=True).click()
    expect(public.locator(".carte-bamako .cadre")).to_have_count(0)

    controle.etape = "carte éteinte"
    sans_carte = controle.page()
    sans_carte.goto(f"{SANS_CARTE}/?vue=carte", wait_until="networkidle")
    fiche = sans_carte.get_by_role("link", name=nom, exact=True)
    expect(fiche).to_be_visible()
    expect(sans_carte.get_by_role("button", name="Carte", exact=True)).to_have_count(0)
    expect(sans_carte.get_by_role("link", name=f"Itinéraire, {nom}")).to_have_count(0)
    expect(sans_carte.locator(".carte-bamako")).to_have_count(0)
    fiche.click()
    sans_carte.wait_for_url("**/centre/**")
    expect(sans_carte.get_by_role("link", name="Itinéraire", exact=True)).to_be_visible()
    expect(sans_carte.get_by_role("link", name="Y aller avec Maps")).to_have_count(0)
    expect(sans_carte.locator(".carte-bamako")).to_have_count(0)
    sans_carte.context.close()

    controle.etape = "fiche"
    public.get_by_role("link", name=nom, exact=True).click()
    public.wait_for_url("**/centre/**")
    expect(public.get_by_role("link", name="Appeler 20 22 00 01")).to_have_attribute(
        "href", "tel:+22320220001"
    )
    expect(public.get_by_role("link", name="Itinéraire")).to_have_attribute("href", itineraire)
    expect(public.get_by_role("link", name="Y aller avec Maps")).to_have_attribute(
        "href", itineraire
    )
    expect(public.locator(".carte-bamako canvas").first).to_be_visible()
    public.get_by_text("Une information est fausse").click()
    controle.verifier(public, "fiche")
    aller(ordinateur, public.url.removeprefix(ADRESSE))
    controle.verifier(ordinateur, "fiche-ordinateur")
    public.get_by_label("Qu'est-ce qui est faux").select_option("horaires")
    public.get_by_role("button", name="Prévenir l'équipe").click()
    expect(public.get_by_text("Merci. L'équipe va vérifier.")).to_be_visible()

    controle.etape = "affichette"
    affichette = controle.page(800)
    aller(affichette, public.url.removeprefix(ADRESSE).split("?")[0] + "/affichette")
    expect(affichette.get_by_text(nom)).to_be_visible()
    controle.verifier(affichette, "affichette")

    controle.etape = "visites"
    aller(gestion, "/equipe/visites")
    expect(gestion.get_by_role("heading", name="Besoins cherchés")).to_be_visible()
    expect(gestion.get_by_text("Maternité").first).to_be_visible()
    controle.verifier(gestion, "equipe-visites")

    controle.etape = "retrait"
    aller(gestion, "/equipe")
    signalee = gestion.get_by_role("link", name=nom)
    expect(signalee).to_contain_text("Erreur signalée")
    controle.verifier(gestion, "equipe-file-signalement")
    signalee.click()
    gestion.wait_for_url("**/equipe/centre/**")
    gestion.get_by_text("Historique de la fiche").click()
    expect(gestion.get_by_text("Vérificatrice Annuaire").first).to_be_visible()
    controle.verifier(gestion, "equipe-historique")
    gestion.get_by_text("Retirer cette fiche").click()
    gestion.get_by_label("Pourquoi").fill("Centre fictif du parcours de contrôle")
    gestion.get_by_role("button", name="Retirer la fiche").click()
    expect(gestion.get_by_text("Fiche retirée")).to_be_visible()
    aller(gestion, "/equipe/centres")
    gestion.get_by_role("link", name=importe).click()
    gestion.wait_for_url("**/equipe/centre/**")
    gestion.get_by_text("Retirer cette fiche").click()
    gestion.get_by_label("Pourquoi").fill("Centre fictif du parcours de contrôle")
    gestion.get_by_role("button", name="Retirer la fiche").click()
    expect(gestion.get_by_text("Fiche retirée")).to_be_visible()
    aller(gestion, "/equipe/centres")
    controle.verifier(gestion, "equipe-toutes-les-fiches")
    reponse = public.request.get(public.url)
    # Le fond de carte et tout le reste viennent de nos serveurs : personne d'autre n'apprend rien.
    if controle.ailleurs:
        controle.noter(f"demandes à d'autres serveurs : {sorted(controle.ailleurs)}")
    if reponse.status != 404:
        controle.noter(f"la fiche retirée répond encore {reponse.status}")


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
    print("Parcours de l'annuaire :", "défauts" if controle.erreurs else "tout va bien")
    return 1 if controle.erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
