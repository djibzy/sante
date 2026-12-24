"""Second parcours de Formation, dans un vrai navigateur : ce qui entoure les exercices. L'équipe
règle ses textes, écrit une fiche et un cas pratique avec image et son, perd puis reprend sa saisie ;
la relectrice signale une erreur, puis valide ; la liste de la classe se compare aux demandes ; une
étudiante travaille sans réseau ; une question publiée est retirée et les notes refaites ; deux
orateurs ont chacun leur note ; un paiement se déclare et se vérifie ; un ami vient avec un code ;
un devis et une facture se téléchargent ; l'année s'archive. Mêmes contrôles que `parcours.py`.

    python essais/complements.py    # FORMATION_ADRESSE=http://localhost:3003 par défaut
"""

import io
import os
import random
import re
import sys
import wave
from datetime import UTC, datetime, timedelta
from pathlib import Path

from parcours import GESTION, RELECTRICE, Controle, aller, carte, inscrire, se_connecter
from playwright.sync_api import Page, expect, sync_playwright

SCHEMA = Path(__file__).resolve().parents[2] / "charte" / "public" / "marque"
CAS = "Une femme de 30 ans, cas inventé, vient avec une plaie propre à la main."


def ouvrir_session(page: Page, telephone: str, retour: str) -> None:
    se_connecter(page, telephone, retour)
    # Changer de page avant la réponse couperait la connexion.
    page.get_by_role("link", name="Compte", exact=True).wait_for()


def adresse_de(page: Page) -> str:
    page.wait_for_url("**/equipe/promotions/**")
    return "/equipe/promotions/" + page.url.rsplit("/", 1)[1]


def reglages(controle: Controle, gestion: Page) -> None:
    controle.etape = "reglages"
    aller(gestion, "/equipe/reglages")
    for champ, texte in {
        "Qui est responsable des données": "Structure d'essai",
        "À qui écrire": "70 00 00 00",
        "Combien de temps": "Durée d'essai",
        "Conditions de vente": "Texte d'essai : remboursé sous 7 jours.",
        "En-tête des devis": "Structure d'essai\nBamako",
    }.items():
        gestion.get_by_label(champ).fill(texte)
    gestion.get_by_role("button", name="Enregistrer les réglages").click()
    expect(gestion.get_by_text("Réglages enregistrés")).to_be_visible()
    controle.muet = True  # aucun Telegram dans cet essai : l'écran doit le dire
    gestion.get_by_role("button", name="M'envoyer un message d'essai").click()
    expect(gestion.locator(".essai")).to_be_visible()
    controle.muet = False
    controle.verifier(gestion, "reglages")
    aller(gestion, "/confidentialite")
    expect(gestion.get_by_text("Structure d'essai")).to_be_visible()
    controle.muet = True  # une page absente répond 404
    aller(gestion, "/nulle-part")
    expect(gestion.get_by_role("heading", name="Page introuvable")).to_be_visible()
    controle.verifier(gestion, "page-introuvable")
    controle.muet = False


def fiche(controle: Controle, gestion: Page, relectrice: Page, adresse: str) -> None:
    controle.etape = "fiche"
    aller(gestion, f"{adresse}/fiches")
    gestion.get_by_role("button", name="Écrire une fiche").click()
    gestion.get_by_label("Titre").fill("Nettoyer une plaie")
    gestion.get_by_label("Contenu").fill("Se laver les mains.\n\nNettoyer du plus propre au sale.")
    controle.verifier(gestion, "equipe-fiche")
    gestion.get_by_role("button", name="Enregistrer la fiche").click()
    expect(gestion.get_by_text("Fiche enregistrée")).to_be_visible()
    aller(relectrice, f"{adresse}/fiches")
    relectrice.get_by_role("button", name="Signaler une erreur").click()
    relectrice.get_by_label("Que faut-il corriger ?").fill("Précisez le sens du geste.")
    relectrice.get_by_role("button", name="Envoyer ma remarque").click()
    expect(relectrice.get_by_text("Votre remarque est envoyée")).to_be_visible()
    gestion.reload(wait_until="networkidle")
    expect(gestion.get_by_text("À corriger : Précisez")).to_be_visible()
    gestion.get_by_role("button", name="Modifier").click()
    gestion.get_by_label("Contenu").fill("Se laver les mains.\n\nDu centre vers le bord.")
    gestion.get_by_role("button", name="Enregistrer la fiche").click()
    expect(gestion.get_by_text("Fiche enregistrée")).to_be_visible()
    relectrice.reload(wait_until="networkidle")
    controle.verifier(relectrice, "relecture-fiche")
    relectrice.get_by_role("button", name="Valider la fiche").click()
    expect(relectrice.get_by_text("est relue")).to_be_visible()
    gestion.reload(wait_until="networkidle")
    gestion.get_by_role("button", name="Publier la fiche").click()
    expect(gestion.get_by_text("est publiée")).to_be_visible()


def question(page: Page, n: int, enonce: str, bon: str, faux: str) -> None:
    page.locator(f"#enonce-{n}").fill(enonce)
    page.get_by_label(f"Question {n + 1}, choix 1", exact=True).fill(bon)
    page.get_by_label(f"Question {n + 1}, choix 2", exact=True).fill(faux)
    page.get_by_label(f"Question {n + 1}, choix 1 : bonne réponse").check()


def son() -> bytes:
    """Un silence d'une demi-seconde : refusé (WAV), le serveur ne garde que des sons légers."""
    memoire = io.BytesIO()
    with wave.open(memoire, "wb") as fichier:
        fichier.setnchannels(1)
        fichier.setsampwidth(1)
        fichier.setframerate(8000)
        fichier.writeframes(b"\x80" * 4000)
    return memoire.getvalue()


def cas_pratique(controle: Controle, gestion: Page, relectrice: Page, adresse: str) -> None:
    controle.etape = "cas-pratique"
    aller(gestion, adresse)
    gestion.get_by_role("button", name="Écrire une série").click()
    gestion.get_by_label("Titre").fill("La plaie de la main")
    question(gestion, 0, "Que faites-vous d'abord ?", "Me laver les mains", "Poser un pansement")
    bloc = gestion.locator("fieldset").first
    bloc.get_by_text("Thème, cas pratique, image, son, fiche").click()
    bloc.get_by_label("Thème").fill("Plaies")
    bloc.get_by_label("Cas pratique").fill(CAS)
    image = next(SCHEMA.glob("*.png"))
    bloc.get_by_label("Image (facultatif)").set_input_files(image)
    bloc.get_by_label("Que montre l'image ?").fill("Un logo, pour l'essai")
    expect(bloc.locator("img")).to_be_visible()
    controle.muet = True  # le refus du son s'écrit dans la console
    bloc.get_by_label("Explication parlée en bambara").set_input_files(
        {"name": "voix.wav", "mimeType": "audio/wav", "buffer": son()}
    )
    expect(bloc.get_by_role("alert")).to_be_visible()
    controle.muet = False
    bloc.get_by_label("Fiche de cours").select_option(label="Nettoyer une plaie")
    bloc.get_by_role("button", name="Ajouter une étape").click()
    expect(gestion.locator("#cas-1")).to_have_value(CAS)
    question(gestion, 1, "Comment nettoyez-vous ?", "Du centre vers le bord", "Au hasard")
    controle.verifier(gestion, "editeur-cas")

    controle.etape = "saisie-gardee"
    gestion.reload(wait_until="networkidle")
    gestion.get_by_role("button", name="Écrire une série").click()
    expect(gestion.get_by_text("n'a pas été enregistrée (2 questions)")).to_be_visible()
    gestion.get_by_role("button", name="La reprendre").click()
    expect(gestion.locator("#enonce-1")).to_have_value("Comment nettoyez-vous ?")
    gestion.get_by_role("button", name="Fermer sans enregistrer").click()
    expect(gestion.get_by_text("sera perdu")).to_be_visible()
    controle.verifier(gestion, "editeur-abandon")
    gestion.get_by_role("button", name="Continuer à écrire").click()
    gestion.get_by_role("button", name="Enregistrer le brouillon").click()
    expect(gestion.get_by_text("Brouillon enregistré")).to_be_visible()

    controle.etape = "remarques"
    aller(relectrice, adresse)
    carte(relectrice, "La plaie de la main").get_by_role("button", name="Lire les questions").click()
    relectrice.get_by_role("button", name="Signaler une erreur dans « Comment").click()
    relectrice.get_by_label("Que faut-il corriger ?").fill("Dites avec quoi.")
    controle.verifier(relectrice, "relecture-remarques")
    relectrice.get_by_role("button", name="Envoyer mes remarques").click()
    expect(relectrice.get_by_text("Vos remarques sont envoyées")).to_be_visible()
    gestion.reload(wait_until="networkidle")
    serie = carte(gestion, "La plaie de la main")
    expect(serie.get_by_text("Remarques du relecteur")).to_be_visible()
    serie.get_by_role("button", name="Modifier").click()
    expect(gestion.get_by_text("Remarque du relecteur : Dites avec quoi.")).to_be_visible()
    gestion.locator("#enonce-1").fill("Comment nettoyez-vous au sérum ?")
    gestion.get_by_role("button", name="Enregistrer le brouillon").click()
    expect(gestion.get_by_text("Brouillon enregistré")).to_be_visible()
    relectrice.reload(wait_until="networkidle")
    carte(relectrice, "La plaie de la main").get_by_role("button", name="Lire les questions").click()
    relectrice.get_by_role("button", name="Valider ces questions").click()
    expect(relectrice.get_by_text("est relue")).to_be_visible()
    gestion.reload(wait_until="networkidle")
    serie.get_by_role("button", name="Publier").click()
    gestion.get_by_role("button", name="Oui, publier").click()
    expect(gestion.get_by_text("est publiée")).to_be_visible()


def liste_de_classe(controle: Controle, gestion: Page, adresse: str) -> None:
    controle.etape = "liste-de-classe"
    aller(gestion, adresse)
    gestion.get_by_text("Comparer avec la liste de la classe").click()
    gestion.get_by_label("Collez les noms").fill("DIALLO Awa\nKeita Moussa\nTraoré Issa")
    gestion.get_by_role("button", name="Comparer", exact=True).click()
    expect(gestion.get_by_text("Pas encore inscrits (1) : Traoré Issa")).to_be_visible()
    controle.verifier(gestion, "equipe-liste")
    for case in gestion.locator("details form input[type=checkbox]").all():
        case.check()
    gestion.get_by_role("button", name="Accepter les 2 cochés").click()
    expect(gestion.get_by_text("2 étudiants entrent dans la promotion")).to_be_visible()


def repondre(page: Page, choix: str) -> None:
    page.locator("label.reponse").filter(has_text=choix).click()
    page.get_by_role("button", name="Valider ma réponse").click()


def hors_ligne(controle: Controle, awa: Page) -> None:
    controle.etape = "hors-ligne"
    aller(awa, "/espace")
    awa.get_by_role("button", name="Garder hors ligne : La plaie").click()
    expect(awa.get_by_role("link", name="Gardé hors ligne")).to_be_visible(timeout=20_000)
    controle.verifier(awa, "espace-garde")
    controle.muet = True  # le navigateur note lui-même la coupure
    awa.context.set_offline(True)
    # Sans l'application gardée sur le téléphone, cette page ne s'ouvrirait pas.
    awa.goto(awa.url.replace("/espace", "/hors-ligne"))
    expect(awa.get_by_role("heading", name="Mes exercices hors ligne")).to_be_visible()
    expect(awa.get_by_text("Vous êtes hors ligne")).to_be_visible()
    controle.verifier(awa, "hors-ligne")
    awa.get_by_role("button", name="Commencer « La plaie").click()
    expect(awa.get_by_text(CAS)).to_be_visible()
    expect(awa.get_by_alt_text("Un logo, pour l'essai")).to_be_visible()
    repondre(awa, "Me laver les mains")
    expect(awa.get_by_text("Juste", exact=True)).to_be_visible()
    controle.verifier(awa, "hors-ligne-correction")
    awa.get_by_role("button", name="Question suivante").click()
    repondre(awa, "Au hasard")
    awa.get_by_role("button", name="Terminer").click()
    expect(awa.get_by_text("Elles partiront au retour du réseau")).to_be_visible()
    awa.context.set_offline(False)
    expect(awa.get_by_text("Vos réponses sont envoyées")).to_be_visible(timeout=15_000)
    controle.muet = False
    aller(awa, "/espace")
    expect(awa.get_by_text("Votre note : 1 sur 2")).to_be_visible()

    controle.etape = "fiche-etudiant"
    carte(awa, "La plaie de la main").get_by_role("link", name="Correction").click()
    controle.verifier(awa, "correction-cas")
    awa.get_by_role("link", name="Lire la fiche de cours : Nettoyer une plaie").first.click()
    expect(awa.get_by_text("Du centre vers le bord")).to_be_visible()
    controle.verifier(awa, "fiche")
    awa.get_by_role("link", name="Toutes les fiches").click()
    expect(awa.get_by_role("link", name="Nettoyer une plaie")).to_be_visible()


def retrait(controle: Controle, gestion: Page, awa: Page, adresse: str) -> None:
    controle.etape = "retrait"
    aller(gestion, adresse)
    carte(gestion, "La plaie de la main").get_by_role("button", name="Lire les questions").click()
    gestion.get_by_role("button", name="Retirer cette question : Comment").click()
    gestion.get_by_label("Quelle est l'erreur ?").fill("Deux réponses étaient justes.")
    controle.verifier(gestion, "equipe-retrait")
    gestion.get_by_role("button", name="Retirer la question").click()
    expect(gestion.get_by_text("Question retirée")).to_be_visible()
    expect(gestion.get_by_text("Une note recalculée")).to_be_visible()
    # La copie à corriger s'ouvre aussitôt.
    expect(gestion.locator("#enonce-0")).to_have_value("Comment nettoyez-vous au sérum ?")
    gestion.get_by_role("button", name="Fermer sans enregistrer").click()
    expect(carte(gestion, "Question corrigée").get_by_text("À relire")).to_be_visible()
    aller(awa, "/espace")
    carte(awa, "La plaie de la main").get_by_role("link", name="Correction").click()
    expect(awa.get_by_text("1 sur 1")).to_be_visible()
    expect(awa.get_by_text("Deux réponses étaient justes.")).to_be_visible()
    controle.verifier(awa, "correction-retiree")

    controle.etape = "reserve"
    gestion.get_by_role("button", name="Écrire une série").click()
    gestion.get_by_text("Reprendre des questions déjà relues").click()
    gestion.get_by_label("Chercher un thème ou un mot").fill("plaies inventé")
    gestion.get_by_role("button", name="Chercher").click()
    gestion.get_by_role("button", name="Reprendre : Que faites-vous").first.click()
    expect(gestion.locator("#enonce-0")).to_have_value("Que faites-vous d'abord ?")
    controle.verifier(gestion, "equipe-reserve")


def notes_a_part(controle: Controle, gestion: Page, adresse: str) -> None:
    controle.etape = "notes-orateurs"
    aller(gestion, f"{adresse}/exposes")
    gestion.get_by_role("button", name="Planifier un exposé").click()
    gestion.get_by_label("Sujet").fill("Le pansement")
    debut = datetime.now(UTC) - timedelta(minutes=5)
    gestion.get_by_label("Date et heure").fill(f"{debut:%Y-%m-%dT%H:%M}")
    for nom in ("Awa Diallo", "Moussa Keïta"):
        gestion.get_by_label(nom).check()
    gestion.get_by_role("button", name="Enregistrer l'exposé").click()
    gestion.get_by_role("button", name="Noter").click()
    gestion.get_by_label("Note sur 20").fill("14")
    gestion.get_by_text("Donner une note à part à chacun").click()
    gestion.get_by_label("Note de Moussa Keïta").fill("17")
    controle.verifier(gestion, "equipe-notes")
    gestion.get_by_role("button", name="Enregistrer la note").click()
    expect(gestion.get_by_text("Moussa Keïta : 17 sur 20")).to_be_visible()


def pack(controle: Controle, gestion: Page, awa: Page, moussa: Page, marque: str) -> None:
    controle.etape = "declaration"
    nom = f"Pack parrain {marque}"
    aller(gestion, "/equipe")
    controle.verifier(gestion, "equipe-tableau")
    gestion.get_by_role("button", name="Nouveau pack").click()
    gestion.get_by_label("Nom du pack").fill(nom)
    gestion.get_by_role("button", name="Créer le pack").click()
    adresse = adresse_de(gestion)
    gestion.get_by_role("button", name="Prix et réglages").click()
    gestion.get_by_label("Comment payer").fill("Orange Money au 70 00 00 00")
    gestion.get_by_label("Jours offerts par parrainage").fill("10")
    gestion.get_by_role("button", name="Enregistrer", exact=True).click()
    gestion.get_by_role("button", name="Mettre en vente").click()
    expect(gestion.get_by_text("Le pack est en vente")).to_be_visible()

    def demander(page: Page, code: str = "") -> None:
        aller(page, "/packs/" + adresse.rsplit("/", 1)[1])
        page.get_by_label("Pseudonyme").fill("Essai")
        page.get_by_label("Code d'un ami").fill(code)
        page.get_by_label("les conditions de vente").check()
        page.get_by_label("ce que Formation garde sur moi").check()
        if not code:
            controle.verifier(page, "pack-conditions")
        page.get_by_role("button", name="Envoyer ma demande").click()
        page.get_by_role("button", name="J'ai payé").click()
        page.get_by_label("Référence du transfert").fill(f"OM{random.randint(10**6, 10**7)}")
        if not code:
            controle.verifier(page, "pack-j-ai-paye")
        page.get_by_role("button", name="Envoyer la référence").click()
        expect(page.get_by_text("L'équipe le vérifie")).to_be_visible()

    demander(awa)
    aller(gestion, adresse)
    controle.verifier(gestion, "equipe-declarations")
    gestion.get_by_role("button", name="Pas trouvé pour Awa Diallo").click()
    gestion.get_by_label("Que dire à l'étudiant ?").fill("Référence inconnue.")
    gestion.get_by_role("button", name="Envoyer la réponse").click()
    expect(gestion.get_by_text("est prévenu")).to_be_visible()
    awa.reload(wait_until="networkidle")
    expect(awa.get_by_text("n'a pas été trouvé : Référence inconnue.")).to_be_visible()
    awa.get_by_role("button", name="J'ai payé").click()
    awa.get_by_label("Référence du transfert").fill(f"OM{marque}77")
    awa.get_by_role("button", name="Envoyer la référence").click()
    expect(awa.get_by_text("L'équipe le vérifie")).to_be_visible()
    gestion.reload(wait_until="networkidle")
    gestion.get_by_role("button", name="Bien reçu de Awa Diallo").click()
    expect(gestion.get_by_text("l'accès de Awa Diallo est ouvert")).to_be_visible()

    controle.etape = "parrainage"
    awa.reload(wait_until="networkidle")
    code = awa.locator(".parrainage .code").inner_text()
    controle.verifier(awa, "pack-parrainage")
    demander(moussa, code)
    gestion.reload(wait_until="networkidle")
    gestion.get_by_role("button", name="Bien reçu de Moussa Keïta").click()
    expect(gestion.get_by_text("l'accès de Moussa Keïta est ouvert")).to_be_visible()

    controle.etape = "effacement"
    aller(awa, "/compte")
    fin = datetime.now(UTC) + timedelta(days=100)  # 90 jours payés, 10 gagnés
    awa.get_by_role("button", name="Effacer mes données").click()
    expect(awa.locator(".perdu")).to_contain_text(re.compile(rf"{fin.day} \S+ {fin.year}"))
    controle.verifier(awa, "compte-effacement")
    awa.get_by_role("button", name="Annuler").click()
    rappel = awa.get_by_label(nom)
    rappel.click()
    expect(rappel).not_to_be_checked()
    awa.reload(wait_until="networkidle")
    expect(awa.get_by_label(nom)).not_to_be_checked()


def factures(controle: Controle, gestion: Page, marque: str) -> None:
    controle.etape = "factures"
    aller(gestion, "/equipe/abonnements")
    gestion.get_by_role("button", name="Abonner une école").click()
    gestion.get_by_label("École", exact=True).fill(f"Facture {marque}")
    gestion.get_by_label("Dernier jour").fill(f"{datetime.now(UTC) + timedelta(days=200):%Y-%m-%d}")
    gestion.get_by_role("button", name="Enregistrer").click()
    ecole = gestion.locator("article").filter(has_text=f"Facture {marque}")
    ecole.get_by_role("button", name="Émettre une facture").click()
    ecole.get_by_role("button", name="Oui, émettre la facture").click()
    expect(ecole.get_by_text(re.compile(r"YSF-\d{4}-\d{4}"))).to_be_visible()
    controle.verifier(gestion, "equipe-factures")
    for bouton in ("Télécharger un devis", "Télécharger la facture"):
        with gestion.expect_download() as recu:
            ecole.get_by_role("button", name=bouton).click()
        if not Path(recu.value.path()).read_bytes().startswith(b"%PDF"):
            controle.noter(f"{bouton} : ce n'est pas un PDF")


def archivage(controle: Controle, gestion: Page, moussa: Page, adresse: str) -> None:
    controle.etape = "archivage"
    aller(gestion, adresse)
    gestion.get_by_role("button", name="Corriger la classe").click()
    gestion.get_by_label("Filière").fill("Soins infirmiers corrigés")
    controle.verifier(gestion, "equipe-classe")
    gestion.get_by_role("button", name="Enregistrer la classe").click()
    expect(gestion.get_by_role("heading", name="Soins infirmiers corrigés")).to_be_visible()
    gestion.get_by_role("button", name="Archiver cette année").click()
    gestion.get_by_role("button", name="Oui, archiver").click()
    expect(gestion.get_by_role("heading", name="Année archivée")).to_be_visible()
    aller(moussa, "/espace")
    expect(moussa.get_by_text("Année terminée")).to_be_visible()
    controle.verifier(moussa, "espace-annee-terminee")
    aller(gestion, "/equipe")
    gestion.get_by_text("Années archivées").click()
    expect(gestion.get_by_role("link", name="Soins infirmiers corrigés").last).to_be_visible()


def parcours(controle: Controle) -> None:
    marque = f"{random.randint(1000, 9999)}"
    gestion = controle.page(1100)
    controle.etape = "gestion"
    ouvrir_session(gestion, GESTION, "/equipe")
    reglages(controle, gestion)
    aller(gestion, "/equipe")
    gestion.get_by_role("button", name="Nouvelle promotion").click()
    gestion.get_by_label("École").fill("École des compléments")
    gestion.get_by_label("Filière").fill("Soins infirmiers")
    gestion.get_by_label("Classe ou groupe").fill(f"groupe {marque}")
    gestion.get_by_role("button", name="Créer la promotion").click()
    adresse = adresse_de(gestion)
    code = gestion.locator(".code").inner_text()
    relectrice = controle.page()
    ouvrir_session(relectrice, RELECTRICE, adresse)
    fiche(controle, gestion, relectrice, adresse)
    cas_pratique(controle, gestion, relectrice, adresse)
    controle.etape = "inscriptions"
    awa = inscrire(controle, code, "Awa Diallo")
    moussa = inscrire(controle, code, "Moussa Keïta")
    liste_de_classe(controle, gestion, adresse)
    hors_ligne(controle, awa)
    retrait(controle, gestion, awa, adresse)
    notes_a_part(controle, gestion, adresse)
    pack(controle, gestion, awa, moussa, marque)
    factures(controle, gestion, marque)
    archivage(controle, gestion, moussa, adresse)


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
    print("Compléments de Formation :", "défauts" if controle.erreurs else "tout va bien")
    return 1 if controle.erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
