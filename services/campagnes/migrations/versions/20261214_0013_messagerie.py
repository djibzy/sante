"""Centre de messagerie : salons et conversations privées d'une campagne.

Trois tables neuves : les fils (`conversations`), leurs messages (`messages`, jamais modifiés,
seulement retirés avec un motif) et où en est chaque compte dans chaque fil (`lectures`). Rien
ne change dans les tables existantes.

Révision : 0013
Précédente : 0012
Créée le : 2026-12-14 17:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("salon", sa.String(length=12), nullable=True),
        sa.Column("compte_a", sa.Uuid(), nullable=True),
        sa.Column("compte_b", sa.Uuid(), nullable=True),
        sa.Column("nom_a", sa.String(length=120), nullable=False),
        sa.Column("nom_b", sa.String(length=120), nullable=False),
        sa.Column("prive_cle", sa.String(length=80), nullable=True),
        sa.Column("ecriture", sa.String(length=12), server_default="tous", nullable=False),
        sa.Column("dernier_numero", sa.Integer(), nullable=False),
        sa.Column("dernier_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "modifie_le",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "ecriture IN ('tous', 'coordination')", name=op.f("ck_conversations_ecriture_valide")
        ),
        sa.CheckConstraint(
            "salon IS NULL OR salon IN ('equipe', 'benevoles', 'partenaires')",
            name=op.f("ck_conversations_salon_valide"),
        ),
        sa.CheckConstraint(
            "(salon IS NOT NULL AND compte_a IS NULL AND compte_b IS NULL) OR (salon IS NULL AND prive_cle IS NOT NULL)",
            name=op.f("ck_conversations_salon_ou_prive"),
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_conversations_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_conversations")),
        sa.UniqueConstraint("campagne_id", "prive_cle", name="uq_conversations_prive"),
        sa.UniqueConstraint("campagne_id", "salon", name="uq_conversations_salon"),
    )
    op.create_index("ix_conversations_compte_a", "conversations", ["compte_a"], unique=False)
    op.create_index("ix_conversations_compte_b", "conversations", ["compte_b"], unique=False)
    op.create_table(
        "lectures",
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("compte_id", sa.Uuid(), nullable=False),
        sa.Column("lu_jusqu_a", sa.Integer(), nullable=False),
        sa.Column("prevenu", sa.Boolean(), nullable=False),
        sa.Column("muet", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            name=op.f("fk_lectures_conversation_id_conversations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("conversation_id", "compte_id", name=op.f("pk_lectures")),
    )
    op.create_index("ix_lectures_compte", "lectures", ["compte_id"], unique=False)
    op.create_table(
        "messages",
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("numero", sa.Integer(), nullable=False),
        sa.Column("auteur_compte", sa.Uuid(), nullable=True),
        sa.Column("auteur_nom", sa.String(length=120), nullable=False),
        sa.Column("auteur_role", sa.String(length=24), nullable=False),
        sa.Column("texte", sa.String(length=1000), nullable=False),
        sa.Column("reponse_a", sa.Uuid(), nullable=True),
        sa.Column("important", sa.Boolean(), nullable=False),
        sa.Column("epingle", sa.Boolean(), nullable=False),
        sa.Column("envoye_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retire_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retire_par", sa.String(length=120), nullable=False),
        sa.Column("motif_retrait", sa.String(length=200), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            name=op.f("fk_messages_conversation_id_conversations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reponse_a"],
            ["messages.id"],
            name=op.f("fk_messages_reponse_a_messages"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_messages")),
        sa.UniqueConstraint("conversation_id", "numero", name="uq_messages_numero"),
    )
    op.create_index("ix_messages_auteur", "messages", ["auteur_compte"], unique=False)
    op.create_index(
        "ix_messages_epingles",
        "messages",
        ["conversation_id"],
        unique=False,
        postgresql_where=sa.text("epingle"),
    )


def downgrade() -> None:
    op.drop_index(
        "ix_messages_epingles", table_name="messages", postgresql_where=sa.text("epingle")
    )
    op.drop_index("ix_messages_auteur", table_name="messages")
    op.drop_table("messages")
    op.drop_index("ix_lectures_compte", table_name="lectures")
    op.drop_table("lectures")
    op.drop_index("ix_conversations_compte_b", table_name="conversations")
    op.drop_index("ix_conversations_compte_a", table_name="conversations")
    op.drop_table("conversations")
