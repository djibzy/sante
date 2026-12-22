"""Raccourcis : une fiche, un centre en ligne. Tous les centres sont fictifs."""

from typing import Any

from httpx import AsyncClient

from .conftest import jeton

GESTION = jeton(["annuaire:admin"], nom="Gestion")
VERIFICATRICE = jeton(["annuaire:verificateur"], nom="Awa Traoré")
POINTS = ["nom", "type", "telephone", "lieu", "horaires", "services"]
JOUR = {"ouvre": "08:00", "ferme": "16:00"}
SEMAINE = [JOUR] * 5 + [None, None]


def fiche(**autres: Any) -> dict[str, Any]:
    return {
        "nom": "CSCom d'essai",
        "type": "cscom",
        "commune": "commune-4",
        "quartier": "Quartier d'essai",
        "repere": "Face à la mairie",
        "telephone": "20 22 00 01",
        "horaires": SEMAINE,
        "services": ["maternite", "consultation"],
        **autres,
    }


async def appeler(
    client: AsyncClient,
    methode: str,
    chemin: str,
    corps: dict[str, Any] | None = None,
    entetes: dict[str, str] | None = None,
    attendu: int = 200,
) -> Any:
    reponse = await client.request(methode, f"/api/v1{chemin}", json=corps, headers=entetes)
    assert reponse.status_code == attendu, reponse.text
    return reponse.json() if reponse.content else None


async def ajouter(client: AsyncClient, **autres: Any) -> dict[str, Any]:
    cree: dict[str, Any] = await appeler(
        client, "POST", "/equipe/centres", fiche(**autres), VERIFICATRICE, 201
    )
    return cree


async def verifier(
    client: AsyncClient,
    centre_id: str,
    attendu: int = 200,
    confirmes: list[str] = POINTS,
    **autres: Any,
) -> Any:
    corps = {"fiche": fiche(**autres), "mode": "telephone", "confirmes": confirmes}
    chemin = f"/equipe/centres/{centre_id}/verification"
    return await appeler(client, "POST", chemin, corps, VERIFICATRICE, attendu)


async def en_ligne(client: AsyncClient, **autres: Any) -> str:
    cree = await ajouter(client, **autres)
    await verifier(client, cree["id"], **autres)
    return str(cree["id"])


async def chercher(client: AsyncClient, **filtres: Any) -> list[str]:
    """Les noms trouvés par le public, sans compte."""
    reponse = await client.get("/api/v1/centres", params=filtres)
    assert reponse.status_code == 200, reponse.text
    page = reponse.json()
    assert page["total"] == len(page["elements"])
    return [c["nom"] for c in page["elements"]]
