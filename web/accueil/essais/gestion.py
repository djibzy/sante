"""Parcours de l'espace de gestion, dans un vrai navigateur, sur téléphone et sur ordinateur : une
vérificatrice sans droit de publier finit une fiche de l'annuaire, qui attend l'accord ; la
direction la renvoie avec un motif, puis met en ligne la suivante ; elle confie une tâche, que la
vérificatrice coche ; elle rappelle un brouillon, puis lui donne le droit de publier seule. Chaque
écran passe les règles WCAG 2.1 A et AA (axe-core, défauts graves et critiques).

Comptes, Annuaire, Professionnels, Formation, Campagnes, les interfaces de l'accueil et de
l'annuaire doivent tourner, et les deux comptes exister (voir .github/workflows/ci.yml).

    python essais/gestion.py        # ACCUEIL_ADRESSE=http://localhost:3006 par défaut
"""

import os
import random
import sys

from parcours import controler
from playwright.sync_api import Browser, Page, expect, sync_playwright

ADRESSE = os.environ.get("ACCUEIL_ADRESSE", "http://localhost:3006")
ANNUAIRE = os.environ.get("ANNUAIRE_ADRESSE", "http://localhost:3007")
DIRECTION = os.environ.get("GESTION_DIRECTION_TELEPHONE", "70 00 00 02")
MOT_DE_PASSE_DIRECTION = os.environ.get("GESTION_DIRECTION_MOT_DE_PASSE", "direction-yasal-2026")
MEMBRE = os.environ.get("GESTION_MEMBRE_TELEPHONE", "70 00 00 52")
MOT_DE_PASSE_MEMBRE = os.environ.get("GESTION_MEMBRE_MOT_DE_PASSE", "annuaire-equipe-2026")
NOM_MEMBRE = os.environ.get("GESTION_MEMBRE_NOM", "Nouvelle Vérificatrice")
CAPTURES = os.environ.get("GESTION_CAPTURES")  # dossier où garder une image de chaque écran
# 401 : session absente avant connexion. 403 : l'accord demandé, et les outils où l'on n'a rien.
IGNORES = ("401", "403", "409", "NUXT_E5002")


def ouvrir(navigateur: Browser, largeur: int, nom: str, erreurs: list[str]) -> Page:
    contexte = navigateur.new_context(
        viewport={"width": largeur, "height": 844}, locale="fr-FR", timezone_id="Africa/Bamako"
    )
    contexte.on(
        "console",
        lambda m: (
            erreurs.append(f"{nom} : {m.text}")
            if m.type == "error" and not any(i in m.text for i in IGNORES)
            else None
        ),
    )
    page = contexte.new_page()
    page.on("pageerror", lambda x: erreurs.append(f"{nom} : exception {x}"))
    return page


def voir(page: Page, etape: str, erreurs: list[str]) -> None:
    controler(page, etape, erreurs)
    if CAPTURES:
        page.screenshot(path=f"{CAPTURES}/{etape}.png", full_page=True)


def entrer(page: Page, telephone: str, mot_de_passe: str) -> None:
    page.goto(f"{ADRESSE}/gestion", wait_until="networkidle")
    page.get_by_label("Votre numéro de téléphone").fill(telephone)
    page.get_by_label("Votre mot de passe").fill(mot_de_passe)
    page.get_by_role("button", name="Se connecter").click()


def ajouter(page: Page, nom: str) -> None:
    page.goto(f"{ANNUAIRE}/equipe/ajouter", wait_until="networkidle")
    page.get_by_label("Nom du centre").fill(nom)
    page.get_by_label("Type de centre").select_option("cscom")
    page.get_by_label("Numéro du centre").fill("20 22 00 01")
    page.get_by_label("Commune").select_option("commune-4")
    page.get_by_label("Quartier").fill("Quartier d'essai")
    page.get_by_label("Repère").fill("Centre fictif, face à la mairie")
    page.get_by_role("checkbox", name="Lundi").check()
    page.get_by_role("checkbox", name="Maternité").check()
    page.get_by_role("button", name="Ajouter, puis vérifier").click()
    page.wait_for_url("**/equipe/centre/**")


def verifier(page: Page) -> None:
    for point in ("Nom", "Type", "Téléphone", "Lieu", "Horaires", "Services"):
        page.get_by_role("checkbox", name=f"{point} confirmé").check()
    page.get_by_role("button", name="Mettre en ligne, vérifié").click()


def parcours(navigateur: Browser, erreurs: list[str]) -> None:
    numero = f"{random.randint(0, 999_999):06d}"
    fini, brouillon = f"CSCom fini {numero}", f"CSCom à finir {numero}"

    membre = ouvrir(navigateur, 390, "membre", erreurs)
    entrer(membre, MEMBRE, MOT_DE_PASSE_MEMBRE)
    expect(membre.get_by_role("heading", name="Mes tâches")).to_be_visible()
    ajouter(membre, brouillon)
    ajouter(membre, fini)
    verifier(membre)
    # Un message, pas une erreur ; et rien pour le public.
    expect(membre.get_by_text("Rien n'est encore en ligne")).to_be_visible()
    expect(membre.locator(".alerte-erreur")).to_have_count(0)
    voir(membre, "membre-envoye", erreurs)
    membre.get_by_role("button", name="J'ai compris").click()
    public = ouvrir(navigateur, 390, "public", erreurs)
    public.goto(f"{ANNUAIRE}/?q={fini}", wait_until="networkidle")
    expect(public.get_by_role("link", name=fini)).to_have_count(0)

    direction = ouvrir(navigateur, 1280, "direction", erreurs)
    entrer(direction, DIRECTION, MOT_DE_PASSE_DIRECTION)
    demande = direction.get_by_role("article", name=fini)
    expect(demande).to_contain_text(NOM_MEMBRE)
    expect(direction.get_by_text("pas de réponse pour le moment")).to_have_count(0)
    demande.get_by_text("Lire avant de décider").click()
    expect(demande.get_by_text("Quartier d'essai, Commune IV")).to_be_visible()
    voir(direction, "direction-ordinateur", erreurs)
    demande.get_by_role("button", name="Renvoyer").click()
    demande.get_by_label("Ce qui est à revoir").fill("Demandez aussi leur numéro de garde")
    demande.get_by_role("button", name="Renvoyer").click()
    expect(demande).to_have_count(0)

    membre.goto(f"{ADRESSE}/gestion", wait_until="networkidle")
    envoyee = membre.get_by_role("article").filter(has_text=fini)
    expect(envoyee.get_by_text("Demandez aussi leur numéro de garde")).to_be_visible()
    envoyee.get_by_role("link", name=fini).click()
    membre.wait_for_url("**/equipe/centre/**")
    verifier(membre)
    expect(membre.get_by_text("Rien n'est encore en ligne")).to_be_visible()

    telephone = ouvrir(navigateur, 390, "direction, téléphone", erreurs)
    entrer(telephone, DIRECTION, MOT_DE_PASSE_DIRECTION)
    demande = telephone.get_by_role("article", name=fini)
    voir(telephone, "direction-telephone", erreurs)
    demande.get_by_role("button", name="Mettre en ligne").click()
    expect(demande).to_have_count(0)
    public.reload(wait_until="networkidle")
    expect(public.get_by_role("link", name=fini, exact=True)).to_be_visible()

    # Le brouillon qui traîne : elle n'est pas reliée à Telegram, le message WhatsApp est prêt.
    a_finir = telephone.get_by_role("article").filter(has_text=brouillon)
    a_finir.get_by_role("button", name="Rappeler").click()
    whatsapp = a_finir.get_by_role("link", name="Envoyer par WhatsApp")
    assert (whatsapp.get_attribute("href") or "").startswith("https://wa.me/223")

    menu = telephone.get_by_role("navigation", name="Espace de gestion")
    menu.get_by_role("button", name="Tâches").click()
    telephone.get_by_label("À qui").select_option(label=NOM_MEMBRE)
    tache = f"Appeler dix centres {numero}"
    telephone.get_by_label("Quoi faire").fill(tache)
    telephone.get_by_label("Pour quand").fill("2030-01-05")
    telephone.get_by_role("button", name="Confier").click()
    expect(telephone.get_by_role("heading", name=tache)).to_be_visible()
    voir(telephone, "direction-taches", erreurs)
    membre.goto(f"{ADRESSE}/gestion", wait_until="networkidle")
    membre.get_by_role("checkbox", name=tache).click()
    expect(membre.get_by_role("checkbox", name=tache)).to_be_checked()
    voir(membre, "membre-taches", erreurs)

    menu.get_by_role("button", name="Équipe").click()
    personne = telephone.get_by_role("group", name=NOM_MEMBRE)
    droit = personne.get_by_role("checkbox", name="Fiches de centres de santé")
    droit.click()
    expect(personne.get_by_text("publie seul")).to_be_visible()
    voir(telephone, "direction-equipe", erreurs)
    # Son prochain jeton porte le droit : la fiche part en ligne sans attendre.
    membre.goto(f"{ANNUAIRE}/equipe", wait_until="networkidle")
    membre.get_by_role("link", name=brouillon).first.click()
    membre.wait_for_url("**/equipe/centre/**")
    verifier(membre)
    expect(membre.get_by_text("Fiche en ligne")).to_be_visible()
    menu.get_by_role("button", name="Voir comme").click()
    titre = telephone.get_by_role("heading", name="Voir comme un autre utilisateur")
    expect(titre).to_be_visible()
    expect(telephone.locator("main").get_by_text("Chargement…")).to_have_count(0)
    voir(telephone, "direction-voir-comme", erreurs)
    menu.get_by_role("button", name="Équipe").click()
    droit.click()  # comme avant, pour rejouer le parcours
    expect(personne.get_by_text("attend mon accord")).to_be_visible()


def main() -> int:
    erreurs: list[str] = []
    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        parcours(navigateur, erreurs)
        navigateur.close()
    for erreur in erreurs:
        print(f"✗ {erreur}")
    if not erreurs:
        print("Espace de gestion : accord, renvoi, tâche, rappel et droits, tout est juste.")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
