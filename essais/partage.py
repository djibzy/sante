"""Le bouton « Partager » et l'aperçu des liens, sur les huit sites.

1. Le bouton n'est posé que sur des pages ouvertes à tous : toute autre page le refuse ici.
2. Lue sans exécuter de script, comme le fait WhatsApp, une page partagée donne son titre et une
   image à une adresse complète, de moins de 600 Ko.
3. Dans un navigateur : le lien partagé ne porte rien de ce qui suit « ? » ou « # » ; l'image du
   statut part vers le partage du téléphone, ou se télécharge quand il n'y en a pas.

Se lance après les parcours : les pages de campagne, d'événement, de formation, de centre et de
produit du marché sont essayées quand ils en ont laissé une.

    uv run --with playwright==1.49.1 python essais/partage.py
"""

import html
import json
import os
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse
from urllib.request import ProxyHandler, Request, build_opener

from playwright.sync_api import Page, expect, sync_playwright

WEB = Path(__file__).resolve().parents[1] / "web"
SITES = {
    "boutique": 3000,
    "prestations": 3001,
    "campagnes": 3002,
    "formation": 3003,
    "professionnels": 3004,
    "marche": 3005,
    "accueil": 3006,
    "annuaire": 3007,
}
# Ajouter une page ici, c'est affirmer que tout le monde peut l'ouvrir sans compte et qu'elle ne
# dit rien d'une personne. Jamais une commande, un compte, un résultat ou le guide des symptômes.
PAGES_PARTAGEES = {
    "annuaire/app/pages/centre/[id]/index.vue",
    "boutique/app/pages/conseils/[slug].vue",
    "boutique/app/pages/offrir.vue",
    "boutique/app/pages/produits/[slug].vue",
    "campagnes/app/pages/decouvrir/[reference].vue",
    "campagnes/app/pages/evenements/[id].vue",
    "campagnes/app/pages/missions/[id].vue",
    "campagnes/app/pages/rapports/[reference].vue",
    "formation/app/pages/packs/index.vue",
    "formation/app/pages/staffs/index.vue",
    "marche/app/components/Partager.vue",
    "marche/app/pages/boutiques/[slug].vue",
    "marche/app/pages/produits/[id].vue",
    "professionnels/app/pages/formations/[id].vue",
}
POIDS_MAX = 600_000
OUVRIR = build_opener(ProxyHandler({}))


def lire(adresse: str) -> tuple[bytes, str]:
    requete = Request(adresse, headers={"User-Agent": "WhatsApp/2.24.20 A"})
    with OUVRIR.open(requete, timeout=15) as reponse:
        return reponse.read(), reponse.headers.get_content_type()


def pages_du_bouton() -> set[str]:
    trouvees = set()
    for site in SITES:
        for fichier in (WEB / site / "app").rglob("*.vue"):
            if re.search(r"<(ChartePartager|Partager)\b", fichier.read_text()):
                trouvees.add(fichier.relative_to(WEB).as_posix())
    return trouvees


def verifier_apercu(adresse: str, titre: str | None) -> list[str]:
    page = lire(adresse)[0].decode()
    balises: dict[str, str] = {}
    for balise in re.findall(r"<meta\b[^>]*>", page):
        nom = re.search(r'property="(og:[a-z_]+)"', balise)
        contenu = re.search(r'content="([^"]*)"', balise)
        if nom and contenu:
            if nom[1] in balises:
                return [f"{adresse} : {nom[1]} en double"]
            balises[nom[1]] = html.unescape(contenu[1])
    erreurs = []
    if titre and titre not in balises.get("og:title", ""):
        erreurs.append(f"{adresse} : titre {balises.get('og:title')!r}, attendu {titre!r}")
    if "?" in balises.get("og:url", "?"):
        erreurs.append(f"{adresse} : adresse annoncée {balises.get('og:url')!r}")
    image = balises.get("og:image", "")
    if not image.startswith("http"):
        return [*erreurs, f"{adresse} : image {image!r}, il faut une adresse complète"]
    contenu_image, genre = lire(image)
    if not genre.startswith("image/") or len(contenu_image) > POIDS_MAX:
        erreurs.append(f"{adresse} : image {genre}, {len(contenu_image)} octets")
    return erreurs


def pages_ouvertes() -> list[tuple[str, str]]:
    """Une page de chaque genre, avec son titre, prise dans les listes ouvertes à tous."""

    def api(port: int, chemin: str) -> Any:
        return json.loads(lire(f"http://localhost:{port}/api/v1{chemin}")[0])

    catalogue = api(8004, "/catalogue")
    recrutent = {c["reference"] for c in catalogue["campagnes"] if c["recrute"]}
    missions = [
        m for m in catalogue["missions"] if m["campagne"] in recrutent and m["etat"] != "passee"
    ]
    produits = [p for p in api(8002, "/produits")["elements"] if p.get("prix_public")]
    sources: list[tuple[str, list[Any], Callable[[Any], tuple[str, str]]]] = [
        ("produit de Bibou", produits, lambda p: (f"3000/produits/{p['slug']}", p["nom"])),
        (
            "campagne",
            [c for c in catalogue["campagnes"] if c["recrute"]],
            lambda c: (f"3002/decouvrir/{c['reference']}", c["nom"]),
        ),
        ("mission", missions, lambda m: (f"3002/missions/{m['id']}", m["titre"])),
        (
            "événement",
            [e for e in api(8004, "/evenements")["evenements"] if e["etat"] != "annule"],
            lambda e: (f"3002/evenements/{e['id']}", e["titre"]),
        ),
        (
            "rapport",
            api(8004, "/rapports"),
            lambda r: (f"3002/rapports/{r['campagne']}", r["titre"]),
        ),
        (
            "formation",
            [f for f in api(8006, "/formations") if f["etat"] != "termine"],
            lambda f: (f"3004/formations/{f['id']}", f["titre"]),
        ),
        (
            "produit du marché",
            api(8007, "/produits")["elements"],
            lambda p: (f"3005/produits/{p['id']}", p["nom"]),
        ),
    ]
    ouvertes = []
    for genre, liste, adresse in sources:
        print(f"  {genre} : {'essayé' if liste else 'aucun, non essayé'}")
        if liste:
            chemin, titre = adresse(liste[0])
            ouvertes.append((f"http://localhost:{chemin}", titre))
    return ouvertes


# Le partage d'un téléphone, imité : on garde ce que la page lui donne.
TELEPHONE = """
  window.partages = []
  navigator.canShare = () => true
  navigator.share = async d => { window.partages.push({
    texte: d.text, fichiers: (d.files ?? []).map(f => [f.name, f.type, f.size]) }) }
"""


def verifier_bouton(page: Page, adresse: str, titre: str, telephone: bool) -> None:
    page.goto(f"{adresse}?jeton=secret#cle", wait_until="networkidle")
    page.get_by_role("button", name=re.compile("^(Partager|Inviter)")).first.click()
    fenetre = page.get_by_role("dialog", name="Partager")
    href = fenetre.get_by_role("link", name="Envoyer sur WhatsApp").get_attribute("href") or ""
    message = parse_qs(urlparse(href).query)["text"][0]
    assert titre in message, message
    assert message.endswith(f"\n{adresse}"), message
    for lien in fenetre.get_by_role("link").all():
        assert "secret" not in (lien.get_attribute("href") or "")
    statut = fenetre.get_by_role("button", name="Mettre en statut")
    expect(statut).to_be_enabled()
    if telephone:
        statut.click()
        partage = page.evaluate("window.partages")[0]
        assert partage["texte"] == message, partage
        nom, genre, taille = partage["fichiers"][0]
        assert genre == "image/jpeg" and 10_000 < taille < 2_000_000, (nom, genre, taille)
    else:
        with page.expect_download() as recu:
            statut.click()
        assert recu.value.suggested_filename.endswith(".jpg")
        expect(fenetre.get_by_role("status")).to_contain_text("Image téléchargée")
        fenetre.get_by_role("button", name="Copier le lien").click()
        expect(fenetre.get_by_role("status")).to_have_text("Lien copié.")
        assert page.evaluate("navigator.clipboard.readText()") == adresse
    assert page.evaluate("document.documentElement.scrollWidth") <= page.evaluate("innerWidth")
    page.keyboard.press("Escape")
    expect(fenetre).to_have_count(0)


def main() -> int:
    erreurs = [
        f"{p} : le bouton est posé sur une page qui n'est pas dans PAGES_PARTAGEES"
        for p in sorted(pages_du_bouton() - PAGES_PARTAGEES)
    ]
    erreurs += [f"{p} : le bouton a disparu" for p in sorted(PAGES_PARTAGEES - pages_du_bouton())]
    for port in SITES.values():
        erreurs += verifier_apercu(f"http://localhost:{port}/", None)
    ouvertes = pages_ouvertes()
    for adresse, titre in ouvertes:
        erreurs += verifier_apercu(adresse, titre)
    ouvertes.append(("http://localhost:3000/offrir", "Offrir à une infirmière"))
    with sync_playwright() as p:
        navigateur = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        for telephone in (True, False):
            contexte = navigateur.new_context(
                viewport={"width": 320 if telephone else 1280, "height": 760},
                locale="fr-FR",
                permissions=["clipboard-read", "clipboard-write"],
            )
            if telephone:
                contexte.add_init_script(TELEPHONE)
            page = contexte.new_page()
            for adresse, titre in ouvertes:
                try:
                    verifier_bouton(page, adresse, titre, telephone)
                except Exception as e:  # chaque page est essayée, même après un défaut
                    erreurs.append(
                        f"{adresse} ({'téléphone' if telephone else 'ordinateur'}) : {e}"
                    )
            contexte.close()
        navigateur.close()
    for erreur in erreurs:
        print(f"- {erreur}")
    print("Partage :", "défauts" if erreurs else "tout va bien")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
