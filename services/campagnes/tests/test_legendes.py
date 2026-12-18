"""Le fichier des légendes d'un dossier du jour, lu publication par publication (D53)."""

from pathlib import Path

from campagnes.legendes import lire

DONNEES = Path(__file__).with_name("donnees")
TEXTE = (DONNEES / "legendes-relais-rouge-j16.txt").read_text(encoding="utf-8")
NOMS = (DONNEES / "legendes-relais-rouge-j16.noms").read_text(encoding="utf-8").split()
VIDEO = "TikTok-Reels-Facebook-WhatsApp_VIDEO_VIH-et-sida-est-ce-la-meme-chose_40s_voix-IA.mp4"
COUVERTURE = "Instagram-Facebook_COUVERTURE-REEL_VIH-et-sida-est-ce-la-meme-chose.png"


def _carrousel(k: int) -> str:
    return f"Instagram-Facebook_CARROUSEL_VIH-et-sida-est-ce-la-meme-chose_{k}-sur-6.png"


def test_le_dossier_du_jour_se_range_par_reseau_et_par_format() -> None:
    lecture = lire(TEXTE, NOMS)
    assert lecture.titre == "VIH et sida : est-ce la même chose ?"
    assert [p.cible for p in lecture.publications] == [
        "tiktok:video", "instagram:reel", "instagram:publication", "instagram:story",
        "instagram:story", "facebook:reel", "facebook:publication", "facebook:story",
        "whatsapp:statut", "whatsapp:statut", "whatsapp:statut",
    ]  # fmt: skip
    # La fiche à faire valider ne va jamais aux bénévoles.
    assert lecture.reserves == ["01_A-FAIRE-VALIDER_VIH-et-sida-est-ce-la-meme-chose.txt"]
    assert not any("VALIDER" in f for p in lecture.publications for f in p.fichiers)


def test_chaque_publication_garde_ses_fichiers_dans_l_ordre_et_son_texte() -> None:
    par_titre = {(p.cible, p.titre): p for p in lire(TEXTE, NOMS).publications}
    tiktok = par_titre[("tiktok:video", "TikTok · Vidéo")]
    assert tiktok.fichiers == [VIDEO]
    assert tiktok.texte.startswith("VIH et sida : est-ce la même chose ? 🤔")
    assert tiktok.texte.endswith("#YasalSante")
    assert tiktok.notes == [
        "Commentaire à écrire, puis à épingler : Même chose, ou pas ? Votre réponse ici 👇 "
        "(la réponse est dans la vidéo)",
        "À cocher avant de publier : « Contenu généré par IA ».",
    ]
    # Le Reel : la vidéo, que le titre désigne, puis sa couverture, qu'il nomme.
    reel = par_titre[("instagram:reel", "Reel")]
    assert reel.fichiers == [VIDEO, COUVERTURE]
    # « …_1-sur-6 à 6-sur-6 » : les six images, dans l'ordre.
    carrousel = par_titre[("instagram:publication", "Carrousel")]
    assert carrousel.fichiers == [_carrousel(k) for k in range(1, 7)]
    assert "Source : OMS, 2026." in carrousel.texte
    assert carrousel.notes == ["à trois heures au moins de la vidéo"]
    story = par_titre[("instagram:story", "Story 1, le matin")]
    assert story.notes[-1] == "Bonne réponse à cocher : Non"
    # Facebook renvoie au texte du Reel Instagram et aux images de la story Instagram.
    assert par_titre[("facebook:reel", "Facebook · Reel")].texte == reel.texte
    assert [f[:24] for f in par_titre[("facebook:story", "Story Facebook")].fichiers] == [
        "Instagram-Facebook_STORY"
    ] * 2
    album = par_titre[("facebook:publication", "Carrousel")]
    assert album.fichiers == carrousel.fichiers
    assert album.texte.startswith("VIH et sida : est-ce la même chose ?\n\nOn entend souvent")


def test_les_statuts_whatsapp_dans_l_ordre_avec_leur_texte() -> None:
    lecture = lire(TEXTE, NOMS)
    statuts = [p for p in lecture.publications if p.cible == "whatsapp:statut"]
    assert [p.titre for p in statuts] == [
        "Statut 1, le matin",
        "Statut 2, deux à trois heures après",
        "Statut 3, le soir",
    ]
    assert statuts[0].texte == "Quiz du jour 🔴 Répondez OUI ou NON à ce statut."
    assert statuts[2].fichiers == [VIDEO]
    # La conduite à tenir vaut pour tout WhatsApp ; la chaîne, sans format, est signalée.
    assert lecture.consignes["whatsapp"].startswith("Quand quelqu'un répond à votre statut")
    assert "ne répondez pas vous-même" in lecture.consignes["whatsapp"]
    assert len(lecture.non_classes) == 1 and "chaînes" in lecture.non_classes[0]
    assert lecture.a_noter.startswith("TikTok : vues, partages, commentaires.")


def test_un_dossier_sans_titre_de_publication() -> None:
    texte = "1. TIKTOK\nLégende à copier :\n\nBonjour #Mali\n\n2. LINKEDIN\nPas de publication.\n"
    lecture = lire(texte, ["TikTok_VIDEO_clip.mp4"])
    (seule,) = lecture.publications
    assert (seule.cible, seule.texte, seule.fichiers) == ("tiktok:video", "Bonjour #Mali", [])
