"""Le catalogue public des formations : ce qui y entre, ce qu'il tait, et l'état tiré des dates."""

from typing import Any

import pytest
from httpx import AsyncClient

from .aides import GESTION, annonce, envoyer, lire, ouvrir, verifiee
from .conftest import Horloge


def formation(**autres: Any) -> dict[str, Any]:
    """L'horloge des tests part du 11 janvier 2027."""
    return annonce(
        **{
            "type": "formation", "titre": "Soins des plaies", "contrat": "", "publique": True,
            "theme": "soins", "ville": "Bamako", "cout_fcfa": 15000, "debut_le": "2027-01-25",
            "fin_le": "2027-01-27", "date_limite": "2027-01-20", **autres,
        }
    )  # fmt: skip


async def publier(client: AsyncClient, **autres: Any) -> dict[str, Any]:
    vue: dict[str, Any] = await envoyer(
        client, "/equipe/annonces", formation(**autres), GESTION, 201
    )
    return vue


async def etat(client: AsyncClient, identifiant: str) -> str:
    return str((await lire(client, f"/formations/{identifiant}", {}))["etat"])


async def test_seulement_ce_qui_est_public(client: AsyncClient, horloge: Horloge) -> None:
    await ouvrir(client)
    awa, _ = await verifiee(client)
    visible = await publier(client)
    membres = await publier(client, titre="Entre nous", publique=False)
    emploi = await envoyer(
        client, "/equipe/annonces", annonce(publique=True, theme="soins"), GESTION, 201
    )
    assert emploi["publique"] is False and emploi["theme"] == ""  # jamais un emploi
    proposee = await envoyer(client, "/annonces", formation(titre="À relire"), awa, 201)

    (seule,) = await lire(client, "/formations", {})
    assert seule["id"] == visible["id"]
    # Ni auteur, ni statut interne, ni motif.
    assert not {"auteur", "auteur_id", "motif", "statut", "publiee_le"} & seule.keys()
    for cachee in (membres, emploi, proposee):
        await lire(client, f"/formations/{cachee['id']}", {}, 404)

    await envoyer(client, f"/equipe/annonces/{proposee['id']}/publication")
    assert len(await lire(client, "/formations", {})) == 2
    await envoyer(client, f"/equipe/annonces/{visible['id']}/retrait")
    await lire(client, f"/formations/{visible['id']}", {}, 404)


async def test_etat_selon_les_dates(client: AsyncClient, horloge: Horloge) -> None:
    cours = (await publier(client))["id"]
    assert await etat(client, cours) == "ouvert"
    horloge.avancer(days=9)  # le 20, dernier jour compris
    assert await etat(client, cours) == "ouvert"
    horloge.avancer(days=1)
    assert await etat(client, cours) == "clos"
    horloge.avancer(days=4)  # le 25
    assert await etat(client, cours) == "en_cours"
    horloge.avancer(days=2)  # le 27, dernier jour compris
    assert await etat(client, cours) == "en_cours"
    horloge.avancer(days=1)
    assert await etat(client, cours) == "termine"
    horloge.avancer(days=364)
    assert await etat(client, cours) == "termine"
    horloge.avancer(days=1)
    await lire(client, f"/formations/{cours}", {}, 404)


async def test_bientot_puis_complete(client: AsyncClient, horloge: Horloge) -> None:
    await ouvrir(client)
    awa, _ = await verifiee(client)
    sans_date = {"debut_le": None, "fin_le": None, "date_limite": None}
    cours = await publier(client, inscriptions_ouvertes=False, **sans_date)
    assert await etat(client, cours["id"]) == "bientot"
    assert len(await lire(client, "/annonces?type=formation", awa)) == 1
    chemin = f"/equipe/annonces/{cours['id']}"
    await envoyer(client, chemin, formation(), methode="PUT")
    assert await etat(client, cours["id"]) == "ouvert"
    await envoyer(client, f"{chemin}/pourvue")
    assert await etat(client, cours["id"]) == "clos"
    # Une formation d'un seul jour, sans date de fin, est terminée le lendemain.
    await envoyer(client, chemin, formation(fin_le=None), methode="PUT")
    horloge.avancer(days=15)
    assert await etat(client, cours["id"]) == "termine"
    # On corrige encore une formation passée sans changer sa date limite.
    await envoyer(client, chemin, formation(description="Compte rendu à venir."), methode="PUT")


async def test_ordre(client: AsyncClient, horloge: Horloge) -> None:
    await publier(client, titre="Passée", debut_le="2027-01-04", fin_le=None)
    await publier(client, titre="Plus ancienne", debut_le="2026-12-01", fin_le=None)
    await publier(client, titre="En cours", debut_le="2027-01-10")
    await publier(client, titre="Annoncée", inscriptions_ouvertes=False)
    await publier(client, titre="Plus tard", debut_le="2027-03-01", fin_le=None)
    await publier(client, titre="Bientôt là")
    titres = [f["titre"] for f in await lire(client, "/formations", {})]
    assert titres == ["Bientôt là", "Plus tard", "Annoncée", "En cours", "Passée", "Plus ancienne"]


@pytest.mark.parametrize(
    ("autres", "mot"),
    [
        ({"theme": ""}, "thème"),
        ({"ville": ""}, "ville"),
        ({"debut_le": None, "fin_le": None}, "début"),
        ({"fin_le": "2027-01-24"}, "finir après"),
        ({"date_limite": None}, "dernier jour"),
        ({"date_limite": "2027-01-10"}, "déjà passée"),
    ],
)
async def test_saisie_incomplete(
    client: AsyncClient, horloge: Horloge, autres: dict[str, Any], mot: str
) -> None:
    refus = await envoyer(client, "/equipe/annonces", formation(**autres), GESTION, 422)
    assert mot in refus["detail"]


async def test_lien_et_theme(client: AsyncClient, horloge: Horloge) -> None:
    for autres in ({"lien": "javascript:alert(1)"}, {"lien": "http://a.ml"}, {"theme": "magie"}):
        await envoyer(client, "/equipe/annonces", formation(**autres), GESTION, 422)
    en_ligne = await publier(client, ville="", en_ligne=True, lien="https://exemple.org/cours")
    vue = await lire(client, f"/formations/{en_ligne['id']}", {})
    assert vue["en_ligne"] and vue["lien"] == "https://exemple.org/cours"
