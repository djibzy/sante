"""Demandes d'accord avant publication

Révision : 0006
Précédente : 0004
Créée le : 2026-12-29 03:21:07.720010
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:

    op.create_table(
        "demandes_publication",
        sa.Column("genre", sa.String(length=40), nullable=False),
        sa.Column("geste", sa.String(length=60), nullable=False),
        sa.Column("objet_id", sa.Uuid(), nullable=False),
        sa.Column("titre", sa.String(length=200), nullable=False),
        sa.Column("corps", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("auteur_id", sa.Uuid(), nullable=False),
        sa.Column("etat", sa.String(length=12), nullable=False),
        sa.Column("motif", sa.String(length=500), server_default="", nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decide_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decide_par", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "etat IN ('en_attente', 'approuvee', 'renvoyee', 'annulee')",
            name=op.f("ck_demandes_publication_etat_valide"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_demandes_publication")),
    )
    op.create_index(
        op.f("ix_demandes_publication_auteur_id"),
        "demandes_publication",
        ["auteur_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_demandes_publication_etat"), "demandes_publication", ["etat"], unique=False
    )
    op.create_index(
        op.f("ix_demandes_publication_objet_id"), "demandes_publication", ["objet_id"], unique=False
    )
    op.create_index(
        "uq_demandes_publication_en_attente",
        "demandes_publication",
        ["geste", "objet_id"],
        unique=True,
        postgresql_where=sa.text("etat = 'en_attente'"),
    )


def downgrade() -> None:

    op.drop_index(
        "uq_demandes_publication_en_attente",
        table_name="demandes_publication",
        postgresql_where=sa.text("etat = 'en_attente'"),
    )
    op.drop_index(op.f("ix_demandes_publication_objet_id"), table_name="demandes_publication")
    op.drop_index(op.f("ix_demandes_publication_etat"), table_name="demandes_publication")
    op.drop_index(op.f("ix_demandes_publication_auteur_id"), table_name="demandes_publication")
    op.drop_table("demandes_publication")
