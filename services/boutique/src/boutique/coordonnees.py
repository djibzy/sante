"""Où trouver la boutique : adresse, horaires et lien d'itinéraire, réglés par le propriétaire.

Le lien d'itinéraire n'est accepté que vers un service de cartes connu (Google Maps,
OpenStreetMap) : le bouton « Itinéraire » n'envoie jamais un client vers un autre site. Vide :
l'adresse et les horaires de la configuration du serveur restent montrés, sans bouton.
"""

from urllib.parse import urlsplit

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.models import ReglageBoutique

CHAMPS = ("adresse", "horaires", "itineraire")
CARTES = ("google.com", "maps.app.goo.gl", "goo.gl", "openstreetmap.org", "osm.org")


class Coordonnees(BaseModel):
    adresse: str | None = Field(None, max_length=200, description="Ex. « Hamdallaye ACI 2000 »")
    horaires: str | None = Field(None, max_length=200, description="Ex. « Du lundi au samedi »")
    itineraire: str | None = Field(None, max_length=200, description="Lien Google Maps")


class LienRefuse(ValueError):
    pass


def lien_de_carte(adresse: str | None) -> str | None:
    texte = (adresse or "").strip()
    if not texte:
        return None
    if "://" not in texte:
        texte = f"https://{texte}"
    morceaux = urlsplit(texte)
    hote = (morceaux.hostname or "").lower()
    connu = any(hote == d or hote.endswith(f".{d}") for d in CARTES)
    if morceaux.scheme not in ("https", "http") or not connu:
        raise LienRefuse("Le lien d'itinéraire doit venir de Google Maps ou d'OpenStreetMap")
    if morceaux.username or morceaux.password or morceaux.port:
        raise LienRefuse("Lien d'itinéraire invalide")
    if hote in ("google.com", "www.google.com", "goo.gl") and not (
        morceaux.path.startswith("/maps") or hote == "goo.gl"
    ):
        raise LienRefuse("Le lien d'itinéraire doit venir de Google Maps ou d'OpenStreetMap")
    requete = f"?{morceaux.query}" if morceaux.query else ""
    return f"https://{hote}{morceaux.path or '/'}{requete}"


async def lire(session: AsyncSession) -> Coordonnees:
    valeurs: dict[str, str | None] = {}
    for champ in CHAMPS:
        reglage = await session.get(ReglageBoutique, f"boutique_{champ}")
        valeurs[champ] = reglage.valeur if reglage else None
    return Coordonnees(**valeurs)


async def ecrire(session: AsyncSession, nouvelles: Coordonnees) -> Coordonnees:
    """Vérifie puis enregistre ; rend les coordonnées d'avant, pour le journal."""
    propres = {
        "adresse": " ".join((nouvelles.adresse or "").split()) or None,
        "horaires": " ".join((nouvelles.horaires or "").split()) or None,
        "itineraire": lien_de_carte(nouvelles.itineraire),
    }
    avant = await lire(session)
    for champ, valeur in propres.items():
        cle = f"boutique_{champ}"
        reglage = await session.get(ReglageBoutique, cle, with_for_update=True)
        if reglage is None:
            session.add(ReglageBoutique(cle=cle, valeur=valeur))
        else:
            reglage.valeur = valeur
    return avant
