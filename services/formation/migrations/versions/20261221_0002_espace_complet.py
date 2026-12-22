"""Exposés, questions proposées, grand exercice du mois, équipe et rappels envoyés.

Révision : 0002
Précédente : 0001
Créée le : 2026-12-21 23:35:08.307826
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "membres_equipe",
        sa.Column("compte_id", sa.Uuid(), nullable=False),
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("telephone", sa.String(length=20), nullable=False),
        sa.Column("role", sa.String(length=40), nullable=False),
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
            "role IN ('formation:admin', 'formation:relecteur')",
            name=op.f("ck_membres_equipe_role_valide"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_membres_equipe")),
        sa.UniqueConstraint("compte_id", "role", name="uq_membres_equipe_role"),
    )
    op.create_table(
        "rappels_envoyes",
        sa.Column("cle", sa.String(length=80), nullable=False),
        sa.Column("envoye_le", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("cle", name=op.f("pk_rappels_envoyes")),
    )
    op.create_table(
        "exposes",
        sa.Column("promotion_id", sa.Uuid(), nullable=False),
        sa.Column("titre", sa.String(length=160), nullable=False),
        sa.Column("consigne", sa.Text(), server_default="", nullable=False),
        sa.Column("lieu", sa.String(length=160), server_default="", nullable=False),
        sa.Column("prevu_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("support", sa.String(length=500), server_default="", nullable=False),
        sa.Column("note", sa.SmallInteger(), nullable=True),
        sa.Column("appreciation", sa.Text(), server_default="", nullable=False),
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
            "note IS NULL OR note BETWEEN 0 AND 20", name=op.f("ck_exposes_note_sur_vingt")
        ),
        sa.ForeignKeyConstraint(
            ["promotion_id"],
            ["promotions.id"],
            name=op.f("fk_exposes_promotion_id_promotions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_exposes")),
    )
    op.create_index(op.f("ix_exposes_promotion_id"), "exposes", ["promotion_id"], unique=False)
    op.create_table(
        "orateurs",
        sa.Column("expose_id", sa.Uuid(), nullable=False),
        sa.Column("inscription_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["expose_id"],
            ["exposes.id"],
            name=op.f("fk_orateurs_expose_id_exposes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["inscription_id"],
            ["inscriptions.id"],
            name=op.f("fk_orateurs_inscription_id_inscriptions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("expose_id", "inscription_id", name=op.f("pk_orateurs")),
    )
    op.create_index(
        op.f("ix_orateurs_inscription_id"), "orateurs", ["inscription_id"], unique=False
    )
    op.create_table(
        "propositions",
        sa.Column("inscription_id", sa.Uuid(), nullable=False),
        sa.Column("enonce", sa.Text(), nullable=False),
        sa.Column("choix", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("bonnes", postgresql.ARRAY(sa.SmallInteger()), nullable=False),
        sa.Column("explication", sa.Text(), server_default="", nullable=False),
        sa.Column("statut", sa.String(length=20), nullable=False),
        sa.Column("motif", sa.String(length=300), server_default="", nullable=False),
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
            "statut IN ('en_attente', 'retenue', 'refusee')",
            name=op.f("ck_propositions_statut_valide"),
        ),
        sa.ForeignKeyConstraint(
            ["inscription_id"],
            ["inscriptions.id"],
            name=op.f("fk_propositions_inscription_id_inscriptions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_propositions")),
    )
    op.create_index(
        op.f("ix_propositions_inscription_id"), "propositions", ["inscription_id"], unique=False
    )
    op.add_column(
        "tentatives",
        sa.Column("deja_terminee", sa.Boolean(), server_default="false", nullable=False),
    )
    op.add_column(
        "series",
        sa.Column("est_mensuelle", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("tentatives", "deja_terminee")
    op.drop_column("series", "est_mensuelle")
    op.drop_index(op.f("ix_propositions_inscription_id"), table_name="propositions")
    op.drop_table("propositions")
    op.drop_index(op.f("ix_orateurs_inscription_id"), table_name="orateurs")
    op.drop_table("orateurs")
    op.drop_index(op.f("ix_exposes_promotion_id"), table_name="exposes")
    op.drop_table("exposes")
    op.drop_table("rappels_envoyes")
    op.drop_table("membres_equipe")
