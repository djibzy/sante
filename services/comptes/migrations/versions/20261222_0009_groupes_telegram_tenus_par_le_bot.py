"""Groupes Telegram tenus par le bot, et bouton sous un message privé.

Révision : 0009
Précédente : 0008
Créée le : 2026-12-22 21:17:17.008133
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "groupes_telegram",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("titre", sa.String(length=160), nullable=False),
        sa.Column("source", sa.String(length=30), nullable=False),
        sa.Column("sujet_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "permissions", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
        sa.Column(
            "relie_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_groupes_telegram")),
        sa.UniqueConstraint("chat_id", name=op.f("uq_groupes_telegram_chat_id")),
    )
    op.add_column(
        "messages_telegram",
        sa.Column(
            "bouton", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
    )


def downgrade() -> None:
    op.drop_column("messages_telegram", "bouton")
    op.drop_table("groupes_telegram")
