"""Remplir la boutique depuis un fichier Excel ou CSV."""

import re
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from openpyxl import Workbook, load_workbook
from openpyxl.drawing.image import Image as ImageExcel
from PIL import Image

from boutique.import_catalogue import lecture, liens
from boutique.import_catalogue.colonnes import COLONNES

from .aides import fiche
from .conftest import jeton

ADMIN = jeton(["boutique:admin"])
ENTETES = ["Nom", "Rayon", "Prix", "Couleur", "Tailles", "Stock", "Photos"]
RAYON = "Tuniques médicales"


def image(couleur: tuple[int, int, int] = (16, 0, 208), cote: int = 300) -> bytes:
    tampon = BytesIO()
    Image.new("RGB", (cote, cote), couleur).save(tampon, "PNG")
    return tampon.getvalue()


def excel(
    lignes: list[list[Any]],
    photos: dict[str, bytes] | None = None,
    entetes: list[str] | None = None,
) -> bytes:
    classeur = Workbook()
    feuille = classeur.active
    feuille.title = "Articles"
    feuille.append(entetes or ENTETES)
    for ligne in lignes:
        feuille.append(ligne)
    for n in range(2, 40):
        feuille.row_dimensions[n].height = 60
    for case, contenu in (photos or {}).items():
        posee = ImageExcel(BytesIO(contenu))
        posee.width = posee.height = 60
        feuille.add_image(posee, case)
    tampon = BytesIO()
    classeur.save(tampon)
    return tampon.getvalue()


async def apercu(client: AsyncClient, contenu: bytes, nom: str = "articles.xlsx") -> dict[str, Any]:
    reponse = await client.post(
        "/api/v1/admin/import/apercu", files={"fichier": (nom, contenu)}, headers=ADMIN
    )
    assert reponse.status_code == 200, reponse.text
    donnees: dict[str, Any] = reponse.json()
    return donnees


async def importer(client: AsyncClient, contenu: bytes) -> dict[str, Any]:
    vu = await apercu(client, contenu)
    reponse = await client.post(
        f"/api/v1/admin/import/{vu['import_id']}/enregistrer", headers=ADMIN
    )
    assert reponse.status_code == 200, reponse.text
    donnees: dict[str, Any] = reponse.json()
    return donnees


async def gestion(client: AsyncClient, nom: str) -> dict[str, Any]:
    trouves = await client.get("/api/v1/admin/produits", params={"q": nom}, headers=ADMIN)
    [produit] = trouves.json()
    return dict(produit)


async def test_reserve_a_l_equipe(client: AsyncClient) -> None:
    for entetes, attendu in (({}, 401), (jeton(), 403), (jeton(["boutique:atelier"]), 403)):
        modele = await client.get("/api/v1/admin/import/modele.xlsx", headers=entetes)
        envoi = await client.post(
            "/api/v1/admin/import/apercu", files={"fichier": ("a.xlsx", b"PK")}, headers=entetes
        )
        assert (modele.status_code, envoi.status_code) == (attendu, attendu)


async def test_le_modele_se_remplit_et_s_importe(client: AsyncClient) -> None:
    modele = await client.get("/api/v1/admin/import/modele.xlsx", headers=ADMIN)
    assert modele.status_code == 200
    classeur = load_workbook(BytesIO(modele.content))
    assert classeur.sheetnames == ["Articles", "Listes", "Exemple", "Mode d'emploi"]
    rayons = [c.value for c in classeur["Listes"]["A"]]
    assert RAYON in rayons
    vide = await client.post(
        "/api/v1/admin/import/apercu",
        files={"fichier": ("a.xlsx", modele.content)},
        headers=ADMIN,
    )
    assert vide.status_code == 422 and "Aucun article" in vide.json()["detail"]
    # L'exemple du modèle doit lui-même être correct.
    exemple, articles = classeur["Exemple"], classeur["Articles"]
    for rangee in exemple.iter_rows(min_row=2, max_row=5):
        for cellule in rangee:
            if cellule.value is not None:
                articles.cell(cellule.row, cellule.column, cellule.value)
    tampon = BytesIO()
    classeur.save(tampon)
    vu = await apercu(client, tampon.getvalue())
    assert [(a["nom"], a["action"], a["erreurs"]) for a in vu["articles"]] == [
        ("Tunique Aïcha", "nouveau", []),
        ("Tensiomètre de bras", "nouveau", []),
    ]


async def test_article_en_deux_couleurs_avec_photos_et_stock(client: AsyncClient) -> None:
    contenu = excel(
        [
            ["Tunique Aïcha", "tuniques medicales", 15000, "Bleu roi", "S, M", "5, 10"],
            ["Tunique Aïcha", None, None, "Corail #FF7F50", "S à L", "1, 0, 2"],
            ["Tunique Aïcha", None, "17 000 FCFA", "Bleu roi", "XXL", 3],
        ],
        {"G2": image(), "G3": image((255, 127, 80))},
    )
    vu = await apercu(client, contenu)
    [article] = vu["articles"]
    assert article["action"] == "nouveau" and article["erreurs"] == article["alertes"] == []
    assert article["lignes"] == [2, 3, 4] and article["rayon"] == RAYON
    assert len(article["vignettes"]) == 2
    assert article["vignettes"][0].startswith("data:image/webp;base64,")
    # L'aperçu n'écrit rien.
    assert (await client.get("/api/v1/produits/tunique-aicha")).status_code == 404

    resultat = await importer(client, contenu)
    assert (resultat["crees"], resultat["photos"], resultat["a_envoyer"]) == (1, 2, [])
    produit = await fiche(client, "tunique-aicha")
    assert produit["prix_public"] == 15000
    variantes = {(v["couleur"], v["taille"]): v for v in produit["variantes"]}
    assert len(variantes) == 6
    assert variantes["Bleu roi", "XXL"]["prix"] == 17000
    assert variantes["Bleu roi", "S"]["prix"] == 15000
    assert variantes["Bleu roi", "S"]["sku"] == "TUNIQUE-AICHA-BLEU-ROI-S"
    assert variantes["Corail", "M"]["couleur_hex"] == "#ff7f50"
    assert variantes["Corail", "M"]["disponibilite"] == "epuise"
    assert [i["couleur"] for i in produit["images"]] == ["Bleu roi", "Corail"]
    photo = await client.get(produit["images"][0]["url"])
    assert photo.headers["content-type"] == "image/webp"
    stock = (await client.get("/api/v1/admin/stock", headers=ADMIN)).json()
    niveaux = {s["sku"]: s["niveau"] for s in stock if s["produit_slug"] == "tunique-aicha"}
    assert niveaux["TUNIQUE-AICHA-BLEU-ROI-M"] == 10 and niveaux["TUNIQUE-AICHA-CORAIL-L"] == 2


async def test_importer_deux_fois_ne_double_rien(client: AsyncClient) -> None:
    lignes = [["Tunique Aïcha", RAYON, 15000, "Blanc", "S, M", "5, 10"]]
    contenu = excel(lignes, {"G2": image()})
    await importer(client, contenu)
    avant = await gestion(client, "Aïcha")
    vu = await apercu(client, contenu)
    assert vu["articles"][0]["action"] == "inchange"
    # Le stock a vécu depuis : le fichier d'origine ne le remet pas à son point de départ.
    perte = {
        "produit_id": avant["id"],
        "variante_id": avant["variantes"][0]["id"],
        "quantite": 2,
        "motif": "perte",
    }
    assert (
        await client.post("/api/v1/admin/stock/mouvements", json=perte, headers=ADMIN)
    ).status_code == 201
    lignes[0][2] = 14000
    lignes.append(["tunique aicha", None, None, "Noir", "M"])
    contenu = excel(lignes, {"G2": image()})
    [article] = (await apercu(client, contenu))["articles"]
    assert article["changements"] == ["Prix : 15 000 FCFA → 14 000 FCFA", "Ajout : Noir M"]
    assert any("Stock ignoré" in a for a in article["alertes"])
    resultat = await importer(client, contenu)
    assert (resultat["crees"], resultat["modifies"], resultat["photos"]) == (0, 1, 0)
    apres = await gestion(client, "Aïcha")
    assert apres["id"] == avant["id"] and apres["prix_public"] == 14000
    assert len(apres["images"]) == 1 and len(apres["variantes"]) == 3
    stock = (await client.get("/api/v1/admin/stock", headers=ADMIN)).json()
    assert next(s for s in stock if s["variante_id"] == perte["variante_id"])["niveau"] == 3


async def test_case_vide_ne_change_rien(client: AsyncClient) -> None:
    avant = await gestion(client, "Tunique col V")
    entetes = ["Nom", "Résumé", "Prix"]
    await importer(client, excel([[avant["nom"], "Nouveau résumé"]], entetes=entetes))
    apres = await gestion(client, "Tunique col V")
    assert apres.pop("resume") == "Nouveau résumé"
    avant.pop("resume")
    assert apres == avant


async def test_erreurs_dites_ligne_par_ligne_et_les_autres_passent(client: AsyncClient) -> None:
    contenu = excel(
        [
            ["Bon article", RAYON, 5000],
            ["Sans rayon", None, 5000],
            ["Rayon inconnu", "Bijoux", 5000],
            ["Prix faux", RAYON, "cher"],
            ["Prix absent", RAYON],
            ["Stock court", RAYON, 5000, "Blanc", "S, M, L", "5, 10"],
            ["Deux couleurs", RAYON, 5000, "Blanc, Noir", "S"],
            ["Taille double", RAYON, 5000, "Blanc", "S, S"],
            [None, RAYON, 5000],
            ["Virgule", RAYON, 5000, "Blanc", 36.37],
        ],
        {"G20": image()},
    )
    vu = await apercu(client, contenu)
    erreurs = {a["nom"]: " ".join(a["erreurs"]) for a in vu["articles"]}
    assert erreurs["Bon article"] == ""
    assert erreurs["Sans rayon"] == "Ligne 3 : il manque le rayon"
    assert "Ligne 4, Rayon : « Bijoux » n'existe pas" in erreurs["Rayon inconnu"]
    assert erreurs["Prix faux"] == "Ligne 5, Prix : « cher » n'est pas un montant en FCFA"
    assert erreurs["Prix absent"] == "Ligne 6 : il manque le prix"
    assert "3 tailles mais 2 nombres" in erreurs["Stock court"]
    assert "une seule couleur par ligne" in erreurs["Deux couleurs"]
    assert "deux fois" in erreurs["Taille double"]
    assert "changé en nombre par Excel" in erreurs["Virgule"]
    assert "Ligne 10 : il manque le nom de l'article" in vu["erreurs"]
    assert any(e.startswith("Ligne 20 : une photo") for e in vu["erreurs"])
    resultat = await importer(client, contenu)
    assert (resultat["crees"], resultat["laisses"]) == (1, 8)


async def test_article_pharmaceutique_jamais_avec_un_prix(client: AsyncClient) -> None:
    entetes = ["Nom", "Rayon", "Prix", "Catégorie", "Prix professionnel"]
    contenu = excel([["Gants d'examen", RAYON, 4000, "Pharmaceutique", 3000]], entetes=entetes)
    assert "pharmacien" in (await apercu(client, contenu))["articles"][0]["alertes"][0]
    await importer(client, contenu)
    produit = await gestion(client, "Gants d'examen")
    assert produit["categorie_reglementaire"] == "pharmaceutique"
    assert produit["prix_public"] is None and produit["prix_pro"] is None
    # Un article pharmaceutique ne devient pas vendable par un second import.
    encore = excel([["Gants d'examen", None, 4000, "Vente libre"]], entetes=entetes)
    assert (await apercu(client, encore))["articles"][0]["action"] == "erreur"


async def test_cout_de_la_piece_garde_pour_l_equipe(client: AsyncClient) -> None:
    entetes = ["Nom", "Rayon", "Prix", "Coût"]
    contenu = excel(
        [["Tunique Aïcha", RAYON, 15000, "9 000"], ["Tunique Oumou", RAYON, 5000, 6000]],
        entetes=entetes,
    )
    aicha, oumou = (await apercu(client, contenu))["articles"]
    assert aicha["alertes"] == [] and "à vérifier" in oumou["alertes"][0]
    await importer(client, contenu)
    assert (await gestion(client, "Aïcha"))["prix_revient"] == 9000
    assert "9000" not in (await client.get("/api/v1/produits/tunique-aicha")).text
    # Une case vide garde le coût ; un autre coût se voit dans l'aperçu.
    vide = excel([["Tunique Aïcha", None, 15000, None]], entetes=entetes)
    assert (await apercu(client, vide))["articles"][0]["action"] == "inchange"
    change = excel([["Tunique Aïcha", None, None, 9500]], entetes=entetes)
    assert (await apercu(client, change))["articles"][0]["changements"] == [
        "Coût : 9 000 FCFA → 9 500 FCFA"
    ]


async def test_csv_d_un_excel_francais(client: AsyncClient) -> None:
    texte = (
        "Nom;Rayon;Prix;En ligne;Métiers;Genre\r\n"
        f"Blouse Énergie;{RAYON};12 500;non;Infirmier, Médecins;femme\r\n"
    )
    for codage in ("cp1252", "utf-8-sig"):
        vu = await apercu(client, texte.encode(codage), "articles.csv")
        assert vu["articles"][0]["erreurs"] == [] and vu["articles"][0]["prix"] == 12500
    fin = await client.post(f"/api/v1/admin/import/{vu['import_id']}/enregistrer", headers=ADMIN)
    assert fin.json()["crees"] == 1
    produit = await gestion(client, "Blouse Énergie")
    assert produit["est_actif"] is False and produit["genre"] == "femme"
    assert produit["metiers"] == ["infirmier", "medecin"]
    assert (await client.get("/api/v1/produits/blouse-energie")).status_code == 404


async def test_photos_par_nom_de_fichier(client: AsyncClient) -> None:
    contenu = excel([["Tunique Aïcha", RAYON, 15000, "Blanc", "S", None, "face.jpg, dos.jpg"]])
    assert (await apercu(client, contenu))["articles"][0]["fichiers"] == ["face.jpg", "dos.jpg"]
    a_envoyer = (await importer(client, contenu))["a_envoyer"]
    assert [p["fichier"] for p in a_envoyer] == ["face.jpg", "dos.jpg"]
    adresse = f"/api/v1/admin/import/photos/{a_envoyer[0]['produit_id']}"
    for attendu in (True, False):  # la même photo deux fois n'est gardée qu'une fois
        reponse = await client.post(
            adresse,
            files={"fichier": ("face.jpg", image())},
            data={"couleur": "Blanc"},
            headers=ADMIN,
        )
        assert reponse.json() == {"ajoutee": attendu}
    fausse = await client.post(adresse, files={"fichier": ("x.jpg", b"texte")}, headers=ADMIN)
    assert fausse.status_code == 422
    assert (await client.post(adresse, headers=ADMIN)).status_code == 422
    [photo] = (await gestion(client, "Aïcha"))["images"]
    assert photo["texte_alternatif"] == "Tunique Aïcha, Blanc" and photo["couleur"] == "Blanc"


async def test_fichiers_refuses(app: FastAPI, client: AsyncClient) -> None:
    async def refus(contenu: bytes, nom: str) -> tuple[int, str]:
        reponse = await client.post(
            "/api/v1/admin/import/apercu", files={"fichier": (nom, contenu)}, headers=ADMIN
        )
        return reponse.status_code, reponse.json()["detail"]

    assert "Enregistrer sous" in (await refus(b"\xd0\xcf\x11\xe0abc", "vieux.xls"))[1]
    assert (await refus(b"PK\x03\x04abime", "a.xlsx"))[0] == 422
    assert "ligne des titres" in (await refus(b"bonjour;monde\r\n1;2", "a.csv"))[1]
    app.state.parametres.taille_max_import = 100
    assert (await refus(b"x" * 101, "a.csv"))[0] == 413


async def test_un_import_ne_se_confirme_que_par_son_auteur(
    app: FastAPI, client: AsyncClient
) -> None:
    vu = await apercu(client, excel([["Tunique Aïcha", RAYON, 15000]]))
    autre = jeton(["boutique:admin"])
    adresse = f"/api/v1/admin/import/{vu['import_id']}/enregistrer"
    assert (await client.post(adresse, headers=autre)).status_code == 404
    chemin = "/api/v1/admin/import/..%2F..%2Fx.csv/enregistrer"
    assert (await client.post(chemin, headers=ADMIN)).status_code == 404
    # Le fichier déposé n'a pas d'adresse publique.
    [garde] = (Path(app.state.parametres.dossier_medias) / "imports").iterdir()
    assert (await client.get(f"/medias/imports/{garde.name}")).status_code == 404


def test_photo_un_peu_de_travers_reste_sur_sa_ligne() -> None:
    from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, TwoCellAnchor

    classeur = Workbook()
    feuille = classeur.active
    feuille.append(ENTETES)
    feuille.append(["Premier", RAYON, 1000])
    feuille.append(["Second", RAYON, 1000])
    for n in (2, 3):
        feuille.row_dimensions[n].height = 60
    posee = ImageExcel(BytesIO(image()))
    # Commence dans le bas de la ligne 2, mais presque toute la photo est sur la ligne 3.
    posee.anchor = TwoCellAnchor(
        _from=AnchorMarker(col=6, row=1, rowOff=50 * 12700),
        to=AnchorMarker(col=7, row=2, rowOff=55 * 12700),
    )
    feuille.add_image(posee)
    tampon = BytesIO()
    classeur.save(tampon)
    lu = lecture.lire(tampon.getvalue(), "a.xlsx")
    assert [(ligne.numero, len(ligne.photos)) for ligne in lu.lignes] == [(2, 0), (3, 1)]


def _placer_dans_la_cellule(contenu: bytes, case: str, photo: bytes) -> bytes:
    """Le fichier tel qu'Excel l'écrit avec « Placer dans la cellule »."""
    principal = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    riche = "http://schemas.microsoft.com/office/spreadsheetml/2017/richdata"
    office = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    paquet = "http://schemas.openxmlformats.org/package/2006/relationships"
    ajouts = {
        "xl/media/image9.png": photo,
        "xl/metadata.xml": f"""<metadata xmlns="{principal}" xmlns:xlrd="{riche}">
            <metadataTypes count="1"><metadataType name="XLRICHVALUE"/></metadataTypes>
            <futureMetadata name="XLRICHVALUE" count="1"><bk><extLst>
            <ext uri="x"><xlrd:rvb i="0"/></ext></extLst></bk></futureMetadata>
            <valueMetadata count="1"><bk><rc t="1" v="0"/></bk></valueMetadata></metadata>""",
        "xl/richData/rdrichvalue.xml": f"""<rvData xmlns="{riche}" count="1">
            <rv s="0"><v>0</v><v>5</v></rv></rvData>""",
        "xl/richData/rdrichvaluestructure.xml": f"""<rvStructures xmlns="{riche}" count="1">
            <s t="_localImage"><k n="_rvRel:LocalImageIdentifier" t="i"/><k n="CalcOrigin"/></s>
            </rvStructures>""",
        "xl/richData/richValueRel.xml": f"""<richValueRels xmlns:r="{office}"
            xmlns="http://schemas.microsoft.com/office/spreadsheetml/2022/richvaluerel">
            <rel r:id="rId1"/></richValueRels>""",
        "xl/richData/_rels/richValueRel.xml.rels": f"""<Relationships xmlns="{paquet}">
            <Relationship Id="rId1" Type="{office}/image" Target="../media/image9.png"/>
            </Relationships>""",
    }
    sortie = BytesIO()
    with zipfile.ZipFile(BytesIO(contenu)) as avant, zipfile.ZipFile(sortie, "w") as apres:
        for nom in avant.namelist():
            donnees = avant.read(nom)
            if nom == "xl/worksheets/sheet1.xml":
                texte, remplacees = re.subn(
                    rf'<c r="{case}"[^>]*?(/>|>.*?</c>)',
                    f'<c r="{case}" t="e" vm="1"><v>#VALUE!</v></c>',
                    donnees.decode(),
                )
                assert remplacees == 1
                donnees = texte.encode()
            apres.writestr(nom, donnees)
        for nom, ajout in ajouts.items():
            apres.writestr(nom, ajout)
    return sortie.getvalue()


async def test_photo_placee_dans_la_cellule(client: AsyncClient) -> None:
    contenu = excel([["Tunique Aïcha", RAYON, 15000, None, None, None, "x"]])
    resultat = await importer(client, _placer_dans_la_cellule(contenu, "G2", image()))
    assert (resultat["crees"], resultat["photos"]) == (1, 1)

    # Une partie d'image illisible n'empêche pas de lire les articles.
    abime = BytesIO()
    entier = zipfile.ZipFile(BytesIO(_placer_dans_la_cellule(contenu, "G2", image())))
    with entier, zipfile.ZipFile(abime, "w") as sortie:
        for nom in entier.namelist():
            sortie.writestr(nom, b"<x" if nom == "xl/metadata.xml" else entier.read(nom))
    lu = lecture.lire(abime.getvalue(), "a.xlsx")
    assert len(lu.lignes) == 1 and "placées dans les cellules" in lu.alertes[0]


# --- Photos par lien ------------------------------------------------------------------------------


def _site(
    reponses: dict[str, httpx.Response], demandes: list[httpx.Request]
) -> httpx.MockTransport:
    def repondre(requete: httpx.Request) -> httpx.Response:
        demandes.append(requete)
        return reponses[requete.headers["host"]]

    return httpx.MockTransport(repondre)


@pytest.fixture
def adresses(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    connues = {
        "photos.ml": "93.184.216.34",
        "interne.ml": "10.0.0.5",
        "drive.google.com": "8.8.8.8",
    }

    async def resoudre(hote: str) -> list[str]:
        return [connues.get(hote, hote)]

    monkeypatch.setattr(liens, "_adresses", resoudre)
    return connues


async def test_lien_suivi_a_l_adresse_verifiee(adresses: dict[str, str]) -> None:
    demandes: list[httpx.Request] = []
    site = _site({"photos.ml": httpx.Response(200, content=image())}, demandes)
    assert await liens.telecharger("https://photos.ml/a.png", 10_000, site) == image()
    assert demandes[0].url.host == "93.184.216.34"
    assert demandes[0].extensions["sni_hostname"] == "photos.ml"
    with pytest.raises(liens.LienRefuse, match="trop lourde"):
        await liens.telecharger("https://photos.ml/a.png", 10, site)


@pytest.mark.parametrize(
    "lien",
    [
        "http://photos.ml/a.png",
        "https://photos.ml:8443/a.png",
        "https://moi:secret@photos.ml/a.png",
        "https://interne.ml/a.png",
        "https://127.0.0.1/a.png",
        "https://169.254.169.254/latest/meta-data",
    ],
)
async def test_lien_vers_le_reseau_interne_refuse(adresses: dict[str, str], lien: str) -> None:
    demandes: list[httpx.Request] = []
    with pytest.raises(liens.LienRefuse):
        await liens.telecharger(lien, 10_000, _site({}, demandes))
    renvoi = httpx.Response(302, headers={"location": lien})
    with pytest.raises(liens.LienRefuse):
        await liens.telecharger(
            "https://photos.ml/a", 10_000, _site({"photos.ml": renvoi}, demandes)
        )
    assert len(demandes) == 1  # seulement le site public qui renvoyait ailleurs


async def test_lien_de_partage_google_drive(adresses: dict[str, str]) -> None:
    demandes: list[httpx.Request] = []
    page = httpx.Response(200, html="<html>Connexion</html>")
    with pytest.raises(liens.LienRefuse, match="ouvre une page"):
        await liens.telecharger(
            "https://drive.google.com/file/d/abc_123/view?usp=sharing",
            10_000,
            _site({"drive.google.com": page}, demandes),
        )
    assert demandes[0].url.path == "/uc" and demandes[0].url.params["id"] == "abc_123"


def test_toutes_les_colonnes_ont_un_titre_reconnu() -> None:
    from boutique.import_catalogue.colonnes import cle_du_titre

    for colonne in COLONNES:
        assert cle_du_titre(colonne.titre + " *") == colonne.cle
