"""Les staffs, côté fiches : les retrouver, qui les présente, leur date et leur exposé noté.
La séance dans Telegram est dans formation.conduite."""

from datetime import datetime, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation import acces, passage
from formation.models import (
    Etape,
    Exposant,
    Expose,
    GenreStaff,
    Groupe,
    MembreEquipe,
    Orateur,
    RoleMembre,
    Staff,
    StatutQuestions,
    StatutStaff,
)
from formation.schemas import QuestionStaff

DUREE = timedelta(minutes=35)
FICHE = (
    selectinload(Staff.exposants).selectinload(Exposant.inscription),
    selectinload(Staff.promotion),
    selectinload(Staff.expose).selectinload(Expose.orateurs),
)
EN_SEANCE = (Etape.EXPOSE, Etape.QUESTIONS, Etape.EXERCICE, Etape.CORRECTION, Etape.ARRET)


def refus(message: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, message)


async def lire(session: AsyncSession, identifiant: UUID, *, verrou: bool = False) -> Staff:
    requete = select(Staff).options(*FICHE).where(Staff.id == identifiant)
    if verrou:  # sans bloquer les présences et les réponses qui arrivent pendant ce temps
        requete = requete.with_for_update(of=Staff, key_share=True)
    trouve = await session.scalar(requete.execution_options(populate_existing=True))
    if trouve is None:
        raise acces.introuvable("Staff")
    return trouve


async def groupe_de(session: AsyncSession, promotion_id: UUID) -> Groupe | None:
    trouve: Groupe | None = await session.scalar(
        select(Groupe).where(Groupe.promotion_id == promotion_id)
    )
    return trouve


async def entrees(session: AsyncSession) -> list[Groupe]:
    return list(await session.scalars(select(Groupe).where(Groupe.promotion_id.is_(None))))


async def responsables(session: AsyncSession, staff: Staff) -> list[UUID]:
    """Qui prévenir dans l'équipe : la gestion, et la personne qui a retenu ce staff."""
    comptes = set(await gestion(session))
    return sorted(comptes | ({staff.decide_par} if staff.decide_par else set()))


async def gestion(session: AsyncSession) -> list[UUID]:
    return list(
        await session.scalars(
            select(MembreEquipe.compte_id).where(MembreEquipe.role == RoleMembre.GESTION)
        )
    )


async def relecteurs(session: AsyncSession) -> list[UUID]:
    return list(
        await session.scalars(
            select(MembreEquipe.compte_id).where(MembreEquipe.role == RoleMembre.RELECTURE)
        )
    )


def est_confirme(staff: Staff) -> bool:
    return any(e.confirme_le for e in staff.exposants)


def presente_par(staff: Staff) -> str:
    """« Awa Diallo (INFSS, Sage-femme) et Moussa Keïta (…) ». Une classe a déjà son école."""
    noms = []
    for exposant in sorted(staff.exposants, key=lambda e: e.inscription.numero):
        i = exposant.inscription
        precision = ", ".join(x for x in (i.ecole, i.filiere or staff.promotion.filiere) if x)
        noms.append(f"{i.nom} ({precision})" if precision else i.nom)
    return " et ".join(noms)


def a_un_exercice(staff: Staff) -> bool:
    return bool(staff.questions) and staff.statut_questions == StatutQuestions.RELUES


def remplir_questions(staff: Staff, questions: list[QuestionStaff]) -> None:
    """De nouvelles questions sont toujours à relire ; les mêmes gardent leur relecture."""
    nouvelles = [q.model_dump() for q in questions]
    if nouvelles == staff.questions:
        return
    staff.questions = nouvelles
    staff.statut_questions = StatutQuestions.A_RELIRE if nouvelles else StatutQuestions.ABSENTES
    staff.motif_questions, staff.relue_par, staff.relue_le = "", "", None


async def fixer_date(session: AsyncSession, staff: Staff, prevu_le: datetime) -> None:
    """Pose ou change la date. Chaque exposant confirme alors de nouveau."""
    if prevu_le <= passage.maintenant():
        raise refus("Cette date est déjà passée")
    voisin = await session.scalar(
        select(Staff.sujet).where(
            Staff.promotion_id == staff.promotion_id,
            Staff.id != staff.id,
            Staff.statut == StatutStaff.RETENU,
            Staff.prevu_le > prevu_le - DUREE,
            Staff.prevu_le < prevu_le + DUREE,
        )
    )
    if voisin is not None:
        raise refus(f"Un autre staff occupe déjà ce moment : {voisin}")
    staff.prevu_le = prevu_le
    staff.etape, staff.fin_etape_le, staff.rang = Etape.ATTENTE, None, 0
    for exposant in staff.exposants:
        exposant.confirme_le = None
    accorder_expose(staff)


def accorder_expose(staff: Staff) -> None:
    """La fiche « exposé » suit le staff : le programme, la note et la progression s'y lisent."""
    if staff.genre != GenreStaff.EXPOSE or staff.prevu_le is None:
        return
    if staff.expose is None:
        staff.expose = Expose(
            promotion_id=staff.promotion_id,
            orateurs=[Orateur(inscription_id=e.inscription_id) for e in staff.exposants],
        )
    staff.expose.titre = staff.sujet
    staff.expose.prevu_le = staff.prevu_le
    staff.expose.support = staff.support
    staff.expose.lieu = "Groupe Telegram"
