"""Raccourcis : une promotion, des étudiants acceptés, une série relue et publiée."""

from typing import Any

from httpx import AsyncClient

from .conftest import jeton

GESTION = jeton(["formation:admin"], nom="Gestion")
RELECTRICE = jeton(["formation:relecteur"], nom="Dr Awa Traoré")
QUESTIONS = [
    {"enonce": "Combien de temps dure un lavage de mains ?", "choix": ["10 s", "40 s"],
     "bonnes": [1], "explication": "De 40 à 60 secondes à l'eau et au savon."},
    {"enonce": "Quels gants pour un geste stérile ?", "choix": ["Stériles", "Aucun"],
     "bonnes": [0]},
    {"enonce": "Quand se frictionner les mains ?", "choix": ["Avant", "Après", "Jamais"],
     "bonnes": [0, 1]},
]  # fmt: skip


async def envoyer(
    client: AsyncClient,
    chemin: str,
    corps: dict[str, Any] | None = None,
    entetes: dict[str, str] = GESTION,
    attendu: int = 200,
    methode: str = "POST",
) -> Any:
    reponse = await client.request(methode, f"/api/v1{chemin}", json=corps, headers=entetes)
    assert reponse.status_code == attendu, reponse.text
    return reponse.json() if reponse.content else None


async def lire(
    client: AsyncClient, chemin: str, entetes: dict[str, str], attendu: int = 200
) -> Any:
    return await envoyer(client, chemin, None, entetes, attendu, "GET")


async def regler(client: AsyncClient, **champs: str) -> Any:
    return await envoyer(client, "/equipe/reglages", champs, methode="PUT")


async def promotion(client: AsyncClient, **autres: Any) -> dict[str, Any]:
    corps = {"ecole": "INFSS Bamako", "filiere": "Soins infirmiers", "annee": 1,
             "lien_telegram": "https://t.me/+AbCdEf123", **autres}  # fmt: skip
    resultat: dict[str, Any] = await envoyer(client, "/equipe/promotions", corps, attendu=201)
    return resultat


async def demander(
    client: AsyncClient, code: str, entetes: dict[str, str], pseudonyme: str, attendu: int = 201
) -> Any:
    corps = {"code": code, "pseudonyme": pseudonyme, "accepte_notice": True}
    return await envoyer(client, "/inscriptions", corps, entetes, attendu)


async def etudiant(client: AsyncClient, promo: dict[str, Any], pseudonyme: str) -> dict[str, str]:
    entetes = jeton(nom=f"{pseudonyme} Diallo")
    demande = await demander(client, promo["code"], entetes, pseudonyme)
    await envoyer(client, f"/equipe/inscriptions/{demande['id']}/decision", {"statut": "acceptee"})
    return entetes


def saisie(**autres: Any) -> dict[str, Any]:
    return {
        "type": "quiz",
        "titre": "Hygiène des mains",
        "ouvre_le": "2027-01-11T10:00:00Z",
        "ferme_le": "2027-01-11T12:00:00Z",
        "secondes_par_question": 30,
        "questions": QUESTIONS,
        **autres,
    }


async def publiee(client: AsyncClient, promo: dict[str, Any], **autres: Any) -> str:
    serie = await envoyer(
        client, f"/equipe/promotions/{promo['id']}/series", saisie(**autres), attendu=201
    )
    await envoyer(client, f"/equipe/series/{serie['id']}/relecture", entetes=RELECTRICE)
    await envoyer(client, f"/equipe/series/{serie['id']}/publication")
    identifiant: str = serie["id"]
    return identifiant


def bonnes(question: dict[str, Any]) -> list[int]:
    trouvees: list[int] = next(q["bonnes"] for q in QUESTIONS if q["enonce"] == question["enonce"])  # type: ignore[assignment]
    return trouvees
