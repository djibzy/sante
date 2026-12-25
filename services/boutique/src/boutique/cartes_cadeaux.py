"""Cartes cadeaux d'un montant libre (« 10 000 FCFA chez Bibou »).

L'équipe vend la carte une fois l'argent reçu et donne son code. Le code se saisit au moment de
commander, ou se présente à la boutique ; la carte paie ce qu'elle peut, le reste se règle comme
d'habitude, et ce qui n'est pas dépensé reste dessus. L'argent est entré en caisse à la vente :
le tableau de bord ne recompte pas un paiement fait avec une carte. Ce qui a été payé avec une
carte revient sur la carte, jamais en espèces.
"""

import secrets
from collections import defaultdict
from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.commandes.cycle import Moyen
from boutique.models import CarteCadeau, Commande, Paiement, Remboursement

# Sans I, O, 0 ni 1 : un code se recopie à la main ou se dicte au téléphone.
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
MONTANT_MIN, MONTANT_MAX = 1_000, 1_000_000


class CarteRefusee(Exception):
    """Code inconnu, carte vide ou expirée : le motif est montré au client."""


def nouveau_code() -> str:
    blocs = ("".join(secrets.choice(ALPHABET) for _ in range(4)) for _ in range(2))
    return "BIBOU-" + "-".join(blocs)


def normaliser(code: str) -> str:
    return "".join(code.split()).upper()


async def trouver(
    session: AsyncSession, saisi: str, aujourd_hui: date, *, verrouiller: bool = False
) -> CarteCadeau:
    """La carte si elle peut payer ; `verrouiller` : deux commandes simultanées ne dépensent pas
    deux fois le même argent."""
    requete = (
        select(CarteCadeau)
        .where(CarteCadeau.code == normaliser(saisi))
        .execution_options(populate_existing=True)
    )
    if verrouiller:
        requete = requete.with_for_update()
    carte = await session.scalar(requete)
    if carte is None or not carte.est_active:
        raise CarteRefusee("Cette carte cadeau n'existe pas. Vérifiez le code.")
    if carte.expire_le is not None and aujourd_hui > carte.expire_le:
        raise CarteRefusee(f"Cette carte cadeau a expiré le {carte.expire_le:%d/%m/%Y}.")
    if carte.solde == 0:
        raise CarteRefusee("Cette carte cadeau est entièrement dépensée.")
    return carte


def payer(commande: Commande, carte: CarteCadeau, reste: int, acteur_id: UUID | None) -> Paiement:
    """Paie avec la carte ce qu'elle peut du reste ; la carte est déjà verrouillée."""
    montant = min(carte.solde, reste)
    carte.solde -= montant
    commande.montant_paye = (commande.montant_paye or 0) + montant
    return Paiement(
        montant=montant,
        moyen=Moyen.CARTE_CADEAU,
        reference=carte.code,
        encaisse_par=acteur_id,
    )


def paye_par_carte(commande: Commande) -> dict[str, int]:
    """Ce que chaque carte a payé sur la commande, moins ce qui lui a déjà été rendu."""
    par_code: dict[str, int] = defaultdict(int)
    for paiement in commande.paiements:
        if paiement.moyen == Moyen.CARTE_CADEAU and paiement.reference:
            par_code[paiement.reference] += paiement.montant
    for rendu in commande.remboursements:
        if rendu.moyen == Moyen.CARTE_CADEAU and rendu.reference:
            par_code[rendu.reference] -= rendu.montant
    return {code: montant for code, montant in par_code.items() if montant > 0}


async def rendre_sur_la_carte(
    session: AsyncSession, commande: Commande, du: int, acteur_id: UUID | None
) -> int:
    """Remet sur les cartes ce qui est dû au client, dans la limite de ce qu'elles ont payé."""
    total = 0
    for code, paye in paye_par_carte(commande).items():
        montant = min(du - total, paye)
        if montant <= 0:
            break
        carte = await session.scalar(
            select(CarteCadeau).where(CarteCadeau.code == code).with_for_update()
        )
        if carte is None:
            continue
        carte.solde += montant
        commande.montant_paye -= montant
        commande.remboursements.append(
            Remboursement(
                montant=montant,
                moyen=Moyen.CARTE_CADEAU,
                reference=code,
                motif="Remis sur la carte cadeau",
                rembourse_par=acteur_id,
            )
        )
        total += montant
    return total
