"""Mode test du bot : le propriétaire essaie Yasal Santé comme le verrait une autre personne.

`/test`, réservé aux administrateurs, propose un mode : étudiant de 1re, 2e ou 3e année,
professionnel, utilisateur standard. Chaque mode est un vrai compte à part, sans aucun rôle,
créé la première fois. Changer de mode relie la conversation Telegram à ce compte : la mini-app, les
groupes et les messages suivent, sans que les autres produits aient à connaître les essais.

Un compte de test ne donne donc aucun droit : une inscription, une relecture ou un paiement passent
par les mêmes étapes que pour tout le monde. Pendant un essai, le compte du propriétaire n'est plus
relié à Telegram : ses propres codes et alertes ne lui parviennent pas ici.
"""

import secrets
from uuid import UUID

from argon2 import PasswordHasher
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from comptes.models import (
    CompteEssai,
    JetonRafraichissement,
    JournalAudit,
    LiaisonTelegram,
    Utilisateur,
)
from socle.audit import journaliser
from socle.security import ROLE_ADMIN

FIN = "fin"
MODES = {
    "etudiant1": "Étudiant, 1re année",
    "etudiant2": "Étudiant, 2e année",
    "etudiant3": "Étudiant, 3e année",
    "professionnel": "Professionnel de santé",
    "standard": "Utilisateur standard",
}
# Numéros réservés à la fiction (Amérique du Nord, 555-0100 à 555-0199) : ils n'appartiennent à
# personne, aucun code ne peut donc partir chez quelqu'un.
NUMEROS = tuple(f"+120255501{n:02}" for n in range(100))


class PlusDeNumero(Exception):
    """Tous les numéros réservés aux comptes de test sont pris."""


async def est_un_essai(session: AsyncSession, utilisateur_id: UUID) -> bool:
    return (
        await session.scalar(
            select(CompteEssai.id).where(CompteEssai.utilisateur_id == utilisateur_id)
        )
        is not None
    )


async def situation(session: AsyncSession, chat_id: int) -> tuple[Utilisateur, str | None] | None:
    """Le propriétaire qui parle dans cette conversation, et le mode où il se trouve (`None` : son
    propre compte). Rien si la personne n'est pas, à cet instant, un administrateur actif."""
    liaison = await session.scalar(
        select(LiaisonTelegram).where(LiaisonTelegram.chat_id == chat_id).with_for_update()
    )
    if liaison is None:
        return None
    essai = await session.scalar(
        select(CompteEssai).where(CompteEssai.utilisateur_id == liaison.utilisateur_id)
    )
    proprietaire = await session.get(
        Utilisateur, essai.proprietaire_id if essai else liaison.utilisateur_id
    )
    if proprietaire is None or not proprietaire.est_actif or ROLE_ADMIN not in proprietaire.roles:
        return None
    return proprietaire, essai.mode if essai else None


async def _compte_du_mode(session: AsyncSession, proprietaire_id: UUID, mode: str) -> Utilisateur:
    trouve = await session.scalar(
        select(Utilisateur)
        .join(CompteEssai, CompteEssai.utilisateur_id == Utilisateur.id)
        .where(
            CompteEssai.proprietaire_id == proprietaire_id,
            CompteEssai.mode == mode,
            Utilisateur.est_actif,
        )
    )
    if trouve is not None:
        return trouve
    # Un compte de test supprimé depuis « Mon compte » laisse la place à un neuf.
    await session.execute(
        delete(CompteEssai).where(
            CompteEssai.proprietaire_id == proprietaire_id, CompteEssai.mode == mode
        )
    )
    pris = set(
        await session.scalars(
            select(Utilisateur.telephone).where(Utilisateur.telephone.in_(NUMEROS))
        )
    )
    libre = next((n for n in NUMEROS if n not in pris), None)
    if libre is None:
        raise PlusDeNumero
    compte = Utilisateur(
        telephone=libre,
        nom=f"Test {MODES[mode]}",
        mot_de_passe_hash=PasswordHasher().hash(secrets.token_urlsafe(32)),
        roles=[],
    )
    session.add(compte)
    await session.flush()
    session.add(CompteEssai(utilisateur_id=compte.id, proprietaire_id=proprietaire_id, mode=mode))
    return compte


async def passer(
    session: AsyncSession, chat_id: int, mode: str
) -> tuple[Utilisateur, str | None] | None:
    """Passe la conversation au compte de ce mode, ou rend la sienne au propriétaire (`fin`).
    Renvoie le compte maintenant relié ; rien si la personne n'en a pas le droit."""
    if mode != FIN and mode not in MODES:
        return None
    ici = await situation(session, chat_id)
    if ici is None:
        return None
    proprietaire, _ = ici
    liaison = await session.scalar(
        select(LiaisonTelegram).where(LiaisonTelegram.chat_id == chat_id)
    )
    assert liaison is not None
    voulu = None if mode == FIN else mode
    compte = (
        proprietaire if voulu is None else await _compte_du_mode(session, proprietaire.id, voulu)
    )
    if compte.id == liaison.utilisateur_id:
        return compte, voulu
    quitte, nom_telegram = liaison.utilisateur_id, liaison.nom_telegram
    # Ce compte a pu être relié ailleurs (autre téléphone du propriétaire) : une seule liaison.
    await session.execute(
        delete(LiaisonTelegram).where(
            (LiaisonTelegram.chat_id == chat_id) | (LiaisonTelegram.utilisateur_id == compte.id)
        )
    )
    session.add(
        LiaisonTelegram(utilisateur_id=compte.id, chat_id=chat_id, nom_telegram=nom_telegram)
    )
    if quitte != proprietaire.id:
        # Sinon la mini-app rouvrirait la session du mode précédent. Les sessions du propriétaire,
        # elles, ne sont jamais touchées.
        await session.execute(
            delete(JetonRafraichissement).where(JetonRafraichissement.utilisateur_id == quitte)
        )
    journaliser(
        session,
        JournalAudit,
        action="telegram.mode_test",
        acteur_id=proprietaire.id,
        objet_type="utilisateur",
        objet_id=compte.id,
        details={"mode": mode},
    )
    await session.commit()
    return compte, voulu
