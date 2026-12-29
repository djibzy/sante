"""Parcours de contrôle de Campagnes, dans un vrai navigateur : chaque page s'affiche et s'hydrate
sans erreur, passe les règles WCAG 2.1 A et AA vérifiées par axe-core (défauts graves et
critiques), ne déborde pas d'un écran de téléphone, et l'outil marche de bout en bout :

le propriétaire tient l'annuaire, ouvre une campagne, consigne les accords et la lance, fait
valider un contenu, compose le plan du jour, ouvre le recrutement ; une bénévole suit le lien
d'inscription, crée son compte, lit la notice et la charte, propose sa fiche ; le propriétaire
voit le numéro de son compte, l'accepte (sa fiche est créée à partir de sa demande) et lui confie
une mission ; elle confirme, prend une publication et déclare ses compteurs ; le propriétaire
relit ; une formation est confiée d'un coup aux bénévoles de la campagne, leurs présences notées
ensemble ; la bénévole télécharge son attestation et signale un problème, la direction répond ;
le propriétaire fait proposer un plan d'action et des indicateurs, saisit une valeur, lit le
point du jour, consigne l'évaluation et télécharge le rapport ; il corrige le cadrage, fixe une
cible, ferme le plan ; une responsable des bénévoles, refusée puis acceptée, lit sans pouvoir
valider, puis perd son accès ; une liste est importée dans l'annuaire, deux bénévoles sont
acceptés d'un coup (l'un reconnu par son numéro), l'un d'eux supprime son compte ; un brouillon
créé par erreur est supprimé ; un partenaire est accepté pour sa structure ; le propriétaire note
un poste de budget et le soutien promis, dépose un fichier, exporte la campagne ; la bénévole et
le partenaire téléchargent ce qui leur est remis, et le partenaire ne voit que ce qui est partagé ;
le propriétaire écrit aux bénévoles dans leur salon, la bénévole répond et lui écrit en privé ;
le propriétaire lit le journal et trouve une rubrique par un mot ; une personne protège son compte
par un second code, que la connexion demande ensuite ; la session du propriétaire se ferme après
quinze minutes sans activité et sa saisie se retrouve au retour ; celle de la bénévole reste
ouverte ; le manifeste et les icônes de l'application sont servis.

Les services Comptes et Campagnes, l'interface construite et le compte du propriétaire (rôle
campagnes:proprietaire) doivent exister (voir .github/workflows/ci.yml).

    python essais/parcours.py        # CAMPAGNES_ADRESSE=http://localhost:3002 par défaut

Avec CAMPAGNES_CAPTURES=un/dossier, chaque écran vérifié est aussi photographié.
Avec CAMPAGNES_ADRESSE=https://campagnes.essai.localhost et CAMPAGNES_CERTIFICAT_INTERNE=1, le
même parcours se rejoue sur l'installation complète (infra/installer.sh), à travers Caddy.
"""

import base64
import hashlib
import hmac
import os
import random
import re
import struct
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from playwright.sync_api import Browser, BrowserContext, Locator, Page, expect, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeout

ADRESSE = os.environ.get("CAMPAGNES_ADRESSE", "http://localhost:3002")
PROPRIETAIRE = os.environ.get("CAMPAGNES_PROPRIETAIRE_TELEPHONE", "70 00 00 10")
ESPACES = ("Cadrage", "Publications", "Bénévoles", "Budget", "Résultats")
MOT_DE_PASSE = os.environ.get("CAMPAGNES_MOT_DE_PASSE", "campagnes-equipe-2026")
MOT_DE_PASSE_PUBLIC = "benevole-2026"
CAPTURES = os.environ.get("CAMPAGNES_CAPTURES", "")
# Répétition du déploiement sur « essai.localhost » : Caddy y signe lui-même ses certificats.
CERTIFICAT_INTERNE = os.environ.get("CAMPAGNES_CERTIFICAT_INTERNE", "") == "1"
# Une image d'un pixel, pour essayer le dépôt d'un fichier.
IMAGE = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)
AXE = (Path(__file__).resolve().parents[1] / "node_modules" / "axe-core" / "axe.min.js").read_text()
REGLES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]
# 401 : session absente avant connexion. NUXT_E5002 : manifeste interrompu par la navigation.
IGNORES = ("401", "NUXT_E5002")


class Controle:
    def __init__(self, navigateur: Browser) -> None:
        self.navigateur = navigateur
        self.erreurs: list[str] = []
        self.etape = ""
        self.captures = 0
        self.tolere: tuple[str, ...] = ()  # refus attendus par l'étape en cours

    def contexte(self, largeur: int = 390) -> BrowserContext:
        contexte = self.navigateur.new_context(
            viewport={"width": largeur, "height": 844},
            accept_downloads=True,
            locale="fr-FR",
            timezone_id="Africa/Bamako",
            ignore_https_errors=CERTIFICAT_INTERNE,
        )
        contexte.on("console", lambda m: self.noter(m.text) if m.type == "error" else None)
        contexte.on(
            "page", lambda page: page.on("pageerror", lambda e: self.noter(f"exception : {e}"))
        )
        return contexte

    def noter(self, texte: str) -> None:
        if not any(i in texte for i in (*IGNORES, *self.tolere)):
            self.erreurs.append(f"{self.etape} : {texte}")

    def verifier(self, page: Page, etape: str) -> None:
        """Accessibilité et largeur, sur la page telle qu'elle est affichée."""
        self.etape = etape
        # Les fondus en cours (les actions d'un message au survol) se terminent avant la mesure
        # des contrastes : à mi-fondu, un texte est à demi transparent.
        # Trois secondes au plus : une animation remplacée ou en pause ne finit jamais.
        page.evaluate(
            """() => Promise.race([new Promise(r => setTimeout(r, 3000)), Promise.all(document.getAnimations()
              .filter(a => a.effect?.getTiming().iterations !== Infinity).map(a => a.finished.catch(() => null)))])"""
        )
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
        # Chaque écran finit par un petit pied de page : deux lignes sur un téléphone, puis les
        # autres outils en petits caractères quand le domaine est réglé.
        pied = page.locator("footer.pied")
        if pied.count() != 1:
            self.erreurs.append(f"{etape} : pas de pied de page")
        elif (pied.bounding_box() or {"height": 0})["height"] > 200:
            self.erreurs.append(f"{etape} : le pied de page est trop haut")
        if CAPTURES:
            self.captures += 1
            nom = re.sub(r"[^a-z0-9]+", "-", etape.lower()).strip("-")
            page.screenshot(path=f"{CAPTURES}/{self.captures:02d}-{nom}.png", full_page=True)

    def aller(self, page: Page, chemin: str, etape: str = "") -> None:
        self.etape = etape or chemin
        page.goto(f"{ADRESSE}{chemin}", wait_until="networkidle")


class Authentificateur:
    """L'application d'authentification d'un téléphone : le code du moment pour une clé (TOTP,
    RFC 6238). Un code ne sert qu'une fois : le suivant est celui de la demi-minute d'après, que
    le service accepte avec un pas d'avance."""

    def __init__(self, cle: str) -> None:
        self.cle = base64.b32decode(cle.replace(" ", ""))
        self.dernier = 0

    def code(self) -> str:
        pas = max(self.dernier + 1, int(time.time()) // 30)
        while pas > int(time.time()) // 30 + 1:  # au-delà de l'avance admise : on attend
            time.sleep(1)
        self.dernier = pas
        empreinte = hmac.new(self.cle, struct.pack(">Q", pas), hashlib.sha1).digest()
        debut = empreinte[-1] & 0x0F
        nombre = struct.unpack(">I", empreinte[debut : debut + 4])[0] & 0x7FFFFFFF
        return f"{nombre % 10**6:06d}"


def saisir_identifiants(page: Page, telephone: str, mot_de_passe: str) -> None:
    page.get_by_label("Numéro de téléphone").fill(telephone)
    page.get_by_label("Mot de passe").fill(mot_de_passe)
    page.get_by_role("button", name="Se connecter").click()


def connecter(
    controle: Controle,
    telephone: str,
    largeur: int = 390,
    *,
    mot_de_passe: str = MOT_DE_PASSE,
    horloge: bool = False,
) -> Page:
    """`horloge` : le temps de la page se pilote (essai de la fermeture pour inactivité)."""
    page = controle.contexte(largeur).new_page()
    if horloge:
        page.clock.install()
    controle.aller(page, "/connexion", "connexion")
    saisir_identifiants(page, telephone, mot_de_passe)
    page.wait_for_url(re.compile(f"{re.escape(ADRESSE)}/(benevole/aujourdhui|partenaire)?$"))
    page.wait_for_load_state("networkidle")
    return page


def inscrire(controle: Controle, nom: str, telephone: str, invitation: str = "") -> Page:
    """Une personne crée son compte : elle arrive sur la demande d'espace, avec la notice. Avec
    `invitation` (la référence d'une campagne), elle part du lien d'inscription de la campagne."""
    page = controle.contexte().new_page()
    arrivee = f"{ADRESSE}/demande?etape=profil"
    if invitation:
        arrivee = f"{ADRESSE}/demande?campagne={invitation}&etape=profil"
        controle.aller(page, f"/demande?campagne={invitation}", "lien d'inscription")
        page.get_by_role("link", name="Créer un compte").click()
        page.wait_for_url(re.compile("/inscription"))
        page.wait_for_load_state("networkidle")
        controle.etape = "inscription"
    else:
        controle.aller(page, "/inscription", "inscription")
    page.get_by_label("Prénom et nom").fill(nom)
    page.get_by_label("Numéro de téléphone").fill(telephone)
    page.get_by_label("Mot de passe").fill(MOT_DE_PASSE_PUBLIC)
    page.get_by_label(re.compile("J'accepte les")).check()
    controle.verifier(page, "inscription")
    page.get_by_role("button", name="Créer mon compte").click()
    page.wait_for_url(arrivee)
    expect(page.get_by_role("heading", name="Comment voulez-vous participer ?")).to_be_visible()
    return page


def demander(controle: Controle, page: Page, type_: str, etape: str, campagne: str = "") -> None:
    """Une question par page : toucher une réponse ouvre la suivante."""
    suite = page.get_by_role("button", name="Continuer")
    controle.verifier(page, f"{etape}, profil")
    page.get_by_role("button", name=re.compile(f"^{type_}")).click()
    expect(page.get_by_text(re.compile("^2 sur"))).to_be_visible()
    if page.get_by_role("heading", name="Quelle campagne ?").count():
        # Le lien d'inscription a déjà désigné la campagne.
        choisie = page.locator(".une-campagne[aria-pressed=true]")
        controle.verifier(page, f"{etape}, campagne")
        if campagne:
            choisie.click()
        else:
            page.get_by_role("button", name="Je ne sais pas encore").click()
    page.get_by_label("Quartier ou zone (facultatif)").fill("Lafiabougou")
    controle.verifier(page, f"{etape}, identité")
    # La flèche recule d'une page, et ce qui est écrit reste.
    page.get_by_role("button", name="Étape précédente").click()
    expect(page.get_by_label("Quartier ou zone (facultatif)")).to_have_count(0)
    page.go_back()
    expect(page.get_by_label("Quartier ou zone (facultatif)")).to_have_value("Lafiabougou")
    if type_ == "Bénévole":
        # Sa fiche proposée : prénom et nom repris de son compte, ses disponibilités ; le numéro
        # est celui de son compte. La charte et la majorité sont décochées au départ.
        expect(page.get_by_label("Prénom", exact=True)).not_to_be_empty()
        expect(page.get_by_text("celui de votre compte")).to_be_visible()
        suite.click()
        page.get_by_label("Matin").check()
        controle.verifier(page, f"{etape}, disponibilités")
        suite.click()
        expect(page.get_by_role("heading", name="Charte du bénévole", exact=True)).to_be_visible()
        expect(page.get_by_label(re.compile("J'ai lu cette charte"))).not_to_be_checked()
        page.get_by_label(re.compile("J'ai lu cette charte")).check()
        page.get_by_label("J'ai 18 ans ou plus.").check()
        controle.verifier(page, f"{etape}, charte")
    suite.click()
    expect(page.get_by_label(re.compile("J'ai lu cette information"))).not_to_be_checked()
    page.get_by_label(re.compile("J'ai lu cette information")).check()
    controle.verifier(page, etape)
    page.get_by_role("button", name="Envoyer ma demande").click()
    expect(page.locator(".alerte-succes")).to_contain_text("Votre demande est envoyée")
    expect(page.locator(".pastille", has_text="En attente")).to_be_visible()


def chercher_demande(page: Page, nom: str) -> None:
    """Les demandes en attente se lisent par ordre d'arrivée : une demande se retrouve par son nom."""
    page.get_by_label("Chercher une demande par son nom").fill(nom)
    page.get_by_label("Chercher une demande par son nom").press("Enter")
    expect(page.locator("article", has_text=nom)).to_be_visible()


def chercher_acces(page: Page, nom: str) -> None:
    """Les accès donnés se lisent page par page : un accès se retrouve par son nom."""
    page.get_by_label("Chercher un accès par son nom").fill(nom)
    page.get_by_label("Chercher un accès par son nom").press("Enter")
    expect(page.locator("article", has_text=nom)).to_be_visible()


def fil_nomme(page: Page, titre: str) -> Locator:
    """Une conversation de la messagerie, par son titre (pas par son dernier message)."""
    return page.locator(".fil").filter(has=page.locator(".ligne-1 strong", has_text=titre))


def succes(page: Page, texte: str) -> None:
    expect(page.locator(".alerte-succes")).to_contain_text(texte)


def passer_accueil(page: Page) -> None:
    """Les écrans courts du premier jour d'un bénévole : ses réseaux, puis sa mission."""
    page.get_by_role("button", name="Continuer").click()
    page.get_by_text("Facebook", exact=True).click()
    page.get_by_role("button", name="Continuer").click()
    page.get_by_role("button", name=re.compile("^Voir ")).click()


def telephone_au_hasard() -> str:
    return f"7{random.randint(1, 9)} {random.randint(10, 99)} {random.randint(10, 99)} {random.randint(10, 99)}"


def main() -> int:
    numero = random.randint(1000, 9999)
    aujourd_hui = datetime.now(UTC).date()
    # L'heure de Bamako est l'heure UTC. Une mission sans heure de fermeture ne prend plus de
    # choix à 22 h : passé 21 h, le parcours lui en donne une, pour se rejouer à toute heure.
    le_soir = datetime.now(UTC).hour >= 21
    nom_campagne = f"Parlons VIH {numero}"
    benevole, partenaire = f"Awa Parcours{numero}", f"Moussa Fondation{numero}"
    responsable = f"Mariam Coordination{numero}"
    structure = f"Fondation Parcours {numero}"
    with sync_playwright() as p:
        controle = Controle(p.chromium.launch())

        # Un visiteur : la présentation, ce que l'outil garde, les formulaires d'entrée.
        visiteur = controle.contexte().new_page()
        for chemin in (
            "/", "/decouvrir", "/missions", "/evenements", "/rapports", "/confidentialite",
            "/connexion", "/mot-de-passe-oublie",
        ):  # fmt: skip
            controle.aller(visiteur, chemin)
            controle.verifier(visiteur, f"visiteur {chemin}")
        # Le bouton de l'accueil suit la personne jusqu'à sa demande, profil déjà choisi.
        accueil = controle.contexte().new_page()
        controle.aller(accueil, "/", "entrées de l'accueil")
        accueil.get_by_role("link", name="Devenir partenaire").click()
        accueil.wait_for_url(re.compile(r"/inscription\?retour=.*profil(=|%3D)partenaire"))
        accueil.close()

        # Un code donné par l'équipe (sans SMS) se saisit directement.
        visiteur.get_by_label("Numéro de téléphone").fill("76 00 00 00")
        visiteur.get_by_role("button", name="J'ai déjà un code").click()
        expect(visiteur.get_by_label("Code reçu")).to_be_visible()
        controle.verifier(visiteur, "code de secours")
        controle.aller(visiteur, "/campagnes")
        expect(visiteur.get_by_role("heading", name="Connectez-vous")).to_be_visible()
        robots = visiteur.request.get(f"{ADRESSE}/robots.txt").text()
        if "Disallow: /" not in robots:
            controle.erreurs.append("robots.txt : l'outil n'est pas fermé aux moteurs")

        # Le propriétaire tient l'annuaire puis ouvre la campagne.
        proprio = connecter(controle, PROPRIETAIRE, largeur=1280)
        expect(proprio.get_by_role("heading", name=re.compile("Bonjour"))).to_be_visible()
        # Le tableau de bord du propriétaire, pas un état d'attente : ses tuiles sont là.
        expect(proprio.locator(".tuile", has_text="en cours")).to_be_visible()
        tenir = proprio.get_by_role("button", name="Je tiens l'annuaire")
        if tenir.count():
            tenir.click()
            succes(proprio, "Vous tenez l'annuaire")
        controle.verifier(proprio, "accueil du propriétaire")

        # Les journées mondiales : le propriétaire en retient une pour l'équipe, puis ouvre le
        # formulaire d'une campagne à partir d'elle, le thème déjà repris.
        controle.aller(proprio, "/journees", "journées mondiales")
        expect(
            proprio.get_by_role("heading", name="Journées mondiales de la santé")
        ).to_be_visible()
        sida = "Journée mondiale de lutte contre le sida"
        proprio.get_by_role("button", name=re.compile(sida)).first.click()
        fiche_journee = proprio.locator("#journee-choisie")
        expect(fiche_journee.get_by_role("heading", name=sida)).to_be_visible()
        fiche_journee.get_by_role("button", name="Retenir cette journée pour l'équipe").click()
        expect(
            fiche_journee.get_by_role("button", name="Ne plus retenir cette journée")
        ).to_be_visible()
        proprio.get_by_role("button", name="Retenues", exact=True).click()
        expect(proprio.get_by_text("Retenue par l'équipe")).to_have_count(1)
        controle.verifier(proprio, "journées mondiales")
        proprio.set_viewport_size({"width": 390, "height": 844})
        controle.verifier(proprio, "journées mondiales sur téléphone")
        proprio.set_viewport_size({"width": 1280, "height": 844})
        fiche_journee.get_by_role("link", name="Créer une campagne pour cette journée").click()
        proprio.wait_for_url(re.compile(r"/campagnes/nouvelle\?journee=sida"))
        expect(proprio.get_by_label("Thème")).to_have_value(sida)
        controle.verifier(proprio, "campagne à partir d'une journée")

        controle.aller(proprio, "/campagnes/nouvelle", "ouvrir une campagne")
        proprio.get_by_label("Nom de la campagne").fill(nom_campagne)
        proprio.get_by_label("Thème").fill("Comprendre, se protéger, respecter")
        proprio.get_by_label("Début", exact=True).fill(aujourd_hui.strftime("%d/%m/%Y"))
        proprio.get_by_label("Fin", exact=True).fill(
            (aujourd_hui + timedelta(days=30)).strftime("%d/%m/%Y")
        )
        proprio.get_by_role("button", name="Suivant").click()
        proprio.get_by_label("Commune").fill("Bamako")
        proprio.get_by_label("Lieux de terrain").fill("Lafiabougou, Hamdallaye")
        proprio.get_by_label("Public visé").fill("Jeunes de 18 à 30 ans")
        proprio.get_by_role("button", name="Suivant").click()
        proprio.get_by_label("Objectif", exact=True).fill("Faire connaître les lieux de dépistage")
        proprio.get_by_label("Changement attendu").fill("Savoir où se faire dépister")
        proprio.get_by_label("Canaux de diffusion").fill("Facebook, WhatsApp")
        proprio.get_by_role("button", name="Suivant").click()
        proprio.get_by_label(re.compile("Ouvrir l'espace partenaire")).check()
        proprio.get_by_label("Ce qui est attendu des partenaires").fill("Soutenir six causeries")
        controle.verifier(proprio, "ouvrir une campagne")
        proprio.get_by_role("button", name="Créer la campagne").click()
        proprio.wait_for_url(re.compile(r"/campagnes/CA-\d+/cadrage$"))
        reference = proprio.url.split("/")[-2]
        base = f"/campagnes/{reference}"
        expect(proprio.get_by_role("heading", name="État : Brouillon")).to_be_visible()
        expect(proprio.get_by_role("button", name="Déclarer la campagne prête")).to_be_disabled()

        # Une activité de terrain, partagée avec les partenaires.
        controle.aller(proprio, f"{base}/activites", "activités")
        proprio.get_by_role("button", name="Ajouter une activité").click()
        proprio.get_by_label("Titre").fill("Causerie au lycée")
        proprio.get_by_label("Jour").fill(aujourd_hui.strftime("%d/%m/%Y"))
        proprio.get_by_label("Début", exact=True).fill("09:00")
        proprio.get_by_label("Fin", exact=True).fill("11:00")
        proprio.get_by_label("Lieu", exact=True).fill("Lycée de Lafiabougou")
        proprio.get_by_label("Responsable sur place").fill("Mariam Référente")
        proprio.get_by_label("Participation prévue").fill("60")
        proprio.get_by_label(re.compile("Montrer cette activité aux partenaires")).check()
        controle.verifier(proprio, "activités")
        proprio.get_by_role("button", name="Enregistrer").click()
        succes(proprio, "« Causerie au lycée » enregistrée")

        # Les accords consignés, puis le lancement : prêt, en cours.
        controle.aller(proprio, f"{base}/cadrage", "préparer")
        proprio.get_by_label("La direction approuve le lancement.").check()
        proprio.get_by_label("Le fond a été relu par un professionnel désigné.").check()
        proprio.get_by_label("Nom du relecteur").fill("Dr Keïta")
        proprio.get_by_label("Référence des décisions").fill("Compte rendu du 28 novembre")
        proprio.get_by_role("button", name="Consigner les accords").click()
        succes(proprio, "Accords consignés")
        controle.verifier(proprio, "préparer")
        proprio.get_by_role("button", name="Déclarer la campagne prête").click()
        proprio.get_by_role("button", name="Lancer la campagne").click()
        expect(proprio.get_by_role("heading", name="État : En cours")).to_be_visible()

        # Un contenu, validé pour sa version ; puis le plan du jour.
        controle.aller(proprio, f"{base}/contenus", "contenus")
        proprio.get_by_role("button", name="Ajouter un contenu").click()
        proprio.get_by_label("Titre").fill("Où se faire dépister")
        proprio.get_by_label("Format").fill("Visuel")
        proprio.get_by_label("Canal").fill("Facebook")
        proprio.get_by_label("Texte de publication").fill(
            "Le dépistage est gratuit et confidentiel. Parlons-en."
        )
        controle.verifier(proprio, "contenus")
        proprio.get_by_role("button", name="Enregistrer").click()
        succes(proprio, "cette version reste à valider")
        proprio.get_by_role("button", name="Valider cette version").click()
        proprio.get_by_label("Un professionnel désigné a relu ce texte.").check()
        proprio.get_by_label("Nom du relecteur").fill("Dr Keïta")
        proprio.get_by_label("Référence de la décision").fill("Validation du 28 novembre")
        proprio.get_by_role("button", name="Valider la version 1").click()
        succes(proprio, "version 1 : validée")

        # « Lancer la journée » : le texte du jour et les réseaux de la campagne, en un clic.
        controle.aller(proprio, f"{base}/publications?voir=journee", "lancer la journée")
        lancer = proprio.locator(".lancer")
        expect(lancer).to_contain_text("Le dépistage est gratuit et confidentiel")
        expect(lancer.get_by_label(re.compile("^Facebook"))).to_be_checked()
        lancer.get_by_label(re.compile("^WhatsApp")).uncheck()
        controle.verifier(proprio, "lancer la journée")
        if le_soir:
            # Lancée d'un clic, la mission du jour ne prend plus de choix à 22 h : le soir, elle
            # se compose dans le calendrier, avec une heure de fermeture.
            controle.aller(proprio, f"{base}/digital", "mission du soir")
            proprio.get_by_role("button", name="Composer un plan").click()
            fiche = proprio.locator("#plan-nouveau")
            fiche.get_by_label("État").select_option("publie")
            fiche.get_by_label("Fermeture").fill(f"{aujourd_hui.isoformat()}T23:59")
            fiche.get_by_label("Réseau").select_option("facebook")
            fiche.get_by_label("Format").select_option("reel")
            controle.verifier(proprio, "mission du soir")
            fiche.get_by_role("button", name="Enregistrer le plan").click()
            succes(proprio, "Plan publié")
            controle.aller(proprio, f"{base}/publications?voir=journee", "lancer la journée")
        else:
            lancer.get_by_role("button", name="Lancer la mission du jour").click()
        expect(lancer).to_contain_text("La mission du jour est lancée")
        controle.verifier(proprio, "mission du jour lancée")

        # Le recrutement s'ouvre : la campagne a son lien d'inscription et un message à envoyer.
        controle.aller(proprio, f"{base}/benevoles", "recrutement")
        proprio.get_by_role("button", name="Ouvrir le recrutement").click()
        succes(proprio, "Le recrutement est ouvert")
        expect(proprio.get_by_label("Message à envoyer")).to_have_value(
            re.compile(rf"/demande\?campagne={reference}")
        )
        controle.verifier(proprio, "recrutement")

        # La bénévole suit le lien, crée son compte, lit la notice et la charte, demande son espace.
        numero_awa = telephone_au_hasard()
        awa = inscrire(controle, benevole, numero_awa, invitation=reference)
        demander(controle, awa, "Bénévole", "demande de la bénévole", campagne=reference)
        controle.aller(awa, "/benevole", "bénévole sans accès")
        expect(
            awa.get_by_role("heading", name="Votre espace n'est pas encore ouvert")
        ).to_be_visible()

        # Le propriétaire voit le numéro du compte, puis l'accepte : sa fiche est créée à partir
        # de sa demande et liée, sur la campagne qu'elle a nommée.
        controle.aller(proprio, f"/acces?onglet=demandes&campagne={reference}", "accès")
        demande = proprio.locator("article", has_text=benevole)
        expect(demande).to_contain_text("Numéro du compte")
        expect(demande).to_contain_text("charte")
        demande.get_by_role("button", name="Examiner").click()
        expect(demande.get_by_label(re.compile(re.escape(reference)))).to_be_checked()
        expect(demande.get_by_label("Créer sa fiche à partir de sa demande")).to_be_checked()
        controle.verifier(proprio, "examen d'une demande")
        demande.get_by_role("button", name="Accepter et donner cet accès").click()
        succes(proprio, f"{benevole} : accès donné")
        # Un message prêt à partir la prévient, avec le lien de son écran.
        prevenir = proprio.get_by_role("link", name=f"Prévenir {benevole} sur WhatsApp")
        expect(prevenir).to_have_attribute("href", re.compile(r"wa\.me/223.*aujourdhui"))

        # Il lui confie une mission de terrain.
        controle.aller(proprio, f"{base}/missions", "missions")
        proprio.get_by_role("button", name="Confier une mission").click()
        proprio.get_by_label("Chercher un bénévole").fill(benevole)
        proprio.get_by_label("Chercher un bénévole").press("Enter")
        proprio.get_by_label("Bénévole", exact=True).select_option(
            label=f"{benevole} – Lafiabougou"
        )
        proprio.get_by_label("Activité").select_option(index=1)
        proprio.get_by_label("Ce que fait le bénévole").fill("Accueil des participants")
        expect(proprio.get_by_label("Référent sur place")).to_have_value("Mariam Référente")
        controle.verifier(proprio, "confier une mission")
        proprio.get_by_role("button", name="Confier la mission").click()
        succes(proprio, "Mission confiée")

        # La bénévole ouvre l'outil : trois écrans courts la première fois, où elle dit ses réseaux
        # (gardés sur son téléphone), puis tout ce qu'elle a à faire tient sur « Aujourd'hui ».
        controle.aller(awa, "/", "premier jour de la bénévole")
        awa.wait_for_url(f"{ADRESSE}/benevole/aujourdhui")
        expect(awa.get_by_role("heading", name="Voici votre mission")).to_be_visible()
        controle.verifier(awa, "premier jour de la bénévole")
        awa.get_by_role("button", name="Continuer").click()
        expect(awa.get_by_role("button", name="Continuer")).to_be_disabled()
        awa.get_by_text("Facebook", exact=True).click()
        controle.verifier(awa, "mes réseaux")
        awa.get_by_role("button", name="Continuer").click()
        awa.get_by_role("button", name="Voir ma mission").click()

        # Son rendez-vous de terrain : « Je viens », sans changer de page.
        rendez_vous = awa.locator("article.terrain", has_text="Lycée de Lafiabougou")
        expect(rendez_vous).to_contain_text("Mariam Référente")
        controle.verifier(awa, "aujourd'hui")
        rendez_vous.get_by_role("button", name="Je viens").click()
        expect(rendez_vous.get_by_text("Vous venez. Merci !")).to_be_visible()

        # Publier : un bouton. Il prend la mission, copie le texte et ouvre l'appli ; la question
        # qui suit est la seule : « C'est publié ? ».
        jour = awa.locator("article.mission")
        expect(jour).to_have_count(1)
        publier = jour.get_by_role("button", name=re.compile("^Publier sur Facebook"))
        publier.click()
        expect(jour.get_by_text("C'est publié sur Facebook ?")).to_be_visible()
        for page_ouverte in awa.context.pages[1:]:
            page_ouverte.close()
        jour.get_by_text("Voir les fichiers et le texte", exact=True).click()
        expect(jour.get_by_text("Pas de fichier pour cette mission")).to_be_visible()
        expect(jour).to_contain_text("Le dépistage est gratuit et confidentiel")
        expect(jour.get_by_role("button", name="Copier la légende pour Facebook")).to_be_visible()
        controle.verifier(awa, "publication du jour")
        # Sans réseau, « Oui, c'est publié » reste sur le téléphone et part seul au retour.
        controle.tolere = ("ERR_INTERNET_DISCONNECTED",)  # coupure voulue par l'étape
        awa.context.set_offline(True)
        jour.get_by_role("button", name="Oui, c'est publié").click()
        expect(jour.get_by_text("noté sur votre téléphone", exact=False)).to_be_visible()
        awa.context.set_offline(False)
        expect(awa.get_by_text(re.compile("Le réseau est revenu"))).to_be_visible()
        controle.tolere = ()
        expect(jour.get_by_text("Merci", exact=False)).to_be_visible()

        # Le soir : un seul chiffre, les vues ; le reste est facultatif et replié.
        soir = awa.locator(".soir")
        ecrire = soir.get_by_role("button", name="Les écrire maintenant")
        if ecrire.count():
            ecrire.click()
        soir.get_by_label("Facebook : vues").fill("120")
        soir.get_by_text("Ajouter une capture ou d'autres chiffres").click()
        soir.get_by_label("Lien public (facultatif)").fill(
            f"https://www.facebook.com/parcours/posts/{numero}?fbclid=suivi"
        )
        reactions = soir.locator(
            ".champ", has=awa.get_by_label("Réactions / mentions J'aime", exact=True)
        )
        reactions.get_by_label("moins de 5").check()
        controle.verifier(awa, "les vues du soir")
        soir.get_by_role("button", name="Envoyer").click()
        expect(soir.get_by_role("status")).to_contain_text("1 publication comptée")
        for chemin in ("/annuaire", "/acces", base, f"{base}/bilan"):
            controle.aller(awa, chemin, f"bénévole sur {chemin}")
            expect(awa.get_by_role("heading", name="Écran réservé")).to_be_visible()

        # Le propriétaire relit : le relevé entre dans les totaux relus.
        controle.aller(proprio, f"{base}/releves", "relevés")
        releve = proprio.locator("article", has_text=benevole)
        expect(releve).to_contain_text("120")
        expect(releve).to_contain_text("moins de 5")
        controle.verifier(proprio, "relevés")
        # La confirmation se fait aussi depuis la liste « À valider », en un clic.
        controle.aller(proprio, base, "aujourd'hui, côté équipe")
        a_valider = proprio.locator(".a-valider")
        expect(a_valider).to_contain_text(benevole)
        controle.verifier(proprio, "aujourd'hui, côté équipe")
        a_valider.get_by_role("button", name="Tout confirmer (1)").click()
        succes(proprio, "Relevé confirmé : il compte dans les résultats")
        expect(a_valider.get_by_role("button", name="Tout confirmer")).to_have_count(0)

        # Elle met ses compteurs à jour ; cette fois la direction ne retient pas le relevé : la
        # version confirmée reste comptée, dans le déclaré comme dans le relu.
        controle.aller(awa, "/benevole/aujourdhui", "mise à jour du relevé")
        soir = awa.locator(".soir")
        mettre_a_jour = soir.get_by_role("button", name="Mettre à jour")
        if mettre_a_jour.count():
            mettre_a_jour.click()
        # Les chiffres de la dernière fois sont repris : on ne change que ce qui a bougé.
        expect(soir.get_by_label("Facebook : vues")).to_have_value("120")
        expect(soir.get_by_role("button", name="Envoyer")).to_be_disabled()
        soir.get_by_label("Facebook : vues").fill("90000")
        soir.get_by_role("button", name="Envoyer").click()
        expect(soir.get_by_role("status")).to_contain_text("1 publication comptée")
        controle.aller(proprio, f"{base}/releves", "relevé non retenu")
        releve = proprio.locator("article", has_text=benevole)
        expect(releve).to_contain_text("90 000")
        releve.get_by_role("button", name="Ne pas retenir…").click()
        releve.get_by_label("Motif").select_option("incoherent")
        controle.verifier(proprio, "relevé non retenu")
        releve.get_by_role("button", name="Ne pas retenir", exact=True).click()
        succes(proprio, "non retenu")
        controle.aller(proprio, f"{base}/releves?statut=rejete", "relevés non retenus")
        expect(proprio.locator("article", has_text=benevole)).to_contain_text(
            "Dernière version relue, toujours comptée"
        )
        controle.aller(awa, "/benevole?voir=publications", "relevé non retenu vu par la bénévole")
        expect(awa.get_by_text("Non retenu : chiffres incohérents.")).to_be_visible()
        controle.verifier(awa, "relevé non retenu vu par la bénévole")

        controle.aller(proprio, f"{base}/digital", "synthèse digitale")
        vues = proprio.locator("tr", has_text="Vues")
        expect(vues).to_contain_text("120")
        expect(vues).not_to_contain_text("90 000")
        controle.verifier(proprio, "synthèse digitale")

        controle.aller(proprio, f"{base}/statistiques", "statistiques des chaînes")
        expect(proprio.get_by_role("heading", name="YASAL")).to_be_visible()
        expect(proprio.locator(".tuile", has_text="Vues")).to_contain_text("120")
        controle.verifier(proprio, "statistiques des chaînes")

        # La mission est faite, l'activité comptée : le bilan.
        controle.aller(proprio, f"{base}/missions", "présence")
        faite = proprio.locator("article", has_text="Accueil des participants")
        expect(faite).to_contain_text("le bénévole a confirmé")
        faite.get_by_role("button", name="Modifier, noter la présence").click()
        proprio.get_by_label("État", exact=True).select_option("realisee")
        proprio.get_by_label("Présence").select_option("present")
        proprio.get_by_label("Heures faites").fill("2")
        proprio.get_by_role("button", name="Enregistrer").click()
        succes(proprio, "Mission corrigée")
        controle.aller(proprio, f"{base}/activites", "comptage")
        proprio.get_by_role("button", name="Modifier, saisir le comptage").click()
        proprio.get_by_label("État").select_option("realisee")
        proprio.get_by_label("Participation observée").fill("45")
        proprio.get_by_label("Preuve du comptage").fill("Feuille de comptage n° 1")
        proprio.get_by_role("button", name="Enregistrer").click()
        succes(proprio, "enregistrée")
        controle.aller(proprio, f"{base}/bilan", "bilan")
        expect(proprio.locator(".tuile", has_text="participations observées")).to_contain_text("45")
        expect(proprio.locator(".tuile", has_text="déclarées par la coordination")).to_contain_text(
            "2 h"
        )
        controle.verifier(proprio, "bilan")
        with proprio.expect_download() as telechargement:
            proprio.get_by_role("button", name="Exporter le digital (CSV)").click()
        if telechargement.value.suggested_filename != f"bilan-{reference}.csv":
            controle.erreurs.append("bilan : nom du fichier exporté inattendu")

        # Une formation des bénévoles : la mission est confiée d'un coup aux bénévoles de la
        # campagne, la feuille de présence s'imprime, les présences se notent ensemble.
        controle.aller(proprio, f"{base}/activites", "formation")
        proprio.get_by_role("button", name="Ajouter une activité").click()
        proprio.get_by_label("Titre").fill("Formation des relais")
        proprio.get_by_label("Nature").select_option("formation")
        proprio.get_by_label("Jour").fill(aujourd_hui.strftime("%d/%m/%Y"))
        proprio.get_by_label("Lieu", exact=True).fill("Maison des jeunes")
        proprio.get_by_label("Responsable sur place").fill("Mariam Référente")
        expect(proprio.get_by_label("Bénévoles attendus")).to_be_visible()
        controle.verifier(proprio, "formation")
        proprio.get_by_role("button", name="Enregistrer").click()
        succes(proprio, "« Formation des relais » enregistrée")
        formation = proprio.locator("article", has_text="Formation des relais")
        formation.get_by_role("link", name="Équipe et présences").click()
        proprio.wait_for_url(re.compile(r"voir=presences&activite="))
        expect(proprio.get_by_label("Ce que font les bénévoles")).to_have_value(
            "Participer à la formation"
        )
        proprio.get_by_label(re.compile("Seulement les bénévoles dont l'accès nomme")).check()
        controle.verifier(proprio, "équipe et présences")
        proprio.get_by_role("button", name="Confier la mission").click()
        succes(proprio, "1 mission confiée")
        with proprio.expect_download() as feuille:
            proprio.get_by_role("button", name="Feuille de présence (PDF)").click()
        if feuille.value.suggested_filename != f"presences-{reference}.pdf":
            controle.erreurs.append("présences : nom de la feuille inattendu")
        proprio.get_by_role("button", name="Tous présents").click()
        controle.verifier(proprio, "présences à noter")
        proprio.get_by_role("button", name="Enregistrer 1 présence").click()
        succes(proprio, "1 présence enregistrée")
        controle.aller(proprio, f"{base}/bilan", "bilan après la formation")
        expect(proprio.locator(".tuile", has_text="formé")).to_contain_text("1")

        # La bénévole lit ce qui est consigné, télécharge son attestation, signale un problème.
        controle.aller(awa, "/benevole", "moi")
        engagement = awa.locator(
            "article", has=awa.get_by_role("button", name="Télécharger mon attestation (PDF)")
        )
        expect(engagement).to_contain_text("Formation des bénévoles : 1 séance suivie")
        expect(engagement).to_contain_text("Activités de terrain : 1 mission tenue, 2 heures")
        expect(engagement).to_contain_text("1 publication")
        controle.verifier(awa, "moi")
        with awa.expect_download() as attestation:
            engagement.get_by_role("button", name="Télécharger mon attestation (PDF)").click()
        if attestation.value.suggested_filename != f"attestation-{reference}.pdf":
            controle.erreurs.append("attestation : nom du fichier inattendu")
        # Le numéro imprimé se vérifie sans compte ; un numéro inventé est dit inconnu.
        imprime = re.search(rb"AT-\d+-[0-9A-F]{8}", Path(attestation.value.path()).read_bytes())
        inconnu = controle.contexte().new_page()
        if imprime:
            verifier = f"/verifier/{imprime.group().decode()}"
            controle.aller(inconnu, verifier, "vérifier une attestation")
            expect(inconnu.get_by_text("Attestation authentique")).to_be_visible()
            expect(inconnu.get_by_role("status")).to_contain_text("Awa ")
            controle.verifier(inconnu, "vérifier une attestation")
        controle.tolere = ("404",)  # le numéro inventé : refus attendu
        controle.aller(inconnu, "/verifier/AT-999-00000000", "attestation inconnue")
        expect(inconnu.get_by_text("Aucune attestation ne porte ce numéro")).to_be_visible()
        controle.tolere = ()
        inconnu.context.close()
        # Le kit de la campagne : elle choisit le badge, adapte son texte et le télécharge.
        controle.aller(awa, "/benevole?voir=textes", "textes et kit")
        awa.get_by_role("link", name=re.compile("Kit photo")).first.click()
        awa.wait_for_url(re.compile(r"/kit/"))
        expect(awa.get_by_role("heading", name="Kit de la campagne")).to_be_visible()
        expect(awa.locator(".modele img")).to_have_count(16)
        awa.get_by_role("radio", name=re.compile("Badge rond")).click()
        awa.get_by_label("Message", exact=True).fill("Je participe")
        controle.verifier(awa, "kit de la campagne")
        with awa.expect_download() as badge:
            awa.get_by_role("button", name="Télécharger cette image (PNG)").click()
        if badge.value.suggested_filename != f"{reference}_badge_couleur.png":
            controle.erreurs.append("kit : nom du fichier inattendu")
        if not Path(badge.value.path()).read_bytes().startswith(b"\x89PNG"):
            controle.erreurs.append("kit : l'image téléchargée n'est pas un PNG")
        controle.aller(awa, "/benevole", "retour à l'espace de la bénévole")
        awa.get_by_role("main").get_by_role("link", name="Signaler un problème").click()
        awa.wait_for_url(f"{ADRESSE}/benevole?voir=signalement")
        awa.get_by_label("De quoi s'agit-il ?").select_option("materiel")
        awa.get_by_label("Ce qui s'est passé").fill("Le mégaphone du stand ne fonctionne plus.")
        controle.verifier(awa, "signaler un problème")
        awa.get_by_role("button", name="Envoyer le signalement").click()
        succes(awa, "Votre signalement est envoyé")

        # La direction le lit, répond et clôt ; la bénévole lit la réponse.
        controle.aller(proprio, f"{base}/signalements", "signalements")
        recu = proprio.locator("article", has_text="Le mégaphone du stand")
        expect(recu).to_contain_text(benevole)
        expect(proprio.get_by_role("heading", name=re.compile("1 à traiter"))).to_be_visible()
        recu.get_by_role("button", name="Répondre").click()
        recu.get_by_label("Suite donnée").select_option("clos")
        recu.get_by_label("Réponse au bénévole").fill("Un autre mégaphone arrive demain matin.")
        controle.verifier(proprio, "signalements")
        recu.get_by_role("button", name="Enregistrer").click()
        succes(proprio, "Signalement clos")
        controle.aller(awa, "/benevole/signalement", "réponse au signalement")
        expect(awa.get_by_text("Un autre mégaphone arrive demain matin.")).to_be_visible()
        controle.verifier(awa, "réponse au signalement")

        # Le pilotage : un plan type, une action faite avec sa preuve, un risque noté.
        controle.aller(proprio, f"{base}/plan", "plan d'action")
        proprio.get_by_role("button", name="Proposer un plan type").click()
        succes(proprio, "Plan type proposé")
        action = proprio.locator("article", has_text="Former les bénévoles")
        action.get_by_role("button", name="Modifier, noter l'avancement").click()
        proprio.get_by_label("État").select_option("faite")
        proprio.get_by_label("Preuve").fill("Feuille de présence du jour")
        controle.verifier(proprio, "plan d'action")
        proprio.get_by_role("button", name="Enregistrer").click()
        succes(proprio, "« Former les bénévoles » enregistrée")
        expect(proprio.get_by_role("heading", name=re.compile("1 sur 17 faite"))).to_be_visible()
        proprio.get_by_role("button", name="Noter un risque").click()
        proprio.get_by_label("Ce qui peut arriver").fill("Pluie le jour de la séance")
        proprio.get_by_label("Parade prévue").fill("Salle de repli à la mairie")
        proprio.get_by_role("button", name="Enregistrer").click()
        succes(proprio, "« Pluie le jour de la séance » enregistré")
        controle.verifier(proprio, "risques")

        # Les indicateurs : cinq se calculent, deux se saisissent chaque semaine.
        controle.aller(proprio, f"{base}/indicateurs", "indicateurs")
        proprio.get_by_role("button", name="Proposer les indicateurs types").click()
        succes(proprio, "Indicateurs types proposés")
        expect(proprio.locator("tr", has_text="Bénévoles formés").locator(".total")).to_have_text(
            "1"
        )
        portee = proprio.locator("tr", has_text="Portée du compte officiel")
        portee.get_by_role("button", name="Saisir").click()
        proprio.get_by_label(re.compile(r"^S1 ")).fill("4200")
        controle.verifier(proprio, "saisie d'un indicateur")
        proprio.get_by_role("button", name="Enregistrer les valeurs").click()
        succes(proprio, "1 semaine enregistrée")
        expect(portee.locator(".total")).to_contain_text("4 200")
        controle.verifier(proprio, "indicateurs")

        # Le point du jour dit ce qui attend ; le rapport rassemble le tout.
        controle.aller(proprio, base, "à faire")
        porte_cadrage = proprio.get_by_role("link", name=re.compile("^Cadrage.*en retard"))
        expect(porte_cadrage).to_be_visible()
        controle.verifier(proprio, "à faire")
        porte_cadrage.click()
        proprio.wait_for_url(f"{ADRESSE}{base}/cadrage")
        a_faire = proprio.get_by_role("region", name="À faire")
        expect(a_faire.get_by_role("link", name=re.compile("en retard"))).to_be_visible()
        controle.verifier(proprio, "espace cadrage")
        controle.aller(proprio, f"{base}/resultats", "résultats")
        expect(proprio.locator(".tuile", has_text="vues déclarées")).to_contain_text("120")
        proprio.get_by_label("Ce que l'on retient").fill("Les causeries du soir attirent davantage")
        proprio.get_by_role("button", name="Consigner l'évaluation").click()
        succes(proprio, "Évaluation consignée")
        controle.verifier(proprio, "résultats")
        with proprio.expect_download() as rapport:
            proprio.get_by_role("button", name="Rapport de campagne (PDF)").click()
        if rapport.value.suggested_filename != f"rapport-{reference}.pdf":
            controle.erreurs.append("rapport : nom du fichier inattendu")
        if CAPTURES:
            rapport.value.save_as(f"{CAPTURES}/rapport.pdf")

        # Le cadrage se corrige, une cible se fixe, le plan s'enrichit puis se ferme.
        controle.aller(proprio, f"{base}/cadrage?voir=cadrage", "cadrage")
        proprio.get_by_role("button", name="Où et pour qui").click()
        proprio.get_by_label("Public visé").fill("Jeunes de 18 à 30 ans et leurs parents")
        controle.verifier(proprio, "cadrage")
        proprio.get_by_role("button", name="Enregistrer le cadrage").click()
        proprio.wait_for_url(re.compile(rf"{base}/cadrage$"))
        proprio.get_by_text("Le cadrage en bref").click()
        expect(proprio.get_by_text("Jeunes de 18 à 30 ans et leurs parents")).to_be_visible()

        # L'identité de la campagne : couleur, slogan, signataire ; puis l'exemple d'attestation.
        controle.aller(proprio, f"{base}/cadrage?voir=cadrage", "identité de la campagne")
        proprio.get_by_label("Rouge").check()
        proprio.get_by_label("Slogan", exact=True).fill("Informé, protégé : parlons-en")
        proprio.get_by_label("Mot-dièse", exact=True).fill("ParlonsVIH")
        proprio.get_by_label("Fonction").fill("Coordinatrice de la campagne")
        proprio.get_by_label("Nom", exact=True).fill("Fatoumata Diarra")
        controle.verifier(proprio, "identité de la campagne")
        proprio.get_by_role("button", name="Enregistrer l'identité").click()
        succes(proprio, "Identité enregistrée")
        with proprio.expect_download() as exemple:
            proprio.get_by_role("button", name="Voir une attestation d'exemple (PDF)").click()
        if exemple.value.suggested_filename != f"attestation-exemple-{reference}.pdf":
            controle.erreurs.append("attestation d'exemple : nom du fichier inattendu")
        controle.aller(proprio, f"{base}/missions", "attestations en lot")
        with proprio.expect_download() as lot:
            proprio.get_by_role("button", name="Toutes les attestations (PDF)").click()
        if lot.value.suggested_filename != f"attestations-{reference}.pdf":
            controle.erreurs.append("attestations en lot : nom du fichier inattendu")

        # Le slogan se lit en tête de la vue d'ensemble.
        controle.aller(proprio, base, "slogan de la campagne")
        slogan = proprio.locator(".entete-campagne .slogan")
        expect(slogan).to_have_text("Informé, protégé : parlons-en")

        # Les logos de l'attestation : le symbole du thème, déposé puis choisi.
        controle.aller(proprio, f"{base}/cadrage?voir=cadrage", "logos de l'attestation")
        logos = proprio.locator("form.logos-form")
        logos.get_by_text("Déposer une image de logo").click()
        logos.get_by_label("Image (PNG, JPEG ou WebP)").set_input_files(
            {"name": "Ruban rouge.png", "mimeType": "image/png", "buffer": IMAGE}
        )
        logos.get_by_label(re.compile("Les personnes qu.on voit dans ce fichier")).check()
        logos.get_by_role("button", name="Déposer cette image").click()
        succes(proprio, "Image « Ruban rouge.png » déposée")
        logos.get_by_role("button", name="Ajouter : symbole du thème").click()
        logos.get_by_label("Image", exact=True).select_option(label="Ruban rouge.png")
        controle.verifier(proprio, "logos de l'attestation")
        logos.get_by_role("button", name="Enregistrer les logos").click()
        succes(proprio, "Logos enregistrés")

        controle.aller(proprio, f"{base}/digital", "cibles")
        proprio.get_by_role("button", name="Fixer les cibles").click()
        proprio.get_by_role("button", name="Ajouter une cible").click()
        proprio.get_by_label("Cible", exact=True).fill("500")
        controle.verifier(proprio, "cibles")
        proprio.get_by_role("button", name="Enregistrer les cibles").click()
        succes(proprio, "Cibles enregistrées")
        expect(proprio.locator("tr", has_text="Facebook · Publication")).to_contain_text("500")
        plan = proprio.locator("article", has_text="Publier sur Facebook")
        plan.get_by_role("button", name="Modifier").click()
        proprio.get_by_label(re.compile("Un bénévole peut prendre plusieurs offres")).check()
        proprio.get_by_role("button", name="Ajouter une offre").click()
        seconde = proprio.locator("fieldset.offre").nth(1)
        seconde.get_by_label("Réseau").select_option("whatsapp")
        expect(seconde.get_by_label("Format")).to_have_value("statut")
        expect(seconde.get_by_label("Titre de la mission")).to_have_value("Publier sur WhatsApp")
        proprio.get_by_label("Nombre d'offres au plus par bénévole").fill("2")
        controle.verifier(proprio, "modifier un plan")
        proprio.get_by_role("button", name="Enregistrer le plan").click()
        succes(proprio, "Plan publié")
        plan = proprio.locator("article", has_text="Publier sur WhatsApp")
        expect(plan).to_contain_text("Jusqu'à 2 offres par bénévole")
        plan.get_by_role("button", name="Fermer aux nouveaux choix").click()
        succes(proprio, "Plan fermé")
        expect(plan.locator(".pastille", has_text="Fermé")).to_be_visible()

        # Une responsable des bénévoles : refusée d'abord, elle corrige, puis est acceptée.
        mariam = inscrire(controle, responsable, telephone_au_hasard())
        demander(controle, mariam, "Membre de l'équipe", "demande de l'équipe")
        controle.aller(proprio, "/acces", "refus d'une demande")
        chercher_demande(proprio, responsable)
        demande = proprio.locator("article", has_text=responsable)
        demande.get_by_role("button", name="Refuser…").click()
        demande.get_by_label("Mot pour la personne (facultatif)").fill("Précisez votre zone.")
        controle.verifier(proprio, "refus d'une demande")
        demande.get_by_role("button", name="Refuser la demande").click()
        succes(proprio, f"{responsable} : demande refusée")
        controle.aller(mariam, "/demande", "demande refusée")
        expect(mariam.get_by_text("« Précisez votre zone. »")).to_be_visible()
        controle.verifier(mariam, "demande refusée")
        mariam.get_by_role("button", name="Corriger et renvoyer").click()
        mariam.get_by_role("button", name=re.compile("^Membre de l'équipe")).click()
        expect(mariam.get_by_text(re.compile("^2 sur"))).to_be_visible()
        if mariam.get_by_role("heading", name="Quelle campagne ?").count():
            mariam.get_by_role("button", name="Je ne sais pas encore").click()
        mariam.get_by_label("Quartier ou zone (facultatif)").fill("Hamdallaye")
        mariam.get_by_role("button", name="Continuer").click()
        mariam.get_by_label(re.compile("J'ai lu cette information")).check()
        mariam.get_by_role("button", name="Envoyer ma demande").click()
        succes(mariam, "Votre demande est envoyée")
        controle.aller(proprio, "/acces", "accès de la responsable")
        chercher_demande(proprio, responsable)
        demande = proprio.locator("article", has_text=responsable)
        expect(demande).to_contain_text("2ᵉ envoi")
        demande.get_by_role("button", name="Examiner").click()
        expect(demande.get_by_label("Rôle")).to_have_value("responsable_benevoles")
        demande.get_by_label(re.compile(re.escape(reference))).check()
        demande.get_by_role("button", name="Accepter et donner cet accès").click()
        succes(proprio, f"{responsable} : accès donné")

        # Elle lit le cadrage et l'annuaire de sa campagne ; ni accords, ni contenus, ni accès.
        # Une seule campagne, un seul espace : elle y arrive directement.
        controle.aller(mariam, "/", "accueil de la responsable")
        mariam.wait_for_url(f"{ADRESSE}{base}/benevoles")
        mariam.get_by_text("Le cadrage en bref").click()
        expect(mariam.get_by_text("Faire connaître les lieux de dépistage")).to_be_visible()
        expect(mariam.get_by_text("Accords obtenus")).to_have_count(0)
        controle.verifier(mariam, "accueil de la responsable")
        controle.aller(mariam, f"{base}/digital", "digital lu par la responsable")
        expect(mariam.get_by_text("Vous voyez les plans publiés.")).to_be_visible()
        controle.aller(mariam, f"{base}/benevoles", "équipe, vue par la responsable")
        expect(mariam.get_by_role("link", name=re.compile("^Activités"))).to_be_visible()
        controle.verifier(mariam, "équipe, vue par la responsable")
        controle.aller(mariam, "/annuaire", "annuaire lu par la responsable")
        expect(mariam.locator("article", has_text=benevole)).to_be_visible()
        expect(mariam.get_by_role("button", name="Ajouter un bénévole")).to_have_count(0)
        expect(mariam.get_by_role("button", name="Modifier")).to_have_count(0)
        controle.verifier(mariam, "annuaire lu par la responsable")
        for chemin in (
            f"{base}/contenus",
            f"{base}/releves",
            f"{base}/bilan",
            f"{base}/budget",
            "/acces",
            "/structures",
        ):
            controle.aller(mariam, chemin, f"responsable sur {chemin}")
            expect(mariam.get_by_role("heading", name="Écran réservé")).to_be_visible()

        # Son périmètre s'élargit, puis son accès est retiré : son espace se referme.
        controle.aller(proprio, "/acces?onglet=membres", "modifier un accès")
        chercher_acces(proprio, responsable)
        acces = proprio.locator("article", has_text=responsable)
        acces.get_by_role("button", name="Modifier").click()
        acces.get_by_label("Toutes les campagnes, y compris les futures").check()
        controle.verifier(proprio, "modifier un accès")
        acces.get_by_role("button", name="Enregistrer cet accès").click()
        succes(proprio, f"{responsable} : accès mis à jour")
        expect(acces).to_contain_text("toutes les campagnes")
        acces.get_by_role("button", name="Retirer l'accès").click()
        acces.get_by_role("button", name="Oui, retirer cet accès").click()
        succes(proprio, f"{responsable} : accès retiré")
        expect(acces.locator(".pastille", has_text="Retiré")).to_be_visible()
        controle.aller(mariam, "/campagnes", "accès retiré")
        expect(
            mariam.get_by_role("heading", name="Votre espace n'est pas encore ouvert")
        ).to_be_visible()

        # L'annuaire : une fiche de plus, « indisponible » ne se combine avec rien.
        controle.aller(proprio, "/annuaire", "annuaire")
        proprio.get_by_role("button", name="Ajouter un bénévole").click()
        proprio.get_by_label("Prénom").fill("Binta")
        proprio.get_by_label("Nom", exact=True).fill(f"Koné{numero}")
        proprio.get_by_label("Téléphone de coordination").fill(telephone_au_hasard())
        proprio.get_by_label("Matin").check()
        proprio.get_by_label("Indisponible").check()
        expect(proprio.get_by_label("Matin")).not_to_be_checked()
        proprio.get_by_label("Week-end").check()
        expect(proprio.get_by_label("Indisponible")).not_to_be_checked()
        controle.verifier(proprio, "fiche de bénévole")
        proprio.get_by_role("button", name="Enregistrer la fiche").click()
        succes(proprio, f"Fiche de Binta Koné{numero} enregistrée")
        proprio.get_by_label("Nom, zone ou équipe").fill(f"Koné{numero}")
        proprio.get_by_role("button", name="Chercher").click()
        expect(proprio.locator("article", has_text=f"Binta Koné{numero}")).to_contain_text(
            "week-end"
        )
        # À sa demande, une fiche sans mission ni accès s'efface ; celle d'une bénévole en
        # mission attend la fin de conservation de sa campagne.
        proprio.locator("article", has_text=f"Binta Koné{numero}").get_by_role(
            "button", name="Modifier"
        ).click()
        proprio.get_by_role("button", name="Effacer cette fiche").click()
        proprio.get_by_role("button", name="Oui, effacer définitivement").click()
        succes(proprio, f"Fiche de Binta Koné{numero} effacée")
        expect(proprio.locator("article", has_text=f"Binta Koné{numero}")).to_have_count(0)
        proprio.get_by_label("Nom, zone ou équipe").fill(benevole)
        proprio.get_by_role("button", name="Chercher").click()
        proprio.locator("article", has_text=benevole).get_by_role("button", name="Modifier").click()
        proprio.get_by_role("button", name="Effacer cette fiche").click()
        controle.tolere = ("409",)  # le refus est la réponse attendue
        proprio.get_by_role("button", name="Oui, effacer définitivement").click()
        expect(proprio.locator(".alerte-erreur")).to_contain_text("liée à un accès actif")
        controle.tolere = ()
        proprio.get_by_role("button", name="Fermer", exact=True).click()
        expect(proprio.locator("article", has_text=benevole)).to_be_visible()
        controle.verifier(proprio, "annuaire")

        # Une liste importée : la ligne valide entre, l'autre est rendue avec sa raison.
        numero_binta = telephone_au_hasard()
        proprio.get_by_role("button", name="Importer une liste").click()
        proprio.get_by_label("Lignes à importer").fill(
            "Prénom\tNom\tTéléphone\tZone\tÉquipe\tDisponibilités\n"
            f"Binta\tListe{numero}\t{numero_binta}\tHamdallaye\tÉquipe 2\tMatin, week-end\n"
            f"Sans\tNuméro{numero}\t12\t\t\t\n"
        )
        expect(
            proprio.get_by_text("2 lignes lues, sans compter la ligne de titres")
        ).to_be_visible()
        proprio.get_by_label("Ces personnes sont").select_option("en_attente")
        controle.verifier(proprio, "importer une liste")
        proprio.get_by_role("button", name="Importer 2 lignes").click()
        succes(proprio, "1 fiche ajoutée sur 2 lignes")
        expect(proprio.get_by_text("Ligne 3 :")).to_be_visible()  # la ligne de titres compte
        proprio.get_by_role("button", name="Fermer", exact=True).click()

        # Trois bénévoles demandent leur espace par le lien ; l'une est reconnue par son numéro.
        # Ce numéro n'est pas vérifié : sa demande s'examine seule, comparée à la fiche importée,
        # qui n'est liée que sur ce choix. Les deux autres sont acceptés d'un coup, leur fiche
        # créée à partir de leur demande.
        binta = inscrire(controle, f"Binta Liste{numero}", numero_binta, invitation=reference)
        demander(controle, binta, "Bénévole", "demande reconnue", campagne=reference)
        cheick = inscrire(
            controle, f"Cheick Départ{numero}", telephone_au_hasard(), invitation=reference
        )
        demander(controle, cheick, "Bénévole", "demande nouvelle", campagne=reference)
        dede = inscrire(controle, f"Dédé Lot{numero}", telephone_au_hasard(), invitation=reference)
        demander(controle, dede, "Bénévole", "seconde demande nouvelle", campagne=reference)
        controle.aller(proprio, f"/acces?onglet=demandes&campagne={reference}", "accepter en lot")
        demande = proprio.locator("article", has_text=f"Binta Liste{numero}")
        expect(demande).to_contain_text("Déjà dans l'annuaire")
        proprio.get_by_label("Choisir les 2 demandes de bénévoles affichées").check()
        controle.verifier(proprio, "accepter en lot")
        proprio.get_by_role("button", name="Accepter ces 2 bénévoles").click()
        succes(proprio, "2 bénévoles acceptés")
        demande.get_by_role("button", name="Examiner").click()
        expect(demande.get_by_label("La fiche qui porte son numéro")).to_be_checked()
        expect(demande).to_contain_text("n'est pas vérifié")
        demande.get_by_role("button", name="Accepter et donner cet accès").click()
        succes(proprio, f"Binta Liste{numero} : accès donné")
        controle.aller(binta, "/", "espace de la bénévole reconnue")
        binta.wait_for_url(f"{ADRESSE}/benevole/aujourdhui")
        controle.aller(binta, "/benevole", "fiche de la bénévole reconnue")
        binta.get_by_text("Ce que la coordination sait de moi").click()
        expect(binta.get_by_text("Équipe 2")).to_be_visible()  # c'est bien la fiche importée

        # Cheick change d'avis : depuis « Mon compte », il supprime son compte et ses données.
        controle.aller(cheick, "/compte", "mon compte")
        garde = cheick.get_by_text("Campagnes garde sur vous")
        expect(garde).to_contain_text("votre fiche de bénévole")
        controle.verifier(cheick, "mon compte")
        cheick.get_by_role("button", name="Supprimer mon compte…").click()
        cheick.get_by_label("Mot de passe", exact=True).fill(MOT_DE_PASSE_PUBLIC)
        cheick.get_by_label("Je veux supprimer mon compte").check()
        controle.verifier(cheick, "supprimer mon compte")
        cheick.get_by_role("button", name="Supprimer définitivement").click()
        cheick.wait_for_url(re.compile(r"compte=supprime"))
        succes(cheick, "Votre compte est supprimé")
        controle.aller(proprio, "/annuaire", "annuaire après un départ")
        proprio.get_by_label("Nom, zone ou équipe").fill(str(numero))
        proprio.get_by_role("button", name="Chercher").click()
        expect(proprio.locator("article", has_text=f"Binta Liste{numero}")).to_contain_text(
            "Approuvée"
        )
        expect(proprio.locator("article", has_text=f"Cheick Départ{numero}")).to_have_count(0)

        # Un brouillon et une activité créés par erreur se suppriment.
        controle.aller(proprio, "/campagnes/nouvelle", "brouillon en trop")
        proprio.get_by_label("Nom de la campagne").fill(f"Créée par erreur {numero}")
        proprio.get_by_role("button", name="Créer la campagne").click()
        proprio.wait_for_url(re.compile(r"/campagnes/CA-\d+/cadrage$"))
        en_trop = proprio.url.split("/")[-2]
        controle.aller(proprio, f"/campagnes/{en_trop}/activites", "activité en trop")
        proprio.get_by_role("button", name="Ajouter une activité").click()
        proprio.get_by_label("Titre").fill("Saisie en double")
        proprio.get_by_role("button", name="Enregistrer").click()
        succes(proprio, "« Saisie en double » enregistrée")
        proprio.get_by_role("button", name=re.compile("^Modifier")).click()
        proprio.get_by_role("button", name="Supprimer…").click()
        controle.verifier(proprio, "supprimer une activité")
        proprio.get_by_role("button", name="Oui, supprimer").click()
        succes(proprio, "« Saisie en double » supprimée")
        controle.aller(proprio, f"/campagnes/{en_trop}/cadrage", "supprimer un brouillon")
        proprio.get_by_text("Copier ou supprimer la campagne").click()
        proprio.get_by_role("button", name="Supprimer cette campagne…").click()
        controle.verifier(proprio, "supprimer un brouillon")
        proprio.get_by_role("button", name="Oui, supprimer").click()
        proprio.wait_for_url(re.compile(r"/campagnes\?supprimee="))
        succes(proprio, f"La campagne {en_trop} est supprimée")
        controle.tolere = ("409",)
        controle.aller(proprio, f"{base}/cadrage", "une campagne lancée ne se supprime pas")
        proprio.get_by_text("Copier ou supprimer la campagne").click()
        expect(proprio.get_by_role("button", name="Supprimer cette campagne…")).to_have_count(0)
        controle.tolere = ()

        # Le partenaire : accepté pour sa structure, il ne voit que le partagé et le relu.
        controle.aller(proprio, "/structures", "structures")
        proprio.get_by_role("button", name="Ajouter une structure").click()
        proprio.get_by_label("Nom", exact=True).fill(structure)
        proprio.get_by_label("Type").fill("Fondation")
        controle.verifier(proprio, "structures")
        proprio.get_by_role("button", name="Enregistrer").click()
        succes(proprio, f"{structure} enregistrée")
        moussa = inscrire(controle, partenaire, telephone_au_hasard())
        demander(controle, moussa, "Partenaire", "demande du partenaire")
        controle.aller(proprio, "/acces", "accès du partenaire")
        chercher_demande(proprio, partenaire)
        demande = proprio.locator("article", has_text=partenaire)
        demande.get_by_role("button", name="Examiner").click()
        expect(demande.get_by_label("Rôle")).to_have_value("partenaire")
        demande.get_by_label(re.compile(re.escape(reference))).check()
        demande.get_by_label("Structure du partenaire").select_option(label=structure)
        demande.get_by_role("button", name="Accepter et donner cet accès").click()
        succes(proprio, f"{partenaire} : accès donné")
        controle.aller(proprio, "/acces?onglet=membres", "accès donnés")
        chercher_acces(proprio, partenaire)
        expect(proprio.locator("article", has_text=partenaire)).to_contain_text(structure)
        controle.verifier(proprio, "accès donnés")
        controle.aller(proprio, "/acces?onglet=annuaire", "responsable de l'annuaire")
        expect(proprio.get_by_text("Vous tenez l'annuaire.")).to_be_visible()
        controle.verifier(proprio, "responsable de l'annuaire")

        # La messagerie : le propriétaire écrit aux bénévoles dans leur salon, marque la consigne
        # importante et l'épingle ; la bénévole la lit sur son téléphone, y répond, puis écrit en
        # privé à la coordination ; le partenaire n'a que le salon des partenaires.
        controle.aller(proprio, "/messages", "messagerie du propriétaire")
        if proprio.locator("#filtre").count():
            proprio.locator("#filtre").select_option(label=nom_campagne)
        fil_nomme(proprio, "Bénévoles").first.click()
        proprio.get_by_label("Votre message").fill("Briefing samedi à 9 h au centre.")
        proprio.get_by_label(re.compile("Important")).check()
        proprio.get_by_role("button", name="Envoyer").click()
        consigne = proprio.locator(".message", has_text="Briefing samedi")
        expect(consigne).to_contain_text("Important")
        consigne.hover()
        consigne.get_by_role("button", name="Épingler").click()
        expect(proprio.locator(".epingle", has_text="Briefing samedi")).to_be_visible()
        controle.verifier(proprio, "salon des bénévoles")

        controle.aller(awa, "/messages", "messagerie de la bénévole")
        expect(fil_nomme(awa, "Équipe de coordination")).to_have_count(0)
        expect(fil_nomme(awa, "Bénévoles").locator(".compteur")).to_have_text("1")
        controle.verifier(awa, "messagerie de la bénévole")
        fil_nomme(awa, "Bénévoles").click()
        expect(awa.locator(".epingle", has_text="Briefing samedi")).to_be_visible()
        recue = awa.locator(".message", has_text="Briefing samedi")
        recue.get_by_role("button", name="Répondre").click()
        awa.get_by_label("Votre message").fill("Je serai là.")
        awa.get_by_role("button", name="Envoyer").click()
        expect(awa.locator(".message.mien", has_text="Je serai là.")).to_contain_text(
            "Briefing samedi"
        )
        controle.verifier(awa, "fil des bénévoles sur téléphone")
        awa.get_by_role("button", name="Revenir à la liste").click()
        awa.get_by_role("button", name="Nouveau message").click()
        expect(awa.locator(".contact", has_text="Fatoumata")).to_be_visible()
        controle.verifier(awa, "nouveau message privé")
        awa.locator(".contact", has_text="Fatoumata").click()
        awa.get_by_label("Votre message").fill("Puis-je venir avec mon frère ?")
        awa.get_by_role("button", name="Envoyer").click()
        expect(awa.locator(".message.mien", has_text="mon frère")).to_be_visible()

        controle.aller(proprio, "/messages", "conversation privée")
        if proprio.locator("#filtre").count():
            proprio.locator("#filtre").select_option(label=nom_campagne)
        fil_nomme(proprio, benevole).click()
        expect(proprio.locator(".message", has_text="mon frère")).to_be_visible()
        controle.verifier(proprio, "conversation privée")

        controle.aller(moussa, "/messages", "messagerie du partenaire")
        expect(fil_nomme(moussa, "Partenaires")).to_be_visible()
        expect(fil_nomme(moussa, "Bénévoles")).to_have_count(0)
        controle.verifier(moussa, "messagerie du partenaire")

        # Les moyens : un poste de budget, le soutien promis par la structure.
        controle.aller(proprio, f"{base}/moyens", "moyens")
        proprio.get_by_role("button", name="Ajouter un poste").click()
        proprio.get_by_label("Poste", exact=True).fill("Affiches et dépliants")
        proprio.get_by_label("Catégorie").select_option("impression")
        proprio.get_by_label("Prévu (FCFA)").fill("150000")
        proprio.get_by_role("button", name="Enregistrer").click()
        succes(proprio, "« Affiches et dépliants » enregistré")
        proprio.get_by_role("button", name="Noter un partenariat").click()
        proprio.get_by_label("Structure").select_option(label=structure)
        proprio.get_by_label("Ce qui est demandé").fill("Impression de 500 affiches")
        proprio.get_by_label("Promis (FCFA)").fill("100000")
        proprio.get_by_label("Où en est-on").select_option("promis")
        proprio.get_by_label("Ce que la campagne lui doit").fill("Son logo sur les affiches")
        controle.verifier(proprio, "moyens")
        proprio.get_by_role("button", name="Enregistrer").click()
        succes(proprio, "Partenariat enregistré")
        expect(proprio.locator(".tuile", has_text="restent à trouver")).to_contain_text(
            "50 000 FCFA"
        )
        controle.verifier(proprio, "budget et partenariats")

        # Un fichier déposé, remis aux bénévoles et aux partenaires ; l'archive de la campagne.
        controle.aller(proprio, f"{base}/fichiers", "fichiers")
        proprio.get_by_label("Importer des fichiers").set_input_files(
            {"name": "Affiche de la campagne.png", "mimeType": "image/png", "buffer": IMAGE}
        )
        # Le format est mesuré, les réseaux proposés : un tableau à vérifier avant l'envoi.
        tableau = proprio.get_by_role("region", name=re.compile("Fichiers à déposer"))
        expect(tableau).to_contain_text("Affiche de la campagne.png")
        proprio.get_by_label("Les remettre aux bénévoles de la campagne.").check()
        proprio.get_by_label("Les remettre aux partenaires, dans leur espace.").check()
        proprio.get_by_label(re.compile("Les personnes qu.on voit dans ce fichier")).check()
        controle.verifier(proprio, "fichiers")
        proprio.get_by_role("button", name="Valider et déposer").click()
        succes(proprio, "« Affiche de la campagne.png » déposé")
        expect(proprio.locator("article", has_text="Affiche de la campagne.png")).to_contain_text(
            "aux bénévoles et aux partenaires"
        )
        controle.verifier(proprio, "fichier déposé")
        controle.aller(proprio, f"{base}/bilan", "archive de la campagne")
        with proprio.expect_download() as archive:
            proprio.get_by_role("button", name="Exporter la campagne (ZIP)").click()
        if archive.value.suggested_filename != f"campagne-{reference}.zip":
            controle.erreurs.append("export : nom de l'archive inattendu")
        controle.aller(awa, "/benevole?voir=textes", "supports de la bénévole")
        # Un fichier joint à aucune mission est rangé dans « Moi », avec les textes à partager.
        expect(awa.get_by_role("heading", name=re.compile("^Autres fichiers"))).to_be_visible()
        with awa.expect_download() as support:
            awa.get_by_role("button", name=re.compile("^Télécharger")).click()
        if support.value.suggested_filename != "Affiche de la campagne.png":
            controle.erreurs.append("supports : nom du fichier inattendu")
        controle.verifier(awa, "supports de la bénévole")

        controle.aller(moussa, "/", "espace du partenaire")
        moussa.wait_for_url(f"{ADRESSE}/partenaire")
        partage = moussa.locator("article", has_text=nom_campagne)
        expect(partage).to_contain_text("Soutenir six causeries")
        expect(partage).to_contain_text("Impression de 500 affiches")
        expect(partage).to_contain_text("Son logo sur les affiches")
        with moussa.expect_download() as remis:
            partage.get_by_role("button", name=re.compile("Télécharger")).click()
        if remis.value.suggested_filename != "Affiche de la campagne.png":
            controle.erreurs.append("espace du partenaire : nom du fichier inattendu")
        expect(partage).to_contain_text("Causerie au lycée")
        expect(partage.locator("tr", has_text="Vues")).to_contain_text("120")
        texte = partage.inner_text()
        for interdit in (
            benevole,
            "Mariam Référente",
            "facebook.com",
            "Feuille de comptage",
            "Affiches et dépliants",  # le budget ne se montre pas aux partenaires
        ):
            if interdit in texte:
                controle.erreurs.append(
                    f"espace du partenaire : « {interdit} » ne devrait pas paraître"
                )
        controle.verifier(moussa, "espace du partenaire")
        for chemin in ("/campagnes", "/annuaire", "/benevole", f"{base}/bilan", "/journal"):
            controle.aller(moussa, chemin, f"partenaire sur {chemin}")
            expect(moussa.get_by_role("heading", name="Écran réservé")).to_be_visible()

        # L'aperçu : le propriétaire voit la campagne comme un bénévole, puis comme le partenaire,
        # sans changer de compte. Lecture seule : un geste du bénévole n'y part pas.
        controle.aller(proprio, f"{base}/cadrage", "préparer, avant l'aperçu")
        proprio.get_by_role("link", name="Voir comme un bénévole").click()
        proprio.wait_for_url(re.compile(r"/benevole/aujourdhui\?apercu="))
        bandeau = proprio.get_by_role("complementary", name="Aperçu")
        expect(bandeau).to_contain_text("ce que voit un bénévole")
        expect(proprio.locator(".marque-du-jour", has_text=nom_campagne)).to_be_visible()
        prendre = proprio.get_by_role("button", name=re.compile("^Publier sur"))
        if prendre.count():
            prendre.first.click()
            expect(proprio.get_by_role("status").filter(has_text="ne fait rien")).to_be_visible()
        controle.verifier(proprio, "aperçu bénévole")
        bandeau.get_by_role("link", name="Voir comme un partenaire").click()
        proprio.wait_for_url(re.compile(r"/partenaire\?apercu="))
        proprio.get_by_label("Partenaire", exact=True).select_option(label=structure)
        apercu = proprio.locator("article", has_text=nom_campagne)
        expect(apercu).to_contain_text("Impression de 500 affiches")
        expect(apercu).to_contain_text("Causerie au lycée")
        if apercu.inner_text() != texte:
            controle.erreurs.append("aperçu partenaire : différent de l'espace du partenaire")
        controle.verifier(proprio, "aperçu partenaire")

        # Le journal : le propriétaire lit qui a fait quoi, sans le contenu des fiches.
        proprio.get_by_text("Mon espace", exact=True).click()
        proprio.get_by_role("link", name="Journal").click()
        lignes = proprio.locator("table.journal tbody tr")
        expect(lignes.first).to_be_visible()
        proprio.get_by_label("Sujet").select_option("fichier")
        proprio.get_by_label("Campagne", exact=True).fill(reference.lower())
        proprio.get_by_role("button", name="Afficher", exact=True).click()
        # Deux dépôts : l'image du ruban (logos de l'attestation), puis l'affiche.
        expect(lignes).to_have_count(2)
        expect(lignes.first).to_contain_text("Fichier déposé")
        expect(lignes.first).to_contain_text(nom_campagne)
        expect(lignes.first).to_contain_text("Affiche de la campagne.png")
        controle.verifier(proprio, "journal")
        controle.aller(awa, "/journal", "journal demandé par la bénévole")
        expect(awa.get_by_role("heading", name="Écran réservé")).to_be_visible()

        # Le second code de connexion : une personne l'active dans « Mon compte » avec
        # l'application de son téléphone ; la connexion le demande ensuite et refuse un code faux.
        numero_salif = telephone_au_hasard()
        salif = inscrire(controle, f"Salif Secondcode{numero}", numero_salif)
        controle.aller(salif, "/compte", "second code")
        carte = salif.locator("#second-code")
        carte.get_by_label("Votre mot de passe").fill(MOT_DE_PASSE_PUBLIC)
        carte.get_by_role("button", name="Préparer le second code").click()
        expect(carte.locator(".cle")).to_be_visible()
        application = Authentificateur(carte.locator(".cle").inner_text())
        lien = carte.get_by_role("link", name="ouvrez l'application").get_attribute("href") or ""
        if not lien.startswith("otpauth://totp/"):
            controle.erreurs.append("second code : le lien vers l'application est inattendu")
        controle.verifier(salif, "clé du second code")
        carte.get_by_label("Code de votre application").fill(application.code())
        carte.get_by_role("button", name="Activer le second code").click()
        expect(carte.get_by_text("Second code activé")).to_be_visible()
        expect(carte.get_by_text("Actif", exact=True)).to_be_visible()
        controle.verifier(salif, "second code actif")
        # Se déconnecter se demande en deux temps : le premier appui ne ferme rien.
        salif.get_by_role("button", name="Se déconnecter").click()
        expect(salif.get_by_text("Vous déconnecter ?")).to_be_visible()
        salif.get_by_role("button", name="Non", exact=True).click()
        expect(salif.get_by_role("link", name="Mon compte")).to_be_visible()
        salif.get_by_role("button", name="Se déconnecter").click()
        salif.get_by_role("button", name="Oui, me déconnecter").click()
        salif.wait_for_url(f"{ADRESSE}/")
        controle.aller(salif, "/connexion?retour=/compte", "connexion avec le second code")
        saisir_identifiants(salif, numero_salif, MOT_DE_PASSE_PUBLIC)
        champ = salif.get_by_label("Code de votre application d'authentification")
        expect(champ).to_be_focused()
        controle.verifier(salif, "connexion avec le second code")
        champ.fill("000000")
        salif.get_by_role("button", name="Se connecter").click()
        expect(salif.get_by_role("alert")).to_contain_text("n'est pas le bon")
        champ.fill(application.code())
        salif.get_by_role("button", name="Se connecter").click()
        salif.wait_for_url(f"{ADRESSE}/compte")
        expect(salif.locator("#second-code").get_by_text("Actif", exact=True)).to_be_visible()

        # Une mission de terrain qui cherche du monde : le bénévole la prend lui-même, et la
        # coordination le voit inscrit sans rien ressaisir.
        controle.aller(proprio, f"{base}/activites", "activité qui cherche des bénévoles")
        proprio.get_by_role("button", name="Ajouter une activité").click()
        proprio.get_by_label("Titre").fill("Stand au marché")
        proprio.get_by_label("Jour").fill((aujourd_hui + timedelta(days=2)).strftime("%d/%m/%Y"))
        proprio.get_by_label("Lieu", exact=True).fill("Marché de Lafiabougou")
        proprio.get_by_label(re.compile("^Bénévoles cherchés")).fill("3")
        proprio.get_by_role("button", name="Enregistrer").click()
        succes(proprio, "« Stand au marché » enregistrée")
        controle.aller(dede, "/", "missions à prendre")
        dede.wait_for_url(f"{ADRESSE}/benevole/aujourdhui")
        passer_accueil(dede)
        stand = dede.get_by_role("listitem").filter(has_text="Stand au marché")
        expect(stand).to_contain_text("3 places")
        expect(stand.locator("svg.image-scene")).to_be_visible()
        controle.verifier(dede, "missions à prendre")
        stand.get_by_role("button", name=re.compile("^Je participe")).click()
        pris = dede.locator("article.terrain", has_text="Marché de Lafiabougou")
        expect(pris).to_contain_text("Vous venez")
        controle.verifier(dede, "mission de terrain prise")
        controle.aller(proprio, f"{base}/missions", "inscription vue par la coordination")
        expect(proprio.locator("article", has_text="Stand au marché")).to_contain_text(
            f"Dédé Lot{numero}"
        )

        # Les catalogues, sans compte : la campagne, ses missions rangées par type, la fiche d'une
        # mission. Le lieu exact n'y est pas : il se lit une fois inscrit.
        controle.aller(visiteur, "/decouvrir", "catalogue des campagnes")
        visiteur.get_by_label("Rechercher").fill(nom_campagne)
        visiteur.get_by_role("link", name=nom_campagne, exact=True).click()
        visiteur.wait_for_url(f"{ADRESSE}/decouvrir/{reference}")
        visiteur.get_by_role("button", name="Partager la campagne").click()
        fenetre = visiteur.get_by_role("dialog", name="Partager")
        expect(fenetre.get_by_role("link", name="Envoyer sur WhatsApp")).to_have_attribute(
            "href", re.compile(rf"^https://wa\.me/\?text=.*decouvrir%2F{reference}$")
        )
        expect(fenetre.get_by_role("button", name="Mettre en statut")).to_be_enabled()
        controle.verifier(visiteur, "partager une campagne")
        fenetre.get_by_role("button", name="Fermer").click()
        expect(visiteur.get_by_role("heading", name="Sur le terrain")).to_be_visible()
        controle.verifier(visiteur, "une campagne du catalogue")
        controle.aller(visiteur, f"/missions?type=terrain&campagne={reference}", "missions")
        controle.verifier(visiteur, "catalogue filtré")
        visiteur.get_by_role("link", name="Stand au marché", exact=True).click()
        visiteur.wait_for_url(re.compile(r"/missions/[0-9a-f-]{36}"))
        expect(visiteur.get_by_role("heading", name="Stand au marché")).to_be_visible()
        expect(visiteur.get_by_text("Marché de Lafiabougou")).to_have_count(0)
        controle.verifier(visiteur, "fiche d'une mission")

        # Une mission de création se prend depuis sa fiche, et arrive dans « Mes missions ».
        controle.aller(proprio, f"{base}/activites", "mission de création")
        proprio.get_by_role("button", name="Ajouter une activité").click()
        proprio.get_by_label("Titre").fill("Trois affiches")
        proprio.get_by_label("Nature").select_option("creation")
        proprio.get_by_label("À remettre le").fill(
            (aujourd_hui + timedelta(days=3)).strftime("%d/%m/%Y")
        )
        proprio.get_by_label(re.compile("^Bénévoles cherchés")).fill("2")
        proprio.get_by_role("button", name="Enregistrer").click()
        succes(proprio, "« Trois affiches » enregistrée")
        controle.aller(dede, "/missions?type=creation", "missions de création")
        dede.get_by_role("link", name="Trois affiches", exact=True).first.click()
        dede.wait_for_url(re.compile(r"/missions/[0-9a-f-]{36}"))
        dede.get_by_role("button", name="Je m'inscris").click()
        expect(dede.get_by_text("Inscription confirmée").first).to_be_visible()
        controle.verifier(dede, "inscrit à une mission de création")

        # Le partenaire prend part à une mission et propose sa campagne ; le propriétaire répond.
        controle.aller(moussa, "/partenaire", "propositions du partenaire")
        moussa.get_by_role("link", name="Prendre part à une mission").click()
        moussa.get_by_role("link", name="Stand au marché", exact=True).first.click()
        moussa.wait_for_url(re.compile(r"/missions/[0-9a-f-]{36}"))
        moussa.get_by_label("Précisez (facultatif)").fill("Deux tentes")
        controle.verifier(moussa, "prendre part à une mission")
        moussa.get_by_role("button", name="Nous voulons y prendre part").click()
        expect(moussa.get_by_text("Votre proposition est envoyée").first).to_be_visible()
        controle.aller(moussa, "/partenaire/proposer", "proposer une campagne")
        moussa.get_by_label("Nom de la campagne").fill(f"Allaitement {numero}")
        moussa.get_by_label("Ce que vous voulez changer").fill("Que les mères trouvent de l'aide")
        controle.verifier(moussa, "proposer une campagne")
        moussa.get_by_role("button", name="Envoyer ma proposition").click()
        succes(moussa, "Votre proposition est envoyée")
        controle.aller(moussa, "/partenaire", "mes propositions")
        expect(moussa.locator(".mes-propositions .carte")).to_have_count(2)
        controle.verifier(moussa, "mes propositions")
        controle.aller(proprio, "/propositions", "propositions à répondre")
        controle.verifier(proprio, "propositions à répondre")
        for titre, suite in (
            (f"Allaitement {numero}", "ouverte en brouillon"),
            ("Stand au marché", "Le partenariat est noté"),
        ):
            carte = proprio.locator("article", has_text=structure).filter(has_text=titre)
            carte.get_by_role("button", name="Accepter").click()
            succes(proprio, suite)
        controle.aller(moussa, "/partenaire", "réponses reçues")
        expect(moussa.locator(".mes-propositions .pastille", has_text="Acceptée")).to_have_count(2)

        # La page d'accueil se compose dans l'outil : une publication avec son image, une publicité.
        controle.aller(proprio, "/page-accueil", "composer l'accueil")
        for genre, titre in (("Publication", "Journée portes ouvertes"), ("Publicité", "Pagnes")):
            proprio.get_by_role("button", name="Ajouter", exact=True).click()
            proprio.get_by_label(genre, exact=True).check()
            proprio.get_by_label("Titre", exact=True).fill(f"{titre} {numero}")
            proprio.get_by_label("Image", exact=True).set_input_files(
                {"name": "photo.png", "mimeType": "image/png", "buffer": IMAGE}
            )
            controle.verifier(proprio, f"composer : {genre}")
            proprio.get_by_role("button", name="Publier", exact=True).click()
            succes(proprio, "est sur la page d'accueil")
        controle.verifier(proprio, "page d'accueil composée")
        controle.aller(visiteur, "/", "accueil avec publications")
        une = visiteur.locator("article.affiche", has_text=f"Pagnes {numero}")
        expect(une.get_by_text("Publicité", exact=True)).to_be_visible()
        expect(une.locator("img")).to_have_js_property("complete", True)
        controle.verifier(visiteur, "accueil avec publications")

        # Un webinaire et un live, un dans chaque espace. Un compte sans rôle s'inscrit d'un geste et
        # reçoit alors le lien ; ensuite l'équipe dit ce qui s'est passé.
        controle.aller(proprio, f"{base}/publications?voir=evenements", "événements")
        demain = (aujourd_hui + timedelta(days=1)).strftime("%d/%m/%Y")
        ce_jour = aujourd_hui.strftime("%d/%m/%Y")
        for espace, genre, titre, jour in (
            ("Formation", "Webinaire", f"Parler sans juger {numero}", demain),
            ("Sensibilisation", "Live", f"Vos questions en direct {numero}", ce_jour),
        ):
            proprio.get_by_role("button", name="Préparer un événement").click()
            proprio.get_by_label(espace, exact=True).check()
            proprio.get_by_label(genre, exact=True).check()
            proprio.get_by_label("Titre", exact=True).fill(titre)
            proprio.get_by_label("Jour", exact=True).fill(jour)
            proprio.get_by_label("Lien pour rejoindre").fill("https://meet.example.org/salle")
            proprio.get_by_label("Qui parle").fill("Dr Keïta")
            proprio.get_by_label("État").select_option("annonce")
            controle.verifier(proprio, f"préparer : {genre}")
            proprio.get_by_role("button", name="Annoncer", exact=True).click()
            succes(proprio, "est annoncé")
        kadi = inscrire(controle, f"Kadi Public{numero}", telephone_au_hasard())
        controle.aller(kadi, f"/evenements?q=Parler sans juger {numero}", "programme")
        expect(kadi.get_by_role("heading", name="Formation", exact=True)).to_be_visible()
        controle.verifier(kadi, "programme des événements")
        kadi.get_by_role("link", name=f"Parler sans juger {numero}", exact=True).click()
        kadi.wait_for_url(re.compile(r"/evenements/[0-9a-f-]{36}"))
        expect(kadi.get_by_role("link", name="Rejoindre")).to_have_count(0)
        kadi.get_by_role("button", name="Je m'inscris").click()
        expect(kadi.get_by_role("link", name="Rejoindre")).to_be_visible()
        controle.verifier(kadi, "inscrite à un événement")
        controle.aller(kadi, "/evenements", "mes événements")
        expect(kadi.locator(".miens")).to_contain_text(f"Parler sans juger {numero}")
        controle.verifier(kadi, "mes événements")
        controle.aller(proprio, f"{base}/publications?voir=evenements", "inscriptions")
        proprio.get_by_text("1 inscription", exact=True).click()
        expect(proprio.get_by_text(f"Kadi Public{numero}")).to_be_visible()
        proprio.get_by_role(
            "button", name=f"Dire ce qui s'est passé : Vos questions en direct {numero}"
        ).click()
        proprio.get_by_label("Personnes venues").fill("120")
        proprio.get_by_label("Lien pour revoir").fill("https://www.youtube.com/watch?v=essai")
        proprio.get_by_label("Ce qui s'est dit").fill("Le dépistage est gratuit et sans jugement.")
        proprio.get_by_label("État").select_option("tenu")
        controle.verifier(proprio, "après un événement")
        proprio.get_by_role("button", name="Enregistrer", exact=True).click()
        succes(proprio, "est enregistré")
        controle.verifier(proprio, "événements de la campagne")

        # Le rapport : écrit, publié, lu sans compte avec ses chiffres.
        controle.aller(proprio, f"{base}/resultats?voir=rapport", "rapport à publier")
        proprio.get_by_label("Titre", exact=True).fill(f"Ce que nous avons appris {numero}")
        proprio.get_by_label("Ce qui s'est passé").fill("Trois semaines de causeries et un live.")
        proprio.get_by_label(re.compile("^Ce que d'autres")).fill("Le déroulé d'une causerie.")
        controle.verifier(proprio, "rapport à publier")
        proprio.get_by_role("button", name="Publier le rapport").click()
        succes(proprio, "Le rapport est en ligne")
        controle.aller(visiteur, "/rapports", "rapports")
        controle.verifier(visiteur, "rapports publiés")
        visiteur.get_by_role("link", name=f"Ce que nous avons appris {numero}", exact=True).click()
        visiteur.wait_for_url(f"{ADRESSE}/rapports/{reference}")
        expect(visiteur.locator(".chiffres")).to_contain_text("120")
        expect(visiteur.get_by_role("link", name=re.compile("^Revoir"))).to_be_visible()
        controle.verifier(visiteur, "un rapport")
        controle.aller(visiteur, "/", "accueil avec événements et rapports")
        expect(visiteur.get_by_role("heading", name="Webinaires, exposés, lives")).to_be_visible()
        controle.verifier(visiteur, "accueil avec événements et rapports")

        # Le trésorier : un seul espace, le budget. Il y arrive directement ; le reste ne
        # s'affiche pas et ne s'ouvre pas, même par son adresse.
        tresorier = f"Oumar Trésorier{numero}"
        oumar = inscrire(controle, tresorier, telephone_au_hasard())
        demander(controle, oumar, "Membre de l'équipe", "demande du trésorier")
        controle.aller(proprio, "/acces", "accès du trésorier")
        chercher_demande(proprio, tresorier)
        demande = proprio.locator("article", has_text=tresorier)
        demande.get_by_role("button", name="Examiner").click()
        demande.get_by_label("Rôle").select_option("direction")
        demande.get_by_label("Ce que cette personne voit").select_option("tresorier")
        demande.get_by_label(re.compile(re.escape(reference))).check()
        controle.verifier(proprio, "accès du trésorier")
        demande.get_by_role("button", name="Accepter et donner cet accès").click()
        succes(proprio, f"{tresorier} : accès donné")
        controle.aller(oumar, "/", "accueil du trésorier")
        oumar.wait_for_url(f"{ADRESSE}{base}/budget")
        expect(oumar.get_by_text("Affiches et dépliants").first).to_be_visible()
        expect(oumar.get_by_role("link", name=re.compile("Tous les espaces"))).to_have_count(0)
        controle.verifier(oumar, "espace du trésorier")
        # Le pied de page suit la personne : le trésorier n'y voit pas les espaces des autres.
        expect(oumar.get_by_role("navigation", name="Raccourcis")).to_have_count(0)
        for chemin in (
            f"{base}/benevoles",
            f"{base}/cadrage?voir=textes",
            f"{base}/publications",
            "/annuaire",
            "/journees",
        ):
            controle.aller(oumar, chemin, f"trésorier sur {chemin}")
            expect(oumar.get_by_role("heading", name="Écran réservé")).to_be_visible()

        # La vue d'ensemble du propriétaire : une porte par espace, puis chaque espace avec son
        # retour. Les anciennes adresses mènent à l'écran qui les remplace.
        controle.aller(proprio, base, "vue d'ensemble")
        portes = proprio.get_by_role("region", name="Les espaces").get_by_role("link")
        expect(portes).to_have_count(5)
        for porte, nom in enumerate(ESPACES):
            expect(portes.nth(porte)).to_contain_text(nom)
        controle.verifier(proprio, "vue d'ensemble")
        portes.nth(2).click()
        proprio.wait_for_url(f"{ADRESSE}{base}/benevoles")
        raccourcis = proprio.get_by_role("navigation", name="Raccourcis").get_by_role("link")
        expect(raccourcis).to_have_text(["Cadrage", "Publications", "Budget", "Résultats"])
        proprio.get_by_role("link", name="← Tous les espaces").click()
        proprio.wait_for_url(f"{ADRESSE}{base}")
        for ancienne, nouvelle in (
            ("tableau", base),
            ("programmation", f"{base}/publications"),
            ("aujourdhui", f"{base}/benevoles"),
            ("digital", f"{base}/publications?voir=calendrier"),
            ("releves?statut=relu", f"{base}/publications?statut=relu&voir=releves"),
            ("contenus", f"{base}/cadrage?voir=textes"),
            ("equipe", f"{base}/benevoles"),
            ("preparation?voir=textes", f"{base}/cadrage?voir=textes"),
            ("moyens", f"{base}/budget"),
        ):
            controle.aller(proprio, f"{base}/{ancienne}", f"ancienne adresse {ancienne}")
            expect(proprio).to_have_url(f"{ADRESSE}{nouvelle}")
        controle.aller(proprio, f"{base}/publications?voir=calendrier", "calendrier")
        expect(proprio.get_by_role("link", name="← Publications")).to_be_visible()
        controle.verifier(proprio, "calendrier")
        for page_equipe, titre in (
            ("", "Les espaces"),
            ("/cadrage", "Les étapes"),
            ("/publications", "Ce qui est prévu"),
            ("/benevoles", "Tout pour les bénévoles"),
            ("/budget", "Dépenses"),
            ("/resultats", "Résultats"),
        ):
            proprio.set_viewport_size({"width": 390, "height": 844})
            controle.aller(proprio, f"{base}{page_equipe}", f"téléphone {titre}")
            expect(proprio.get_by_role("heading", name=titre)).to_be_visible()
            controle.verifier(proprio, f"téléphone {titre}")
        proprio.set_viewport_size({"width": 1280, "height": 844})

        # Nouvelle publication, sur un seul écran : le kit (classé tout seul par réseau), le
        # message, les réseaux en pastilles, une légende adaptée, le lien du compte par réseau, les
        # comptes à identifier, l'aperçu ; deux boutons, envoyer ou programmer ;
        # ce qui n'est pas indispensable est dans « Options ».
        controle.aller(proprio, f"{base}/publications", "nouvelle publication")
        expect(proprio.get_by_role("heading", name="Nouvelle publication")).to_be_visible()
        if proprio.get_by_role("button", name="Écrire un nouveau texte").count():
            proprio.get_by_role("button", name="Écrire un nouveau texte").click()
        expect(proprio.get_by_label("Mots-dièse")).to_have_value(re.compile("ParlonsVIH", re.I))
        proprio.get_by_role("button", name="Envoyer maintenant").click()
        expect(proprio.get_by_role("alert")).to_contain_text("message")
        texte = "Le dépistage est gratuit et confidentiel."
        proprio.get_by_label("Message", exact=True).fill(texte)
        # Une affiche carrée : classée toute seule, elle coche Facebook et Instagram.
        proprio.get_by_label("Importer des fichiers").set_input_files(
            {"name": "Affiche.png", "mimeType": "image/png", "buffer": IMAGE}
        )
        kit = proprio.get_by_role("region", name="Le kit")
        expect(kit).to_contain_text("Carré · Facebook, Instagram")
        pastilles = proprio.get_by_role("group", name="Où les bénévoles le partagent")
        for nom, coche in [("Facebook", "true"), ("Instagram", "true"), ("WhatsApp", "false")]:
            expect(pastilles.get_by_role("button", name=re.compile(f"^{nom}"))).to_have_attribute(
                "aria-pressed", coche
            )
        # TikTok coché quand même : l'outil signale qu'aucun fichier ne lui convient.
        pastilles.get_by_role("button", name="TikTok").click()
        tiktok = proprio.locator(".lignes-reseaux li", has_text="TikTok")
        expect(tiktok).to_contain_text("Aucun fichier du kit ne convient à TikTok")
        # Une vidéo verticale, mesurée dans le navigateur : TikTok est servi, le signal s'efface.
        proprio.locator(".kit input[type=file][multiple]").set_input_files(
            str(Path(__file__).with_name("video-verticale.mp4"))
        )
        expect(kit).to_contain_text("Vertical · ")
        expect(tiktok).not_to_contain_text("Aucun fichier du kit ne convient")
        # Son image d'aperçu, nommée comme elle : elle devient sa miniature, pas un fichier de plus.
        proprio.locator(".kit input[type=file][multiple]").set_input_files(
            {"name": "video-verticale-miniature.png", "mimeType": "image/png", "buffer": IMAGE}
        )
        expect(kit).to_contain_text("Miniature : video-verticale-miniature.png")
        expect(kit).to_contain_text("2/30")
        # Une deuxième affiche : le kit devient un carrousel, dont l'ordre se change.
        proprio.locator(".kit input[type=file][multiple]").set_input_files(
            {"name": "Affiche 2.png", "mimeType": "image/png", "buffer": IMAGE}
        )
        expect(kit).to_contain_text("Carrousel de 2 images")
        kit.get_by_role("button", name="Avancer Affiche 2.png dans le carrousel").click()
        expect(kit.get_by_label("Image 1 du carrousel")).to_be_visible()
        expect(
            kit.get_by_role("button", name="Avancer Affiche 2.png dans le carrousel")
        ).to_be_disabled()
        # Le lien du compte Facebook ne va qu'aux bénévoles Facebook.
        facebook = proprio.locator(".lignes-reseaux li", has_text="Facebook")
        facebook.get_by_role("button", name=re.compile("^Adapt")).click()
        proprio.get_by_label("Lien de votre compte Facebook").fill(
            "https://www.facebook.com/parlonsvih"
        )
        proprio.get_by_role("tab", name="Facebook").click()
        expect(proprio.locator(".telephone")).to_contain_text("facebook.com/parlonsvih")
        tiktok.get_by_role("button", name=re.compile("^Adapt")).click()
        proprio.get_by_label("Légende pour TikTok").fill("Dépistage gratuit, parlons-en")
        proprio.get_by_text(re.compile("^Options")).click()
        proprio.get_by_label("Compte à identifier").fill("MinSanteMali")
        proprio.get_by_label("Compte à identifier").press("Enter")
        comptes = proprio.get_by_role("region", name="Comptes à identifier")
        expect(comptes.get_by_role("button", name="Retirer @MinSanteMali")).to_be_visible()
        proprio.get_by_role("tab", name="TikTok").click()
        apercu = proprio.locator(".telephone")
        expect(apercu).to_contain_text("Dépistage gratuit, parlons-en")
        expect(apercu).to_contain_text("@MinSanteMali")
        expect(apercu).not_to_contain_text("facebook.com/parlonsvih")
        proprio.get_by_role("button", name="Programmer", exact=True).click()
        expect(proprio.get_by_label("À (heure de Bamako)")).to_be_visible()
        expect(proprio.get_by_role("button", name="Programmer", exact=True)).to_be_visible()
        # Les horaires se voient avant l'envoi, et se changent.
        horaires = proprio.get_by_role("region", name=re.compile("^Horaires"))
        expect(horaires).to_contain_text("22 h")
        expect(horaires).to_contain_text("Preuves jusqu'au")
        horaires.get_by_role("button", name="Changer les horaires").click()
        proprio.get_by_label("Heure de fermeture, le dernier jour").fill("20:00")
        expect(horaires).to_contain_text("20 h")
        controle.verifier(proprio, "nouvelle publication")
        expect(proprio.get_by_label("Message", exact=True)).to_have_value(texte)

        # Installation sur l'écran d'accueil : le manifeste et ses icônes sont servis.
        manifeste = visiteur.request.get(f"{ADRESSE}/site.webmanifest").json()
        if manifeste.get("name") != "Yasal Campagnes" or manifeste.get("display") != "standalone":
            controle.erreurs.append("manifeste : nom ou affichage inattendu")
        for icone in [i["src"] for i in manifeste.get("icons", [])] + ["/apple-touch-icon.png"]:
            if visiteur.request.get(f"{ADRESSE}{icone}").headers.get("content-type") != "image/png":
                controle.erreurs.append(f"manifeste : {icone} n'est pas servie")

        # Quinze minutes sans activité : la session du propriétaire se ferme, sa saisie du cadrage
        # se retrouve au retour ; celle de la bénévole, qui ne voit que ses missions, reste ouverte.
        veille = connecter(controle, PROPRIETAIRE, largeur=1280, horloge=True)
        controle.aller(veille, "/campagnes/nouvelle", "fermeture pour inactivité")
        veille.get_by_label("Nom de la campagne").fill(f"Saisie interrompue {numero}")
        veille.get_by_label("Thème").fill("Lavage des mains")
        veille.clock.run_for(2_000)
        veille.clock.fast_forward("14:00")
        expect(veille.get_by_role("heading", name="Ouvrir une campagne")).to_be_visible()
        with veille.expect_response(lambda r: r.url.endswith("/auth/deconnexion")) as fermeture:
            veille.clock.fast_forward("02:00")
        veille.wait_for_url(re.compile(r"/connexion\?motif=inactivite"))
        expect(veille.get_by_text("fermée après 15 minutes sans activité")).to_be_visible()
        # Fermée sur le serveur aussi : le jeton de rafraîchissement est révoqué, son cookie retiré.
        if fermeture.value.status != 204 or veille.context.cookies():
            controle.erreurs.append("inactivité : la session n'est pas fermée sur le serveur")
        controle.verifier(veille, "session fermée pour inactivité")
        saisir_identifiants(veille, PROPRIETAIRE, MOT_DE_PASSE)
        veille.wait_for_url(f"{ADRESSE}/campagnes/nouvelle")
        expect(veille.get_by_text("Une saisie non enregistrée")).to_be_visible()
        controle.verifier(veille, "copie de reprise")
        veille.get_by_role("button", name="Reprendre cette saisie").click()
        expect(veille.get_by_label("Nom de la campagne")).to_have_value(
            f"Saisie interrompue {numero}"
        )
        expect(veille.get_by_label("Thème")).to_have_value("Lavage des mains")
        # Se déconnecter soi-même efface les copies gardées sur ce poste.
        veille.get_by_role("button", name="Se déconnecter").click()
        veille.get_by_role("button", name="Oui, me déconnecter").click()
        veille.wait_for_url(f"{ADRESSE}/")
        if veille.evaluate(
            "Object.keys(localStorage).some(c => c.startsWith('campagnes.brouillon.'))"
        ):
            controle.erreurs.append("copie de reprise : elle reste après la déconnexion")

        patiente = connecter(controle, numero_awa, mot_de_passe=MOT_DE_PASSE_PUBLIC, horloge=True)
        journal_patiente: list[str] = []
        patiente.on("console", lambda m: journal_patiente.append(f"console {m.type} : {m.text}"))
        patiente.on("framenavigated", lambda f: journal_patiente.append(f"navigation : {f.url}"))
        patiente.on("request", lambda r: journal_patiente.append(f"requête : {r.method} {r.url}"))
        patiente.on("requestfailed", lambda r: journal_patiente.append(f"échec : {r.url}"))

        def diagnostic() -> None:
            # À l'échec : ce que la page affiche et ce qu'elle a fait depuis la connexion.
            print(f"DIAGNOSTIC adresse : {patiente.url}")
            print(f"DIAGNOSTIC titres : {patiente.locator('h1, h2').all_inner_texts()}")
            for ligne in journal_patiente:
                print(f"DIAGNOSTIC {ligne}")

        # L'horloge n'avance qu'une fois la bénévole arrivée dans son espace : la connexion
        # passe par l'accueil, qui la redirige après avoir lu son rôle. Avancer le temps pendant
        # cette redirection mesurerait une situation impossible (20 minutes en un instant).
        try:
            patiente.wait_for_url(f"{ADRESSE}/benevole/aujourdhui")
            expect(patiente.get_by_role("heading", name=re.compile("^Bonjour"))).to_be_visible()
            journal_patiente.append(f"avant l'horloge : {patiente.url}")
            patiente.clock.fast_forward("20:00")
            patiente.clock.run_for(1_000)
            expect(patiente.get_by_role("heading", name=re.compile("^Bonjour"))).to_be_visible()
        except (AssertionError, PlaywrightTimeout):
            diagnostic()
            raise
        if "/connexion" in patiente.url:
            controle.erreurs.append(
                "inactivité : la session d'une bénévole ne devrait pas se fermer"
            )

    for erreur in controle.erreurs:
        print(f"✗ {erreur}")
    print(
        f"Campagnes : {reference} lancée, bénévoles acceptés (une par une et en lot), relevé relu, "
        "compte supprimé, partenaire servi."
    )
    return 1 if controle.erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
