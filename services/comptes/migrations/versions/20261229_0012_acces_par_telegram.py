"""Créer son compte ou retrouver son mot de passe par Telegram ; numéro du Telegram relié.

Révision : 0012
Précédente : 0011
Créée le : 2026-12-29 01:02:19.950257
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "acces_telegram",
        sa.Column("jeton_empreinte", sa.String(length=64), nullable=False),
        sa.Column("telephone", sa.String(length=20), nullable=False),
        sa.Column("espace", sa.String(length=20), nullable=True),
        sa.Column("chat_id", sa.BigInteger(), nullable=True),
        sa.Column("nom_telegram", sa.String(length=120), nullable=True),
        sa.Column("prouve_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("par_contact", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("code_empreinte", sa.String(length=64), nullable=True),
        sa.Column("essais", sa.Integer(), server_default="0", nullable=False),
        sa.Column("envois", sa.Integer(), server_default="0", nullable=False),
        sa.Column("expire_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("utilise_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_acces_telegram")),
        sa.UniqueConstraint("jeton_empreinte", name=op.f("uq_acces_telegram_jeton_empreinte")),
    )
    op.create_index(op.f("ix_acces_telegram_chat_id"), "acces_telegram", ["chat_id"], unique=False)
    op.create_index(
        op.f("ix_acces_telegram_telephone"), "acces_telegram", ["telephone"], unique=False
    )
    op.add_column("liaisons_telegram", sa.Column("telephone", sa.String(length=20), nullable=True))
    op.create_unique_constraint(
        op.f("uq_liaisons_telegram_telephone"), "liaisons_telegram", ["telephone"]
    )


def downgrade() -> None:
    op.drop_constraint(op.f("uq_liaisons_telegram_telephone"), "liaisons_telegram", type_="unique")
    op.drop_column("liaisons_telegram", "telephone")
    op.drop_index(op.f("ix_acces_telegram_telephone"), table_name="acces_telegram")
    op.drop_index(op.f("ix_acces_telegram_chat_id"), table_name="acces_telegram")
    op.drop_table("acces_telegram")
