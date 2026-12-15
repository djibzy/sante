"""Annonces de la coordination par Telegram, aux bénévoles et à l'équipe d'une campagne.

Le texte part par le bot (campagnes.messager) et n'est pas gardé ici : le journal note qui a
écrit, à qui et combien l'ont reçu. Seuls les comptes reliés au bot reçoivent l'annonce.
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, horloge
from campagnes.acces import Contexte
from campagnes.messager import messager_pour
from campagnes.models import Campagne, Membre, membres_campagnes
from campagnes.referentiel import DOUBLE_CASQUETTE, Role, StatutMembre
from campagnes.routes import COORDINATEUR, parametres
from socle.db import session_db
from socle.limites import LimiteDebit

routeur = APIRouter(prefix="/api/v1", tags=["annonces"])

TELEGRAM_ABSENT = "Le bot Telegram n'est pas encore installé sur ce site."
DESTINATAIRES: dict[str, tuple[Role, ...]] = {
    "benevoles": (Role.BENEVOLE,),
    "equipe": (Role.DIRECTION, Role.RESPONSABLE),
    "tous": (Role.BENEVOLE, Role.DIRECTION, Role.RESPONSABLE),
}


class AnnonceEntree(BaseModel):
    texte: str = Field(min_length=1, max_length=500)
    destinataires: Literal["benevoles", "equipe", "tous"] = "benevoles"


class AnnonceSortie(BaseModel):
    destinataires: int
    sur_telegram: int
    sans_telegram: int


class EtatAnnonces(BaseModel):
    telegram: bool


async def comptes_habilites(
    session: AsyncSession, campagne: Campagne, roles: tuple[Role, ...]
) -> list[Membre]:
    """Les comptes actifs qui ont l'un de ces rôles sur la campagne."""
    sur_la_campagne = select(membres_campagnes.c.membre_id).where(
        membres_campagnes.c.campagne_id == campagne.id
    )
    return list(
        await session.scalars(
            select(Membre).where(
                Membre.statut == StatutMembre.ACTIF,
                Membre.role.in_([r.value for r in roles]),
                or_(Membre.toutes_campagnes, Membre.id.in_(sur_la_campagne)),
                or_(Membre.expire_le.is_(None), Membre.expire_le > horloge.maintenant()),
            )
        )
    )


async def benevoles_habilites(session: AsyncSession, campagne: Campagne) -> list[Membre]:
    """Ceux qui agissent comme bénévoles sur la campagne : les bénévoles, et les membres de
    l'équipe liés à leur propre fiche (double casquette)."""
    membres = await comptes_habilites(session, campagne, (Role.BENEVOLE, *DOUBLE_CASQUETTE))
    return [m for m in membres if m.role == Role.BENEVOLE or m.profil_id is not None]


@routeur.get("/annonces", summary="Les annonces par Telegram sont-elles possibles ?")
async def etat(request: Request, _: Contexte = Depends(COORDINATEUR)) -> EtatAnnonces:
    return EtatAnnonces(
        telegram=messager_pour(parametres(request), getattr(request.app.state, "messager", None))
        is not None
    )


@routeur.post(
    "/campagnes/{reference}/annonces",
    summary="Envoyer une annonce par Telegram aux bénévoles ou à l'équipe de la campagne",
    dependencies=[Depends(LimiteDebit("annonces", nombre=20, secondes=3600))],
)
async def annoncer(
    reference: str,
    donnees: AnnonceEntree,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> AnnonceSortie:
    messager = messager_pour(parametres(request), getattr(request.app.state, "messager", None))
    if messager is None:
        raise HTTPException(status.HTTP_409_CONFLICT, TELEGRAM_ABSENT)
    campagne = await acces.campagne(session, ctx, reference)
    acces.ouverte(campagne)
    membres = [
        m
        for m in await comptes_habilites(session, campagne, DESTINATAIRES[donnees.destinataires])
        if m.compte_id != ctx.compte_id
    ]
    if not membres:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Personne à prévenir : aucun compte n'a ce rôle ici."
        )
    texte = (
        f"📣 {campagne.nom} ({campagne.reference})\n\n{donnees.texte.strip()}\n\n"
        f"— {ctx.nom or 'La coordination'}"
    )
    try:
        bilan = await messager.ecrire([(m.compte_id, texte) for m in membres])
    except Exception as exc:  # noqa: BLE001 - Comptes injoignable : rien n'est parti
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "L'annonce n'a pas pu partir. Réessayez dans quelques minutes.",
        ) from exc
    acces.tracer(
        session, ctx, request, "annonce.envoyee", "campagne", campagne.id,
        {
            "campagne": campagne.reference,
            "destinataires": donnees.destinataires,
            "nombre": len(membres),
            "sur_telegram": bilan.relies,
        },
    )  # fmt: skip
    await session.commit()
    return AnnonceSortie(
        destinataires=len(membres), sur_telegram=bilan.relies, sans_telegram=bilan.non_relies
    )
