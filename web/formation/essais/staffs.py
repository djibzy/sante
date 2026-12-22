"""Un staff de bout en bout : le site dans un vrai navigateur, et le bot dans un Telegram imité.

L'équipe ouvre les staffs de 1re année, relie le groupe Telegram et l'entrée de la communauté (un
groupe à sujets). Deux étudiants de deux écoles s'inscrivent, relient Telegram, entrent dans le
groupe par le bot. Awa propose un exposé, l'équipe le retient, Awa écrit l'exercice, la
professionnelle de santé le relit. Le bot annonce et conduit la séance ; l'équipe la suit et passe
les étapes ; chacun répond avec les boutons, reçoit son résultat ; l'équipe note l'exposé.

Le Telegram imité écoute là où Comptes l'attend (COMPTES_TELEGRAM_API, http://localhost:8099) ; le
bot et les rappels de Formation sont lancés ici, avec l'environnement du lanceur. La base est
neuve : les staffs d'une année ne s'ouvrent qu'une fois. Voir .github/workflows/ci.yml.

    python essais/staffs.py
"""

import contextlib
import json
import os
import random
import re
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from parcours import GESTION, RELECTRICE, Controle, aller, se_connecter
from playwright.sync_api import Locator, Page, expect, sync_playwright

PORT = 8099
GROUPE, ENTREE = -1001, -1002
SUJET_ANNONCES = 7
AWA, MOUSSA = 5001, 5002  # leurs numéros Telegram
EXERCICE = [
    ("Que fait-on en premier devant une plaie sale ?", ["On se lave les mains", "On la bande"]),
    ("Avec quoi nettoie-t-on une plaie simple ?", ["De l'eau propre et du savon", "Du sable"]),
    ("Que surveille-t-on les jours suivants ?", ["Rougeur, chaleur, pus", "La couleur du lit"]),
]  # la bonne réponse est toujours la première


class FauxTelegram(ThreadingHTTPServer):
    """Les méthodes de Telegram dont le bot se sert, et ce que chacun voit dans son téléphone."""

    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", PORT), _Requete)
        self.appels: list[tuple[str, dict[str, Any]]] = []
        self.a_lire: list[dict[str, Any]] = []
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def recevoir(self, **contenu: Any) -> None:
        self.a_lire.append({"update_id": len(self.a_lire) + 1, **contenu})

    def repondre(self, methode: str, donnees: dict[str, Any]) -> Any:
        if methode == "getUpdates":
            suite = [m for m in self.a_lire if m["update_id"] >= donnees.get("offset", 0)]
            if not suite:
                time.sleep(0.2)
            return suite
        self.appels.append((methode, donnees))
        if methode == "getChatMember":
            if donnees["user_id"] != 123456:
                return {"status": "member"}
            droits = ("restrict_members", "invite_users", "pin_messages", "promote_members")
            return {"status": "administrator", **{f"can_{d}": True for d in droits}}
        return {
            "sendMessage": {"message_id": len(self.appels)},
            "getChat": {"permissions": {"can_send_messages": True}},
            "getMe": {"id": 123456, "username": "EssaiBot"},
            "getChatMemberCount": 24,
            "createChatInviteLink": {"invite_link": "https://t.me/+EssaiStaffs"},
        }.get(methode, True)

    def messages(self, chat: int) -> list[dict[str, Any]]:
        return [d for m, d in list(self.appels) if m == "sendMessage" and d["chat_id"] == chat]

    def attendre(self, chat: int, texte: str, secondes: float = 25) -> dict[str, Any]:
        """Le dernier message de cette conversation qui contient `texte`."""
        return attendre(
            lambda: next((m for m in reversed(self.messages(chat)) if texte in m["text"]), None),
            f"message « {texte} » dans {chat}",
            secondes,
        )

    def appuyer(self, personne: int, message: dict[str, Any], bouton: str) -> str:
        """Appuie sur un bouton ; renvoie la phrase que Telegram montre."""
        rangees = message["reply_markup"]["inline_keyboard"]
        donnee = next(b["callback_data"] for r in rangees for b in r if b["text"] == bouton)
        numero = f"appui-{len(self.a_lire)}"
        self.recevoir(callback_query={"id": numero, "from": {"id": personne}, "data": donnee})
        reponse = attendre(
            lambda: next(
                (d for _, d in list(self.appels) if d.get("callback_query_id") == numero), None
            ),
            f"réponse au bouton {bouton}",
        )
        return str(reponse["text"])


class _Requete(BaseHTTPRequestHandler):
    server: FauxTelegram

    def do_POST(self) -> None:
        corps = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        methode = self.path.rsplit("/", 1)[1]
        resultat = self.server.repondre(methode, json.loads(corps or b"{}"))
        reponse = json.dumps({"ok": True, "result": resultat}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(reponse)))
        self.end_headers()
        with contextlib.suppress(BrokenPipeError):  # le bot s'arrête pendant sa lecture
            self.wfile.write(reponse)

    def log_message(self, *_: Any) -> None:
        pass


def attendre(lire: Callable[[], Any], quoi: str, secondes: float = 25) -> Any:
    fin = time.monotonic() + secondes
    while time.monotonic() < fin:
        if vu := lire():
            return vu
        time.sleep(0.2)
    raise AssertionError(f"jamais arrivé : {quoi}")


def relier_groupe(telegram: FauxTelegram, bloc: Locator, chat: int, titre: str, **ou: Any) -> None:
    commande = bloc.locator("code").first.inner_text()
    telegram.recevoir(
        message={
            "chat": {"id": chat, "type": "supergroup", "title": titre},
            "from": {"id": 1},
            "text": commande,
            **ou,
        }
    )
    telegram.attendre(chat, "")
    bloc.get_by_role("button", name="C'est fait").click()


def inscrire(
    controle: Controle, telegram: FauxTelegram, nom: str, ecole: str, filiere: str, numero: int
) -> Page:
    page = controle.page()
    aller(page, "/staffs")
    if nom.startswith("Awa"):
        controle.verifier(page, "staffs-accueil")
    page.get_by_role("link", name="Créer mon compte").click()
    page.get_by_label("Prénom et nom").fill(nom)
    page.get_by_label("Numéro de téléphone").fill(f"6{random.randint(0, 9_999_999):07d}")
    page.get_by_label("Mot de passe").fill("etudiante-2026")
    page.get_by_role("checkbox").check()
    page.get_by_role("button", name="Créer mon compte").click()
    page.wait_for_url("**/staffs")
    page.get_by_label("Votre année").select_option(label="1re année")
    page.get_by_label("Votre école").fill(ecole)
    page.get_by_label("Votre filière").fill(filiere)
    page.get_by_label("Pseudonyme").fill(nom.split()[0])
    page.get_by_role("checkbox").check()
    if nom.startswith("Awa"):
        controle.verifier(page, "staffs-inscription")
    page.get_by_role("button", name="Envoyer ma demande").click()
    expect(page.get_by_text("Votre demande est envoyée")).to_be_visible()

    # Relier Telegram : le lien du compte, ouvert dans la conversation privée avec le bot.
    aller(page, "/compte")
    page.get_by_role("button", name=re.compile("Relier")).click()
    lien = page.get_by_role("link", name="Ouvrir Telegram").get_attribute("href") or ""
    telegram.recevoir(
        message={
            "chat": {"id": numero, "type": "private"},
            "from": {"id": numero, "first_name": nom.split()[0]},
            "text": f"/start {lien.partition('start=')[2]}",
        }
    )
    telegram.attendre(numero, "")
    page.reload(wait_until="networkidle")
    expect(page.get_by_text("Relié", exact=True)).to_be_visible()
    return page


def entrer(telegram: FauxTelegram, numero: int) -> str:
    """Touche le lien d'entrée du groupe ; renvoie la décision du bot."""
    avant = len(telegram.appels)
    telegram.recevoir(
        chat_join_request={
            "chat": {"id": GROUPE, "type": "supergroup"},
            "from": {"id": numero},
            "user_chat_id": numero,
        }
    )
    decision: str = attendre(
        lambda: next(
            (m for m, _ in telegram.appels[avant:] if m.endswith("ChatJoinRequest")), None
        ),
        "réponse à la demande d'entrée",
    )
    return decision


def parcours(controle: Controle, telegram: FauxTelegram) -> None:
    controle.etape = "groupes"
    gestion = controle.page(1100)
    se_connecter(gestion, GESTION, "/equipe")
    gestion.get_by_role("link", name="Communauté et staffs").click()
    annee = gestion.locator("article").filter(has_text="1re année")
    annee.get_by_role("button", name="Ouvrir ce groupe").click()
    expect(gestion.get_by_text("Reliez maintenant leur groupe")).to_be_visible()
    annee.get_by_role("button", name="Relier le groupe Telegram").click()
    controle.verifier(gestion, "communaute-liaison")
    relier_groupe(telegram, annee, GROUPE, "Staffs 1re année")
    annee.get_by_role("button", name="Créer le lien d'entrée").click()
    expect(annee.get_by_text("Le bot a tous les droits")).to_be_visible()
    entree = gestion.locator("article").last
    entree.get_by_role("button", name="Relier un groupe d'entrée").click()
    relier_groupe(
        telegram, entree, ENTREE, "Communauté Yasal Santé",
        message_thread_id=SUJET_ANNONCES, is_topic_message=True,
    )  # fmt: skip
    gestion.get_by_role("button", name="Publier l'invitation").click()
    expect(gestion.get_by_text("L'invitation est publiée")).to_be_visible()
    controle.verifier(gestion, "communaute")
    if any(m.get("message_thread_id") != SUJET_ANNONCES for m in telegram.messages(ENTREE)):
        controle.noter("le bot a écrit hors du sujet des annonces")

    controle.etape = "inscriptions"
    awa = inscrire(controle, telegram, "Awa Diallo", "École A", "Sage-femme", AWA)
    moussa = inscrire(controle, telegram, "Moussa Keïta", "École B", "Infirmier", MOUSSA)
    if entrer(telegram, AWA) != "declineChatJoinRequest":
        controle.noter("une inscription non vérifiée entre dans le groupe")
    annee.get_by_role("link").first.click()
    gestion.get_by_role("link", name="Séries et inscriptions").click()
    for nom in ("Awa Diallo", "Moussa Keïta"):
        gestion.get_by_role("button", name=f"Accepter {nom}").click()
        expect(gestion.get_by_text(f"{nom} entre dans la promotion")).to_be_visible()
    for numero in (AWA, MOUSSA):
        if entrer(telegram, numero) != "approveChatJoinRequest":
            controle.noter("un étudiant accepté n'entre pas dans le groupe")
    telegram.attendre(GROUPE, "Bienvenue à Moussa")

    controle.etape = "candidature"
    aller(awa, "/staffs")
    awa.get_by_role("link", name="Ouvrir mes staffs").click()
    awa.get_by_role("button", name="Proposer un sujet").click()
    awa.get_by_label("Sujet", exact=True).fill("Nettoyer une plaie simple")
    for n, point in enumerate(("Se préparer", "Nettoyer", "Surveiller"), 1):
        awa.get_by_label(f"Point {n} du plan").fill(point)
    awa.get_by_label("Pourquoi ce sujet ?").fill("On nous l'a peu montré en stage.")
    awa.get_by_label("Vos jours et heures possibles").fill("Mardi après 20 h")
    controle.verifier(awa, "candidature")
    awa.get_by_role("button", name="Envoyer à l'équipe").click()
    expect(awa.get_by_text("Sujet envoyé")).to_be_visible()

    gestion.get_by_role("link", name="Staffs", exact=True).click()
    gestion.wait_for_url("**/staffs")
    adresse = re.sub(r"^https?://[^/]+", "", gestion.url)
    fiche = gestion.locator("article").filter(has_text="Nettoyer une plaie simple")
    fiche.get_by_role("button", name="Retenir").click()
    dater(fiche, timedelta(hours=2))
    controle.verifier(gestion, "equipe-staffs-decision")
    fiche.get_by_role("button", name="Retenir à cette date").click()
    expect(gestion.get_by_text("Sujet retenu")).to_be_visible()
    telegram.attendre(ENTREE, "Nettoyer une plaie simple")

    controle.etape = "preparation"
    awa.reload(wait_until="networkidle")
    awa.get_by_role("button", name="Préparer mon staff").click()
    awa.get_by_role("button", name="Écrire les questions").click()
    for n, (enonce, choix) in enumerate(EXERCICE):
        if n:
            awa.locator("summary").filter(has_text=f"Question {n + 1}").click()
        awa.locator(f"#enonce-{n}").fill(enonce)
        for i, texte in enumerate(choix, 1):
            awa.get_by_label(f"Question {n + 1}, choix {i}", exact=True).fill(texte)
        awa.get_by_label(f"Question {n + 1}, choix 1 : bonne réponse").check()
    controle.verifier(awa, "preparation")
    awa.get_by_role("button", name="Enregistrer", exact=True).click()
    expect(awa.get_by_text("Préparation enregistrée")).to_be_visible()

    controle.etape = "relecture"
    relectrice = controle.page()
    se_connecter(relectrice, RELECTRICE, adresse)
    expect(relectrice.get_by_text(EXERCICE[2][0])).to_be_visible()
    expect(relectrice.get_by_text("Awa Diallo")).to_have_count(0)
    controle.verifier(relectrice, "equipe-staffs-relecture")
    relectrice.get_by_role("button", name="Valider l'exercice").click()
    expect(relectrice.get_by_text("Exercice validé. Il sera posé")).to_be_visible()

    # Avancé à tout à l'heure : le bot annonce la séance et redemande à Awa si elle vient.
    aller(gestion, adresse)
    fiche.get_by_role("button", name="Changer la date").click()
    dater(fiche, timedelta(minutes=14))
    fiche.get_by_role("button", name="Changer la date").click()
    expect(gestion.get_by_text("Nouvelle date enregistrée")).to_be_visible()

    seance(controle, telegram, gestion, awa)

    controle.etape = "note"
    fiche.get_by_role("button", name="Noter l'exposé").click()
    fiche.get_by_label("Note sur 20").fill("16")
    fiche.get_by_label("Appréciation").fill("Clair, et dans le temps.")
    fiche.get_by_role("button", name="Enregistrer la note").click()
    expect(fiche.get_by_text("16 sur 20")).to_be_visible()
    fiche.get_by_text("Résultats de l'exercice (1)").click()
    expect(fiche.get_by_text("Moussa Keïta (Moussa) : 2 sur 3")).to_be_visible()
    controle.verifier(gestion, "equipe-staffs-termine")
    awa.reload(wait_until="networkidle")
    expect(awa.get_by_text("Votre note : 16 sur 20")).to_be_visible()
    controle.verifier(awa, "mes-staffs-note")
    aller(moussa, "/espace")
    controle.verifier(moussa, "espace-staffs")
    moussa.get_by_role("link", name="Voir les staffs").click()
    expect(moussa.get_by_role("link", name="Refaire l'exercice")).to_be_visible()
    expect(moussa.get_by_text("16 sur 20")).to_have_count(0)
    controle.verifier(moussa, "mes-staffs-programme")


def dater(fiche: Locator, dans: timedelta) -> None:
    fiche.get_by_label("Date et heure").fill(f"{datetime.now(UTC) + dans:%Y-%m-%dT%H:%M}")


def seance(controle: Controle, telegram: FauxTelegram, gestion: Page, awa: Page) -> None:
    controle.etape = "seance"
    demande = telegram.attendre(AWA, "Serez-vous là")
    if any("Staff à " in m["text"] for m in telegram.messages(GROUPE)):
        controle.noter("séance annoncée sans l'accord de l'exposante")
    telegram.appuyer(AWA, demande, "Je serai là")
    annonce = telegram.attendre(GROUPE, "Staff à ")
    for personne in (AWA, MOUSSA):
        telegram.appuyer(personne, annonce, "Je suis là")
    direct = gestion.locator(".direct")
    expect(direct.get_by_text("2 présents")).to_be_visible(timeout=15_000)
    controle.verifier(gestion, "equipe-seance-bientot")
    awa.reload(wait_until="networkidle")
    expect(awa.get_by_text("Présence confirmée")).to_be_visible()
    controle.verifier(awa, "mes-staffs-confirme")

    direct.get_by_role("button", name="Commencer maintenant").click()
    telegram.attendre(GROUPE, "C'est parti")
    droits = [d for m, d in telegram.appels if m == "setChatPermissions"]
    if not droits or any(droits[-1]["permissions"].values()):
        controle.noter("le groupe n'est pas fermé pendant l'exposé")
    if ("promoteChatMember", {"chat_id": GROUPE, "user_id": AWA, "can_manage_chat": True}) not in (
        telegram.appels
    ):
        controle.noter("l'exposante n'a pas la parole")
    passer(direct, "Exposé")
    telegram.attendre(GROUPE, "Place à vos questions")
    passer(direct, "Questions")
    for n, (enonce, _) in enumerate(EXERCICE, 1):
        question = telegram.attendre(GROUPE, enonce)
        if "votre exercice" not in telegram.appuyer(AWA, question, "A"):
            controle.noter("l'exposante répond à son propre exercice")
        telegram.appuyer(MOUSSA, question, "B" if n == 3 else "A")
        expect(direct.get_by_text(f"question {n} sur 3")).to_be_visible(timeout=15_000)
        if n == 1:
            controle.verifier(gestion, "equipe-seance-exercice")
        passer(direct, f"question {n} sur 3")
    telegram.attendre(GROUPE, "Le groupe est ouvert pendant 10 min", 40)
    passer(direct, "question 3 sur 3")
    telegram.attendre(GROUPE, "Le staff est terminé")
    telegram.attendre(MOUSSA, "2 bonnes réponses sur 3")
    ouverture = [d for m, d in telegram.appels if m == "setChatPermissions"][-1]
    if ouverture["permissions"] != {"can_send_messages": True}:
        controle.noter("le groupe ne retrouve pas ses réglages")
    expect(direct).to_have_count(0, timeout=15_000)


def passer(direct: Locator, etape: str) -> None:
    """L'écran suit la séance tout seul ; l'équipe passe à la suite quand il montre l'étape."""
    expect(direct.locator(".etape")).to_contain_text(etape, timeout=15_000)
    direct.get_by_role("button", name="Passer à la suite").click()
    expect(direct.page.get_by_text("Le bot passe à la suite")).to_be_visible()


def main() -> int:
    telegram = FauxTelegram()
    processus = [
        subprocess.Popen([sys.executable, "-m", module])
        for module in ("comptes.telegram", "formation.rappels")
    ]
    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        controle = Controle(navigateur)
        try:
            parcours(controle, telegram)
        finally:
            for erreur in controle.erreurs:
                print(f"- {erreur}")
            for programme in processus:
                programme.terminate()
        navigateur.close()
    print("Staffs de Formation :", "défauts" if controle.erreurs else "tout va bien")
    return 1 if controle.erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
