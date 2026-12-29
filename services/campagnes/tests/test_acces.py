"""Entrer dans Campagnes : sans rôle on ne voit rien, une demande ne donne rien avant décision,
une habilitation est bornée, personne ne se sert soi-même."""

from datetime import timedelta
from uuid import UUID

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select, update

from campagnes.models import DemandeAcces, Membre

from .aides import (
    API,
    PROPRIETAIRE,
    acces_donnes,
    campagne,
    compte,
    corps_demande,
    demander,
    habiliter,
    journal,
    nommer_editeur,
    ok,
    profil,
)
from .conftest import MIDI, jeton

INTERNES = ("/campagnes", "/profils", "/structures", "/admin/membres", "/admin/demandes")


async def test_sans_jeton_ou_sans_role_rien_ne_s_ouvre(client: AsyncClient) -> None:
    refus = await client.get(f"{API}/moi")
    assert refus.status_code == 401
    inconnu = compte(50)
    reponse = await client.get(f"{API}/moi", headers=inconnu)
    # Aucune réponse ne se garde en cache : chacune dépend de qui la demande.
    assert refus.headers["cache-control"] == reponse.headers["cache-control"] == "no-store"
    moi = await ok(reponse)
    assert moi["role"] is None and moi["campagnes"] == [] and moi["demande"] is None
    for chemin in (*INTERNES, "/espace-benevole", "/espace-partenaire"):
        assert (await client.get(f"{API}{chemin}", headers=inconnu)).status_code == 403, chemin
    # Le référentiel et la notice se lisent : ils ne contiennent aucune donnée.
    assert (await client.get(f"{API}/referentiel", headers=inconnu)).status_code == 200


async def test_l_administrateur_du_socle_n_est_pas_proprietaire(client: AsyncClient) -> None:
    admin = jeton(["admin"], "Administrateur des serveurs")
    assert (await ok(await client.get(f"{API}/moi", headers=admin)))["role"] is None
    assert (await client.get(f"{API}/profils", headers=admin)).status_code == 403
    proprietaire = await ok(await client.get(f"{API}/moi", headers=PROPRIETAIRE))
    assert proprietaire["role"] == "proprietaire" and proprietaire["toutes_campagnes"]
    assert proprietaire["gere_les_acces"] and proprietaire["annuaire_sans_editeur"] is True


async def test_notice_accord_puis_decision(app: FastAPI, client: AsyncClient) -> None:
    ca = await campagne(client)
    awa = compte(10, "Awa")
    lecture = await ok(await client.get(f"{API}/demande", headers=awa))
    lue = lecture["notice"]
    assert lecture["peut_demander"] and lecture["demande"] is None
    texte = " ".join(lue["paragraphes"])
    # Ce qui reste à faire valider est un rappel interne, absent du texte lu par le bénévole.
    assert lue["a_valider"] and "Projet" not in texte and "valider" not in texte
    assert "statut VIH" in texte
    # La notice dit tout ce que l'outil garde d'un bénévole, y compris ce qui est facultatif.
    assert "capture d'écran" in texte and "compte rendu" in texte and "« Messages »" in texte
    assert "rappels par SMS" in texte
    corps = {
        "nom": "Awa Diallo",
        "type": "equipe",
        "accord": True,
        "notice_version": lue["version"],
        "notice_empreinte": lue["empreinte"],
    }
    # Sans accord, avec un champ en trop ou une notice qui n'est pas celle affichée : refusé.
    sans_accord = await client.post(f"{API}/demande", json={**corps, "accord": False}, headers=awa)
    assert sans_accord.status_code == 422
    en_trop = await client.post(f"{API}/demande", json={**corps, "sante": "x"}, headers=awa)
    assert en_trop.status_code == 422
    autre_notice = await client.post(
        f"{API}/demande", json={**corps, "notice_empreinte": "0" * 64}, headers=awa
    )
    assert autre_notice.status_code == 409

    demande = await ok(await client.post(f"{API}/demande", json=corps, headers=awa))
    assert demande["statut"] == "en_attente" and "compte_id" not in demande
    assert demande["accord"]["notice_empreinte"] == lue["empreinte"]
    # Une demande ne donne aucun droit.
    assert (await ok(await client.get(f"{API}/moi", headers=awa)))["role"] is None
    assert (await client.get(f"{API}/campagnes", headers=awa)).status_code == 403

    a_examiner = await ok(await client.get(f"{API}/admin/demandes", headers=PROPRIETAIRE))
    assert [d["nom"] for d in a_examiner["demandes"]] == ["Awa Diallo"]
    assert a_examiner["en_attente"] == 1 and a_examiner["suivant"] is None
    decision = {
        "action": "approuver",
        "revision_attendue": demande["revision"],
        "habilitation": {"role": "responsable_benevoles", "campagnes": [ca["reference"]]},
    }
    url = f"{API}/admin/demandes/{demande['id']}/decision"
    perimee = await client.post(
        url, headers=PROPRIETAIRE, json={**decision, "revision_attendue": 9}
    )
    assert perimee.status_code == 409 and perimee.json()["detail"]["code"] == "conflit"
    assert (await ok(await client.post(url, headers=PROPRIETAIRE, json=decision)))[
        "statut"
    ] == "approuvee"
    assert (await client.post(url, headers=PROPRIETAIRE, json=decision)).status_code == 409

    moi = await ok(await client.get(f"{API}/moi", headers=awa))
    assert moi["role"] == "responsable_benevoles" and moi["campagnes"] == [ca["reference"]]
    assert not moi["gere_les_acces"] and not moi["toutes_campagnes"]
    assert (await client.get(f"{API}/admin/membres", headers=awa)).status_code == 403
    actions = await journal(app)
    assert "demande.envoyee" in actions and "demande.approuvee" in actions
    async with app.state.sessions() as session:
        gardee = await session.scalar(select(DemandeAcces))
        assert gardee.notice_version == lue["version"] and gardee.consenti_le == MIDI


async def test_refus_nouvelle_demande_et_retrait(client: AsyncClient) -> None:
    awa = compte(11)
    demande = await demander(client, awa)
    url = f"{API}/admin/demandes/{demande['id']}/decision"
    refus = {"action": "refuser", "revision_attendue": demande["revision"], "note": "Hors zone"}
    refusee = await ok(await client.post(url, headers=PROPRIETAIRE, json=refus))
    assert refusee["statut"] == "refusee" and refusee["note_decision"] == "Hors zone"
    lecture = await ok(await client.get(f"{API}/demande", headers=awa))
    assert lecture["peut_demander"] and lecture["demande"]["statut"] == "refusee"

    corps = corps_demande(lecture)
    sans_revision = await client.post(f"{API}/demande", json=corps, headers=awa)
    assert sans_revision.status_code == 409
    corps["revision_attendue"] = lecture["demande"]["revision"]
    renvoyee = await ok(await client.post(f"{API}/demande", json=corps, headers=awa))
    assert renvoyee["statut"] == "en_attente" and renvoyee["tentative"] == 2
    assert renvoyee["note_decision"] == ""

    assert (await client.post(f"{API}/demande/retrait", headers=awa)).status_code == 204
    assert (await ok(await client.get(f"{API}/demande", headers=awa)))["demande"] is None
    assert (await client.post(f"{API}/demande/retrait", headers=awa)).status_code == 404


async def test_une_habilitation_est_bornee(client: AsyncClient) -> None:
    ca = await campagne(client)
    await nommer_editeur(client)
    fiche = await profil(client)
    attente = await profil(client, prenom="Binta", statut_demande="en_attente")
    structure = await ok(
        await client.post(
            f"{API}/structures", json={"nom": "Fondation Santé"}, headers=PROPRIETAIRE
        ),
        201,
    )
    ref = [ca["reference"]]

    async def refuse(numero: int, attendu: int, role: str, **h: object) -> None:
        await habiliter(client, compte(numero), role, attendu=attendu, **h)  # type: ignore[arg-type]

    await refuse(20, 422, "benevole", campagnes=ref)  # sans fiche
    await refuse(21, 422, "benevole", toutes=True, profil_id=fiche["id"])  # jamais « toutes »
    # Une fiche en attente : accepter le bénévole la retient, et retenir une fiche est l'acte
    # du responsable de l'annuaire, pas de toute personne qui gère les accès.
    direction = compte(29, "Direction")
    await habiliter(client, direction, "direction", toutes=True, nom="Direction")
    await refuse(22, 403, "benevole", campagnes=ref, profil_id=attente["id"], par=direction)
    await refuse(23, 422, "partenaire", campagnes=ref)  # sans structure
    await refuse(24, 422, "partenaire", toutes=True, structure_id=structure["id"])
    await refuse(25, 422, "direction")  # ni campagne, ni toutes
    await refuse(26, 422, "direction", campagnes=["CA-999"])
    await refuse(27, 422, "proprietaire", toutes=True)
    # Double casquette (D45) : un responsable se lie à une fiche approuvée, jamais en attente.
    await refuse(28, 422, "responsable_benevoles", campagnes=ref, profil_id=attente["id"])

    await habiliter(client, compte(30), "benevole", campagnes=ref, profil_id=fiche["id"])
    # La même fiche ne se lie pas à un second compte.
    await refuse(31, 409, "benevole", campagnes=ref, profil_id=fiche["id"])
    await habiliter(client, compte(32), "partenaire", campagnes=ref, structure_id=structure["id"])
    # Le responsable de l'annuaire (ici le propriétaire) accepte Binta : sa fiche est retenue.
    await habiliter(client, compte(33), "benevole", campagnes=ref, profil_id=attente["id"])
    retenue = await ok(await client.get(f"{API}/profils/{attente['id']}", headers=PROPRIETAIRE))
    assert retenue["statut_demande"] == "approuvee"


async def test_qui_gere_les_acces(client: AsyncClient) -> None:
    ca = await campagne(client)
    limitee, complete = compte(40, "Direction limitée"), compte(41, "Direction")
    await habiliter(client, limitee, "direction", campagnes=[ca["reference"]], nom="Limitée")
    await habiliter(client, complete, "direction", toutes=True, nom="Complète")
    assert (await client.get(f"{API}/admin/demandes", headers=limitee)).status_code == 403
    membres = await acces_donnes(client, complete)
    assert {m["nom"] for m in membres} == {"Limitée", "Complète"}
    moi = next(m for m in membres if m["nom"] == "Complète")
    autre = next(m for m in membres if m["nom"] == "Limitée")
    assert autre["campagnes"] == [ca["reference"]] and not autre["toutes_campagnes"]

    # Personne ne modifie ni ne retire son propre accès, ni ne décide de sa propre demande.
    corps = {"role": "direction", "toutes_campagnes": True}
    url = f"{API}/admin/membres"
    assert (
        await client.patch(f"{url}/{moi['id']}", json=corps, headers=complete)
    ).status_code == 403
    assert (await client.post(f"{url}/{moi['id']}/retrait", headers=complete)).status_code == 403

    # La direction complète change le rôle d'un autre, puis lui retire son accès.
    corps = {"role": "responsable_benevoles", "campagnes": [ca["reference"]]}
    change = await ok(await client.patch(f"{url}/{autre['id']}", json=corps, headers=complete))
    assert change["role"] == "responsable_benevoles"
    assert (await ok(await client.get(f"{API}/moi", headers=limitee)))["role"] == change["role"]
    retire = await ok(await client.post(f"{url}/{autre['id']}/retrait", headers=complete))
    assert retire["statut"] == "retire"
    assert (await ok(await client.get(f"{API}/moi", headers=limitee)))["role"] is None
    assert (await client.get(f"{API}/campagnes", headers=limitee)).status_code == 403
    # Un accès retiré ne revient pas par une nouvelle demande : la direction le réactive.
    blocage = await ok(await client.get(f"{API}/demande", headers=limitee))
    assert not blocage["peut_demander"] and "déjà enregistré" in blocage["motif"]


async def test_un_acces_echu_ne_donne_plus_rien(app: FastAPI, client: AsyncClient) -> None:
    ca = await campagne(client)
    awa = compte(45)
    await habiliter(client, awa, "responsable_benevoles", campagnes=[ca["reference"]])
    assert (await client.get(f"{API}/campagnes", headers=awa)).status_code == 200
    async with app.state.sessions() as session:
        await session.execute(
            update(Membre)
            .where(Membre.compte_id == UUID(int=45))
            .values(expire_le=MIDI - timedelta(minutes=1))
        )
        await session.commit()
    assert (await client.get(f"{API}/campagnes", headers=awa)).status_code == 403
    assert (await ok(await client.get(f"{API}/moi", headers=awa)))["role"] is None


async def test_un_seul_compte_tient_l_annuaire(app: FastAPI, client: AsyncClient) -> None:
    ca = await campagne(client)
    mariam = compte(60, "Mariam")
    membre = await habiliter(
        client, mariam, "responsable_benevoles", campagnes=[ca["reference"]], nom="Mariam"
    )
    fiche = {"prenom": "Awa", "nom": "Diallo"}
    # Tant que personne n'est nommé, personne n'écrit — pas même le propriétaire.
    sans_editeur = await client.post(f"{API}/profils", json=fiche, headers=PROPRIETAIRE)
    assert sans_editeur.status_code == 403 and "nommer" in sans_editeur.json()["detail"]
    # Seul le propriétaire nomme.
    nommer = {"membre_id": None}
    url = f"{API}/admin/editeur-annuaire"
    assert (await client.put(url, json=nommer, headers=mariam)).status_code == 403

    await nommer_editeur(client)
    assert (
        await client.post(f"{API}/profils", json=fiche, headers=PROPRIETAIRE)
    ).status_code == 201
    assert (await client.post(f"{API}/profils", json=fiche, headers=mariam)).status_code == 403

    membres = await acces_donnes(client)
    await nommer_editeur(client, membres[0]["id"])
    assert (await ok(await client.get(url, headers=mariam))) == {
        "defini": True,
        "nom": "Mariam",
        "moi": True,
    }
    assert (await client.post(f"{API}/profils", json=fiche, headers=mariam)).status_code == 201
    relevee = await client.post(f"{API}/profils", json=fiche, headers=PROPRIETAIRE)
    assert relevee.status_code == 403  # la relève est explicite : l'ancien titulaire n'écrit plus

    # Celui qui tient l'annuaire ne perd pas son accès sans qu'un autre soit nommé.
    retrait = await client.post(
        f"{API}/admin/membres/{membres[0]['id']}/retrait", headers=PROPRIETAIRE
    )
    assert retrait.status_code == 409
    assert membre["statut"] == "approuvee"
    assert (await journal(app)).count("annuaire.editeur") == 2


async def test_le_second_code_peut_etre_exige_de_la_coordination(
    app: FastAPI, client: AsyncClient
) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    mariam = compte(60, "Mariam Coulibaly")
    await habiliter(client, mariam, "direction", toutes=True, nom="Mariam Coulibaly")
    await nommer_editeur(client)
    fiche = await profil(client)
    awa = compte(61, "Awa Diallo")
    await habiliter(client, awa, "benevole", campagnes=[ref], profil_id=fiche["id"])

    # Par défaut, rien n'est exigé : « moi » dit seulement comment la session a été ouverte.
    moi = await ok(await client.get(f"{API}/moi", headers=PROPRIETAIRE))
    assert moi["second_facteur"] is False and moi["second_facteur_manquant"] is False

    app.state.parametres.second_facteur_exige = True
    # Propriétaire et direction connectés par le seul mot de passe : leurs écrans se ferment.
    for entetes in (PROPRIETAIRE, mariam):
        for chemin in INTERNES:
            refus = await client.get(f"{API}{chemin}", headers=entetes)
            assert refus.status_code == 403, chemin
            assert refus.json()["detail"]["code"] == "second_facteur_exige"
            assert "Mon compte" in refus.json()["detail"]["message"]
        # « Moi » et ses propres données restent à leur portée : c'est là qu'ils l'apprennent.
        moi = await ok(await client.get(f"{API}/moi", headers=entetes))
        assert moi["role"] and moi["second_facteur_manquant"] is True
        assert (await client.get(f"{API}/moi/donnees", headers=entetes)).status_code == 200
        assert (await client.get(f"{API}/moi/oubli", headers=entetes)).status_code == 200
    ecrire = await client.post(f"{API}/campagnes", json={"nom": "Sans second code"}, headers=mariam)
    assert ecrire.status_code == 403

    # Avec le second code, tout se rouvre.
    protege = jeton(
        ["campagnes:proprietaire"], "Fatoumata, propriétaire", UUID(int=1), second_facteur=True
    )
    moi = await ok(await client.get(f"{API}/moi", headers=protege))
    assert moi["second_facteur"] is True and moi["second_facteur_manquant"] is False
    for chemin in INTERNES:
        assert (await client.get(f"{API}{chemin}", headers=protege)).status_code == 200
    mariam_protegee = jeton([], "Mariam Coulibaly", UUID(int=60), second_facteur=True)
    assert (await client.get(f"{API}/campagnes", headers=mariam_protegee)).status_code == 200

    # Un bénévole ne voit que ses écrans : rien ne lui est demandé de plus. Un compte sans rôle
    # non plus.
    moi = await ok(await client.get(f"{API}/moi", headers=awa))
    assert moi["role"] == "benevole" and moi["second_facteur_manquant"] is False
    assert (await client.get(f"{API}/espace-benevole", headers=awa)).status_code == 200
    assert (await client.get(f"{API}/demande", headers=compte(62))).status_code == 200


async def test_ma_demande_d_avant_mon_role_se_retire(client: AsyncClient) -> None:
    """Une personne demande son espace, puis reçoit le rôle de propriétaire dans Comptes : sa
    demande reste dans la file. Elle ne la décide pas elle-même ; elle la retire."""
    await demander(client, compte(70, "Djibril"), type_="equipe", nom="Djibril")
    devenu = jeton(["campagnes:proprietaire"], "Djibril", UUID(int=70), "+22376000070")
    moi = await ok(await client.get(f"{API}/moi", headers=devenu))
    assert moi["role"] == "proprietaire" and moi["compte_id"] == str(UUID(int=70))

    file = await ok(
        await client.get(f"{API}/admin/demandes", params={"statut": "en_attente"}, headers=devenu)
    )
    mienne = next(d for d in file["demandes"] if d["compte_id"] == moi["compte_id"])
    decision = {"action": "refuser", "revision_attendue": mienne["revision"]}
    refus = await client.post(
        f"{API}/admin/demandes/{mienne['id']}/decision", json=decision, headers=devenu
    )
    assert refus.status_code == 403 and "propre demande" in refus.json()["detail"]

    await ok(await client.post(f"{API}/demande/retrait", headers=devenu), 204)
    file = await ok(
        await client.get(f"{API}/admin/demandes", params={"statut": "en_attente"}, headers=devenu)
    )
    assert all(d["compte_id"] != moi["compte_id"] for d in file["demandes"])
    assert file["en_attente"] == 0
