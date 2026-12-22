"""Le catalogue public des formations : lu sans compte. N'y entrent que les formations relues par la
gestion et marquées « publique » ; ni inscription ni paiement ici, le contact ou le lien suffit."""

from datetime import date, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from professionnels import acces, horloge
from professionnels.models import Annonce, EtatFormation, StatutAnnonce, TypeAnnonce
from professionnels.schemas import FormationPublique
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1/formations", tags=["catalogue"])

# Une formation finie reste un an, pour montrer ce qui s'est fait.
JOURS_APRES_LA_FIN = 365
ORDRE = list(EtatFormation)


def etat(annonce: Annonce, jour: date) -> EtatFormation:
    """Les dates d'abord : une formation complète finit par être « en cours », puis « terminée »."""
    fin = annonce.fin_le or annonce.debut_le
    if fin and fin < jour:
        return EtatFormation.TERMINE
    if annonce.debut_le and annonce.debut_le <= jour:
        return EtatFormation.EN_COURS
    if annonce.statut == StatutAnnonce.POURVUE:
        return EtatFormation.CLOS
    if not annonce.inscriptions_ouvertes:
        return EtatFormation.BIENTOT
    if annonce.date_limite and annonce.date_limite < jour:
        return EtatFormation.CLOS
    return EtatFormation.OUVERT


def _visible(jour: date) -> list[ColumnElement[bool]]:
    fin = func.coalesce(Annonce.fin_le, Annonce.debut_le, jour)
    return [
        Annonce.type == TypeAnnonce.FORMATION,
        Annonce.publique.is_(True),
        Annonce.statut.in_([StatutAnnonce.PUBLIEE, StatutAnnonce.POURVUE]),
        fin >= jour - timedelta(days=JOURS_APRES_LA_FIN),
    ]


def _vue(annonce: Annonce, jour: date) -> FormationPublique:
    champs = FormationPublique.model_fields.keys() - {"etat"}
    return FormationPublique(
        etat=etat(annonce, jour), **{champ: getattr(annonce, champ) for champ in champs}
    )


def _rang(formation: FormationPublique) -> tuple[int, int]:
    """Par état, puis la plus proche d'abord ; pour les finies, la plus récente d'abord."""
    debut = (formation.debut_le or date.max).toordinal()
    finie = formation.etat == EtatFormation.TERMINE
    return ORDRE.index(formation.etat), -debut if finie else debut


@routeur.get("", summary="Toutes les formations du catalogue")
async def lister(session: AsyncSession = Depends(session_db)) -> list[FormationPublique]:
    jour = horloge.maintenant().date()
    lignes = await session.scalars(
        select(Annonce).where(*_visible(jour)).order_by(Annonce.publiee_le.desc()).limit(500)
    )
    return sorted((_vue(a, jour) for a in lignes), key=_rang)


@routeur.get("/{formation_id}", summary="Une formation du catalogue")
async def lire(
    formation_id: UUID, session: AsyncSession = Depends(session_db)
) -> FormationPublique:
    jour = horloge.maintenant().date()
    annonce = await session.scalar(
        select(Annonce).where(Annonce.id == formation_id, *_visible(jour))
    )
    if annonce is None:
        raise acces.introuvable("Formation")
    return _vue(annonce, jour)
