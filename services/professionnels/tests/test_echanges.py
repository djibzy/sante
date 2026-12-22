"""Annonces (emploi, formation continue) et canal privé."""

from httpx import AsyncClient

from .aides import GESTION, MODERATRICE, annonce, envoyer, lire, ouvrir, verifiee
from .conftest import Bot, Horloge, jeton


async def test_annonces_reservees(client: AsyncClient) -> None:
    for chemin in ("/annonces?type=emploi", "/canal"):
        await lire(client, chemin, {}, 401)
        await lire(client, chemin, jeton(), 403)
    await envoyer(client, "/annonces", annonce(), jeton(), 403)
    await envoyer(client, "/equipe/annonces", annonce(), MODERATRICE, 403)


async def test_publier_previent_les_bons_metiers(
    client: AsyncClient, bot: Bot, horloge: Horloge
) -> None:
    await ouvrir(client)
    awa, _ = await verifiee(client, "Awa Diallo")
    await verifiee(client, "Sira Sage", metier="sage_femme")
    await verifiee(client, "Moussa Muet", alertes_emploi=False)
    compte = await lire(client, "/moi/donnees", awa)
    assert compte["fiche"]["alertes_emploi"]
    bot.recus.clear()
    offre = await envoyer(
        client, "/equipe/annonces", annonce(metiers=["infirmier"], cout_fcfa=5), attendu=201
    )
    assert offre["cout_fcfa"] is None  # une offre d'emploi n'a pas de coût
    assert len(bot.recus) == 1 and "Infirmière de nuit" in bot.recus[0][1]
    await envoyer(client, "/equipe/annonces", annonce(titre="Pour tous"), attendu=201)
    assert len(bot.recus) == 3
    formation = annonce(type="formation", titre="Plaies", cout_fcfa=0)
    await envoyer(client, "/equipe/annonces", formation, attendu=201)
    assert len(bot.recus) == 3  # personne n'a demandé les alertes de formation

    vues = await lire(client, "/annonces?type=emploi", awa)
    assert {a["titre"] for a in vues} == {"Infirmière de nuit", "Pour tous"}
    (cours,) = await lire(client, "/annonces?type=formation", awa)
    assert cours["cout_fcfa"] == 0 and cours["contrat"] == ""

    # Visible jusqu'au dernier jour compris ; retirée, plus du tout.
    horloge.avancer(days=9)
    assert len(await lire(client, "/annonces?type=emploi", awa)) == 2
    await envoyer(client, f"/equipe/annonces/{offre['id']}/retrait")
    assert len(await lire(client, "/annonces?type=emploi", awa)) == 1
    horloge.avancer(days=1)
    assert await lire(client, "/annonces?type=emploi", awa) == []
    await envoyer(client, "/equipe/annonces", annonce(), attendu=422)
    await envoyer(client, f"/equipe/annonces/{offre['id']}/publication", attendu=409)


async def test_les_annonces_de_mon_metier_d_abord(client: AsyncClient, horloge: Horloge) -> None:
    await ouvrir(client)
    awa, _ = await verifiee(client)
    for titre, metiers in (("Pour moi", ["infirmier"]), ("Pour une autre", ["sage_femme"])):
        corps = annonce(titre=titre, metiers=metiers)
        await envoyer(client, "/equipe/annonces", corps, attendu=201)
        horloge.avancer(minutes=1)
    vues = await lire(client, "/annonces?type=emploi", awa)
    assert [a["titre"] for a in vues] == ["Pour moi", "Pour une autre"]


async def test_proposition(client: AsyncClient, bot: Bot, horloge: Horloge) -> None:
    await ouvrir(client)
    awa, _ = await verifiee(client)
    propose = await envoyer(client, "/annonces", annonce(), awa, 201)
    refusee = await envoyer(client, "/annonces", annonce(titre="Douteuse"), awa, 201)
    assert await lire(client, "/annonces?type=emploi", awa) == []
    toutes = await lire(client, "/equipe/annonces", GESTION)
    assert {a["auteur"] for a in toutes} == {"Awa Diallo"}
    chemin = f"/equipe/annonces/{refusee['id']}"
    await envoyer(client, f"{chemin}/refus", {"motif": "Contact inconnu"})
    await envoyer(client, f"{chemin}/refus", {"motif": "Encore"}, attendu=409)
    bot.recus.clear()
    chemin = f"/equipe/annonces/{propose['id']}"
    await envoyer(client, chemin, annonce(titre="Corrigée"), methode="PUT")
    await envoyer(client, f"{chemin}/publication")
    assert len(bot.recus) == 1
    await envoyer(client, f"{chemin}/publication", attendu=409)
    await envoyer(client, f"{chemin}/retrait")
    await envoyer(client, f"{chemin}/publication")
    assert len(bot.recus) == 1  # pas deux fois
    miennes = {a["titre"]: a for a in await lire(client, "/annonces/miennes", awa)}
    assert miennes["Corrigée"]["statut"] == "publiee"
    assert miennes["Douteuse"]["motif"] == "Contact inconnu"
    # Ses données effacées, l'annonce reste, sans son nom.
    await envoyer(client, "/moi/donnees", None, awa, 204, "DELETE")
    assert {a["auteur"] for a in await lire(client, "/equipe/annonces", GESTION)} == {""}


async def test_publier_malgre_un_bot_en_panne(
    client: AsyncClient, bot: Bot, horloge: Horloge
) -> None:
    await ouvrir(client)
    await verifiee(client)
    bot.en_panne = True
    await envoyer(client, "/equipe/annonces", annonce(), attendu=201)


async def test_canal(client: AsyncClient) -> None:
    await ouvrir(client)
    awa, _ = await verifiee(client, "Awa Diallo")
    sira, _ = await verifiee(client, "Sira Sage", metier="sage_femme")
    question = await envoyer(client, "/canal", {"texte": " Qui connaît ce protocole ? "}, awa, 201)
    assert question["texte"] == "Qui connaît ce protocole ?" and question["le_mien"]
    await envoyer(client, "/equipe/canal", {"texte": "Bienvenue"}, MODERATRICE, 201)
    await envoyer(client, "/equipe/canal", {"texte": "Non"}, GESTION, 403)
    recents = await lire(client, "/canal", sira)
    assert [(m["auteur"], m["equipe"]) for m in recents] == [
        ("Équipe Yasal Santé", True),
        ("Awa Diallo", False),
    ]
    assert len(await lire(client, f"/canal?avant={recents[0]['id']}", sira)) == 1

    # Un signalement n'est vu que des modérateurs.
    chemin = f"/canal/{question['id']}"
    await envoyer(client, f"{chemin}/signalement", None, sira, 204)
    assert not any(m["signale"] for m in await lire(client, "/canal", awa))
    assert len(await lire(client, "/equipe/canal/signales", MODERATRICE)) == 1
    await envoyer(client, f"/equipe{chemin}/garde", None, MODERATRICE, 204)
    assert await lire(client, "/equipe/canal/signales", MODERATRICE) == []

    await envoyer(client, chemin, None, sira, 403, "DELETE")
    await envoyer(client, f"/equipe{chemin}", None, MODERATRICE, 204, "DELETE")
    retire = (await lire(client, "/canal", awa))[-1]
    assert retire["retire"] and retire["texte"] == ""
    await envoyer(client, chemin, None, awa, 404, "DELETE")
    mien = await envoyer(client, "/canal", {"texte": "Erreur"}, awa, 201)
    await envoyer(client, f"/canal/{mien['id']}", None, awa, 204, "DELETE")


async def test_annonce_pourvue(client: AsyncClient) -> None:
    await ouvrir(client)
    awa, _ = await verifiee(client)
    moussa, _ = await verifiee(client, "Moussa Keïta")
    mienne = await envoyer(client, "/annonces", annonce(), awa, 201)
    chemin = f"/annonces/{mienne['id']}/pourvue"
    await envoyer(client, chemin, None, awa, 409)  # pas encore en ligne
    await envoyer(client, f"/equipe/annonces/{mienne['id']}/publication")
    await envoyer(client, chemin, None, moussa, 404)  # pas la sienne
    await envoyer(client, chemin, None, jeton(), 403)
    assert len(await lire(client, "/annonces?type=emploi", moussa)) == 1

    assert (await envoyer(client, chemin, None, awa))["statut"] == "pourvue"
    assert await lire(client, "/annonces?type=emploi", moussa) == []
    assert (await lire(client, "/equipe/journal", GESTION))[0]["action"] == "Annonce pourvue"
    # Si la personne se désiste, la gestion la remet en ligne ; elle peut aussi la dire pourvue.
    await envoyer(client, f"/equipe/annonces/{mienne['id']}/publication")
    await envoyer(client, f"/equipe{chemin}")
    await envoyer(client, f"/equipe{chemin}", attendu=409)
