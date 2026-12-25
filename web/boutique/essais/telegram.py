"""Bibou ouverte depuis Telegram, dans un vrai navigateur, avec des données signées comme le fait
Telegram : un Telegram inconnu se connecte une fois et se relie, puis il est reconnu tout seul ;
des données falsifiées n'ouvrent aucun compte. Comptes et la boutique doivent tourner, Comptes
avec le même jeton de bot d'essai (COMPTES_TELEGRAM_JETON, voir .github/workflows/ci.yml).

    python essais/telegram.py            # BIBOU_ADRESSE=http://localhost:3000 par défaut
"""

import hashlib
import hmac
import json
import os
import random
import sys
import time
from urllib.parse import quote, urlencode

from playwright.sync_api import Browser, Page, expect, sync_playwright

ADRESSE = os.environ.get("BIBOU_ADRESSE", "http://localhost:3000")
COMPTES = os.environ.get("COMPTES_ADRESSE", "http://localhost:8001")
JETON = os.environ["COMPTES_TELEGRAM_JETON"]
MOT_DE_PASSE = "cliente-telegram-2026"


def init_data(telegram_id: int) -> str:
    """Les données signées que Telegram donne à la mini-app. Le nom et la photo portent les
    caractères qui se perdaient quand l'adresse était décodée (%, &, +, accents)."""
    champs = {
        "auth_date": str(int(time.time())),
        "query_id": "AAEssai",
        "user": json.dumps(
            {
                "id": telegram_id,
                "first_name": "Aïssata & 100 % + soin",
                "photo_url": "https://t.me/i/userpic/320/essai%2Bphoto.svg?a=1&b=2",
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
    }
    verification = "\n".join(f"{cle}={valeur}" for cle, valeur in sorted(champs.items()))
    cle = hmac.new(b"WebAppData", JETON.encode(), hashlib.sha256).digest()
    champs["hash"] = hmac.new(cle, verification.encode(), hashlib.sha256).hexdigest()
    return urlencode(champs, quote_via=quote)


def ouvrir(navigateur: Browser, donnees: str) -> Page:
    """Une ouverture depuis le bot : navigateur neuf, sans session ni rien de gardé."""
    page = navigateur.new_context(viewport={"width": 390, "height": 844}).new_page()
    page.goto(
        f"{ADRESSE}/telegram#tgWebAppData={quote(donnees, safe='')}"
        "&tgWebAppVersion=9.1&tgWebAppPlatform=android",
        wait_until="networkidle",
    )
    return page


def main() -> int:
    telegram_id = random.randrange(10**9, 10**10)
    telephone = f"76{random.randrange(10**6):06d}"
    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=os.environ.get("CHROME") or None)
        inscription = navigateur.new_context().request.post(
            f"{COMPTES}/api/v1/auth/inscription",
            data={
                "telephone": telephone,
                "nom": "Aïssata Cliente",
                "mot_de_passe": MOT_DE_PASSE,
                "accepte_conditions": True,
            },
        )
        assert inscription.ok, inscription.text()

        # Première fois : ce Telegram n'est relié à aucun compte ; la cliente se connecte.
        page = ouvrir(navigateur, init_data(telegram_id))
        expect(page.get_by_role("alert")).to_have_count(0)
        page.get_by_role("link", name="Me connecter").click()
        page.get_by_label("Numéro de téléphone").fill(telephone)
        page.get_by_label("Mot de passe", exact=True).fill(MOT_DE_PASSE)
        page.get_by_role("button", name="Se connecter").click()
        expect(page.get_by_text("Ce Telegram est maintenant relié")).to_be_visible()

        # Ensuite : reconnue dès l'ouverture, sans rien saisir, en mode vente (pied de page).
        page = ouvrir(navigateur, init_data(telegram_id))
        expect(page).to_have_url(f"{ADRESSE}/")
        expect(page.locator("footer").get_by_role("link", name="Tous nos services")).to_have_count(
            0
        )
        page.goto(f"{ADRESSE}/mon-compte", wait_until="networkidle")
        expect(page.get_by_text("Aïssata Cliente").first).to_be_visible()

        # Données falsifiées (le numéro d'une autre personne, sans la signature) : refusées.
        fausses = init_data(telegram_id + 1).replace(str(telegram_id + 1), str(telegram_id))
        page = ouvrir(navigateur, fausses)
        expect(page.get_by_role("alert")).to_contain_text("depuis le bot Telegram")
        expect(page.get_by_role("link", name="Me connecter")).to_be_visible()
        navigateur.close()
    print("Bibou dans Telegram : tout va bien")
    return 0


if __name__ == "__main__":
    sys.exit(main())
