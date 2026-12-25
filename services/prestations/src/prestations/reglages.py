"""Ce que la gestion règle à l'écran : coordonnées et mentions des factures, délai de paiement,
coût d'un passage, règle des pièces perdues, second code exigé."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from prestations.config import ParametresPrestations
from prestations.models import Reglages


@dataclass(frozen=True)
class Emetteur:
    """Ce qui s'imprime en tête et au bas d'un relevé ou d'une facture."""

    nom: str
    coordonnees: str
    mentions_legales: str


async def lire(session: AsyncSession) -> Reglages:
    """Les réglages en cours ; ceux par défaut tant que rien n'a été enregistré."""
    return await session.get(Reglages, 1) or Reglages(
        id=1,
        coordonnees="",
        mentions_legales="",
        delai_paiement_jours=30,
        cout_passage=None,
        regle_pieces_perdues="",
        delai_piece_perdue_jours=None,
        second_code_exige=False,
    )


async def a_modifier(session: AsyncSession) -> Reglages:
    """La ligne des réglages, créée au besoin et verrouillée."""
    await session.execute(insert(Reglages).values(id=1).on_conflict_do_nothing())
    requete = select(Reglages).with_for_update().execution_options(populate_existing=True)
    return (await session.scalars(requete)).one()


def emetteur(reglages: Reglages, parametres: ParametresPrestations) -> Emetteur:
    return Emetteur(
        nom=parametres.nom_service,
        coordonnees=reglages.coordonnees or parametres.coordonnees,
        mentions_legales=reglages.mentions_legales or parametres.mentions_legales,
    )


def suite_piece_perdue(reglages: Reglages) -> str:
    """La phrase du relevé quand il manque des pièces, selon la règle de la gestion."""
    if reglages.regle_pieces_perdues:
        return reglages.regle_pieces_perdues
    delai = reglages.delai_piece_perdue_jours
    sous = f" sous {delai} jours" if delai else ""
    return f"Nous les recherchons ; une pièce perdue vous sera remplacée ou remboursée{sous}."
