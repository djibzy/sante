"""Univers « Papeterie professionnelle » et prix dégressifs (paliers de quantité) des produits.

Révision : 0023
Précédente : 0022
Créée le : 2026-12-07 21:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "produits",
        sa.Column(
            "paliers",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
    )
    op.drop_constraint(op.f("ck_rayons_univers_valide"), "rayons", type_="check")
    op.create_check_constraint(
        op.f("ck_rayons_univers_valide"),
        "rayons",
        "univers IN ('tenues', 'equipement', 'campagnes', 'papeterie')",
    )


def downgrade() -> None:
    # Les rayons de papeterie reviennent dans « Kits et matériel » plutôt que d'être perdus.
    op.execute("UPDATE rayons SET univers = 'equipement' WHERE univers = 'papeterie'")
    op.drop_constraint(op.f("ck_rayons_univers_valide"), "rayons", type_="check")
    op.create_check_constraint(
        op.f("ck_rayons_univers_valide"),
        "rayons",
        "univers IN ('tenues', 'equipement', 'campagnes')",
    )
    op.drop_column("produits", "paliers")
