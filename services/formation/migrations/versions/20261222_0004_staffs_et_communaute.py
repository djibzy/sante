"""Staffs : communauté ouverte à toutes les écoles, candidatures, séances, groupes Telegram.

Révision : 0004
Précédente : 0003
Créée le : 2026-12-22 21:25:11.038200
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


GENRE = op.f("ck_promotions_genre_valide")


def upgrade() -> None:
    op.drop_constraint(GENRE, "promotions", type_="check")
    op.create_check_constraint(GENRE, "promotions", "genre IN ('classe', 'pack', 'communaute')")
    # « staff-veille:<groupe>:<staff>:<date> »
    op.alter_column("rappels_envoyes", "cle", type_=sa.String(length=120))
    op.create_table(
        "codes_groupe",
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("promotion_id", sa.Uuid(), nullable=True),
        sa.Column("expire_le", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["promotion_id"],
            ["promotions.id"],
            name=op.f("fk_codes_groupe_promotion_id_promotions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_codes_groupe")),
    )
    op.create_table(
        "groupes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("promotion_id", sa.Uuid(), nullable=True),
        sa.Column("titre", sa.String(length=160), nullable=False),
        sa.Column("relie_le", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["promotion_id"],
            ["promotions.id"],
            name=op.f("fk_groupes_promotion_id_promotions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_groupes")),
        sa.UniqueConstraint("promotion_id", name=op.f("uq_groupes_promotion_id")),
    )
    op.create_table(
        "staffs",
        sa.Column("promotion_id", sa.Uuid(), nullable=False),
        sa.Column("auteur_id", sa.Uuid(), nullable=False),
        sa.Column("genre", sa.String(length=20), nullable=False),
        sa.Column("statut", sa.String(length=20), nullable=False),
        sa.Column("sujet", sa.String(length=160), nullable=False),
        sa.Column("plan", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("motivation", sa.Text(), server_default="", nullable=False),
        sa.Column("disponibilites", sa.String(length=300), server_default="", nullable=False),
        sa.Column("motif", sa.String(length=500), server_default="", nullable=False),
        sa.Column("decide_par", sa.Uuid(), nullable=True),
        sa.Column("prevu_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("support", sa.String(length=500), server_default="", nullable=False),
        sa.Column("questions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("statut_questions", sa.String(length=20), nullable=False),
        sa.Column("motif_questions", sa.String(length=500), server_default="", nullable=False),
        sa.Column("relue_par", sa.String(length=120), server_default="", nullable=False),
        sa.Column("relue_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("etape", sa.String(length=20), nullable=False),
        sa.Column("fin_etape_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rang", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("annonce_id", sa.Integer(), nullable=True),
        sa.Column("expose_id", sa.Uuid(), nullable=True),
        sa.Column("serie_id", sa.Uuid(), nullable=True),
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
            "etape IN ('attente', 'annonce', 'expose', 'questions', 'exercice', 'correction', 'arret', 'finie')",
            name=op.f("ck_staffs_etape_valide"),
        ),
        sa.CheckConstraint("genre IN ('expose', 'exercice')", name=op.f("ck_staffs_genre_valide")),
        sa.CheckConstraint(
            "statut IN ('propose', 'a_corriger', 'retenu', 'refuse', 'annule', 'termine')",
            name=op.f("ck_staffs_statut_valide"),
        ),
        sa.CheckConstraint(
            "statut NOT IN ('retenu', 'termine') OR prevu_le IS NOT NULL",
            name=op.f("ck_staffs_date_fixee"),
        ),
        sa.CheckConstraint(
            "statut_questions IN ('absentes', 'a_relire', 'a_corriger', 'relues')",
            name=op.f("ck_staffs_questions_valides"),
        ),
        sa.ForeignKeyConstraint(
            ["auteur_id"],
            ["inscriptions.id"],
            name=op.f("fk_staffs_auteur_id_inscriptions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["expose_id"],
            ["exposes.id"],
            name=op.f("fk_staffs_expose_id_exposes"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["promotion_id"],
            ["promotions.id"],
            name=op.f("fk_staffs_promotion_id_promotions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["serie_id"], ["series.id"], name=op.f("fk_staffs_serie_id_series"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staffs")),
        sa.UniqueConstraint("expose_id", name=op.f("uq_staffs_expose_id")),
    )
    op.create_index(
        "ix_staffs_a_conduire",
        "staffs",
        ["prevu_le"],
        unique=False,
        postgresql_where=sa.text("statut = 'retenu'"),
    )
    op.create_index(op.f("ix_staffs_auteur_id"), "staffs", ["auteur_id"], unique=False)
    op.create_index(op.f("ix_staffs_promotion_id"), "staffs", ["promotion_id"], unique=False)
    op.create_table(
        "exposants",
        sa.Column("staff_id", sa.Uuid(), nullable=False),
        sa.Column("inscription_id", sa.Uuid(), nullable=False),
        sa.Column("confirme_le", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["inscription_id"],
            ["inscriptions.id"],
            name=op.f("fk_exposants_inscription_id_inscriptions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["staff_id"],
            ["staffs.id"],
            name=op.f("fk_exposants_staff_id_staffs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("staff_id", "inscription_id", name=op.f("pk_exposants")),
    )
    op.create_index(
        op.f("ix_exposants_inscription_id"), "exposants", ["inscription_id"], unique=False
    )
    op.create_table(
        "presences",
        sa.Column("staff_id", sa.Uuid(), nullable=False),
        sa.Column("inscription_id", sa.Uuid(), nullable=False),
        sa.Column("arrivee_le", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["inscription_id"],
            ["inscriptions.id"],
            name=op.f("fk_presences_inscription_id_inscriptions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["staff_id"],
            ["staffs.id"],
            name=op.f("fk_presences_staff_id_staffs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("staff_id", "inscription_id", name=op.f("pk_presences")),
    )
    op.create_index(
        op.f("ix_presences_inscription_id"), "presences", ["inscription_id"], unique=False
    )
    op.create_table(
        "reponses_staff",
        sa.Column("staff_id", sa.Uuid(), nullable=False),
        sa.Column("inscription_id", sa.Uuid(), nullable=False),
        sa.Column("rang", sa.SmallInteger(), nullable=False),
        sa.Column("choix", sa.SmallInteger(), nullable=False),
        sa.Column("correcte", sa.Boolean(), nullable=False),
        sa.Column("repondue_le", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["inscription_id"],
            ["inscriptions.id"],
            name=op.f("fk_reponses_staff_inscription_id_inscriptions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["staff_id"],
            ["staffs.id"],
            name=op.f("fk_reponses_staff_staff_id_staffs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "staff_id", "inscription_id", "rang", name=op.f("pk_reponses_staff")
        ),
    )
    op.create_index(
        op.f("ix_reponses_staff_inscription_id"), "reponses_staff", ["inscription_id"], unique=False
    )
    op.add_column(
        "inscriptions", sa.Column("ecole", sa.String(length=160), server_default="", nullable=False)
    )
    op.add_column(
        "inscriptions",
        sa.Column("filiere", sa.String(length=120), server_default="", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("inscriptions", "filiere")
    op.drop_column("inscriptions", "ecole")
    op.drop_index(op.f("ix_reponses_staff_inscription_id"), table_name="reponses_staff")
    op.drop_table("reponses_staff")
    op.drop_index(op.f("ix_presences_inscription_id"), table_name="presences")
    op.drop_table("presences")
    op.drop_index(op.f("ix_exposants_inscription_id"), table_name="exposants")
    op.drop_table("exposants")
    op.drop_index(op.f("ix_staffs_promotion_id"), table_name="staffs")
    op.drop_index(op.f("ix_staffs_auteur_id"), table_name="staffs")
    op.drop_index(
        "ix_staffs_a_conduire", table_name="staffs", postgresql_where=sa.text("statut = 'retenu'")
    )
    op.drop_table("staffs")
    op.drop_table("groupes")
    op.drop_table("codes_groupe")
    op.drop_constraint(GENRE, "promotions", type_="check")
    op.create_check_constraint(GENRE, "promotions", "genre IN ('classe', 'pack')")
    op.execute("DELETE FROM rappels_envoyes WHERE length(cle) > 80")
    op.alter_column("rappels_envoyes", "cle", type_=sa.String(length=80))
