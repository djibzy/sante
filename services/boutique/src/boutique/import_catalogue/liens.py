"""Télécharger une photo donnée par un lien.

Le serveur va chercher une adresse écrite dans un fichier : elle ne doit jamais l'amener sur son
propre réseau (autres services, base, métadonnées de l'hébergeur). Seul https sur le port normal
est suivi, vers une adresse IP publique ; la connexion se fait à l'adresse vérifiée, et chaque
redirection repasse par les mêmes contrôles.
"""

import asyncio
import ipaddress
import re
import socket

import httpx

REDIRECTIONS_MAX = 5
DELAI = 40.0  # secondes, tout compris


class LienRefuse(ValueError):
    """Le lien ne donne pas de photo ; le message s'adresse à l'équipe."""


def lien_direct(lien: str) -> str:
    """Les liens de partage de Google Drive et Dropbox ouvrent une page : on prend le fichier."""
    drive = re.match(r"https://drive\.google\.com/(?:file/d/|open\?(?:.*&)?id=)([\w-]+)", lien)
    if drive:
        return f"https://drive.google.com/uc?export=download&id={drive[1]}"
    if re.match(r"https://(www\.)?dropbox\.com/", lien):
        return str(httpx.URL(lien).copy_remove_param("dl").copy_add_param("raw", "1"))
    return lien


async def _adresses(hote: str) -> list[str]:
    infos = await asyncio.get_running_loop().getaddrinfo(
        hote, 443, family=socket.AF_INET, type=socket.SOCK_STREAM
    )
    return [str(info[4][0]) for info in infos]


async def _adresse_publique(hote: str) -> str:
    try:
        adresses = await _adresses(hote)
    except (OSError, UnicodeError) as exc:
        raise LienRefuse("Le site de ce lien est introuvable") from exc
    if not adresses or not all(ipaddress.ip_address(a).is_global for a in adresses):
        raise LienRefuse("Ce lien n'est pas une adresse publique")
    return adresses[0]


async def telecharger(
    lien: str, poids_max: int, transport: httpx.AsyncBaseTransport | None = None
) -> bytes:
    try:
        async with (
            asyncio.timeout(DELAI),
            httpx.AsyncClient(transport=transport, trust_env=False, timeout=15) as client,
        ):
            return await _suivre(client, lien_direct(lien), poids_max)
    except (TimeoutError, httpx.HTTPError, httpx.InvalidURL) as exc:
        raise LienRefuse("Ce lien ne répond pas") from exc


async def _suivre(client: httpx.AsyncClient, lien: str, poids_max: int) -> bytes:
    url = httpx.URL(lien)
    for _ in range(REDIRECTIONS_MAX + 1):
        if url.scheme != "https" or url.port not in (None, 443) or not url.host or url.userinfo:
            raise LienRefuse("Le lien doit commencer par https://")
        requete = client.build_request(
            "GET",
            url.copy_with(host=await _adresse_publique(url.host)),
            headers={"Host": url.host, "User-Agent": "Mozilla/5.0", "Accept": "image/*,*/*;q=0.5"},
            extensions={"sni_hostname": url.host},  # le certificat reste vérifié pour ce nom
        )
        reponse = await client.send(requete, stream=True)
        try:
            if reponse.is_redirect:
                url = url.join(reponse.headers["location"])
                continue
            if reponse.status_code != 200:
                raise LienRefuse(f"Ce lien ne donne pas de photo (réponse {reponse.status_code})")
            if reponse.headers.get("content-type", "").startswith("text/html"):
                raise LienRefuse(
                    "Ce lien ouvre une page, pas une photo : partagez la photo avec « toute "
                    "personne ayant le lien », ou envoyez son fichier"
                )
            contenu = bytearray()
            async for morceau in reponse.aiter_bytes():
                contenu += morceau
                if len(contenu) > poids_max:
                    raise LienRefuse(f"Photo trop lourde : {poids_max // (1024 * 1024)} Mo au plus")
            return bytes(contenu)
        finally:
            await reponse.aclose()
    raise LienRefuse("Ce lien renvoie sans fin vers d'autres adresses")
