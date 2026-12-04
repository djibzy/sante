"""Boîte d'envoi du bot Telegram : messages des produits (rappels, annonces) aux comptes reliés.

Révision : 0007
Précédente : 0006
Créée le : 2026-12-04 03:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "messages_telegram",
        sa.Column("utilisateur_id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(length=30), nullable=False),
        sa.Column("texte", sa.String(length=4000), nullable=False),
        sa.Column("essais", sa.Integer(), server_default="0", nullable=False),
        sa.Column("envoye_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("abandonne_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["utilisateur_id"],
            ["utilisateurs.id"],
            name=op.f("fk_messages_telegram_utilisateur_id_utilisateurs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_messages_telegram")),
    )
    op.create_index(
        "ix_messages_telegram_a_envoyer",
        "messages_telegram",
        ["cree_le"],
        unique=False,
        postgresql_where=sa.text("envoye_le IS NULL AND abandonne_le IS NULL"),
    )
    op.create_index(
        op.f("ix_messages_telegram_utilisateur_id"),
        "messages_telegram",
        ["utilisateur_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_messages_telegram_utilisateur_id"), table_name="messages_telegram")
    op.drop_index("ix_messages_telegram_a_envoyer", table_name="messages_telegram")
    op.drop_table("messages_telegram")
