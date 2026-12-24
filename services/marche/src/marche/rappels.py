"""Les commandes restées sans réponse : la boutique est rappelée au bout de deux heures, l'équipe
prévenue au bout d'un jour, ou tout de suite si la boutique n'a ni Telegram ni SMS. Jamais la nuit.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import InstrumentedAttribute

from marche.commandes import maintenant
from marche.config import ParametresMarche
from marche.messager import ecrire, ecrire_equipe
from marche.models import Boutique, Commande, SousCommande, StatutCommande

JOURNEE = range(8, 20)  # heures de Bamako (UTC)


@dataclass(frozen=True)
class Attente:
    part_id: UUID
    reference: str
    boutique_id: UUID
    boutique: str
    telephone: str
    vendeur: UUID | None


async def _en_attente(
    session: AsyncSession, heures: int, colonne: InstrumentedAttribute[datetime | None]
) -> list[list[Attente]]:
    """Les parts pas encore préparées depuis ``heures``, réunies par boutique."""
    lignes = await session.execute(
        select(
            SousCommande.id,
            Commande.reference,
            Boutique.id,
            Boutique.nom,
            Boutique.telephone,
            Boutique.proprietaire_id,
        )
        .join(SousCommande.commande)
        .join(SousCommande.boutique)
        .where(
            SousCommande.statut == StatutCommande.RECUE,
            SousCommande.cree_le < maintenant() - timedelta(hours=heures),
            colonne.is_(None),
        )
        .order_by(SousCommande.id)
    )
    par_boutique: dict[UUID, list[Attente]] = defaultdict(list)
    for ligne in lignes.all():
        attente = Attente(*ligne)
        par_boutique[attente.boutique_id].append(attente)
    return list(par_boutique.values())


def _references(parts: list[Attente]) -> str:
    suite = "…" if len(parts) > 5 else ""
    return ", ".join(p.reference for p in parts[:5]) + suite


async def _alerter(parametres: ParametresMarche, parts: list[Attente], raison: str) -> bool:
    texte = (
        f"{parts[0].boutique} n'a pas préparé {len(parts)} commande(s) : "
        f"{_references(parts)}. {raison} "
        f"Appelez la boutique : {parts[0].telephone or 'numéro absent'}. "
        f"{parametres.url_publique}/equipe"
    )
    return await ecrire_equipe(parametres, texte) >= 0


async def rappeler(sessions: async_sessionmaker[AsyncSession], parametres: ParametresMarche) -> int:
    """Renvoie le nombre de messages partis. Si Comptes ne répond pas, rien n'est noté : le passage
    suivant réessaie."""
    if maintenant().hour not in JOURNEE or not parametres.url_comptes:
        return 0
    partis = 0
    async with sessions() as session:

        async def noter(parts: list[Attente], **valeurs: object) -> None:
            await session.execute(
                update(SousCommande)
                .where(SousCommande.id.in_([p.part_id for p in parts]))
                .values(**valeurs)
                .execution_options(synchronize_session=False)
            )
            await session.commit()

        for parts in await _en_attente(session, parametres.rappel_heures, SousCommande.rappel_le):
            lien = f"{parametres.url_publique}/vendeur"
            joints = await ecrire(
                parametres,
                parts[0].vendeur,
                f"{parts[0].boutique} : {len(parts)} commande(s) attendent votre réponse "
                f"depuis plus de {parametres.rappel_heures} h ({_references(parts)}). "
                f"Préparez, ou annulez : {lien}",
                f"Le marche Yasal : des clients attendent votre reponse. {lien}",
            )
            if joints < 0:
                return partis
            partis += joints
            if joints == 0:
                if not await _alerter(parametres, parts, "Elle ne reçoit aucun message."):
                    return partis
                await noter(parts, rappel_le=maintenant(), alerte_le=maintenant())
            else:
                await noter(parts, rappel_le=maintenant())
        for parts in await _en_attente(session, parametres.alerte_heures, SousCommande.alerte_le):
            raison = f"Le client attend depuis plus de {parametres.alerte_heures} h."
            if not await _alerter(parametres, parts, raison):
                return partis
            partis += 1
            await noter(parts, alerte_le=maintenant())
    return partis
