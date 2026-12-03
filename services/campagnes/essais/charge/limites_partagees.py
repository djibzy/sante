"""Les limites de débit tiennent avec plusieurs processus et après un redémarrage.

Le service Comptes tourne avec plusieurs processus (`lancer.sh limites`). Depuis une seule
adresse, plus d'essais de connexion que la limite (200 par 10 minutes) partent au même instant,
sur des comptes inconnus : exactement 200 doivent être examinés (réponse 401), les autres
refusés par la limite (429). Avec des limites gardées dans chaque processus, chacun en aurait
laissé passer 200. Puis, une fois le service redémarré (`apres-redemarrage`), un essai de plus
depuis la même adresse doit encore être refusé.

Lancé par `lancer.sh limites` sur une base jetable ; jamais sur une base réelle.

    CHARGE_API_COMPTES=http://localhost:8014/api/v1 \\
        uv run python services/campagnes/essais/charge/limites_partagees.py [essais]
    CHARGE_API_COMPTES=… uv run python …/limites_partagees.py apres-redemarrage

Sort en erreur si le compte n'est pas exact.
"""

import asyncio
import os
import sys
import time
from collections import Counter

import httpx

API = os.environ.get("CHARGE_API_COMPTES", "http://localhost:8011/api/v1")
LIMITE = 200  # services/comptes/src/comptes/routes/auth.py, limite « connexion »
ADRESSE = "41.73.200.9"


async def essais(client: httpx.AsyncClient, nombre: int, decalage: int) -> Counter[int]:
    async def essai(i: int) -> int:
        reponse = await client.post(
            f"{API}/auth/connexion",
            json={"telephone": f"+2237099{(decalage + i) % 10_000:04d}", "mot_de_passe": "x" * 12},
            headers={"X-Forwarded-For": ADRESSE},
        )
        return reponse.status_code

    return Counter(await asyncio.gather(*(essai(i) for i in range(nombre))))


async def main() -> int:
    apres_redemarrage = len(sys.argv) > 1 and sys.argv[1] == "apres-redemarrage"
    nombre = 1 if apres_redemarrage else int(sys.argv[1]) if len(sys.argv) > 1 else 260
    limites = httpx.Limits(max_connections=500, max_keepalive_connections=500)
    async with httpx.AsyncClient(timeout=300, limits=limites) as client:
        debut = time.perf_counter()
        codes = await essais(client, nombre, 5000 if apres_redemarrage else 0)
        duree = time.perf_counter() - debut
    if apres_redemarrage:
        print(f"Après le redémarrage, un essai de plus depuis la même adresse : {dict(codes)}")
        attendu: Counter[int] = Counter({429: 1})
    else:
        print(
            f"{nombre} essais de connexion au même instant depuis une même adresse, sur "
            f"plusieurs processus ({duree:.1f} s) : {dict(codes)}"
        )
        attendu = Counter({401: min(nombre, LIMITE), 429: max(0, nombre - LIMITE)})
    if codes != attendu:
        print(f"✗ Attendu {dict(attendu)}.")
        return 1
    print("✓ La limite est commune aux processus." if not apres_redemarrage else "✓ Elle tient.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
