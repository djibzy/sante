"""Équipe et partenaires : la gestion ajoute une personne par son numéro (le rôle est donné à
son compte par le service Comptes), change son rôle, la retire, et lui confie une commande."""

from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from boutique.equipe.annuaire import AnnuaireIndisponible, CompteEquipe, SansCompte
from boutique.models import JournalAudit

from .aides import commander, ligne
from .conftest import jeton

GERANT = jeton(["boutique:admin"], nom="Djibril")


class FauxAnnuaire:
    """Joue le service Comptes : des comptes par numéro, leurs rôles."""

    def __init__(self) -> None:
        self.comptes: dict[str, CompteEquipe] = {}
        self.roles: dict[str, set[str]] = {}
        self.panne = False

    def creer(self, telephone: str, nom: str) -> CompteEquipe:
        compte = CompteEquipe(uuid4(), nom, telephone)
        self.comptes[telephone] = compte
        self.roles[telephone] = set()
        return compte

    async def changer_role(
        self, telephone: str, role: str, *, retirer: bool, demande_par: UUID
    ) -> CompteEquipe:
        if self.panne:
            raise AnnuaireIndisponible("panne")
        numero = "+223" + telephone.replace(" ", "")[-8:]
        if numero not in self.comptes:
            raise SansCompte("Aucun compte à ce numéro : la personne crée d'abord son compte")
        if retirer:
            self.roles[numero].discard(role)
        else:
            self.roles[numero].add(role)
        return self.comptes[numero]


@pytest.fixture
def annuaire(app: FastAPI) -> FauxAnnuaire:
    faux = FauxAnnuaire()
    app.state.annuaire = faux
    return faux


async def ajouter(client: AsyncClient, telephone: str, role: str, **autres: Any) -> Any:
    reponse = await client.post(
        "/api/v1/admin/equipe",
        json={"telephone": telephone, "role": role, **autres},
        headers=GERANT,
    )
    return reponse


async def test_ajouter_changer_retirer(
    app: FastAPI, client: AsyncClient, annuaire: FauxAnnuaire
) -> None:
    sans = await ajouter(client, "76 11 22 33", "partenaire", metier="couture")
    assert sans.status_code == 404 and "crée d'abord son compte" in sans.json()["detail"]

    annuaire.creer("+22376112233", "Atelier Kanté")
    annuaire.creer("+22366445566", "Moussa Diallo")
    couture = await ajouter(client, "76 11 22 33", "partenaire", metier="couture")
    assert couture.status_code == 201, couture.text
    assert {k: couture.json()[k] for k in ("nom", "role_libelle", "metier_libelle")} == {
        "nom": "Atelier Kanté",
        "role_libelle": "Partenaire",
        "metier_libelle": "Atelier de couture",
    }
    assert annuaire.roles["+22376112233"] == {"boutique:partenaire"}
    gestion = (await ajouter(client, "66 44 55 66", "gestion", metier="couture")).json()
    assert gestion["metier"] is None  # le métier ne concerne que les partenaires
    assert annuaire.roles["+22366445566"] == {"boutique:admin"}

    # Changer de rôle : l'ancien est retiré du compte.
    modifie = await client.patch(
        f"/api/v1/admin/equipe/{gestion['id']}", json={"role": "atelier"}, headers=GERANT
    )
    assert modifie.json()["role"] == "atelier"
    assert annuaire.roles["+22366445566"] == {"boutique:atelier"}
    # Retirer : le compte perd son rôle, la personne reste dans la liste, inactive.
    retire = await client.patch(
        f"/api/v1/admin/equipe/{gestion['id']}", json={"est_actif": False}, headers=GERANT
    )
    assert retire.json()["est_actif"] is False
    assert annuaire.roles["+22366445566"] == set()
    # Ajoutée de nouveau : la même fiche revient.
    revenu = (await ajouter(client, "66 44 55 66", "gestion")).json()
    assert revenu["id"] == gestion["id"] and revenu["est_actif"] is True

    liste = (await client.get("/api/v1/admin/equipe", headers=GERANT)).json()
    assert liste["reliee"] is True
    assert [m["nom"] for m in liste["membres"]] == ["Atelier Kanté", "Moussa Diallo"]

    async with app.state.sessions() as session:
        actions = list(
            await session.scalars(
                select(JournalAudit.action)
                .where(JournalAudit.action.like("equipe.%"))
                .order_by(JournalAudit.cree_le)
            )
        )
    assert actions == [
        "equipe.ajout",
        "equipe.ajout",
        "equipe.modification",
        "equipe.modification",
        "equipe.ajout",
    ]


async def test_droits_et_service_absent(
    app: FastAPI, client: AsyncClient, annuaire: FauxAnnuaire
) -> None:
    for entetes in (jeton(["boutique:atelier"]), jeton(["boutique:partenaire"]), jeton()):
        assert (await client.get("/api/v1/admin/equipe", headers=entetes)).status_code == 403
        reponse = await client.post(
            "/api/v1/admin/equipe",
            json={"telephone": "76 11 22 33", "role": "gestion"},
            headers=entetes,
        )
        assert reponse.status_code == 403

    annuaire.creer("+22376112233", "Atelier Kanté")
    annuaire.panne = True
    assert (await ajouter(client, "76 11 22 33", "partenaire")).status_code == 503
    app.state.annuaire = None
    assert (await client.get("/api/v1/admin/equipe", headers=GERANT)).json()["reliee"] is False
    absent = await ajouter(client, "76 11 22 33", "partenaire")
    assert absent.status_code == 503 and "ligne de commande" in absent.json()["detail"]


async def test_on_ne_retire_pas_ses_propres_droits(
    app: FastAPI, client: AsyncClient, annuaire: FauxAnnuaire
) -> None:
    compte = annuaire.creer("+22370000001", "Djibril")
    moi = (await ajouter(client, "70 00 00 01", "gestion")).json()
    entetes = jeton_de(compte.compte_id, ["boutique:admin"], "Djibril")
    for changement in ({"est_actif": False}, {"role": "partenaire"}):
        reponse = await client.patch(
            f"/api/v1/admin/equipe/{moi['id']}", json=changement, headers=entetes
        )
        assert reponse.status_code == 409
    assert annuaire.roles["+22370000001"] == {"boutique:admin"}


async def test_confier_une_commande(
    app: FastAPI, client: AsyncClient, annuaire: FauxAnnuaire
) -> None:
    annuaire.creer("+22376112233", "Atelier Kanté")
    couture = (await ajouter(client, "76 11 22 33", "partenaire", metier="couture")).json()
    creee = await commander(client, [await ligne(client, "blouse-medicale-brodee", "M")])
    reference = creee["commande"]["reference"]
    adresse = f"/api/v1/admin/commandes/{reference}/confiee"

    assert (
        await client.put(adresse, json={"membre_id": couture["id"]}, headers=jeton())
    ).status_code == 403
    vue = await client.put(adresse, json={"membre_id": couture["id"]}, headers=GERANT)
    assert vue.status_code == 200, vue.text
    assert vue.json()["confiee_a"] == {
        "id": couture["id"],
        "nom": "Atelier Kanté",
        "libelle": "Atelier de couture",
    }
    notes = [e["note"] for e in vue.json()["historique_complet"]]
    assert "Confiée à Atelier Kanté (atelier de couture)" in notes
    assert all(e["note"] != notes[-1] for e in vue.json()["historique"])  # pas pour le client

    liste = (await client.get("/api/v1/admin/equipe", headers=GERANT)).json()
    assert liste["membres"][0]["commandes_confiees"] == 1

    # Une personne retirée de l'équipe ne reçoit plus de commande.
    await client.patch(
        f"/api/v1/admin/equipe/{couture['id']}", json={"est_actif": False}, headers=GERANT
    )
    refus = await client.put(adresse, json={"membre_id": couture["id"]}, headers=GERANT)
    assert refus.status_code == 422
    rendue = await client.put(adresse, json={"membre_id": None}, headers=GERANT)
    assert rendue.json()["confiee_a"] is None


def jeton_de(compte_id: UUID, roles: list[str], nom: str = "Atelier Kanté") -> dict[str, str]:
    from datetime import UTC, datetime, timedelta

    import jwt

    from .conftest import CLE

    maintenant = datetime.now(UTC)
    valeur = jwt.encode(
        {
            "iss": "comptes",
            "aud": "sante",
            "sub": str(compte_id),
            "iat": maintenant,
            "exp": maintenant + timedelta(minutes=15),
            "name": nom,
            "lang": "fr",
            "roles": roles,
            "amr": ["pwd"],
        },
        CLE,
        algorithm="EdDSA",
    )
    return {"Authorization": f"Bearer {valeur}"}


async def test_le_partenaire_ne_voit_que_ce_qu_on_lui_confie(
    app: FastAPI, client: AsyncClient, annuaire: FauxAnnuaire
) -> None:
    from .test_logos import blouse_avec_logo, jeton_logo

    kante = annuaire.creer("+22376112233", "Atelier Kanté")
    autre = annuaire.creer("+22376998877", "Imprimerie Sidibé")
    couture = (await ajouter(client, "76 11 22 33", "partenaire", metier="couture")).json()
    await ajouter(client, "76 99 88 77", "partenaire", metier="impression")
    kante_entetes = jeton_de(kante.compte_id, ["boutique:partenaire"])
    autre_entetes = jeton_de(autre.compte_id, ["boutique:partenaire"], "Imprimerie Sidibé")

    logo = await jeton_logo(client)
    confiee = await commander(
        client,
        [await blouse_avec_logo(client, logo)],
        nom="Clinique Kabala",
        telephone="76 55 44 33",
    )
    reference = confiee["commande"]["reference"]
    await commander(client, [await ligne(client, "blouse-medicale-brodee", "L")])  # pas à lui
    await client.post(
        f"/api/v1/admin/commandes/{reference}/statut", json={"statut": "confirmee"}, headers=GERANT
    )
    assert (await client.get("/api/v1/partenaire/commandes", headers=kante_entetes)).json() == []
    await client.put(
        f"/api/v1/admin/commandes/{reference}/confiee",
        json={"membre_id": couture["id"]},
        headers=GERANT,
    )

    vues = (await client.get("/api/v1/partenaire/commandes", headers=kante_entetes)).json()
    assert [v["reference"] for v in vues] == [reference]
    vue = vues[0]
    assert vue["client"] == "Clinique Kabala"
    assert "76 55 44 33" not in str(vue) and "+22376554433" not in str(vue)
    assert "telephone" not in vue and "total" not in vue and "adresse" not in vue
    assert vue["lignes"][0]["logo"] == "dos" and vue["lignes"][0]["quantite"] == 1
    assert [o["etat"] for o in vue["ordres"]] == ["a_faire"]

    image = f"/api/v1/partenaire/commandes/{reference}/lignes/{vue['lignes'][0]['id']}/logo"
    assert (await client.get(image, headers=kante_entetes)).status_code == 200
    assert (await client.get(image, headers=autre_entetes)).status_code == 404

    # Il fait avancer sa pièce ; l'autre partenaire, non.
    ordre = vue["ordres"][0]["id"]
    chemin = f"/api/v1/partenaire/ordres/{ordre}/etat"
    assert (
        await client.post(chemin, json={"etat": "en_cours"}, headers=autre_entetes)
    ).status_code == 404
    avance = await client.post(chemin, json={"etat": "en_cours"}, headers=kante_entetes)
    assert avance.status_code == 200, avance.text
    assert avance.json()["etat"] == "en_cours"
    # Le reste de la boutique lui est fermé.
    for adresse in ("/api/v1/admin/commandes", "/api/v1/atelier/ordres", "/api/v1/admin/equipe"):
        assert (await client.get(adresse, headers=kante_entetes)).status_code == 403
    # Accès retiré par la gestion : plus rien, même avec un jeton encore valide.
    await client.patch(
        f"/api/v1/admin/equipe/{couture['id']}", json={"est_actif": False}, headers=GERANT
    )
    ferme = await client.get("/api/v1/partenaire/commandes", headers=kante_entetes)
    assert ferme.status_code == 403
