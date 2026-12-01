"""Raccourcis des tests : comptes, demandes d'accès, campagnes, bénévoles, plans digitaux."""

from typing import Any
from uuid import UUID

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from campagnes.models import JournalAudit

from .conftest import jeton

API = "/api/v1"
PROPRIETAIRE = jeton(["campagnes:proprietaire"], "Fatoumata, propriétaire", UUID(int=1))
JOUR = "2026-12-01"  # le jour de conftest.MIDI


def numero_de(numero: int) -> str:
    """Le numéro de téléphone du compte de test n° `numero`, au format E.164."""
    return f"+2237600{numero:04d}"


def compte(numero: int, nom: str = "") -> dict[str, str]:
    """Un compte YASAL sans rôle dans son jeton : ses droits viennent de Campagnes."""
    return jeton([], nom or f"Compte {numero}", UUID(int=numero), numero_de(numero))


async def ok(reponse: Any, attendu: int = 200) -> Any:
    assert reponse.status_code == attendu, reponse.text
    return reponse.json() if reponse.content else None


async def acces_donnes(
    client: AsyncClient, entetes: dict[str, str] = PROPRIETAIRE, **filtres: Any
) -> list[dict[str, Any]]:
    """La première page des accès donnés."""
    page = await ok(await client.get(f"{API}/admin/membres", headers=entetes, params=filtres))
    resultat: list[dict[str, Any]] = page["membres"]
    return resultat


def corps_demande(
    lecture: dict[str, Any], type_: str = "benevole", nom: str = "Awa Diallo", **autres: Any
) -> dict[str, Any]:
    """Ce qu'envoie le formulaire « Ma demande », d'après la notice et la charte lues."""
    corps: dict[str, Any] = {
        "nom": nom,
        "type": type_,
        "localite": "Lafiabougou",
        "accord": True,
        "notice_version": lecture["notice"]["version"],
        "notice_empreinte": lecture["notice"]["empreinte"],
    }
    if type_ == "benevole":
        prenom, _, famille = nom.partition(" ")
        corps |= {
            "fiche": {
                "prenom": prenom,
                "nom": famille or prenom,
                "zone": "Lafiabougou",
                "disponibilites": ["matin", "week_end"],
            },
            "majeur": True,
            "charte_version": lecture["charte"]["version"],
            "charte_empreinte": lecture["charte"]["empreinte"],
        }
    return {**corps, **autres}


async def demander(
    client: AsyncClient,
    entetes: dict[str, str],
    type_: str = "benevole",
    nom: str = "Awa Diallo",
    **autres: Any,
) -> dict[str, Any]:
    lecture = await ok(await client.get(f"{API}/demande", headers=entetes))
    resultat: dict[str, Any] = await ok(
        await client.post(
            f"{API}/demande", json=corps_demande(lecture, type_, nom, **autres), headers=entetes
        )
    )
    return resultat


async def habiliter(
    client: AsyncClient,
    entetes: dict[str, str],
    role: str,
    *,
    campagnes: list[str] | None = None,
    toutes: bool = False,
    structure_id: str | None = None,
    profil_id: str | None = None,
    par: dict[str, str] = PROPRIETAIRE,
    attendu: int = 200,
    nom: str = "Awa Diallo",
) -> Any:
    """Le compte demande son espace ; le propriétaire (ou `par`) l'accepte avec ce rôle."""
    types = {"benevole": "benevole", "partenaire": "partenaire"}
    demande = await demander(client, entetes, types.get(role, "equipe"), nom)
    reponse = await client.post(
        f"{API}/admin/demandes/{demande['id']}/decision",
        headers=par,
        json={
            "action": "approuver",
            "revision_attendue": demande["revision"],
            "habilitation": {
                "role": role,
                "toutes_campagnes": toutes,
                "campagnes": campagnes or [],
                "structure_id": structure_id,
                "profil_id": profil_id,
            },
        },
    )
    return await ok(reponse, attendu)


async def campagne(client: AsyncClient, **autres: Any) -> dict[str, Any]:
    corps = {
        "nom": "Parlons VIH",
        "theme": "Prévention et dépistage",
        "mode": "mixte",
        "commune": "Bamako",
        "lieux": "Lafiabougou, Hamdallaye",
        "public": "Jeunes de 18 à 30 ans",
        "debut_le": "2026-12-01",
        "fin_le": "2026-12-31",
        "objectif": "Faire connaître les lieux de dépistage aux jeunes de la commune IV",
        "canaux": ["Facebook", "WhatsApp"],
        **autres,
    }
    resultat: dict[str, Any] = await ok(
        await client.post(f"{API}/campagnes", json=corps, headers=PROPRIETAIRE), 201
    )
    return resultat


async def activite(client: AsyncClient, reference: str, **autres: Any) -> dict[str, Any]:
    corps = {
        "titre": "Causerie au lycée",
        "jour": JOUR,
        "heure_debut": "09:00",
        "heure_fin": "11:00",
        "lieu": "Lycée de Lafiabougou",
        "responsable": "Mariam",
        "prevu": 60,
        **autres,
    }
    resultat: dict[str, Any] = await ok(
        await client.post(
            f"{API}/campagnes/{reference}/activites", json=corps, headers=PROPRIETAIRE
        ),
        201,
    )
    return resultat


async def mission(
    client: AsyncClient,
    reference: str,
    fiche: dict[str, Any],
    seance: dict[str, Any],
    **autres: Any,
) -> dict[str, Any]:
    """Une mission de terrain confiée à ce bénévole pour cette activité."""
    corps = {
        "profil_id": fiche["id"],
        "activite_id": seance["id"],
        "titre": "Accueil des participants",
        "jour": seance["jour"],
        "heure_debut": "08:30",
        "heure_fin": "11:30",
        "referent": "Mariam",
        **autres,
    }
    resultat: dict[str, Any] = await ok(
        await client.post(
            f"{API}/campagnes/{reference}/affectations", json=corps, headers=PROPRIETAIRE
        ),
        201,
    )
    return resultat


async def lancer(client: AsyncClient, ca: dict[str, Any]) -> dict[str, Any]:
    """Réunit les prérequis (une activité, les accords) puis passe la campagne « En cours »."""
    reference = ca["reference"]
    await activite(client, reference)
    ca = await ok(
        await client.put(
            f"{API}/campagnes/{reference}/validations",
            headers=PROPRIETAIRE,
            json={
                "validation_medicale": True,
                "validation_direction": True,
                "validation_structure": True,
                "relecteur_clinique": "Dr Keïta",
                "reference_validations": "Compte rendu du 28 novembre",
                "revision_attendue": ca["revision"],
            },
        )
    )
    for cycle in ("pret", "en_cours"):
        ca = await ok(
            await client.post(
                f"{API}/campagnes/{reference}/cycle",
                headers=PROPRIETAIRE,
                json={"cycle": cycle, "revision_attendue": ca["revision"]},
            )
        )
    return ca


async def nommer_editeur(client: AsyncClient, membre_id: str | None = None) -> None:
    await ok(
        await client.put(
            f"{API}/admin/editeur-annuaire", json={"membre_id": membre_id}, headers=PROPRIETAIRE
        )
    )


async def profil(
    client: AsyncClient, entetes: dict[str, str] = PROPRIETAIRE, **autres: Any
) -> dict[str, Any]:
    corps = {
        "prenom": "Awa",
        "nom": "Diallo",
        "telephone": "76 12 34 56",
        "zone": "Lafiabougou",
        "equipe": "Équipe 1",
        "disponibilites": ["matin", "week_end"],
        "role": "Animation",
        "statut_demande": "approuvee",
        **autres,
    }
    resultat: dict[str, Any] = await ok(
        await client.post(f"{API}/profils", json=corps, headers=entetes), 201
    )
    return resultat


async def benevole(
    client: AsyncClient, numero: int, references: list[str], **fiche: Any
) -> tuple[dict[str, str], dict[str, Any]]:
    """Une fiche approuvée et son compte habilité « bénévole » sur ces campagnes."""
    fiche_ = await profil(client, **fiche)
    entetes = compte(numero, f"{fiche_['prenom']} {fiche_['nom']}")
    await habiliter(client, entetes, "benevole", campagnes=references, profil_id=fiche_["id"])
    return entetes, fiche_


async def contenu_valide(client: AsyncClient, reference: str, **autres: Any) -> dict[str, Any]:
    cree = await ok(
        await client.post(
            f"{API}/campagnes/{reference}/contenus",
            headers=PROPRIETAIRE,
            json={
                "titre": "Où se faire dépister",
                "format": "Visuel",
                "canal": "Facebook",
                "texte_publication": "Le dépistage est gratuit et confidentiel. Parlons-en.",
                **autres,
            },
        ),
        201,
    )
    resultat: dict[str, Any] = await ok(
        await client.post(
            f"{API}/contenus/{cree['id']}/validation",
            headers=PROPRIETAIRE,
            json={
                "valide_direction": True,
                "valide_medical": True,
                "relecteur": "Dr Keïta",
                "reference": "Validation du 28 novembre",
                "revision_attendue": cree["revision"],
            },
        )
    )
    return resultat


def offre(contenu: dict[str, Any], reseau: str = "facebook", format_: str = "publication") -> Any:
    return {
        "titre": f"Publier sur {reseau}",
        "reseau": reseau,
        "format": format_,
        "consignes": "Publiez le visuel avec le texte validé, sans le modifier.",
        "contenu_id": contenu["id"],
        "contenu_version": contenu["version"],
    }


async def plan(
    client: AsyncClient, reference: str, offres: list[Any], attendu: int = 201, **autres: Any
) -> Any:
    corps = {"jour": JOUR, "statut": "publie", "offres": offres, **autres}
    return await ok(
        await client.post(
            f"{API}/campagnes/{reference}/digital/plans", json=corps, headers=PROPRIETAIRE
        ),
        attendu,
    )


async def journal(app: FastAPI) -> list[str]:
    async with app.state.sessions() as session:
        return list(await session.scalars(select(JournalAudit.action).order_by(JournalAudit.id)))
