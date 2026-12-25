"""Parcours de contrôle de l'entretien du linge, dans un vrai navigateur : chaque page s'affiche
et s'hydrate sans erreur, passe les règles WCAG 2.1 A et AA vérifiées par axe-core (défauts
graves et critiques), ne déborde pas d'un écran de téléphone, et le service marche de bout en
bout : une structure demande une visite, la gestion signe le contrat, l'agent enlève le linge en
le comptant, le dépose chez le partenaire, le rend avec une pièce manquante, le relevé du mois
tombe juste ; l'agent de terrain n'a pas accès à la gestion. L'agent compte aussi sans réseau : la
saisie part au retour du réseau. La pièce manquante se règle, le mois passé se facture et se paie, le
partenaire dit « c'est prêt », le studio va de l'offre à la publication validée. Sur un réseau lent, ce qui est tapé
et envoyé avant que la page soit prête n'est pas perdu.

Les services, l'interface, les données de démonstration (prestations.donnees_demo) et deux
comptes de l'équipe doivent exister (voir .github/workflows/ci.yml).

    python essais/parcours.py        # PRESTATIONS_ADRESSE=http://localhost:3001 par défaut
"""

import os
import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from playwright.sync_api import Browser, BrowserContext, Page, expect, sync_playwright

ADRESSE = os.environ.get("PRESTATIONS_ADRESSE", "http://localhost:3001")
GESTION = os.environ.get("PRESTATIONS_GESTION_TELEPHONE", "70 00 00 03")
TERRAIN = os.environ.get("PRESTATIONS_TERRAIN_TELEPHONE", "70 00 00 04")
MOT_DE_PASSE = os.environ.get("PRESTATIONS_MOT_DE_PASSE", "prestations-equipe-2026")
AXE = (Path(__file__).resolve().parents[1] / "node_modules" / "axe-core" / "axe.min.js").read_text()
REGLES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]
# 401 : pages de l'équipe avant connexion. ERR_INTERNET_DISCONNECTED : la tournée sans réseau, exprès. NUXT_E5002 : manifeste interrompu par la navigation.
IGNORES = ("401", "NUXT_E5002", "ERR_INTERNET_DISCONNECTED")
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


class Controle:
    def __init__(self, navigateur: Browser) -> None:
        self.navigateur = navigateur
        self.erreurs: list[str] = []
        self.etape = ""

    def contexte(self, largeur: int = 390) -> BrowserContext:
        contexte = self.navigateur.new_context(viewport={"width": largeur, "height": 844})
        contexte.on("console", lambda m: self.noter(m.text) if m.type == "error" else None)
        contexte.on(
            "page", lambda page: page.on("pageerror", lambda e: self.noter(f"exception : {e}"))
        )
        return contexte

    def noter(self, texte: str) -> None:
        if not any(i in texte for i in IGNORES):
            self.erreurs.append(f"{self.etape} : {texte}")

    def verifier(self, page: Page, etape: str) -> None:
        """Accessibilité et largeur, sur la page telle qu'elle est affichée."""
        self.etape = etape
        page.evaluate(AXE)
        defauts = page.evaluate(
            """async (regles) => (await axe.run(document, { runOnly: { type: 'tag', values: regles } }))
              .violations.filter(v => ['serious', 'critical'].includes(v.impact))
              .map(v => `${v.id} (${v.nodes.length}) : ${v.nodes[0].target.join(' ')}`)""",
            REGLES,
        )
        self.erreurs.extend(f"{etape} : accessibilité, {d}" for d in defauts)
        largeur = page.viewport_size["width"] if page.viewport_size else 390
        if page.evaluate("document.documentElement.scrollWidth") > largeur + 1:
            self.erreurs.append(f"{etape} : la page déborde de l'écran")


def reseau_lent(controle: Controle) -> None:
    """Les scripts de la page sont retenus le temps de taper et d'envoyer, comme sur un réseau
    lent : une fois libérés, la saisie est toujours là et l'envoi part (charte commune)."""
    controle.etape = "réseau lent"
    page = controle.contexte().new_page()
    retenus: list = []
    libres = {"oui": False}

    def retenir(route) -> None:  # noqa: ANN001
        if libres["oui"]:
            route.continue_()
        else:
            retenus.append(route)

    page.route(lambda url: "/_nuxt/" in url and url.split("?")[0].endswith(".js"), retenir)

    def liberer() -> None:
        libres["oui"] = True
        for route in retenus:
            route.continue_()
        retenus.clear()

    page.goto(f"{ADRESSE}/entretien-du-linge", wait_until="commit")
    page.wait_for_selector("#structure")
    page.fill("#structure", "Clinique du réseau lent")
    page.select_option("#type", "maternite")
    liberer()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    if (page.input_value("#structure"), page.input_value("#type")) != (
        "Clinique du réseau lent",
        "maternite",
    ):
        controle.erreurs.append("réseau lent : la saisie faite avant le chargement est perdue")

    libres["oui"] = False
    page.goto(f"{ADRESSE}/connexion", wait_until="commit")
    page.wait_for_selector("#mot-de-passe")
    page.fill("#telephone", TERRAIN)
    page.fill("#mot-de-passe", MOT_DE_PASSE)
    page.click("button[type=submit]")  # trop tôt : retenu, puis rejoué
    liberer()
    page.wait_for_url(f"{ADRESSE}/equipe")


def connecter(controle: Controle, telephone: str, largeur: int = 390) -> Page:
    page = controle.contexte(largeur).new_page()
    page.goto(f"{ADRESSE}/connexion", wait_until="networkidle")
    page.get_by_label("Numéro de téléphone").fill(telephone)
    page.get_by_label("Mot de passe").fill(MOT_DE_PASSE)
    page.get_by_role("button", name="Se connecter").click()
    page.wait_for_url(f"{ADRESSE}/equipe")
    page.wait_for_load_state("networkidle")
    return page


def sans_reseau(controle: Controle, agent: Page) -> None:
    """Le réseau tombe : la tournée s'ouvre depuis le téléphone, l'enlèvement et le dépôt y sont
    gardés, et partent d'eux-mêmes quand il revient."""
    controle.etape = "sans réseau"
    agent.goto(f"{ADRESSE}/equipe/tournee", wait_until="networkidle")
    nom = "Clinique de démonstration"
    passage = agent.locator(".passage", has_text=nom)
    if not passage.count():  # pas son jour : elle a appelé
        agent.get_by_role("button", name="Prévoir une collecte").click()
        agent.get_by_label("Structure", exact=True).select_option(label=f"{nom} (CT-101)")
        controle.verifier(agent, "prévoir une collecte")
        agent.get_by_role("button", name="Prévoir cette collecte").click()
        expect(passage).to_be_visible()
    agent.evaluate("navigator.serviceWorker.ready.then(() => null)")
    agent.goto(f"{ADRESSE}/equipe/tournee", wait_until="networkidle")
    agent.context.set_offline(True)
    agent.reload()
    expect(agent.get_by_text("Pas de réseau. Voici la tournée gardée")).to_be_visible()
    passage.get_by_role("button", name="Enlever le linge").click()
    passage.locator("#enlevement-CT-101-drap").fill("4")
    passage.get_by_label("Remis par (nom, fonction)").fill("Awa, lingère")
    passage.get_by_text("Faire signer la structure").click()
    zone = passage.locator("canvas")
    zone.scroll_into_view_if_needed()
    cadre = zone.bounding_box()
    assert cadre is not None
    agent.mouse.move(cadre["x"] + 30, cadre["y"] + 60)
    agent.mouse.down()
    agent.mouse.move(cadre["x"] + 150, cadre["y"] + 20, steps=5)
    agent.mouse.up()
    passage.get_by_role("button", name="Valider 4 pièces").click()
    expect(agent.get_by_role("heading", name="1 saisie à envoyer")).to_be_visible()
    controle.verifier(agent, "tournée sans réseau")
    passage.get_by_label("Partenaire").select_option(
        label="Pressing de démonstration (Hamdallaye, Bamako)"
    )
    passage.get_by_role("button", name="Déposé chez le partenaire").click()
    expect(agent.get_by_role("heading", name="2 saisies à envoyer")).to_be_visible()
    agent.context.set_offline(False)
    expect(agent.get_by_text("à envoyer")).to_have_count(0, timeout=40_000)
    expect(passage).to_contain_text("4 pièces enlevées, remises par Awa, lingère")
    expect(passage.locator(".pastille").first).to_have_text("Chez le partenaire")
    passage.get_by_role("link", name="BC-").click()
    expect(agent.get_by_alt_text("Signature à l'enlèvement")).to_be_visible()
    controle.verifier(agent, "bon signé")


def piece_manquante(controle: Controle, gestion: Page, bon: str, chemin_lien: str) -> None:
    """Retrouver le bon par son numéro, corriger puis régler ; la structure le voit sur son lien."""
    controle.etape = "pièce manquante"
    gestion.goto(f"{ADRESSE}/equipe", wait_until="networkidle")
    gestion.get_by_label("Chercher un bon").fill(bon)
    gestion.get_by_role("button", name="Chercher").click()
    gestion.get_by_role("link", name=bon).click()
    gestion.get_by_label("Ce qu'elle est devenue").select_option("remplacee")
    controle.verifier(gestion, "régler une pièce")
    gestion.get_by_role("button", name="Régler", exact=True).click()
    expect(gestion.locator(".manquantes")).to_contain_text("Tout est réglé")
    structure = controle.contexte().new_page()
    structure.goto(f"{ADRESSE}{chemin_lien}", wait_until="networkidle")
    structure.locator("summary").first.click()
    expect(structure.locator(".lignes").first).to_contain_text("1 remplacée")
    controle.verifier(structure, "la structure suit son linge")
    structure.context.close()


def facture(controle: Controle, gestion: Page) -> None:
    """Le mois passé : factures envoyées par lien, un paiement en partie, le PDF chez la structure."""
    controle.etape = "facture"
    mois = (datetime.now(UTC).replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    gestion.goto(f"{ADRESSE}/equipe/releves", wait_until="networkidle")
    gestion.locator("#mois").fill(mois)
    gestion.get_by_role("button", name="Tout facturer et envoyer").click()
    gestion.get_by_role("button", name="Oui, envoyer").click()
    lien = gestion.locator(".envois .lien-copiable").first.input_value()
    controle.verifier(gestion, "factures du mois")
    panneau = gestion.locator(".facture").first
    panneau.get_by_role("button", name="Noter un paiement").click()
    panneau.get_by_label("Montant reçu (FCFA)").fill("1000")
    panneau.get_by_label("Moyen").select_option("orange_money")
    controle.verifier(gestion, "noter un paiement")
    panneau.get_by_role("button", name="Enregistrer le paiement").click()
    expect(panneau).to_contain_text("payé 1 000 FCFA")
    structure = controle.contexte().new_page()
    structure.goto(f"{ADRESSE}/facture/" + lien.split("/facture/", 1)[1], wait_until="networkidle")
    expect(structure.get_by_text("Déjà payé : 1 000 FCFA")).to_be_visible()
    controle.verifier(structure, "facture par lien")
    pdf = structure.request.get(
        structure.get_by_role("link", name="Ouvrir la facture (PDF)").get_attribute("href") or ""
    )
    if not pdf.ok or not pdf.body().startswith(b"%PDF"):
        controle.erreurs.append("facture : le PDF du lien ne s'ouvre pas")
    structure.context.close()


def partenaire(controle: Controle, gestion: Page, agent: Page) -> None:
    """Le partenaire ouvre son écran et dit « c'est prêt » ; il ne lit pas le nom de la structure."""
    controle.etape = "partenaire"
    gestion.goto(f"{ADRESSE}/equipe/partenaires", wait_until="networkidle")
    carte = gestion.locator(".partenaire", has_text="Pressing de démonstration")
    carte.get_by_role("button", name="Lui ouvrir son écran").click()
    lien = carte.get_by_label("Lien de son écran").input_value()
    page = controle.contexte().new_page()
    page.goto(f"{ADRESSE}/partenaire/" + lien.split("/partenaire/", 1)[1], wait_until="networkidle")
    controle.verifier(page, "écran du partenaire")
    if "Clinique" in page.locator(".page-partenaire").inner_text():
        controle.erreurs.append("partenaire : le nom d'une structure s'affiche")
    page.get_by_role("button", name="C'est prêt").first.click()
    expect(page.get_by_text("Prêt, nous passons le prendre")).to_be_visible()
    page.context.close()


def projet_du_studio(controle: Controle, gestion: Page, structure: str) -> None:
    """Demande, offre, accord, publication à revoir puis validée, bilan."""
    controle.etape = "studio"
    page = controle.contexte().new_page()
    page.goto(f"{ADRESSE}/studio?service=gestion_pages#demande", wait_until="networkidle")
    controle.verifier(page, "/studio")
    page.get_by_label("Nom de la structure").fill(f"{structure} studio")
    page.get_by_label("Type de structure").select_option("clinique")
    page.get_by_label("Votre nom et votre fonction").fill("Awa Traoré, directrice")
    page.get_by_label("Téléphone").fill("76 11 22 33")
    page.get_by_label("Quartier et ville").fill("Badalabougou, Bamako")
    page.get_by_role("button", name="Envoyer la demande").click()
    expect(page.get_by_role("heading", name="Demande envoyée")).to_be_visible()

    gestion.goto(f"{ADRESSE}/equipe/demandes?service=studio", wait_until="networkidle")
    carte = gestion.locator(".demande", has_text=f"{structure} studio")
    carte.get_by_role("button", name="Écrire l'offre").click()
    carte.get_by_label("Prix (FCFA par mois)").fill("75000")
    carte.get_by_role("button", name="Enregistrer l'offre").click()
    gestion.wait_for_url("**/equipe/studio/ST-*")
    gestion.get_by_role("button", name="Envoyer l'offre").click()
    lien = gestion.get_by_label("Lien du projet").input_value()
    page.goto(f"{ADRESSE}/projet/" + lien.split("/projet/", 1)[1], wait_until="networkidle")
    controle.verifier(page, "offre du studio")
    page.get_by_label("Votre nom et votre fonction").fill("Awa Traoré, directrice")
    page.get_by_role("button", name="J'accepte cette offre").click()
    expect(page.get_by_text("Acceptée par Awa Traoré, directrice")).to_be_visible()

    gestion.reload(wait_until="networkidle")
    gestion.get_by_role("button", name="Ajouter une publication").click()
    gestion.get_by_label("Texte exact").fill("Journée de dépistage de la tension, samedi à 9 h.")
    gestion.get_by_role("button", name="Proposer").click()
    expect(gestion.get_by_role("button", name="Demander l'accord (1)")).to_be_visible()
    page.reload(wait_until="networkidle")
    page.get_by_label("Votre nom et votre fonction").fill("Awa Traoré")
    page.get_by_role("button", name="À revoir").click()
    page.get_by_label("Ce qu'il faut changer").fill("Plutôt à 8 h.")
    controle.verifier(page, "publication à valider")
    page.get_by_role("button", name="Demander ce changement").click()
    expect(page.get_by_text("Vous avez demandé : Plutôt à 8 h.")).to_be_visible()

    gestion.reload(wait_until="networkidle")
    gestion.get_by_role("button", name="Retoucher").click()
    gestion.get_by_label("Texte exact").fill("Journée de dépistage de la tension, samedi à 8 h.")
    gestion.get_by_role("button", name="Proposer").click()
    expect(gestion.get_by_role("button", name="Demander l'accord (1)")).to_be_visible()
    page.reload(wait_until="networkidle")
    page.get_by_label("Votre nom et votre fonction").fill("Awa Traoré")
    page.get_by_role("button", name="D'accord pour publier").click()
    expect(page.locator(".publication .pastille")).to_have_text("Validée")
    page.context.close()

    gestion.reload(wait_until="networkidle")
    gestion.get_by_role("button", name="C'est publié").click()
    expect(gestion.locator(".publication .pastille")).to_have_text("Publiée")
    gestion.get_by_label("Messages reçus").fill("42")
    gestion.get_by_role("button", name="Enregistrer le bilan").click()
    expect(gestion.get_by_text("1 publication, 42 messages reçus")).to_be_visible()
    controle.verifier(gestion, "projet du studio")


def reglages(controle: Controle, gestion: Page) -> None:
    """Les règles, un jour férié, une personne ajoutée à l'équipe puis retirée."""
    controle.etape = "réglages"
    gestion.goto(f"{ADRESSE}/equipe/reglages", wait_until="networkidle")
    gestion.get_by_label("RCCM et NIF").fill("RCCM : essai · NIF : essai")
    gestion.get_by_label("Coût d'un passage, essence et temps (FCFA)").fill("1500")
    gestion.get_by_role("button", name="Enregistrer", exact=True).click()
    expect(gestion.get_by_text("Réglages enregistrés.")).to_be_visible()
    gestion.get_by_label("Jour", exact=True).fill(f"{datetime.now(UTC).year}-12-30")
    gestion.get_by_label("Fête").fill("Fête d'essai")
    gestion.get_by_role("button", name="Ajouter ce jour").click()
    gestion.get_by_role("button", name="Retirer Fête d'essai").click()
    expect(gestion.get_by_text("Fête d'essai retiré.")).to_be_visible()
    gestion.get_by_label("Téléphone de son compte Yasal Santé").fill(TERRAIN)
    gestion.get_by_role("button", name="Ajouter à l'équipe").click()
    expect(gestion.get_by_text("fait partie de l'équipe")).to_be_visible()
    controle.verifier(gestion, "équipe")
    gestion.goto(f"{ADRESSE}/equipe/releves", wait_until="networkidle")
    expect(gestion.get_by_text("Marge après la tournée")).to_be_visible()


def main() -> int:
    maintenant = datetime.now(UTC)
    jour_du_contrat = JOURS[maintenant.isoweekday() - 1]
    structure = f"Clinique Parcours {random.randint(1000, 9999)}"
    telephone = f"7{random.randint(1, 9)} {random.randint(10, 99)} {random.randint(10, 99)} {random.randint(10, 99)}"
    with sync_playwright() as p:
        controle = Controle(p.chromium.launch())
        reseau_lent(controle)

        # La structure découvre l'offre et demande une visite.
        page = controle.contexte().new_page()
        for chemin in ("/", "/entretien-du-linge", "/connexion"):
            page.goto(f"{ADRESSE}{chemin}", wait_until="networkidle")
            controle.verifier(page, chemin)
        page.goto(f"{ADRESSE}/entretien-du-linge", wait_until="networkidle")
        page.get_by_label("Nombre de lits").fill("20")
        page.get_by_label("Soignants en tenue").fill("10")
        expect(page.get_by_text("Environ 210 pièces par semaine")).to_be_visible()
        page.get_by_role("button", name="Reporter dans ma demande").click()
        page.get_by_label("Nom de la structure").fill(structure)
        page.get_by_label("Type de structure").select_option("clinique")
        page.get_by_label("Votre nom et votre fonction").fill("Awa Traoré, surveillante générale")
        page.get_by_label("Téléphone").fill(telephone)
        page.get_by_label("Quartier et ville").fill("Badalabougou, Bamako")
        page.get_by_role("button", name="Envoyer la demande").click()
        expect(page.get_by_role("heading", name="Demande envoyée")).to_be_visible()
        controle.verifier(page, "demande envoyée")

        # La gestion rappelle, puis signe le contrat (collecte le jour même, à la pièce).
        gestion = connecter(controle, GESTION, 1280)
        for chemin in (
            "/equipe",
            "/equipe/demandes",
            "/equipe/demandes?onglet=projets",
            "/equipe/contrats",
            "/equipe/partenaires",
            "/equipe/releves",
            "/equipe/collectes",
            "/equipe/reglages",
            "/equipe/tournee",
        ):
            gestion.goto(f"{ADRESSE}{chemin}", wait_until="networkidle")
            controle.verifier(gestion, chemin)
        gestion.goto(f"{ADRESSE}/equipe/demandes", wait_until="networkidle")
        carte = gestion.locator(".demande", has_text=structure)
        expect(carte).to_contain_text("210 pièces par semaine")
        carte.get_by_role("link", name="Signer le contrat").click()
        gestion.wait_for_url("**/equipe/contrats/nouveau?demande=*")
        expect(gestion.get_by_label("Nom", exact=True)).to_have_value(structure)
        gestion.get_by_label(jour_du_contrat, exact=True).check()
        gestion.get_by_label("Retour promis (jours, dimanche exclu)").fill("2")
        gestion.get_by_label("Partenaire par défaut").select_option(
            label="Pressing de démonstration"
        )
        for article, prix in (("blouse", "500"), ("drap", "700"), ("taie", "250")):
            gestion.locator(f"#tarif-{article}").fill(prix)
        # Estimation du mois avec les volumes de la demande : 520 draps, 260 taies, 130 blouses.
        estimation = gestion.locator(".estimation")
        expect(estimation).to_contain_text("494 000 FCFA")
        expect(estimation).to_contain_text("208 000 FCFA (42 %)")
        controle.verifier(gestion, "nouveau contrat")
        gestion.get_by_role("button", name="Signer le contrat").click()
        gestion.wait_for_url("**/equipe/contrats/CT-*")
        contrat = gestion.url.rsplit("/", 1)[-1]

        # La messagerie : la gestion envoie le lien de suivi, la structure écrit, la gestion répond.
        controle.etape = "messagerie"
        gestion.get_by_role("button", name="Envoyer le lien de suivi").click()
        # Aucun compte SMS ici : l'écran le dit, et propose WhatsApp.
        expect(gestion.get_by_text("Aucun SMS n'est parti")).to_be_visible()
        lien = gestion.get_by_label("Lien de suivi", exact=True).input_value()
        chemin_lien = "/contrat/" + lien.split("/contrat/", 1)[1]
        structure_page = controle.contexte().new_page()
        structure_page.goto(f"{ADRESSE}/contrat/{contrat}", wait_until="networkidle")  # sans clé
        expect(structure_page.get_by_text("Ce lien est incomplet")).to_be_visible()
        structure_page.goto(f"{ADRESSE}{chemin_lien}", wait_until="networkidle")
        controle.verifier(structure_page, "suivi par la structure")
        structure_page.get_by_label("Écrire à Yasal Santé").fill(
            "Pouvez-vous passer à 8 h demain ?"
        )
        structure_page.get_by_role("button", name="Envoyer", exact=True).click()
        expect(structure_page.locator(".texte")).to_have_text("Pouvez-vous passer à 8 h demain ?")
        gestion.goto(f"{ADRESSE}/equipe/contrats", wait_until="networkidle")
        expect(gestion.locator("tr", has_text=contrat)).to_contain_text("1 message")
        gestion.goto(f"{ADRESSE}/equipe/contrats/{contrat}", wait_until="networkidle")
        gestion.get_by_label("Écrire à la structure").fill("Oui, nous passerons à 8 h.")
        controle.verifier(gestion, "messages du contrat")
        gestion.get_by_role("button", name="Envoyer", exact=True).click()
        expect(gestion.locator(".fil .texte").last).to_have_text("Oui, nous passerons à 8 h.")
        structure_page.reload(wait_until="networkidle")
        expect(structure_page.locator(".texte").last).to_have_text("Oui, nous passerons à 8 h.")
        structure_page.context.close()

        # L'agent compte le linge à l'enlèvement, le dépose, puis le rend au jour promis.
        controle.etape = "tournée"
        agent = connecter(controle, TERRAIN)
        expect(agent.get_by_role("link", name="Demandes")).to_have_count(0)
        agent.goto(f"{ADRESSE}/equipe/tournee", wait_until="networkidle")
        passage = agent.locator(".passage", has_text=structure)
        passage.get_by_role("button", name="Enlever le linge").click()
        agent.locator(f"#enlevement-{contrat}-drap").fill("12")
        agent.locator(f"#enlevement-{contrat}-blouse").fill("5")
        plus = passage.get_by_role("button", name="Taie d'oreiller : une pièce de plus")
        plus.click()
        plus.click()
        passage.get_by_label("Remis par (nom, fonction)").fill("Mariam, lingère")
        controle.verifier(agent, "enlèvement")
        passage.get_by_role("button", name="Valider 19 pièces").click()
        expect(agent.locator(".alerte-succes")).to_contain_text("19 pièces enlevées")
        expect(agent.get_by_text("Aucun SMS n'est parti")).to_be_visible()
        depot = agent.locator(".carte-collecte", has_text=structure).first
        bon = depot.locator(".reference").inner_text()
        depot.get_by_role("button", name="Déposé chez le partenaire").click()
        expect(agent.locator(".alerte-succes")).to_contain_text(
            f"{bon} : déposée chez Pressing de démonstration"
        )
        # Assez loin pour passer un dimanche ou un jour férié : le linge promis y attend toujours.
        plus_tard = (maintenant + timedelta(days=10)).date().isoformat()
        agent.goto(
            f"{ADRESSE}/equipe/tournee?jour={plus_tard}",
            wait_until="networkidle",
        )
        a_rendre = agent.locator(".carte-collecte", has_text=bon)
        a_rendre.get_by_role("button", name="Rendre et recompter").click()
        a_rendre.get_by_label("Drap").fill("11")
        a_rendre.get_by_label("Reçu par (nom, fonction)").fill("Mariam, lingère")
        controle.verifier(agent, "retour")
        a_rendre.get_by_role("button", name="Valider le retour").click()
        expect(agent.locator(".alerte-succes")).to_contain_text(
            f"{bon} : rendue, 1 pièce(s) manquante(s)"
        )
        agent.goto(f"{ADRESSE}/equipe/collectes/{bon}", wait_until="networkidle")
        expect(agent.locator(".manquantes")).to_contain_text("1 pièce manquante au retour")
        expect(agent.locator(".manquantes")).to_contain_text("Reste à régler : 1 drap")
        controle.verifier(agent, "bon de collecte")
        sans_reseau(controle, agent)
        agent.goto(f"{ADRESSE}/equipe/releves", wait_until="networkidle")
        expect(agent.get_by_text("Ce compte n'a pas accès à cet écran.")).to_be_visible()

        # Le relevé du mois : 11 draps à 700, 5 blouses à 500, 2 taies à 250 ; le pressing
        # facture 400, 300 et 150.
        controle.etape = "relevés"
        gestion.goto(f"{ADRESSE}/equipe/releves", wait_until="networkidle")
        ligne = gestion.locator("tr", has_text=contrat)
        expect(ligne).to_contain_text("10 700 FCFA")
        expect(ligne).to_contain_text("6 200 FCFA")
        expect(ligne).to_contain_text("4 500 FCFA")
        with gestion.expect_download() as telechargement:
            ligne.get_by_role("button", name="PDF").click()
        if not telechargement.value.suggested_filename.startswith(f"releve-{contrat}-"):
            controle.erreurs.append("relevés : nom du PDF inattendu")

        piece_manquante(controle, gestion, bon, chemin_lien)
        facture(controle, gestion)
        partenaire(controle, gestion, agent)
        projet_du_studio(controle, gestion, structure)
        reglages(controle, gestion)
        gestion.get_by_role("button", name="Se déconnecter").click()
        gestion.get_by_role("button", name="Oui, me déconnecter").click()
        gestion.wait_for_url(f"{ADRESSE}/connexion")

    for erreur in controle.erreurs:
        print(f"✗ {erreur}")
    print(f"Entretien du linge : demande, contrat {contrat}, bon {bon}, relevé.")
    return 1 if controle.erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
