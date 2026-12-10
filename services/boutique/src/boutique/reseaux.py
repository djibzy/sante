"""Liens vers les pages de la boutique sur les réseaux sociaux, réglés par le propriétaire.

Une adresse n'est acceptée que sur le site de son réseau (https, nom de domaine attendu) : le
pied de page n'envoie jamais un client vers un autre site. Vide : le réseau n'est pas montré.
"""

from urllib.parse import urlsplit

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.models import ReglageBoutique

DOMAINES: dict[str, tuple[str, ...]] = {
    "facebook": ("facebook.com", "fb.com", "fb.me"),
    "instagram": ("instagram.com",),
    "tiktok": ("tiktok.com",),
    "youtube": ("youtube.com", "youtu.be"),
    "linkedin": ("linkedin.com",),
}


class Reseaux(BaseModel):
    facebook: str | None = Field(None, max_length=200)
    instagram: str | None = Field(None, max_length=200)
    tiktok: str | None = Field(None, max_length=200)
    youtube: str | None = Field(None, max_length=200)
    linkedin: str | None = Field(None, max_length=200)


class AdresseRefusee(ValueError):
    pass


def nettoyer(reseau: str, adresse: str | None) -> str | None:
    """Adresse complète en https sur le site du réseau ; « instagram.com/bibou » est complétée."""
    texte = (adresse or "").strip()
    if not texte:
        return None
    if "://" not in texte:
        texte = f"https://{texte}"
    morceaux = urlsplit(texte)
    hote = (morceaux.hostname or "").lower()
    domaines = DOMAINES[reseau]
    if morceaux.scheme not in ("https", "http") or not any(
        hote == d or hote.endswith(f".{d}") for d in domaines
    ):
        raise AdresseRefusee(f"L'adresse {reseau.capitalize()} doit être sur {domaines[0]}")
    if morceaux.username or morceaux.password or morceaux.port:
        raise AdresseRefusee(f"Adresse {reseau.capitalize()} invalide")
    chemin = morceaux.path or "/"
    requete = f"?{morceaux.query}" if morceaux.query else ""
    return f"https://{hote}{chemin}{requete}"


async def lire(session: AsyncSession) -> Reseaux:
    valeurs: dict[str, str | None] = {}
    for reseau in DOMAINES:
        reglage = await session.get(ReglageBoutique, f"reseau_{reseau}")
        valeurs[reseau] = reglage.valeur if reglage else None
    return Reseaux(**valeurs)


async def ecrire(session: AsyncSession, nouveaux: Reseaux) -> Reseaux:
    """Vérifie puis enregistre toutes les adresses ; rend celles d'avant, pour le journal."""
    propres = {r: nettoyer(r, getattr(nouveaux, r)) for r in DOMAINES}
    avant = await lire(session)
    for reseau, adresse in propres.items():
        reglage = await session.get(ReglageBoutique, f"reseau_{reseau}", with_for_update=True)
        if reglage is None:
            session.add(ReglageBoutique(cle=f"reseau_{reseau}", valeur=adresse))
        else:
            reglage.valeur = adresse
    return avant
