"""Le service Comptes en pointe : N personnes créent leur compte au même instant, puis se
connectent au même instant. D'abord chacune depuis sa propre adresse, puis toutes depuis la même
(une salle sur un seul Wi-Fi, ou l'adresse partagée d'un opérateur mobile) : les limites par
adresse doivent laisser passer une salle entière.

Lancé par `lancer.sh comptes` sur une base jetable ; jamais sur une base réelle.

    CHARGE_API_COMPTES=http://localhost:8011/api/v1 \\
        uv run python services/campagnes/essais/charge/pointe_comptes.py [personnes]

Sort en erreur si une création ou une connexion n'aboutit pas.
"""

import asyncio
import os
import statistics
import sys
import time
from collections import Counter

import httpx

API = os.environ.get("CHARGE_API_COMPTES", "http://localhost:8011/api/v1")
MOT_DE_PASSE = "essai-de-charge-2026"
GRAINE = int(time.time()) % 100_000  # des numéros neufs à chaque essai


def numero(serie: int, i: int) -> str:
    return f"+22370{serie}{(GRAINE * 7 + i) % 100_000:05d}"


def resume(nom: str, resultats: list[tuple[int, float]], duree: float) -> bool:
    temps = sorted(t for _, t in resultats)
    codes = Counter(code for code, _ in resultats)
    centile = temps[max(int(len(temps) * 0.95) - 1, 0)]
    print(
        f"{nom}\n  {duree:5.1f} s, {len(temps) / duree:4.1f} par seconde ; médiane "
        f"{statistics.median(temps):5.0f} ms, 95e centile {centile:5.0f} ms, pire "
        f"{temps[-1]:5.0f} ms ; réponses {dict(codes)}"
    )
    return all(code < 300 for code in codes)


async def main() -> int:
    personnes = int(sys.argv[1]) if len(sys.argv) > 1 else 150
    limites = httpx.Limits(max_connections=500, max_keepalive_connections=500, keepalive_expiry=2)
    tout_passe = True
    async with httpx.AsyncClient(timeout=180, limits=limites) as client:

        async def appel(chemin: str, corps: dict[str, object], adresse: str) -> tuple[int, float]:
            debut = time.perf_counter()
            reponse = await client.post(
                f"{API}{chemin}", json=corps, headers={"X-Forwarded-For": adresse}
            )
            return reponse.status_code, (time.perf_counter() - debut) * 1000

        async def vague(
            nom: str, chemin: str, corps: list[dict[str, object]], adresses: list[str]
        ) -> bool:
            debut = time.perf_counter()
            resultats = await asyncio.gather(
                *(appel(chemin, c, a) for c, a in zip(corps, adresses, strict=True))
            )
            return resume(nom, resultats, time.perf_counter() - debut)

        for serie, salle in ((1, False), (2, True)):
            adresses = [
                "41.73.100.7" if salle else f"41.73.{i // 250}.{i % 250 + 1}"
                for i in range(personnes)
            ]
            origine = "une même adresse (salle, Wi-Fi commun)" if salle else "une adresse chacune"
            comptes = [
                {
                    "telephone": numero(serie, i),
                    "nom": f"Personne {i}",
                    "mot_de_passe": MOT_DE_PASSE,
                    "accepte_conditions": True,
                }
                for i in range(personnes)
            ]
            tout_passe &= await vague(
                f"{personnes} créations de compte au même instant, {origine}",
                "/auth/inscription",
                comptes,
                adresses,
            )
            connexions = [
                {"telephone": numero(serie, i), "mot_de_passe": MOT_DE_PASSE}
                for i in range(personnes)
            ]
            tout_passe &= await vague(
                f"{personnes} connexions au même instant, {origine}",
                "/auth/connexion",
                connexions,
                adresses,
            )
    if not tout_passe:
        print("\n✗ Des créations ou des connexions n'ont pas abouti.")
    return 0 if tout_passe else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
