"""Boîte d'envoi du relais SMS : texte court d'un rappel pour un compte non relié au bot.

Révision : 0008
Précédente : 0007
Créée le : 2026-12-16 15:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "messages_sms",
        sa.Column("utilisateur_id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(length=30), nullable=False),
        sa.Column("texte", sa.String(length=160), nullable=False),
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
            name=op.f("fk_messages_sms_utilisateur_id_utilisateurs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_messages_sms")),
    )
    op.create_index(
        "ix_messages_sms_a_envoyer",
        "messages_sms",
        ["cree_le"],
        unique=False,
        postgresql_where=sa.text("envoye_le IS NULL AND abandonne_le IS NULL"),
    )
    op.create_index(
        op.f("ix_messages_sms_utilisateur_id"), "messages_sms", ["utilisateur_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_messages_sms_utilisateur_id"), table_name="messages_sms")
    op.drop_index("ix_messages_sms_a_envoyer", table_name="messages_sms")
    op.drop_table("messages_sms")
