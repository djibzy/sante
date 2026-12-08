"""Studio : services de communication (gestion des pages, contenus, site web, identité
visuelle) dans les demandes et les contrats, et besoins décrits par la structure.

Révision : 0004
Précédente : 0003
Créée le : 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

AVANT = "service IN ('entretien_linge')"
APRES = (
    "service IN ('entretien_linge', 'gestion_pages', 'creation_contenus', 'site_web', "
    "'identite_visuelle')"
)


def _contrainte(table: str, condition: str) -> None:
    op.drop_constraint(op.f(f"ck_{table}_service_valide"), table, type_="check")
    op.create_check_constraint(op.f(f"ck_{table}_service_valide"), table, condition)


def upgrade() -> None:
    op.add_column(
        "demandes", sa.Column("besoins", postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )
    for table in ("demandes", "contrats"):
        _contrainte(table, APRES)


def downgrade() -> None:
    op.execute("DELETE FROM demandes WHERE service <> 'entretien_linge'")
    for table in ("demandes", "contrats"):
        _contrainte(table, AVANT)
    op.drop_column("demandes", "besoins")
