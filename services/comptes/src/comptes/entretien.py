"""Durées de conservation du service Comptes (loi n° 2013-015) :

- codes envoyés par SMS ou par Telegram, liens de liaison à Telegram : effacés le lendemain,
  comme les demandes d'accès par Telegram ;
- messages du bot Telegram (rappels, annonces) : effacés après 7 jours ;
- sessions (jetons de rafraîchissement) expirées ou fermées : effacées après 30 jours ;
- conversations des visiteurs avec l'équipe : effacées 90 jours après le dernier message ;
- adresses IP du journal d'audit : effacées après un an, l'action reste tracée.

    uv run python -m comptes.outils entretien   (chaque nuit : service comptes-entretien)
"""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import CursorResult, delete, or_, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from comptes.models import (
    AccesTelegram,
    CodeVerification,
    Conversation,
    JetonRafraichissement,
    JournalAudit,
    MessageSms,
    MessageTelegram,
)
from socle.audit import journaliser

CONVERSATION_JOURS = 90  # dit au visiteur, sur la page où il écrit


@dataclass
class Bilan:
    codes: int = 0
    sessions: int = 0
    adresses_ip: int = 0
    messages_telegram: int = 0
    messages_sms: int = 0
    conversations: int = 0


def _nombre(resultat: object) -> int:
    return resultat.rowcount if isinstance(resultat, CursorResult) else 0


async def entretenir(
    sessions: async_sessionmaker[AsyncSession], maintenant: datetime | None = None
) -> Bilan:
    maintenant = maintenant or datetime.now(UTC)
    bilan = Bilan()
    async with sessions() as session:
        bilan.codes = _nombre(
            await session.execute(
                delete(CodeVerification).where(
                    CodeVerification.cree_le < maintenant - timedelta(days=1)
                )
            )
        )
        bilan.codes += _nombre(
            await session.execute(
                delete(AccesTelegram).where(AccesTelegram.cree_le < maintenant - timedelta(days=1))
            )
        )
        bilan.messages_telegram = _nombre(
            await session.execute(
                delete(MessageTelegram).where(
                    MessageTelegram.cree_le < maintenant - timedelta(days=7)
                )
            )
        )
        bilan.messages_sms = _nombre(
            await session.execute(
                delete(MessageSms).where(MessageSms.cree_le < maintenant - timedelta(days=7))
            )
        )
        bilan.conversations = _nombre(
            await session.execute(
                delete(Conversation).where(
                    Conversation.dernier_le < maintenant - timedelta(days=CONVERSATION_JOURS)
                )
            )
        )
        limite = maintenant - timedelta(days=30)
        bilan.sessions = _nombre(
            await session.execute(
                delete(JetonRafraichissement).where(
                    or_(
                        JetonRafraichissement.expire_le < limite,
                        JetonRafraichissement.revoque_le < limite,
                    )
                )
            )
        )
        bilan.adresses_ip = _nombre(
            await session.execute(
                update(JournalAudit)
                .where(
                    JournalAudit.cree_le < maintenant - timedelta(days=365),
                    JournalAudit.adresse_ip.is_not(None),
                )
                .values(adresse_ip=None)
            )
        )
        if any(asdict(bilan).values()):
            journaliser(
                session,
                JournalAudit,
                action="entretien.conservation",
                objet_type="comptes",
                details=asdict(bilan),
            )
        await session.commit()
    return bilan
