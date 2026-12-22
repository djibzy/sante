"""Une annonce peut être « pourvue ».

Révision : 0002
Précédente : 0001
Créée le : 2026-12-22 17:20:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NOM = op.f("ck_annonces_statut_valide")


def upgrade() -> None:
    op.drop_constraint(NOM, "annonces", type_="check")
    op.create_check_constraint(
        NOM, "annonces", "statut IN ('proposee', 'publiee', 'refusee', 'retiree', 'pourvue')"
    )


def downgrade() -> None:
    op.execute("UPDATE annonces SET statut = 'retiree' WHERE statut = 'pourvue'")
    op.drop_constraint(NOM, "annonces", type_="check")
    op.create_check_constraint(
        NOM, "annonces", "statut IN ('proposee', 'publiee', 'refusee', 'retiree')"
    )
