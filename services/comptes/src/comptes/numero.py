"""Le numéro d'un compte : prouver qu'il est à soi, ou en changer.

Deux preuves : un code reçu par SMS à ce numéro, ou le numéro que Telegram partage lui-même quand
la personne appuie sur « Partager mon numéro » (Telegram l'a déjà vérifié ; le bot n'accepte que la
fiche de celui qui l'envoie). La demande en cours est un `CodeVerification` d'objet « numero », qui
porte le numéro à confirmer."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from comptes.models import (
    CodeVerification,
    JournalAudit,
    LiaisonTelegram,
    MessageTelegram,
    Utilisateur,
)
from socle.audit import journaliser

ACTION_CHANGE = "compte.telephone_change"
DEJA_PRIS = "Un autre compte utilise déjà ce numéro. Écrivez à l'équipe si c'est le vôtre."


class NumeroPris(Exception):
    pass


async def pris(session: AsyncSession, telephone: str, sauf: UUID) -> bool:
    autre = await session.scalar(
        select(Utilisateur.id).where(Utilisateur.telephone == telephone, Utilisateur.id != sauf)
    )
    return autre is not None


async def demande_en_cours(session: AsyncSession, utilisateur: Utilisateur) -> str | None:
    """Le numéro que la personne est en train de confirmer."""
    telephone: str | None = await session.scalar(
        select(CodeVerification.telephone)
        .where(
            CodeVerification.utilisateur_id == utilisateur.id,
            CodeVerification.objet == "numero",
            CodeVerification.utilise_le.is_(None),
            CodeVerification.expire_le > datetime.now(UTC),
        )
        .order_by(CodeVerification.cree_le.desc())
        .limit(1)
    )
    return telephone


async def prevenir(session: AsyncSession, utilisateur: Utilisateur, texte: str) -> None:
    """Un message du bot, si le compte y est relié : la personne voit ce qui change chez elle."""
    relie = await session.scalar(
        select(LiaisonTelegram.id).where(LiaisonTelegram.utilisateur_id == utilisateur.id)
    )
    if relie is not None:
        session.add(MessageTelegram(utilisateur_id=utilisateur.id, source="comptes", texte=texte))


async def poser(
    session: AsyncSession,
    utilisateur: Utilisateur,
    telephone: str,
    *,
    moyen: str,
    confirme: bool = True,
    acteur_id: UUID | None = None,
    adresse_ip: str | None = None,
) -> bool:
    """Le numéro est prouvé : il devient celui du compte. Vrai s'il a changé. L'ancien reste dans le
    journal tant que le compte existe, pour qu'un produit qui le garde retrouve la personne."""
    ancien = utilisateur.telephone
    maintenant = datetime.now(UTC)
    utilisateur.telephone_verifie_le = maintenant if confirme else None
    await session.execute(
        update(CodeVerification)
        .where(
            CodeVerification.utilisateur_id == utilisateur.id,
            # Un code « mot de passe » parti à l'ancien numéro ne doit plus rien ouvrir.
            CodeVerification.objet.in_(["numero", "mot_de_passe"])
            if ancien != telephone
            else CodeVerification.objet == "numero",
            CodeVerification.utilise_le.is_(None),
        )
        .values(utilise_le=maintenant)
    )
    details = {"moyen": moyen}
    if ancien != telephone:
        utilisateur.telephone = telephone
        details["ancien"] = ancien
        try:
            await session.flush()
        except IntegrityError as exc:
            await session.rollback()
            raise NumeroPris from exc
        await prevenir(
            session,
            utilisateur,
            "Le numéro de votre compte Yasal Santé vient de changer. Ce n'est pas vous ? Écrivez "
            "tout de suite à l'équipe.",
        )
    journaliser(
        session,
        JournalAudit,
        action=ACTION_CHANGE if ancien != telephone else "compte.telephone_confirme",
        acteur_id=acteur_id or utilisateur.id,
        objet_type="utilisateur",
        objet_id=utilisateur.id,
        details=details,
        adresse_ip=adresse_ip,
    )
    return ancien != telephone


async def ancien_titulaire(session: AsyncSession, telephone: str, role: str) -> Utilisateur | None:
    """Qui a quitté ce numéro et porte encore ce rôle : le dernier en date."""
    comptes = await session.scalars(
        select(JournalAudit.objet_id)
        .where(
            JournalAudit.action == ACTION_CHANGE,
            JournalAudit.details["ancien"].astext == telephone,
        )
        .order_by(JournalAudit.cree_le.desc())
    )
    for compte in comptes:
        utilisateur = await session.get(Utilisateur, UUID(compte), with_for_update=True)
        if utilisateur is not None and role in utilisateur.roles:
            return utilisateur
    return None


async def oublier_anciens(session: AsyncSession, utilisateur_id: UUID) -> None:
    """Compte supprimé : ses anciens numéros quittent le journal, l'action reste."""
    await session.execute(
        update(JournalAudit)
        .where(JournalAudit.action == ACTION_CHANGE, JournalAudit.objet_id == str(utilisateur_id))
        .values(details={})
    )
