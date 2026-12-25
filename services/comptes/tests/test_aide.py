"""« Aider une personne » : qui peut, sur qui, et ce qui reste écrit."""

from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy import select

from comptes.models import JournalAudit, Utilisateur

from .conftest import MOT_DE_PASSE, entete, inscrire
from .test_mot_de_passe import reinitialiser

RECONNU = {"reconnu": "rappel"}


async def equipe(
    app: FastAPI, jetons: dict[str, Any], *roles: str, code: bool = True
) -> dict[str, str]:
    """En-tête d'une personne de l'équipe, session ouverte (ou non) avec le second code."""
    async with app.state.sessions() as session:
        compte = await session.get(Utilisateur, UUID(jetons["utilisateur"]["id"]))
        compte.roles = list(roles)
        await session.commit()
        jeton = app.state.signataire.emettre(compte, second_facteur=code)
    return {"Authorization": f"Bearer {jeton}"}


async def geste(
    client: AsyncClient, entetes: dict[str, str], compte: dict[str, Any], quoi: str, **corps: Any
) -> Response:
    identifiant = compte["utilisateur"]["id"]
    return await client.post(
        f"/api/v1/aide-comptes/{identifiant}/{quoi}", json={**RECONNU, **corps}, headers=entetes
    )


async def test_seulement_l_equipe_avec_second_code(app: FastAPI, client: AsyncClient) -> None:
    aidante = await inscrire(client, "76 00 00 01", "Aidante")
    corps = {"telephone": "76 00 00 01"}
    chemin = "/api/v1/aide-comptes/recherche"
    assert (await client.post(chemin, json=corps)).status_code == 401
    refus = await client.post(chemin, json=corps, headers=entete(aidante))
    assert refus.status_code == 403
    sans_code = await equipe(app, aidante, "comptes:aide", code=False)
    refus = await client.post(chemin, json=corps, headers=sans_code)
    assert refus.json()["detail"]["code"] == "second_facteur_exige"
    autre_role = await equipe(app, aidante, "annuaire:admin")
    assert (await client.post(chemin, json=corps, headers=autre_role)).status_code == 403


async def test_aider_une_personne_bloquee(app: FastAPI, client: AsyncClient) -> None:
    personne = await inscrire(client)
    aidante = await equipe(app, await inscrire(client, "76 00 00 01", "Aidante"), "comptes:aide")
    faux = {"telephone": "76 12 34 56", "mot_de_passe": "faux"}
    for _ in range(5):
        await client.post("/api/v1/auth/connexion", json=faux)

    chemin = "/api/v1/aide-comptes/recherche"
    inconnu = await client.post(chemin, json={"telephone": "76 99 99 99"}, headers=aidante)
    assert inconnu.status_code == 404
    fiche = (await client.post(chemin, json={"telephone": "76 12 34 56"}, headers=aidante)).json()
    assert fiche["bloque_jusqua"] and fiche["modifiable"] and not fiche["equipe"]
    debloque = await geste(client, aidante, personne, "deblocage")
    assert debloque.json()["bloque_jusqua"] is None

    sans_preuve = await client.post(
        f"/api/v1/aide-comptes/{personne['utilisateur']['id']}/code-de-secours",
        json={}, headers=aidante,
    )  # fmt: skip
    assert sans_preuve.status_code == 422
    secours = (await geste(client, aidante, personne, "code-de-secours")).json()
    assert secours["minutes"] == 30
    assert (await reinitialiser(client, secours["code"])).status_code == 200
    assert (await geste(client, aidante, personne, "retrait-second-code")).status_code == 409


async def test_retirer_le_second_code_et_changer_le_numero(
    app: FastAPI, client: AsyncClient
) -> None:
    personne = await inscrire(client)
    aidante = await equipe(app, await inscrire(client, "76 00 00 01", "Aidante"), "comptes:aide")
    preparation = await client.post(
        "/api/v1/auth/second-facteur/preparation",
        json={"mot_de_passe": MOT_DE_PASSE},
        headers=entete(personne),
    )
    assert preparation.status_code == 200
    assert (await geste(client, aidante, personne, "retrait-second-code")).status_code == 200

    pris = await geste(client, aidante, personne, "numero", telephone="76 00 00 01")
    assert pris.status_code == 409
    fait = await geste(client, aidante, personne, "numero", telephone="70 00 00 09")
    assert (fait.json()["telephone"], fait.json()["numero_confirme"]) == ("+22370000009", False)
    brut = {"jeton_rafraichissement": personne["jeton_rafraichissement"]}
    client.cookies.clear()
    assert (await client.post("/api/v1/auth/rafraichir", json=brut)).status_code == 401
    async with app.state.sessions() as session:
        traces = list(
            await session.scalars(
                select(JournalAudit).where(JournalAudit.action.startswith("aide."))
            )
        )
    assert {t.action for t in traces} == {"aide.second_code_retire", "aide.numero_change"}
    assert all(t.details["reconnu"] == "rappel" for t in traces)


@pytest.mark.parametrize("quoi", ["code-de-secours", "retrait-second-code", "deblocage", "numero"])
async def test_ni_soi_ni_l_equipe(app: FastAPI, client: AsyncClient, quoi: str) -> None:
    aidante = await inscrire(client, "76 00 00 01", "Aidante")
    patronne = await inscrire(client, "76 00 00 02", "Patronne")
    admin = await equipe(app, patronne, "admin")
    entetes = await equipe(app, aidante, "comptes:aide")
    numero = {"telephone": "70 00 00 09"} if quoi == "numero" else {}
    assert (await geste(client, entetes, aidante, quoi, **numero)).status_code == 409
    assert (await geste(client, entetes, patronne, quoi, **numero)).status_code == 403
    par_admin = await geste(client, admin, aidante, quoi, **numero)
    assert par_admin.status_code == (409 if quoi == "retrait-second-code" else 200)


async def test_le_journal_pour_l_administrateur(app: FastAPI, client: AsyncClient) -> None:
    personne = await inscrire(client)
    entetes = await equipe(app, await inscrire(client, "76 00 00 01", "Aidante"), "comptes:aide")
    admin = await equipe(app, await inscrire(client, "76 00 00 02", "Patronne"), "admin")
    await geste(client, entetes, personne, "deblocage")
    chemin = "/api/v1/aide-comptes/journal"
    assert (await client.get(chemin, headers=entetes)).status_code == 403
    [ligne] = (await client.get(chemin, headers=admin)).json()
    assert (ligne["par"], ligne["pour"], ligne["action"]) == ("Aidante", "Awa Traoré", "debloque")
