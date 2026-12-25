"""Parrainage : une cliente donne son code à une collègue, chacune a sa réduction.

La collègue l'utilise sur sa première commande. Quand cette commande est remise, la marraine
reçoit un code de remerciement, à elle seule, valable une fois. Éteint tant que le propriétaire
n'a pas choisi la réduction dans les réglages ; l'éteindre arrête les codes donnés, mais les
remerciements déjà gagnés restent valables.
"""

import secrets
from datetime import timedelta
from uuid import UUID

from sqlalchemy import exists, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.cartes_cadeaux import ALPHABET
from boutique.commandes.cycle import Statut
from boutique.commandes.tarifs import aujourd_hui
from boutique.models import CodePromo, Commande, Notification, ReglageBoutique
from boutique.notifications import messages

REGLAGE = "parrainage_pourcent"
PARRAINAGE, RECOMPENSE = "parrainage", "recompense"
VALIDITE_RECOMPENSE = timedelta(days=180)


async def pourcent(session: AsyncSession) -> int | None:
    reglage = await session.get(ReglageBoutique, REGLAGE)
    return int(reglage.valeur) if reglage and reglage.valeur else None


async def regler(session: AsyncSession, nouveau: int | None) -> int | None:
    """Change la réduction (vide : éteint) et l'applique aux codes déjà donnés ; rend l'ancienne."""
    avant = await pourcent(session)
    reglage = await session.get(ReglageBoutique, REGLAGE, with_for_update=True)
    valeur = str(nouveau) if nouveau else None
    if reglage is None:
        session.add(ReglageBoutique(cle=REGLAGE, valeur=valeur))
    else:
        reglage.valeur = valeur
    changements: dict[str, object] = {"est_actif": nouveau is not None}
    if nouveau is not None:
        changements["valeur"] = nouveau
    await session.execute(
        update(CodePromo).where(CodePromo.origine == PARRAINAGE).values(**changements)
    )
    return avant


def _code(prefixe: str) -> str:
    return prefixe + "".join(secrets.choice(ALPHABET) for _ in range(6))


async def code_de(session: AsyncSession, client_id: UUID) -> CodePromo | None:
    """Le code personnel du compte, créé la première fois ; rien tant que la boutique ne lui a
    pas remis une commande (on recommande ce qu'on a reçu)."""
    reduction = await pourcent(session)
    if reduction is None:
        return None
    deja = await session.scalar(
        select(CodePromo).where(CodePromo.client_id == client_id, CodePromo.origine == PARRAINAGE)
    )
    if deja is not None:
        return deja
    telephone = await session.scalar(
        select(Commande.telephone)
        .where(Commande.client_id == client_id, Commande.statut == Statut.LIVREE)
        .order_by(Commande.cree_le.desc())
        .limit(1)
    )
    if telephone is None:
        return None
    code = CodePromo(
        code=_code("AMI-"),
        libelle="Offert par une collègue",
        nature="pourcentage",
        valeur=reduction,
        debut=aujourd_hui(),
        origine=PARRAINAGE,
        client_id=client_id,
        telephone=telephone,
    )
    session.add(code)
    await session.flush()
    return code


async def recompenser(session: AsyncSession, commande: Commande) -> None:
    """La commande d'une filleule vient d'être remise : sa marraine reçoit son remerciement."""
    if not commande.code_promo:
        return
    code = await session.scalar(
        select(CodePromo).where(
            CodePromo.code == commande.code_promo, CodePromo.origine == PARRAINAGE
        )
    )
    if code is None or not code.telephone:
        return
    if await session.scalar(select(exists().where(CodePromo.filleul_commande_id == commande.id))):
        return
    fin = aujourd_hui() + VALIDITE_RECOMPENSE
    merci = CodePromo(
        code=_code("MERCI-"),
        libelle="Merci pour votre parrainage",
        nature="pourcentage",
        valeur=code.valeur,
        debut=aujourd_hui(),
        fin=fin,
        utilisations_max=1,
        origine=RECOMPENSE,
        client_id=code.client_id,
        telephone=code.telephone,
        filleul_commande_id=commande.id,
    )
    session.add(merci)
    session.add(
        Notification(
            canal="sms",
            destinataire=code.telephone,
            message=messages.parrainage(merci.code, merci.valeur, fin),
            etat="a_envoyer",
        )
    )
