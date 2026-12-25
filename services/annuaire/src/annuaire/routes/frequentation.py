"""Ce que le public ouvre et cherche, compté par jour sans suivre personne.

Le site annonce une porte ouverte, une page vue ou un besoin cherché, toujours par un code connu.
Les mots tapés n'arrivent jamais ici ; rien ne dit qui, ni depuis quel appareil."""

from datetime import timedelta

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from annuaire import horloge
from annuaire.models import Compteur
from annuaire.referentiel import SERVICES
from annuaire.routes import GESTION
from annuaire.schemas import BesoinCompte, Compte, Frequentation, Passage
from socle.db import session_db
from socle.ids import uuid7
from socle.limites import LimiteDebit
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1", tags=["fréquentation"])
CONNUS = {
    "page": {
        "accueil": "Accueil de Yasal Santé",
        "annuaire": "Recherche de l'annuaire",
        "fiche": "Fiche d'un centre",
    },
    "porte": {
        "soin": "Trouver un soin",
        "inscrire-centre": "Inscrire mon centre",
        "former": "Se former",
        "informer": "S'informer",
        "partager": "Partager une affiche",
        "benevole": "Agir comme bénévole",
        "bibou": "Bibou",
        "campagnes": "Parler de ma campagne",
        "prestations": "Linge et studio",
        "telegram": "Bot Telegram",
        "compte": "Compte",
    },
    "besoin": {**{code: s.nom for code, s in SERVICES.items()}, "nuit": "Ouvert la nuit"},
}


@routeur.post(
    "/passages",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Une porte ouverte, une page vue, un besoin cherché",
    dependencies=[Depends(LimiteDebit("passages", nombre=300, secondes=60))],
)
async def compter(passage: Passage, session: AsyncSession = Depends(session_db)) -> None:
    """Un code inconnu est ignoré : personne ne remplit la table avec des mots à lui."""
    if passage.cle not in CONNUS[passage.quoi]:
        return
    besoin = passage.quoi == "besoin"
    ajout = insert(Compteur).values(
        id=uuid7(),
        jour=horloge.maintenant().date(),
        quoi=passage.quoi,
        cle=passage.cle,
        commune=(passage.commune or "") if besoin else "",
        nombre=1,
        sans_reponse=int(besoin and not passage.trouve),
    )
    await session.execute(
        ajout.on_conflict_do_update(
            constraint="uq_compteurs_jour_cle",
            set_={
                "nombre": Compteur.nombre + 1,
                "sans_reponse": Compteur.sans_reponse + ajout.excluded.sans_reponse,
            },
        )
    )
    await session.commit()


@routeur.get("/equipe/frequentation", summary="Les portes ouvertes et les besoins cherchés")
async def frequentation(
    jours: int = Query(default=30, ge=1, le=365),
    _: Principal = Depends(GESTION),
    session: AsyncSession = Depends(session_db),
) -> Frequentation:
    depuis = horloge.maintenant().date() - timedelta(days=jours - 1)
    nombre = func.sum(Compteur.nombre)
    lignes = (
        await session.execute(
            select(
                Compteur.quoi,
                Compteur.cle,
                Compteur.commune,
                nombre,
                func.sum(Compteur.sans_reponse),
            )
            .where(Compteur.jour >= depuis)
            .group_by(Compteur.quoi, Compteur.cle, Compteur.commune)
            .order_by(nombre.desc(), Compteur.cle, Compteur.commune)
        )
    ).all()

    def comptes(quoi: str) -> list[Compte]:
        return [
            Compte(cle=cle, nom=CONNUS[quoi].get(cle, cle), nombre=n)
            for q, cle, _commune, n, _vides in lignes
            if q == quoi
        ]

    return Frequentation(
        jours=jours,
        pages=comptes("page"),
        portes=comptes("porte"),
        besoins=[
            BesoinCompte(
                cle=cle,
                nom=CONNUS["besoin"].get(cle, cle),
                nombre=n,
                commune=commune,
                sans_reponse=vides,
            )
            for q, cle, commune, n, vides in lignes
            if q == "besoin"
        ],
    )
