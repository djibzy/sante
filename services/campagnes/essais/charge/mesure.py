"""Essai de charge de Campagnes : temps de réponse des écrans au volume visé, poids des pages,
puis pointes (des bénévoles choisissent une publication au même instant, déclarent leur relevé au
même instant, ou arrivent étalés sur trente secondes).

Lancé par `lancer.sh` sur une base jetable semée par `semis.sql` ; jamais sur une base réelle.
Les jetons sont signés par une clé jetable (`cles.py`), à la place du service Comptes.

    CHARGE_API=http://localhost:8014/api/v1 CHARGE_CLE_PRIVEE=/chemin/privee.pem \\
        uv run python services/campagnes/essais/charge/mesure.py [bénévoles en pointe]

Sort en erreur si une réponse « 5xx » paraît : un essai de charge ne doit jamais en produire.
"""

import asyncio
import gzip
import os
import statistics
import sys
import time
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

API = os.environ.get("CHARGE_API", "http://localhost:8014/api/v1")


def cle_de_l_essai() -> Ed25519PrivateKey:
    cle = serialization.load_pem_private_key(
        Path(os.environ["CHARGE_CLE_PRIVEE"]).read_bytes(), password=None
    )
    if not isinstance(cle, Ed25519PrivateKey):
        sys.exit("CHARGE_CLE_PRIVEE doit être une clé Ed25519 (voir cles.py)")
    return cle


CLE = cle_de_l_essai()
REFERENCE = "CA-101"  # la campagne du semis
PREMIER_BENEVOLE = 1000  # le bénévole n° i est le compte 1000 + i (voir semis.sql)
erreurs_serveur = 0


def jeton(compte: int, roles: list[str] | None = None) -> dict[str, str]:
    maintenant = datetime.now(UTC)
    valeur = jwt.encode(
        {
            "iss": "comptes",
            "aud": "sante",
            "sub": str(UUID(int=compte)),
            "iat": maintenant,
            "exp": maintenant + timedelta(minutes=15),
            "name": f"Compte {compte}",
            "phone_number": f"+2237{compte:07d}",
            "lang": "fr",
            "roles": roles or [],
            "amr": ["pwd"],
        },
        CLE,
        algorithm="EdDSA",
    )
    return {"Authorization": f"Bearer {valeur}"}


PROPRIETAIRE = jeton(1, ["campagnes:proprietaire"])


def compter(code: int) -> int:
    global erreurs_serveur
    if code >= 500:
        erreurs_serveur += 1
    return code


async def chrono(
    client: httpx.AsyncClient, nom: str, chemin: str, entetes: dict[str, str], fois: int = 15
) -> None:
    temps, reponse = [], None
    for _ in range(fois):
        debut = time.perf_counter()
        reponse = await client.get(f"{API}{chemin}", headers=entetes)
        temps.append((time.perf_counter() - debut) * 1000)
        compter(reponse.status_code)
    assert reponse is not None
    brut = len(reponse.content)
    print(
        f"  {nom:<44} {reponse.status_code}  médiane {statistics.median(temps):5.0f} ms   "
        f"pire {max(temps):5.0f} ms   {brut / 1024:6.1f} Ko "
        f"({len(gzip.compress(reponse.content, 6)) / 1024:.1f} compressés)"
    )


async def ecrans(client: httpx.AsyncClient) -> None:
    benevole = jeton(PREMIER_BENEVOLE + 17)
    campagne = f"/campagnes/{REFERENCE}"
    releves = f"{campagne}/digital/releves"
    print("Écrans, un appel à la fois")
    for nom, chemin, entetes in (
        ("Bénévole : mon contexte", "/moi", benevole),
        ("Bénévole : mes missions", "/espace-benevole", benevole),
        ("Bénévole : missions digitales", "/espace-benevole/digital", benevole),
        ("Bénévole : mes engagements", "/espace-benevole/engagements", benevole),
        ("Pilotage : synthèse digitale", f"{campagne}/digital", PROPRIETAIRE),
        ("Pilotage : bilan", f"{campagne}/bilan", PROPRIETAIRE),
        ("Pilotage : à traiter aujourd'hui", f"{campagne}/pilotage", PROPRIETAIRE),
        ("Pilotage : indicateurs par semaine", f"{campagne}/indicateurs", PROPRIETAIRE),
        ("Pilotage : relevés à relire (page)", f"{releves}?statut=soumis", PROPRIETAIRE),
        ("Coordination : missions (page)", f"{campagne}/affectations", PROPRIETAIRE),
        ("Coordination : missions, recherche", f"{campagne}/affectations?q=nom99", PROPRIETAIRE),
        ("Coordination : annuaire (page)", "/profils", PROPRIETAIRE),
        ("Coordination : annuaire, recherche", "/profils?q=zone%207", PROPRIETAIRE),
        ("Accès donnés (page)", "/admin/membres", PROPRIETAIRE),
        ("Journal d'audit (page)", "/journal", PROPRIETAIRE),
    ):  # fmt: skip
        await chrono(client, nom, chemin, entetes)


def resume(nom: str, temps: list[float], duree: float, codes: Counter[Any], requetes: int) -> None:
    temps = sorted(temps)
    centile = temps[max(int(len(temps) * 0.95) - 1, 0)]
    print(
        f"{nom}\n  {duree:5.1f} s, {requetes / duree:4.0f} requêtes/s ; par bénévole : médiane "
        f"{statistics.median(temps):5.0f} ms, 95e centile {centile:5.0f} ms, pire "
        f"{temps[-1]:5.0f} ms ; réponses {dict(codes)}"
    )


async def pointes(client: httpx.AsyncClient, nombre: int) -> None:
    synthese = await client.get(f"{API}/campagnes/{REFERENCE}/digital", headers=PROPRIETAIRE)
    aujourd_hui = datetime.now(UTC).date().isoformat()
    plan = next(p for p in synthese.json()["plans"] if p["jour"] == aujourd_hui)
    offres = plan["offres"]

    async def choisit(i: int, attente: float = 0.0) -> tuple[tuple[int, int], float, Any]:
        await asyncio.sleep(attente)
        entetes = jeton(PREMIER_BENEVOLE + i)
        debut = time.perf_counter()
        page = await client.get(f"{API}/espace-benevole/digital", headers=entetes)
        choix = await client.post(
            f"{API}/espace-benevole/digital/choix",
            headers=entetes,
            json={"plan_id": plan["id"], "offres": [offres[i % len(offres)]["id"]]},
        )
        codes = (compter(page.status_code), compter(choix.status_code))
        return codes, (time.perf_counter() - debut) * 1000, choix

    async def vague(nom: str, indices: range, etalement: float = 0.0) -> list[Any]:
        debut = time.perf_counter()
        resultats = await asyncio.gather(
            *(choisit(i, etalement * rang / len(indices)) for rang, i in enumerate(indices))
        )
        resume(
            nom,
            [temps for _, temps, _ in resultats],
            time.perf_counter() - debut,
            Counter(codes for codes, _, _ in resultats),
            2 * len(indices),
        )
        return resultats

    print()
    resultats = await vague(
        f"{nombre} bénévoles ouvrent leur page et choisissent au même instant",
        range(1, nombre + 1),
    )
    # La réponse au choix donne l'identifiant de la mission créée ; l'offre choisie dit le reste.
    missions = {
        i: reponse.json()["missions"][0]
        for i, (codes, _, reponse) in enumerate(resultats, start=1)
        if codes[1] == 201 and reponse.json()["missions"]
    }
    maintenant = datetime.now(UTC)

    async def declare(i: int, mission: str) -> tuple[int, float]:
        offre = offres[i % len(offres)]
        corps = {
            "affectation_id": mission,
            "publie_le": f"{aujourd_hui}T00:00:00Z",
            "observe_le": maintenant.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "lien_publication": "",
            "mesures": {"vues": 5 + i},
            "revision_attendue": 0,
        }
        if offre["lien_possible"]:
            site = "facebook.com" if offre["reseau"] == "facebook" else "tiktok.com/@a/video"
            corps["lien_publication"] = f"https://www.{site}/charge{i}{int(time.time())}"
        debut = time.perf_counter()
        reponse = await client.post(
            f"{API}/espace-benevole/digital/releves",
            headers=jeton(PREMIER_BENEVOLE + i),
            json=corps,
        )
        return compter(reponse.status_code), (time.perf_counter() - debut) * 1000

    debut = time.perf_counter()
    declares = await asyncio.gather(*(declare(i, m) for i, m in missions.items()))
    resume(
        f"{len(missions)} relevés déclarés au même instant",
        [temps for _, temps in declares],
        time.perf_counter() - debut,
        Counter(code for code, _ in declares),
        len(missions),
    )
    await vague(
        f"{nombre} autres bénévoles arrivent étalés sur 30 secondes",
        range(nombre + 1, 2 * nombre + 1),
        30.0,
    )


async def main() -> int:
    nombre = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    # Les connexions au repos sont lâchées avant que le service ne les ferme (5 secondes) :
    # sans cela, une vague peut reprendre une connexion que le service est en train de fermer.
    limites = httpx.Limits(max_connections=500, max_keepalive_connections=500, keepalive_expiry=2)
    async with httpx.AsyncClient(timeout=120, limits=limites) as client:
        await ecrans(client)
        await pointes(client, nombre)
        print("\nAprès les pointes")
        await chrono(
            client,
            "Pilotage : synthèse digitale",
            f"/campagnes/{REFERENCE}/digital",
            PROPRIETAIRE,
            fois=5,
        )
    if erreurs_serveur:
        print(f"\n✗ {erreurs_serveur} réponse(s) en erreur du serveur (5xx)")
    return 1 if erreurs_serveur else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
