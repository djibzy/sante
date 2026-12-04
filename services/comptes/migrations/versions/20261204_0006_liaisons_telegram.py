"""Bot Telegram : un compte se relie à sa conversation avec le bot ; un code peut aussi servir à
cette liaison.

Révision : 0006
Précédente : 0005
Créée le : 2026-12-04 02:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "liaisons_telegram",
        sa.Column("utilisateur_id", sa.Uuid(), nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("nom_telegram", sa.String(length=120), nullable=False),
        sa.Column(
            "relie_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["utilisateur_id"],
            ["utilisateurs.id"],
            name=op.f("fk_liaisons_telegram_utilisateur_id_utilisateurs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_liaisons_telegram")),
        sa.UniqueConstraint("chat_id", name=op.f("uq_liaisons_telegram_chat_id")),
        sa.UniqueConstraint("utilisateur_id", name=op.f("uq_liaisons_telegram_utilisateur_id")),
    )
    op.drop_constraint(
        op.f("ck_codes_verification_objet_valide"), "codes_verification", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_codes_verification_objet_valide"),
        "codes_verification",
        "objet IN ('mot_de_passe', 'telegram')",
    )


def downgrade() -> None:
    op.execute("DELETE FROM codes_verification WHERE objet = 'telegram'")
    op.drop_constraint(
        op.f("ck_codes_verification_objet_valide"), "codes_verification", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_codes_verification_objet_valide"),
        "codes_verification",
        "objet IN ('mot_de_passe')",
    )
    op.drop_table("liaisons_telegram")
