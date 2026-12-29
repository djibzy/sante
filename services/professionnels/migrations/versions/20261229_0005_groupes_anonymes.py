"""Groupes d'entraide anonymes : une empreinte à la place de l'auteur (professionnels.anonymat).

Révision : 0005
Précédente : 0006 (fusionnée avant celle-ci ; les numéros ne se suivent donc pas)
Créée le : 2026-12-29 03:14:10.509212
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "exclusions_groupes",
        sa.Column("empreinte", sa.String(length=64), nullable=False),
        sa.Column("motif", sa.String(length=300), nullable=False),
        sa.Column("jusqu_au", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exclusions_groupes")),
        sa.UniqueConstraint("empreinte", name=op.f("uq_exclusions_groupes_empreinte")),
    )
    op.create_table(
        "groupes",
        sa.Column("nom", sa.String(length=80), nullable=False),
        sa.Column("description", sa.String(length=300), nullable=False),
        sa.Column("statut", sa.String(length=20), nullable=False),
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
            "statut IN ('propose', 'ouvert', 'ferme', 'refuse')",
            name=op.f("ck_groupes_statut_valide"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_groupes")),
    )
    op.create_table(
        "messages_groupes",
        sa.Column("groupe_id", sa.Uuid(), nullable=False),
        sa.Column("empreinte", sa.String(length=64), nullable=False),
        sa.Column("equipe", sa.Boolean(), nullable=False),
        sa.Column("rang", sa.Integer(), nullable=False),
        sa.Column("metier", sa.String(length=20), nullable=False),
        sa.Column("sujet", sa.String(length=120), nullable=False),
        sa.Column("texte", sa.Text(), nullable=False),
        sa.Column("reponse_a", sa.Uuid(), nullable=True),
        sa.Column("dernier_id", sa.Uuid(), nullable=False),
        sa.Column("retire_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("masque", sa.Boolean(), nullable=False),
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
            "metier IN ('', 'infirmier', 'sage_femme', 'medecin', 'pharmacien', 'technicien', 'aide_soignant', 'autre')",
            name=op.f("ck_messages_groupes_metier_valide"),
        ),
        sa.CheckConstraint("rang >= 0", name=op.f("ck_messages_groupes_rang_positif")),
        sa.ForeignKeyConstraint(
            ["groupe_id"],
            ["groupes.id"],
            name=op.f("fk_messages_groupes_groupe_id_groupes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reponse_a"],
            ["messages_groupes.id"],
            name=op.f("fk_messages_groupes_reponse_a_messages_groupes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_messages_groupes")),
    )
    op.create_index(
        op.f("ix_messages_groupes_dernier_id"), "messages_groupes", ["dernier_id"], unique=False
    )
    op.create_index(
        op.f("ix_messages_groupes_empreinte"), "messages_groupes", ["empreinte"], unique=False
    )
    op.create_index(
        op.f("ix_messages_groupes_groupe_id"), "messages_groupes", ["groupe_id"], unique=False
    )
    op.create_index(
        op.f("ix_messages_groupes_reponse_a"), "messages_groupes", ["reponse_a"], unique=False
    )
    op.create_table(
        "signalements_groupes",
        sa.Column("message_id", sa.Uuid(), nullable=False),
        sa.Column("empreinte", sa.String(length=64), nullable=False),
        sa.Column("motif", sa.String(length=20), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "motif IN ('patient', 'identite', 'irrespect', 'danger', 'autre')",
            name=op.f("ck_signalements_groupes_motif_valide"),
        ),
        sa.ForeignKeyConstraint(
            ["message_id"],
            ["messages_groupes.id"],
            name=op.f("fk_signalements_groupes_message_id_messages_groupes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_signalements_groupes")),
        sa.UniqueConstraint("message_id", "empreinte", name="uq_signalements_groupes_message"),
    )


def downgrade() -> None:
    op.drop_table("signalements_groupes")
    op.drop_index(op.f("ix_messages_groupes_reponse_a"), table_name="messages_groupes")
    op.drop_index(op.f("ix_messages_groupes_groupe_id"), table_name="messages_groupes")
    op.drop_index(op.f("ix_messages_groupes_empreinte"), table_name="messages_groupes")
    op.drop_index(op.f("ix_messages_groupes_dernier_id"), table_name="messages_groupes")
    op.drop_table("messages_groupes")
    op.drop_table("groupes")
    op.drop_table("exclusions_groupes")
