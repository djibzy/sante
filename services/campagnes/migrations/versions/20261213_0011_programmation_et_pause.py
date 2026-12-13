"""Programmation des plans digitaux et pause d'une campagne.

Un plan reçoit une heure d'ouverture et une heure de fermeture, toutes deux facultatives : les
plans existants restent ouverts dès leur publication, jusqu'à la fin de leur jour. Une campagne
peut être « en pause » : la contrainte sur son étape admet cette nouvelle valeur.

Révision : 0011
Précédente : 0010
Créée le : 2026-12-13 16:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

AVANT = "cycle IN ('brouillon', 'pret', 'en_cours', 'cloturee', 'archivee')"
APRES = "cycle IN ('brouillon', 'pret', 'en_cours', 'en_pause', 'cloturee', 'archivee')"


def upgrade() -> None:
    op.add_column("plans_digitaux", sa.Column("ouvre_le", sa.DateTime(timezone=True)))
    op.add_column("plans_digitaux", sa.Column("ferme_le", sa.DateTime(timezone=True)))
    op.create_check_constraint(
        op.f("ck_plans_digitaux_programmation"),
        "plans_digitaux",
        "ouvre_le IS NULL OR ferme_le IS NULL OR ferme_le > ouvre_le",
    )
    op.drop_constraint(op.f("ck_campagnes_cycle_valide"), "campagnes", type_="check")
    op.create_check_constraint(op.f("ck_campagnes_cycle_valide"), "campagnes", APRES)


def downgrade() -> None:
    op.execute("UPDATE campagnes SET cycle = 'en_cours' WHERE cycle = 'en_pause'")
    op.drop_constraint(op.f("ck_campagnes_cycle_valide"), "campagnes", type_="check")
    op.create_check_constraint(op.f("ck_campagnes_cycle_valide"), "campagnes", AVANT)
    op.drop_constraint(op.f("ck_plans_digitaux_programmation"), "plans_digitaux", type_="check")
    op.drop_column("plans_digitaux", "ferme_le")
    op.drop_column("plans_digitaux", "ouvre_le")
