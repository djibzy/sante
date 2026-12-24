"""Le catalogue public des formations : lu sans compte. N'y entrent que les formations relues par la
gestion et marquées « publique ». On répond à l'organisateur par son contact ou son lien et, s'il
l'a voulu, par un court formulaire. Aucun paiement ici."""

from datetime import date, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import ColumnElement, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from professionnels import acces, effectif, horloge
from professionnels.messager import annoncer
from professionnels.models import (
    Annonce,
    EtatFormation,
    Inscrit,
    RoleMembre,
    StatutAnnonce,
    TypeAnnonce,
)
from professionnels.routes import parametres
from professionnels.schemas import FormationPublique, SaisieInscription
from socle.db import session_db
from socle.ids import uuid7
from socle.limites import LimiteDebit

routeur = APIRouter(prefix="/api/v1/formations", tags=["catalogue"])

# Une formation finie reste un an, pour montrer ce qui s'est fait.
JOURS_APRES_LA_FIN = 365
ORDRE = list(EtatFormation)
A_VENIR = (EtatFormation.OUVERT, EtatFormation.BIENTOT)
INSCRIPTIONS = LimiteDebit("inscription", 20, 3600)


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
    champs = FormationPublique.model_fields.keys() - {"etat", "mise_en_avant"}
    actuel = etat(annonce, jour)
    jusqu_au = annonce.mise_en_avant_jusqu_au
    return FormationPublique(
        etat=actuel,
        mise_en_avant=jusqu_au is not None and jusqu_au >= jour and actuel in A_VENIR,
        **{champ: getattr(annonce, champ) for champ in champs},
    )


def _rang(formation: FormationPublique) -> tuple[bool, int, int]:
    """Les places payées, signalées à l'écran ; ensuite par état, puis la plus proche d'abord ;
    pour les finies, la plus récente d'abord."""
    debut = (formation.debut_le or date.max).toordinal()
    finie = formation.etat == EtatFormation.TERMINE
    return (
        not formation.mise_en_avant,
        ORDRE.index(formation.etat),
        -debut if finie else debut,
    )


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


@routeur.post(
    "/{formation_id}/inscription",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Demander sa place, sans compte",
    dependencies=[Depends(INSCRIPTIONS)],
)
async def s_inscrire(
    formation_id: UUID,
    saisie: SaisieInscription,
    request: Request,
    session: AsyncSession = Depends(session_db),
) -> None:
    """Un second envoi du même numéro ne change rien, et ne le dit pas : la réponse n'apprend à
    personne qui est inscrit."""
    instant = horloge.maintenant()
    annonce = await session.scalar(
        select(Annonce)
        .options(selectinload(Annonce.auteur))
        .where(Annonce.id == formation_id, *_visible(instant.date()))
    )
    if annonce is None:
        raise acces.introuvable("Formation")
    if not annonce.inscription_ici or etat(annonce, instant.date()) != EtatFormation.OUVERT:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Les inscriptions ne sont pas ouvertes sur cette page"
        )
    ajoute = await session.scalar(
        insert(Inscrit)
        .values(
            id=uuid7(),
            annonce_id=annonce.id,
            nom=saisie.nom,
            telephone=saisie.telephone,
            precision=saisie.precision,
            cree_le=instant,
        )
        .on_conflict_do_nothing(constraint="uq_inscrits_annonce")
        .returning(Inscrit.id)
    )
    await session.commit()
    if ajoute is None:
        return
    # Ni nom ni numéro dans Telegram : la liste se lit sur le site.
    p = parametres(request)
    texte = f"Une personne s'inscrit à « {annonce.titre} »."
    if annonce.auteur:
        await annoncer(p, [annonce.auteur.compte_id], f"{texte} {p.url_publique}/proposer")
    else:
        await effectif.prevenir(
            session, p, RoleMembre.GESTION, f"{texte} {p.url_publique}/equipe/annonces"
        )
