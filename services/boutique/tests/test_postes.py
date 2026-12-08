"""Postes de l'équipe : la gestion crée des postes, coche ce que chacun permet, et peut
déléguer la création des postes ; personne ne donne plus qu'il n'a. L'équipe donne son avis
sur une commande ou un devis."""

from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from boutique.entretien import anonymiser
from boutique.models import AvisEquipe, Commande, JournalAudit

from .aides import commander, ligne
from .test_equipe import GERANT, FauxAnnuaire, ajouter, annuaire, jeton_de

__all__ = ["annuaire"]  # la fixture, importée pour ces tests

POSTES = "/api/v1/admin/postes-equipe"


async def creer_poste(
    client: AsyncClient, nom: str, autorisations: list[str], entetes: dict[str, str] = GERANT
) -> Any:
    return await client.post(
        POSTES, json={"nom": nom, "autorisations": autorisations}, headers=entetes
    )


def id_du_poste(reponse: Any, nom: str) -> str:
    return next(p["id"] for p in reponse.json()["postes"] if p["nom"] == nom)


async def membre_avec_poste(
    client: AsyncClient, annuaire: FauxAnnuaire, telephone: str, nom: str, poste_id: str
) -> tuple[dict[str, Any], dict[str, str]]:
    compte = annuaire.creer("+223" + telephone.replace(" ", ""), nom)
    reponse = await ajouter(client, telephone, "gestion", poste_id=poste_id)
    assert reponse.status_code == 201, reponse.text
    return reponse.json(), jeton_de(compte.compte_id, ["boutique:admin"], nom)


async def test_un_poste_ne_permet_que_ce_qui_est_coche(
    app: FastAPI, client: AsyncClient, annuaire: FauxAnnuaire
) -> None:
    cree = await creer_poste(client, "Vendeuse", ["commandes.voir", "commandes.avis"])
    assert cree.status_code == 201, cree.text
    groupes = [g["titre"] for g in cree.json()["groupes"]]
    assert groupes == ["Commandes et devis", "Clients", "Boutique", "Équipe"]
    vendeuse_id = id_du_poste(cree, "Vendeuse")
    assert (await creer_poste(client, "vendeuse", [])).status_code == 409  # même nom

    awa, entetes = await membre_avec_poste(client, annuaire, "76 22 33 44", "Awa", vendeuse_id)
    assert awa["poste_nom"] == "Vendeuse"
    assert annuaire.roles["+22376223344"] == {"boutique:admin"}

    moi = (await client.get("/api/v1/admin/moi", headers=entetes)).json()
    assert moi == {
        "nom": "Awa",
        "poste": "Vendeuse",
        "autorisations": ["commandes.voir", "commandes.avis"],
        "proprietaire": False,
    }
    tout = (await client.get("/api/v1/admin/moi", headers=GERANT)).json()
    assert tout["poste"] is None and len(tout["autorisations"]) == 11 and tout["proprietaire"]

    creee = await commander(client, [await ligne(client, "blouse-medicale-brodee", "M")])
    reference = creee["commande"]["reference"]
    assert (await client.get("/api/v1/admin/commandes", headers=entetes)).status_code == 200
    detail = await client.get(f"/api/v1/admin/commandes/{reference}", headers=entetes)
    assert detail.status_code == 200
    refus = await client.post(
        f"/api/v1/admin/commandes/{reference}/statut",
        json={"statut": "confirmee"},
        headers=entetes,
    )
    assert refus.status_code == 403 and "Votre poste" in refus.json()["detail"]
    for adresse in ("/api/v1/admin/produits", "/api/v1/admin/tableau-de-bord"):
        assert (await client.get(adresse, headers=entetes)).status_code == 403
    assert (await client.get(POSTES, headers=entetes)).status_code == 403

    # Son avis sur la commande, que le gérant lit ; elle peut le changer.
    avis = f"/api/v1/admin/commandes/{reference}/avis-equipe"
    donne = await client.put(
        avis, json={"sens": "a_revoir", "commentaire": "Taille à confirmer"}, headers=entetes
    )
    assert donne.status_code == 200, donne.text
    change = await client.put(
        avis, json={"sens": "favorable", "commentaire": "Confirmée au téléphone"}, headers=entetes
    )
    assert [(a["auteur"], a["sens_libelle"], a["est_le_mien"]) for a in change.json()] == [
        ("Awa", "Favorable", True)
    ]
    lus = (await client.get(avis, headers=GERANT)).json()
    assert lus[0]["commentaire"] == "Confirmée au téléphone" and lus[0]["est_le_mien"] is False
    assert (await client.delete(avis, headers=entetes)).json() == []


async def test_deleguer_sans_donner_plus_qu_on_a(
    app: FastAPI, client: AsyncClient, annuaire: FauxAnnuaire
) -> None:
    chef = await creer_poste(
        client, "Chef d'équipe", ["commandes.voir", "equipe.membres", "equipe.postes"]
    )
    chef_id = id_du_poste(chef, "Chef d'équipe")
    _, entetes = await membre_avec_poste(client, annuaire, "76 22 33 44", "Awa", chef_id)
    gerant = annuaire.creer("+22370000001", "Djibril")
    gerant_fiche = (await ajouter(client, "70 00 00 01", "gestion")).json()

    # Elle crée un poste avec ce qu'elle a, pas plus.
    vente = await creer_poste(client, "Vente", ["commandes.voir"], entetes)
    assert vente.status_code == 201
    vente_id = id_du_poste(vente, "Vente")
    trop = await creer_poste(client, "Caisse", ["commandes.voir", "paiements"], entetes)
    assert trop.status_code == 403 and "que vous n'avez pas" in trop.json()["detail"]
    elargi = await client.patch(
        f"{POSTES}/{vente_id}", json={"autorisations": ["catalogue"]}, headers=entetes
    )
    assert elargi.status_code == 403

    # Elle ajoute quelqu'un à ce poste, mais pas à la gestion complète.
    annuaire.creer("+22366445566", "Moussa")
    moussa = await client.post(
        "/api/v1/admin/equipe",
        json={"telephone": "66 44 55 66", "role": "gestion", "poste_id": vente_id},
        headers=entetes,
    )
    assert moussa.status_code == 201, moussa.text
    complet = await client.patch(
        f"/api/v1/admin/equipe/{moussa.json()['id']}", json={"poste_id": None}, headers=entetes
    )
    assert complet.status_code == 403
    # Un partenaire n'entre pas dans la gestion : elle peut l'ajouter.
    annuaire.creer("+22376112233", "Atelier Kanté")
    partenaire = await client.post(
        "/api/v1/admin/equipe",
        json={"telephone": "76 11 22 33", "role": "partenaire", "metier": "couture"},
        headers=entetes,
    )
    assert partenaire.status_code == 201

    # Le gérant a plus de droits qu'elle : elle ne le touche pas, ni son propre poste.
    retrait = await client.patch(
        f"/api/v1/admin/equipe/{gerant_fiche['id']}", json={"est_actif": False}, headers=entetes
    )
    assert retrait.status_code == 403
    assert annuaire.roles["+22370000001"] == {"boutique:admin"}
    assert (
        await client.patch(f"{POSTES}/{chef_id}", json={"nom": "Cheffe"}, headers=entetes)
    ).status_code == 409
    gerant_entetes = jeton_de(gerant.compte_id, ["boutique:admin"], "Djibril")
    renomme = await client.patch(
        f"{POSTES}/{chef_id}", json={"nom": "Cheffe d'équipe"}, headers=gerant_entetes
    )
    assert renomme.status_code == 200


async def test_supprimer_un_poste(
    app: FastAPI, client: AsyncClient, annuaire: FauxAnnuaire
) -> None:
    vente_id = id_du_poste(await creer_poste(client, "Vente", ["commandes.voir"]), "Vente")
    caisse_id = id_du_poste(await creer_poste(client, "Caisse", ["paiements"]), "Caisse")
    awa, _ = await membre_avec_poste(client, annuaire, "76 22 33 44", "Awa", vente_id)
    occupe = await client.delete(f"{POSTES}/{vente_id}", headers=GERANT)
    assert occupe.status_code == 409 and "autre poste" in occupe.json()["detail"]

    await client.patch(
        f"/api/v1/admin/equipe/{awa['id']}", json={"poste_id": caisse_id}, headers=GERANT
    )
    libre = await client.delete(f"{POSTES}/{vente_id}", headers=GERANT)
    assert libre.status_code == 200
    assert [(p["nom"], p["membres"]) for p in libre.json()["postes"]] == [("Caisse", 1)]

    async with app.state.sessions() as session:
        actions = set(
            await session.scalars(
                select(JournalAudit.action).where(JournalAudit.action.like("equipe.poste%"))
            )
        )
    assert actions == {"equipe.poste_cree", "equipe.poste_supprime"}


async def test_les_avis_partent_avec_l_anonymisation(
    app: FastAPI, client: AsyncClient, annuaire: FauxAnnuaire
) -> None:
    creee = await commander(client, [await ligne(client, "blouse-medicale-brodee", "M")])
    reference = creee["commande"]["reference"]
    await client.put(
        f"/api/v1/admin/commandes/{reference}/avis-equipe",
        json={"sens": "favorable", "commentaire": "Cliente fidèle"},
        headers=GERANT,
    )
    async with app.state.sessions() as session:
        commande_id = await session.scalar(select(Commande.id))
        assert commande_id is not None
        await anonymiser(session, [commande_id])
        await session.commit()
        assert await session.scalar(select(AvisEquipe.id)) is None
