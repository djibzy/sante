"""« Écrire à l'équipe » : conversations des visiteurs, avec ou sans compte.

Révision : 0013
Précédente : 0014 (fusionnée avant celle-ci ; les numéros ne se suivent donc pas)
Créée le : 2026-12-29 03:22:23.330950
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("telephone", sa.String(length=20), nullable=True),
        sa.Column("sujet", sa.String(length=20), nullable=False),
        sa.Column("cle_empreinte", sa.String(length=64), nullable=False),
        sa.Column("utilisateur_id", sa.Uuid(), nullable=True),
        sa.Column("a_traiter", sa.Boolean(), nullable=False),
        sa.Column("reponse_non_lue", sa.Boolean(), nullable=False),
        sa.Column("dernier_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "sujet IN ('question', 'commande', 'campagne', 'compte', 'probleme', 'autre')",
            name=op.f("ck_conversations_sujet_valide"),
        ),
        sa.ForeignKeyConstraint(
            ["utilisateur_id"],
            ["utilisateurs.id"],
            name=op.f("fk_conversations_utilisateur_id_utilisateurs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_conversations")),
        sa.UniqueConstraint("cle_empreinte", name=op.f("uq_conversations_cle_empreinte")),
    )
    op.create_index(
        op.f("ix_conversations_dernier_le"), "conversations", ["dernier_le"], unique=False
    )
    op.create_index(
        op.f("ix_conversations_utilisateur_id"), "conversations", ["utilisateur_id"], unique=False
    )
    op.create_table(
        "messages_visiteurs",
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("equipe", sa.Boolean(), nullable=False),
        sa.Column("auteur_nom", sa.String(length=120), nullable=False),
        sa.Column("texte", sa.String(length=2000), nullable=False),
        sa.Column("efface", sa.Boolean(), nullable=False),
        sa.Column("cree_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            name=op.f("fk_messages_visiteurs_conversation_id_conversations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_messages_visiteurs")),
    )
    op.create_index(
        op.f("ix_messages_visiteurs_conversation_id"),
        "messages_visiteurs",
        ["conversation_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_messages_visiteurs_conversation_id"), table_name="messages_visiteurs")
    op.drop_table("messages_visiteurs")
    op.drop_index(op.f("ix_conversations_utilisateur_id"), table_name="conversations")
    op.drop_index(op.f("ix_conversations_dernier_le"), table_name="conversations")
    op.drop_table("conversations")
