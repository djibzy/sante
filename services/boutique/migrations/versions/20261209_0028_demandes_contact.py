"""Demandes de contact : messages laissés sur la page « Nous contacter ».

Révision : 0028
Précédente : 0027
Créée le : 2026-12-09 23:36:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0028"
down_revision: str | None = "0027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "demandes_contact",
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("telephone", sa.String(length=20), nullable=False),
        sa.Column("objet", sa.String(length=20), nullable=False),
        sa.Column("reference", sa.String(length=20), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("traitee_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("traitee_par", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "objet IN ('question', 'commande', 'structure', 'partenariat', 'autre')",
            name=op.f("ck_demandes_contact_objet_valide"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_demandes_contact")),
    )
    op.create_index(
        "ix_demandes_contact_a_traiter",
        "demandes_contact",
        ["cree_le"],
        unique=False,
        postgresql_where=sa.text("traitee_le IS NULL"),
    )


def downgrade() -> None:
    op.drop_index(
        "ix_demandes_contact_a_traiter",
        table_name="demandes_contact",
        postgresql_where=sa.text("traitee_le IS NULL"),
    )
    op.drop_table("demandes_contact")
