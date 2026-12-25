"""La vie d'un contrat : ses suspensions, et ce que son forfait doit pour un mois."""

from collections import defaultdict
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from prestations import calendrier
from prestations.etats import StatutContrat
from prestations.models import Contrat, Suspension


async def suspensions(
    session: AsyncSession, contrats: Collection[UUID]
) -> dict[UUID, list[Suspension]]:
    """Les périodes de suspension de chaque contrat."""
    trouvees: dict[UUID, list[Suspension]] = defaultdict(list)
    for s in await session.scalars(
        select(Suspension).where(Suspension.contrat_id.in_(contrats)).order_by(Suspension.debut_le)
    ):
        trouvees[s.contrat_id].append(s)
    return trouvees


async def suivre_le_statut(session: AsyncSession, contrat: Contrat) -> None:
    """Ouvre ou ferme la suspension selon le statut qui vient d'être choisi. Terminer un contrat
    suspendu laisse sa suspension ouverte : ses derniers jours ne sont pas dus."""
    en_cours = await session.scalar(
        select(Suspension).where(Suspension.contrat_id == contrat.id, Suspension.fin_le.is_(None))
    )
    aujourd_hui = calendrier.aujourd_hui()
    if contrat.statut == StatutContrat.SUSPENDU and en_cours is None:
        session.add(Suspension(contrat_id=contrat.id, debut_le=aujourd_hui))
    elif contrat.statut == StatutContrat.ACTIF and en_cours is not None:
        en_cours.fin_le = max(aujourd_hui, en_cours.debut_le)


def suspendu_le(jour: date, periodes: Sequence[Suspension]) -> bool:
    return any(p.debut_le <= jour and (p.fin_le is None or jour < p.fin_le) for p in periodes)


@dataclass(frozen=True)
class JoursDus:
    """Les jours du mois que le forfait compte, sur ceux du mois."""

    dus: int
    du_mois: int

    def part(self, forfait: int) -> int:
        exact = Decimal(forfait) * self.dus / self.du_mois
        return int(exact.quantize(Decimal(1), ROUND_HALF_UP))


def jours_dus(
    contrat: Contrat, periodes: Sequence[Suspension], debut: datetime, fin: datetime
) -> JoursDus:
    """Jour par jour : dans le contrat et hors suspension. Sans prorata, le premier et le dernier
    mois comptent entiers ; une suspension, elle, n'est jamais due."""
    premier = debut.date()
    jours = [premier + timedelta(days=n) for n in range((fin - debut).days)]
    au_contrat = [
        jour
        for jour in jours
        if contrat.debut_le <= jour and (contrat.fin_le is None or jour <= contrat.fin_le)
    ]
    actifs = [jour for jour in au_contrat if not suspendu_le(jour, periodes)]
    if contrat.forfait_au_prorata or not actifs:
        return JoursDus(len(actifs), len(jours))
    return JoursDus(len(jours) - (len(au_contrat) - len(actifs)), len(jours))
