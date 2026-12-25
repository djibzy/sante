"""Visites du site, comptées sans suivre personne.

Le navigateur annonce la page ouverte et la page quittée. Le serveur ajoute un à un compteur du
jour et ne garde rien d'autre : ni adresse, ni appareil, ni compte, ni cookie. On sait donc
combien de fois une page est ouverte et où les visites s'arrêtent, jamais qui est venu. Les
étapes de l'achat (visite, fiche, panier, commande) sont comptées une fois par visite, par le
navigateur lui-même.
"""

from datetime import date
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.models import Produit, VisitesJour

Nature = Literal["vue", "sortie"]
ETAPES: dict[str, str] = {
    "etape:visite": "Visites",
    "etape:fiche": "Ont ouvert un article",
    "etape:panier": "Ont mis un article au panier",
    "etape:commande": "Ont ouvert la page de commande",
    "etape:envoyee": "Ont envoyé leur commande",
}
PAGES: dict[str, str] = {
    "accueil": "Accueil",
    "catalogue": "Listes d'articles",
    "recherche": "Recherche",
    "explorer": "Explorer par couleur",
    "composer": "Composer ma tenue",
    "offrir": "Offrir",
    "broderie": "Broderie",
    "commande-equipe": "Commande d'équipe",
    "a-vos-couleurs": "À vos couleurs",
    "guide-des-tailles": "Guide des tailles",
    "questions-frequentes": "Questions fréquentes",
    "conseils": "Conseils",
    "devis": "Demande de devis",
    "contact": "Contact",
    "favoris": "Favoris",
    "panier": "Panier",
    "commande": "Page de commande",
    "suivi": "Suivi d'une commande",
    "compte": "Compte et connexion",
    "autre": "Autres pages",
}
FICHE = "produit:"


async def connue(session: AsyncSession, page: str) -> bool:
    """Une page du site ou la fiche d'un article public : personne ne remplit la table avec des
    noms inventés."""
    if page in PAGES or page in ETAPES:
        return True
    if not page.startswith(FICHE):
        return False
    trouve = await session.scalar(
        select(Produit.id).where(Produit.slug == page.removeprefix(FICHE), Produit.est_actif)
    )
    return trouve is not None


async def compter(session: AsyncSession, page: str, nature: Nature, jour: date) -> None:
    vues, sorties = (1, 0) if nature == "vue" else (0, 1)
    ajout = insert(VisitesJour).values(jour=jour, page=page, vues=vues, sorties=sorties)
    await session.execute(
        ajout.on_conflict_do_update(
            index_elements=[VisitesJour.jour, VisitesJour.page],
            set_={
                "vues": VisitesJour.vues + ajout.excluded.vues,
                "sorties": VisitesJour.sorties + ajout.excluded.sorties,
            },
        )
    )


async def totaux(session: AsyncSession, du: date, au: date) -> dict[str, tuple[int, int]]:
    """Par page : nombre de vues et de sorties sur la période."""
    lignes = await session.execute(
        select(VisitesJour.page, func.sum(VisitesJour.vues), func.sum(VisitesJour.sorties))
        .where(VisitesJour.jour >= du, VisitesJour.jour <= au)
        .group_by(VisitesJour.page)
    )
    return {page: (int(vues), int(sorties)) for page, vues, sorties in lignes}
