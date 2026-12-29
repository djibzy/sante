"""Une annonce préparée sans le droit de publier seul attend la direction."""

from typing import Any
from uuid import uuid4

from httpx import AsyncClient

from .aides import GESTION, annonce, demander, envoyer, lire, ouvrir, verifiee
from .conftest import jeton
from .test_catalogue import publier

DIRECTION = jeton(["admin"], nom="Djibril")
AWA_ID = uuid4()
AWA = jeton(["professionnels:admin"], nom="Awa", publie=[], compte=AWA_ID)


async def attente(client: AsyncClient) -> list[dict[str, Any]]:
    lignes: list[dict[str, Any]] = (await lire(client, "/accords", DIRECTION))["a_approuver"]
    return lignes


async def accepter(client: AsyncClient, demande: dict[str, Any]) -> None:
    corps = {"accepte": True, "version": demande["version"]}
    await envoyer(client, f"/accords/{demande['id']}/decision", corps, DIRECTION)


async def etat(client: AsyncClient, titre: str = "Infirmière de nuit") -> dict[str, Any]:
    lignes = await lire(client, "/equipe/annonces", GESTION)
    trouvee: dict[str, Any] = next(a for a in lignes if a["titre"] == titre)
    return trouvee


async def test_annonce_puis_correction(client: AsyncClient) -> None:
    refus = await envoyer(client, "/equipe/annonces", annonce(), AWA, 403)
    assert refus["detail"]["code"] == "accord_demande"
    assert (await etat(client))["statut"] == "proposee"
    (demande,) = await attente(client)
    assert demande["auteur_id"] == str(AWA_ID)
    # Déjà dans « à approuver » : elle ne compte pas une seconde fois dans « à relire ».
    assert (await lire(client, "/accords", DIRECTION))["files"] == []
    await accepter(client, demande)
    en_ligne = await etat(client)
    assert en_ligne["statut"] == "publiee"

    chemin = f"/equipe/annonces/{en_ligne['id']}"
    corrigee = annonce(titre="Infirmier de nuit")
    await envoyer(client, chemin, corrigee, AWA, 403, "PUT")
    assert (await etat(client))["statut"] == "publiee"  # l'ancien texte reste en ligne
    (demande,) = await attente(client)
    assert {"nom": "Titre", "valeur": "Infirmier de nuit", "avant": "Infirmière de nuit"} in (
        demande["lignes"]
    )
    await accepter(client, demande)
    assert (await etat(client, "Infirmier de nuit"))["statut"] == "publiee"


async def test_mise_en_avant(client: AsyncClient) -> None:
    creee = await publier(client)
    chemin = f"/equipe/annonces/{creee['id']}/mise-en-avant"
    await envoyer(client, chemin, {"jusqu_au": "2027-01-15"}, AWA, 403)
    assert (await etat(client, "Soins des plaies"))["mise_en_avant_jusqu_au"] is None
    (demande,) = await attente(client)
    assert demande["lignes"] == [{"nom": "En tête jusqu'au", "valeur": "15/01/2027", "avant": None}]
    await accepter(client, demande)
    assert (await etat(client, "Soins des plaies"))["mise_en_avant_jusqu_au"] == "2027-01-15"


async def test_le_tableau_ne_dit_rien_d_un_diplome(client: AsyncClient) -> None:
    await ouvrir(client)
    await verifiee(client)
    assert (await demander(client, jeton(nom="Fatou Sidibé"))).status_code == 201
    lu = await lire(client, "/accords", DIRECTION)
    assert lu["files"] == [{"nom": "Diplômes à vérifier", "nombre": 1, "chemin": "/equipe"}]
    assert "Fatou" not in str(lu)
