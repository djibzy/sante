"""Parcours de contrôle du guide des symptômes, dans un vrai navigateur : éteint par défaut, et sur
le vrai site tant que personne n'a signé son contenu ; allumé, il mène d'un endroit du corps à une
liste de centres, arrête tout devant un signe grave, ne montre aucune zone intime à un mineur, et
n'envoie rien d'autre que le soin cherché. Mêmes contrôles d'accessibilité que parcours.py.

    python essais/symptomes.py
        ANNUAIRE_ADRESSE : site ordinaire (http://localhost:3007), guide éteint
        GUIDE_ADRESSE    : site d'essai, guide allumé (http://localhost:3017), lancé avec
                           NUXT_PUBLIC_GUIDE_SYMPTOMES=true NUXT_PUBLIC_SITE_ESSAI=true
"""

import json
import os
import sys
from urllib.parse import parse_qs, urlsplit

from parcours import ADRESSE, Controle
from playwright.sync_api import Page, Request, Route, expect, sync_playwright

GUIDE = os.environ.get("GUIDE_ADRESSE", "http://localhost:3017")

# Centre fictif, rendu par le navigateur seul : rien n'est écrit dans l'annuaire.
CENTRE = {
    "id": "0194f0a0-0000-7000-8000-000000000001",
    "nom": "CSCom d'essai",
    "type": "cscom",
    "commune": "commune-4",
    "quartier": "Quartier d'essai",
    "repere": "Centre fictif",
    "telephone": "+22320220001",
    "telephone_2": "",
    "toujours_ouvert": True,
    "horaires": [None] * 7,
    "ferme_les_feries": False,
    "services": ["consultation", "dents"],
    "latitude": None,
    "longitude": None,
    "ouvert_maintenant": True,
    "verifie_le": "2026-12-20T10:00:00Z",
    "verifie_mode": "telephone",
    "a_confirmer": False,
}


def centres(route: Route) -> None:
    """Un centre pour les dents et les consultations ; aucun pour le reste."""
    service = parse_qs(urlsplit(route.request.url).query).get("service", [""])[0]
    elements = [CENTRE] if service in CENTRE["services"] else []
    corps = {
        "elements": elements,
        "total": len(elements),
        "page": 1,
        "par_page": 20,
        "besoins": [],
        "commune": None,
        "nuit": False,
    }
    route.fulfill(
        json=corps,
        headers={
            "Access-Control-Allow-Origin": GUIDE,
            "Access-Control-Allow-Credentials": "true",
        },
    )


def ouvrir(controle: Controle, envois: list[Request], largeur: int = 390) -> Page:
    page = controle.page(largeur)
    page.route("**/api/v1/centres?*", centres)
    page.goto(f"{GUIDE}/symptomes", wait_until="networkidle")
    page.on("request", lambda envoi: envois.append(envoi))
    return page


def profil(
    page: Page, age: str, sexe: str, enceinte: str = "", corps: str = "Moyenne"
) -> None:
    page.get_by_label(age).check()
    page.get_by_label(sexe).check()
    if enceinte:
        page.get_by_role("group", name="Est-elle enceinte ?").get_by_label(enceinte).check()
    page.get_by_role("group", name="Le corps le plus proche").get_by_label(corps).check()
    page.get_by_role("button", name="Continuer").click()


def parcours(controle: Controle) -> None:
    controle.etape = "éteint"
    for chemin in ("/symptomes", "/symptomes/relecture"):
        page = controle.page()
        reponse = page.request.get(f"{ADRESSE}{chemin}")
        if reponse.status != 404:
            controle.erreurs.append(f"guide éteint : {chemin} répond {reponse.status}")
    page.goto(ADRESSE, wait_until="networkidle")
    expect(page.get_by_role("link", name="Quel soin chercher ?")).to_have_count(0)

    envois: list[Request] = []
    controle.etape = "homme, dents"
    page = ouvrir(controle, envois)
    expect(page.get_by_text("pas encore relu par un soignant")).to_be_visible()
    controle.verifier(page, "guide-profil")
    profil(page, "18 à 64 ans", "Un homme")
    controle.verifier(page, "guide-dangers")
    page.get_by_role("button", name="Aucun de ces signes").click()
    expect(page.locator("[data-zone=intime]")).to_have_count(1)
    controle.verifier(page, "guide-corps-homme")
    page.get_by_role("button", name="De dos").click()
    expect(page.locator("[data-zone=dos]")).to_have_count(1)
    controle.verifier(page, "guide-corps-homme-dos")
    page.get_by_role("button", name="De face").click()
    page.locator("[data-zone=tete] polygon").click()
    controle.verifier(page, "guide-symptomes-tete")
    page.get_by_role("button", name="Mal de dent").click()
    controle.verifier(page, "guide-details")
    page.get_by_label("Supportable").check()
    page.get_by_role("button", name="Voir la réponse").click()
    expect(page.get_by_role("heading", name="dans les prochains jours")).to_be_visible()
    expect(page.get_by_role("link", name="CSCom d'essai", exact=True)).to_be_visible()
    controle.verifier(page, "guide-reponse-jours")
    page.get_by_role("button", name="Recommencer").click()
    expect(page.get_by_label("18 à 64 ans")).not_to_be_checked()

    controle.etape = "grossesse, danger"
    page = ouvrir(controle, envois)
    profil(page, "18 à 64 ans", "Une femme", "Oui")
    page.get_by_label("Enceinte : saigne").check()
    page.get_by_role("button", name="Voir quoi faire").click()
    expect(page.get_by_role("heading", name="Allez-y maintenant")).to_be_visible()
    expect(page.get_by_role("link", name="Protection civile : 122")).to_have_attribute(
        "href", "tel:122"
    )
    # Aucun centre d'urgence dans l'annuaire : la page le dit et montre les consultations.
    expect(page.get_by_text("Voici ceux qui font des consultations")).to_be_visible()
    controle.verifier(page, "guide-urgence")

    controle.etape = "femme, ordinateur"
    page = ouvrir(controle, envois, 1280)
    profil(page, "18 à 64 ans", "Une femme", "Non")
    page.get_by_role("button", name="Aucun de ces signes").click()
    controle.verifier(page, "guide-corps-femme")
    for zone in ("tete", "cou", "poitrine", "ventre", "intime", "bras", "jambes"):
        page.locator(f"[data-zone={zone}] polygon").first.click()
        expect(page.get_by_role("heading", name="Qu'est-ce qui gêne le plus ?")).to_be_visible()
        page.get_by_role("button", name="Retour").click()
    page.get_by_role("button", name="De dos").click()
    controle.verifier(page, "guide-corps-femme-dos")
    page.get_by_role("button", name="Partout, ou je ne sais pas où").click()
    page.get_by_role("button", name="Fièvre", exact=True).click()
    page.get_by_label("Respire vite").check()
    page.get_by_label("Supportable").check()
    page.get_by_role("button", name="Voir la réponse").click()
    expect(page.get_by_role("heading", name="Allez-y maintenant")).to_be_visible()

    controle.etape = "mineur"
    page = ouvrir(controle, envois)
    profil(page, "5 à 11 ans", "Un homme")
    page.get_by_role("button", name="Aucun de ces signes").click()
    expect(page.locator("[data-zone=bras]")).to_have_count(1)
    expect(page.locator("[data-zone=intime]")).to_have_count(0)
    page.get_by_role("button", name="Un endroit intime").click()
    expect(page.locator(".choix button")).to_have_count(1)
    page.get_by_role("button", name="Problème à un endroit intime").click()
    page.get_by_label("Supportable").check()
    page.get_by_role("button", name="Voir la réponse").click()
    expect(page.get_by_role("heading", name="aujourd'hui")).to_be_visible()
    controle.verifier(page, "guide-mineur")

    controle.etape = "corpulence"
    page = ouvrir(controle, envois)
    page.get_by_label("18 à 64 ans").check()
    page.get_by_label("Un homme").check()
    expect(page.locator(".corpulences img")).to_have_count(5)
    page.get_by_role("group", name="Le corps le plus proche").get_by_label("Très forte").check()
    controle.verifier(page, "guide-corpulences")
    page.get_by_role("button", name="Continuer").click()
    page.get_by_role("button", name="Aucun de ces signes").click()
    expect(page.locator(".image img")).to_have_attribute("src", "/corps/homme-obese.webp")
    controle.verifier(page, "guide-corps-obese")
    page.get_by_role("button", name="Tête, yeux, bouche").click()
    page.get_by_role("button", name="Vertiges, malaise").click()
    page.get_by_label("Supportable").check()
    page.get_by_role("button", name="Voir la réponse").click()
    expect(page.get_by_role("heading", name="aujourd'hui")).to_be_visible()
    expect(page.get_by_text("mesure votre tension")).to_be_visible()
    controle.verifier(page, "guide-reponse-obese")

    controle.etape = "enfant très maigre"
    page = ouvrir(controle, envois)
    profil(page, "3 mois à 4 ans", "Une femme", corps="Très maigre")
    page.get_by_role("button", name="Aucun de ces signes").click()
    controle.verifier(page, "guide-corps-maigre")
    page.get_by_role("button", name="Ventre", exact=True).click()
    page.get_by_role("button", name="Diarrhée").click()
    page.get_by_label("Supportable").check()
    page.get_by_role("button", name="Voir la réponse").click()
    expect(page.get_by_role("heading", name="Allez-y maintenant")).to_be_visible()

    controle.etape = "rien ne part"
    if not page.url.endswith("/symptomes"):
        controle.erreurs.append(f"l'adresse de la page a changé : {page.url}")
    garde = page.evaluate("JSON.stringify([{...localStorage}, {...sessionStorage}, document.cookie])")
    for mot in ("intime", "5 à 11", "enfant", "obese", "maigre"):
        if mot in garde:
            controle.erreurs.append(f"le téléphone garde une réponse : {garde}")
    for envoi in envois:
        adresse = urlsplit(envoi.url)
        if adresse.path == "/api/v1/centres":
            inconnus = set(parse_qs(adresse.query)) - {"service", "commune"}
            if inconnus or envoi.method != "GET":
                controle.erreurs.append(f"envoi inattendu : {envoi.method} {envoi.url}")
        elif envoi.post_data and "/auth/" not in adresse.path:
            controle.erreurs.append(f"envoi inattendu : {envoi.url} {envoi.post_data[:200]}")
    if not any("/api/v1/centres" in e.url for e in envois):
        controle.erreurs.append(json.dumps("aucune recherche de centre n'est partie"))

    controle.etape = "relecture"
    page = controle.page(1000)
    page.goto(f"{GUIDE}/symptomes/relecture", wait_until="networkidle")
    expect(page.get_by_role("heading", name="fiche de relecture")).to_be_visible()
    controle.verifier(page, "guide-relecture")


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
    print("Guide des symptômes :", "défauts" if controle.erreurs else "tout va bien")
    return 1 if controle.erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
