"""Relais SMS : remet la boîte d'envoi `messages_sms` (rappels des produits pour les comptes
qui ne sont pas reliés au bot Telegram).

Tourne dans le service comptes-telegram, à côté du bot, dès que `COMPTES_SMS_RELAIS_ACTIF` est
vrai, même sans bot. Le numéro est lu sur le compte au moment de l'envoi, jamais recopié ; le
texte est ramené à l'alphabet GSM (un seul SMS de 160 caractères). Un compte désactivé entre-temps
n'est pas joint.
"""

import asyncio
import logging
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from comptes.models import MessageSms, Utilisateur
from socle.sms import Expediteur, gsm

journal = logging.getLogger(__name__)

# Les API SMS limitent le débit : quelques messages par seconde suffisent pour un rappel.
PAR_LOT = 5
ESSAIS_MAX = 5


async def distribuer_un_lot(
    sessions: async_sessionmaker[AsyncSession], expediteur: Expediteur
) -> int:
    """Remet au plus PAR_LOT SMS ; renvoie le nombre traité. Échec : nouvel essai au lot
    suivant, abandon après ESSAIS_MAX."""
    async with sessions() as session:
        lot = list(
            await session.execute(
                select(MessageSms, Utilisateur.telephone, Utilisateur.est_actif)
                .join(Utilisateur, Utilisateur.id == MessageSms.utilisateur_id)
                .where(MessageSms.envoye_le.is_(None), MessageSms.abandonne_le.is_(None))
                .order_by(MessageSms.cree_le)
                .limit(PAR_LOT)
                .with_for_update(of=MessageSms, skip_locked=True)
            )
        )
        for message, telephone, actif in lot:
            maintenant = datetime.now(UTC)
            if not actif:
                message.abandonne_le = maintenant
                continue
            try:
                await expediteur.envoyer(telephone, gsm(message.texte))
                message.envoye_le = maintenant
            except Exception as exc:  # noqa: BLE001 - un fournisseur indisponible : on réessaie
                message.essais += 1
                if message.essais >= ESSAIS_MAX:
                    message.abandonne_le = maintenant
                    journal.warning("SMS de rappel abandonné : %s", type(exc).__name__)
        await session.commit()
    return len(lot)


async def distribuer(
    sessions: async_sessionmaker[AsyncSession],
    expediteur: Expediteur,
    *,
    continuer: Callable[[], bool] = lambda: True,
) -> None:
    """Vide la boîte d'envoi SMS sans fin : un lot par seconde au plus."""
    while continuer():
        try:
            nombre = await distribuer_un_lot(sessions, expediteur)
        except Exception:  # noqa: BLE001 - base indisponible un instant : on réessaie
            journal.exception("Boîte d'envoi SMS illisible")
            nombre = 0
        await asyncio.sleep(1 if nombre else 5)
