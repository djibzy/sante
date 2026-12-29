"""Un compte créé puis retrouvé par Telegram, dans un vrai navigateur et avec un Telegram imité.

1. Sur le site : Awa écrit son numéro Telegram, le bot lui demande de le partager et lui donne un
   code, elle choisit son mot de passe. Elle se reconnecte avec, puis l'oublie : le code arrive tout
   de suite.
2. Dans la mini-app : Moussa ferme la page pour lire son code, la rouvre et termine.
3. Fanta a un compte à un autre numéro que son Telegram : les deux numéros ouvrent le même compte.

Le Telegram imité est celui de essais/staffs.py ; le bot est lancé ici. Voir
.github/workflows/ci.yml.

    python essais/compte_telegram.py
"""

import hashlib
import hmac
import json
import os
import random
import re
import subprocess
import sys
import time
from urllib.parse import quote, urlencode

from parcours import ADRESSE, Controle, aller
from playwright.sync_api import Page, expect, sync_playwright
from staffs import FauxTelegram, attendre

PARTAGER = "Partager mon numéro"
CODE = "Votre code Yasal Santé"


def numero() -> str:
    return f"6{random.randint(0, 9_999_999):07d}"


def signees(telegram_id: int, prenom: str) -> str:
    champs = {
        "auth_date": str(int(time.time())),
        "user": json.dumps({"id": telegram_id, "first_name": prenom}),
    }
    verification = "\n".join(f"{cle}={valeur}" for cle, valeur in sorted(champs.items()))
    jeton = os.environ["COMPTES_TELEGRAM_JETON"].encode()
    cle = hmac.new(b"WebAppData", jeton, hashlib.sha256).digest()
    champs["hash"] = hmac.new(cle, verification.encode(), hashlib.sha256).hexdigest()
    return urlencode(champs, quote_via=quote)


class Personne:
    """Quelqu'un et sa conversation avec le bot."""

    def __init__(self, telegram: FauxTelegram, prenom: str) -> None:
        self.telegram, self.prenom = telegram, prenom
        self.id = random.randrange(10**8, 10**9)
        self.telephone = numero()

    def ecrire(self, **contenu: object) -> None:
        self.telegram.recevoir(
            message={
                "chat": {"id": self.id, "type": "private"},
                "from": {"id": self.id, "first_name": self.prenom},
                **contenu,
            }
        )

    def suivre(self, page: Page) -> None:
        lien = page.get_by_role("link", name="Ouvrir Telegram").get_attribute("href") or ""
        assert lien.startswith("https://t.me/EssaiBot?start=acces-"), lien
        self.ecrire(text=f"/start {lien.partition('start=')[2]}")

    def partager(self) -> None:
        self.telegram.attendre(self.id, PARTAGER)
        contact = {"phone_number": f"223{self.telephone}", "user_id": self.id}
        self.ecrire(contact=contact)

    def code(self, deja: int = 0) -> str:
        """Le code du dernier message, une fois arrivé le message numéro `deja` + 1."""

        def recus() -> list[str]:
            return [m["text"] for m in self.telegram.messages(self.id) if CODE in m["text"]]

        attendre(lambda: len(recus()) > deja, "le code")
        trouve = re.search(r": (\d{6})", recus()[-1])
        assert trouve
        return trouve.group(1)


def donner_numero(page: Page, bouton: str, telephone: str) -> None:
    page.get_by_role("button", name=bouton).click()
    page.get_by_label("Votre numéro Telegram").fill(telephone)
    page.get_by_role("button", name="Recevoir mon code Telegram").click()
    expect(page.get_by_label("Code reçu dans Telegram")).to_be_visible()


def donner_code(page: Page, code: str) -> None:
    page.get_by_label("Code reçu dans Telegram").fill(code)
    page.get_by_role("button", name="Vérifier le code").click()


def choisir(page: Page, mot_de_passe: str, nom: str = "") -> None:
    if nom:
        page.get_by_label("Prénom et nom").fill(nom)
        page.get_by_role("checkbox").check()
    page.locator("#tg-mot-de-passe").fill(mot_de_passe)
    page.locator("#tg-confirmation").fill(mot_de_passe)
    page.get_by_role("button", name="Créer mon compte" if nom else "Enregistrer").click()


def se_connecter(controle: Controle, telephone: str, mot_de_passe: str) -> Page:
    page = controle.page()
    aller(page, "/connexion")
    page.get_by_label("Numéro de téléphone").fill(telephone)
    page.get_by_label("Mot de passe").fill(mot_de_passe)
    page.get_by_role("button", name="Se connecter").click()
    page.wait_for_url("**/espace")
    return page


def sur_le_site(controle: Controle, telegram: FauxTelegram) -> None:
    awa = Personne(telegram, "Awa")
    page = controle.page()
    aller(page, "/inscription")
    expect(page.get_by_role("button", name="Continuer avec Telegram")).to_be_visible()
    controle.verifier(page, "inscription")
    donner_numero(page, "Continuer avec Telegram", awa.telephone)
    controle.verifier(page, "code")
    awa.suivre(page)
    awa.partager()
    code = awa.code()

    controle.muet = True  # les refus attendus s'écrivent dans la console du navigateur
    donner_code(page, f"{(int(code) + 1) % 10**6:06d}")
    expect(page.get_by_role("alert")).to_contain_text("Ce code n'est pas le bon")
    controle.muet = False
    page.reload(wait_until="networkidle")  # le téléphone recharge la page au retour de Telegram
    donner_code(page, code)
    expect(page.get_by_label("Prénom et nom")).to_be_visible()
    controle.verifier(page, "mot-de-passe")
    choisir(page, "awa-etudiante-2026", "Awa Diallo")
    page.wait_for_url("**/rejoindre")
    telegram.attendre(awa.id, "Bienvenue Awa Diallo")
    se_connecter(controle, awa.telephone, "awa-etudiante-2026")

    # Oublié : ce Telegram est relié, le code part sans rien ouvrir.
    page = controle.page()
    aller(page, "/mot-de-passe-oublie")
    controle.verifier(page, "oublie")
    donner_numero(page, "Utiliser Telegram", awa.telephone)
    donner_code(page, awa.code(deja=1))
    expect(page.get_by_text("au nom de Awa Diallo")).to_be_visible()
    controle.verifier(page, "oublie-mot-de-passe")
    choisir(page, "awa-nouveau-2026")
    page.wait_for_url("**/espace")
    se_connecter(controle, awa.telephone, "awa-nouveau-2026")


def dans_la_mini_app(controle: Controle, telegram: FauxTelegram) -> None:
    moussa = Personne(telegram, "Moussa")
    adresse = f"{ADRESSE}/telegram#tgWebAppData={quote(signees(moussa.id, 'Moussa'), safe='')}"
    controle.muet = True  # « non relié » est une réponse attendue
    page = controle.page()
    page.goto(adresse, wait_until="networkidle")
    page.get_by_role("link", name="Créer mon compte").click()
    donner_numero(page, "Continuer avec Telegram", moussa.telephone)
    controle.verifier(page, "mini-app-code")
    moussa.partager()  # le bot a écrit sans qu'on suive de lien
    code = moussa.code()
    boutons = telegram.messages(moussa.id)[-1]["reply_markup"]["inline_keyboard"]
    assert boutons[-1][0]["text"] == "Écrire mon code", boutons
    page.close()
    page = controle.page()
    page.goto(adresse, wait_until="networkidle")
    donner_code(page, code)
    choisir(page, "moussa-etudiant-2026", "Moussa Keïta")
    expect(page.get_by_text("Ce Telegram est relié à votre compte")).to_be_visible()
    page = controle.page()  # la fois suivante, il est reconnu
    page.goto(adresse, wait_until="networkidle")
    page.wait_for_url("**/espace")
    controle.muet = False


def deux_numeros(controle: Controle, telegram: FauxTelegram) -> None:
    fanta = Personne(telegram, "Fanta")
    du_compte = numero()
    page = controle.page()
    aller(page, "/inscription")
    page.get_by_label("Prénom et nom").fill("Fanta Coulibaly")
    page.get_by_label("Numéro de téléphone").fill(du_compte)
    page.get_by_label("Mot de passe").fill("fanta-etudiante-2026")
    page.get_by_role("checkbox").check()
    page.get_by_role("button", name="Créer mon compte").click()
    page.wait_for_url("**/rejoindre")
    aller(page, "/compte")
    page.get_by_role("button", name=re.compile("Relier")).click()
    lien = page.get_by_role("link", name="Ouvrir Telegram").get_attribute("href") or ""
    fanta.ecrire(text=f"/start {lien.partition('start=')[2]}")
    fanta.partager()
    telegram.attendre(fanta.id, "Vous pouvez aussi vous connecter avec le numéro de ce Telegram")
    page.reload(wait_until="networkidle")
    expect(page.get_by_text("Vous pouvez aussi vous connecter")).to_be_visible()
    for telephone in (du_compte, fanta.telephone):
        se_connecter(controle, telephone, "fanta-etudiante-2026")


def main() -> int:
    telegram = FauxTelegram()
    retour = {"COMPTES_TELEGRAM_MINI_APP_FORMATION": "https://formation.exemple.ml/telegram"}
    bot = subprocess.Popen([sys.executable, "-m", "comptes.telegram"], env=os.environ | retour)
    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        controle = Controle(navigateur)
        try:
            sur_le_site(controle, telegram)
            dans_la_mini_app(controle, telegram)
            deux_numeros(controle, telegram)
        finally:
            for erreur in controle.erreurs:
                print(f"- {erreur}")
            bot.terminate()
        navigateur.close()
    print("Compte par Telegram :", "défauts" if controle.erreurs else "tout va bien")
    return 1 if controle.erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
