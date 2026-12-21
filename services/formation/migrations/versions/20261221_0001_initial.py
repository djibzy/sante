"""Promotions, inscriptions, séries de questions, tentatives et réponses.

Révision : 0001
Précédente : aucune
Créée le : 2026-12-21 23:07:11.664918
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "journal_audit",
        sa.Column("acteur_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("objet_type", sa.String(length=80), nullable=True),
        sa.Column("objet_id", sa.String(length=64), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("adresse_ip", sa.String(length=45), nullable=True),
        sa.Column(
            "cree_le", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_journal_audit")),
    )
    op.create_index(
        op.f("ix_journal_audit_acteur_id"), "journal_audit", ["acteur_id"], unique=False
    )
    op.create_table(
        "limites_debit",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("nom", sa.String(length=40), nullable=False),
        sa.Column("cle", sa.String(length=80), nullable=False),
        sa.Column("instant", sa.Double(), nullable=False),
        sa.Column("expire", sa.Double(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_limites_debit")),
    )
    op.create_index(op.f("ix_limites_debit_expire"), "limites_debit", ["expire"], unique=False)
    op.create_index(
        "ix_limites_debit_origine", "limites_debit", ["nom", "cle", "instant"], unique=False
    )
    op.create_table(
        "promotions",
        sa.Column("ecole", sa.String(length=160), nullable=False),
        sa.Column("filiere", sa.String(length=120), nullable=False),
        sa.Column("annee", sa.SmallInteger(), nullable=False),
        sa.Column("classe", sa.String(length=60), server_default="", nullable=False),
        sa.Column("code", sa.String(length=12), nullable=False),
        sa.Column("lien_telegram", sa.String(length=200), server_default="", nullable=False),
        sa.Column("est_ouverte", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
        sa.CheckConstraint("annee BETWEEN 1 AND 3", name=op.f("ck_promotions_annee_valide")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_promotions")),
        sa.UniqueConstraint("code", name=op.f("uq_promotions_code")),
    )
    op.create_table(
        "inscriptions",
        sa.Column("promotion_id", sa.Uuid(), nullable=False),
        sa.Column("compte_id", sa.Uuid(), nullable=False),
        sa.Column("numero", sa.Integer(), sa.Identity(always=False, start=1), nullable=False),
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("pseudonyme", sa.String(length=40), nullable=False),
        sa.Column("statut", sa.String(length=20), nullable=False),
        sa.Column("notice_version", sa.String(length=20), nullable=False),
        sa.Column("notice_acceptee_le", sa.DateTime(timezone=True), nullable=False),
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
            "statut IN ('en_attente', 'acceptee', 'refusee')",
            name=op.f("ck_inscriptions_statut_valide"),
        ),
        sa.ForeignKeyConstraint(
            ["promotion_id"],
            ["promotions.id"],
            name=op.f("fk_inscriptions_promotion_id_promotions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inscriptions")),
        sa.UniqueConstraint("numero", name=op.f("uq_inscriptions_numero")),
        sa.UniqueConstraint("promotion_id", "compte_id", name="uq_inscriptions_personne"),
    )
    op.create_index(op.f("ix_inscriptions_compte_id"), "inscriptions", ["compte_id"], unique=False)
    op.create_table(
        "series",
        sa.Column("promotion_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("titre", sa.String(length=160), nullable=False),
        sa.Column("consigne", sa.Text(), server_default="", nullable=False),
        sa.Column("statut", sa.String(length=20), nullable=False),
        sa.Column("ouvre_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ferme_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("secondes_par_question", sa.SmallInteger(), nullable=True),
        sa.Column("relue_par", sa.String(length=120), server_default="", nullable=False),
        sa.Column("relue_le", sa.DateTime(timezone=True), nullable=True),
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
            "statut IN ('brouillon', 'relue', 'publiee')", name=op.f("ck_series_statut_valide")
        ),
        sa.CheckConstraint(
            "type <> 'quiz' OR (secondes_par_question IS NOT NULL AND ferme_le IS NOT NULL)",
            name=op.f("ck_series_quiz_chronometre"),
        ),
        sa.CheckConstraint("type IN ('exercice', 'quiz')", name=op.f("ck_series_type_valide")),
        sa.CheckConstraint(
            "ferme_le IS NULL OR ferme_le > ouvre_le", name=op.f("ck_series_dates_coherentes")
        ),
        sa.CheckConstraint(
            "secondes_par_question IS NULL OR secondes_par_question BETWEEN 10 AND 600",
            name=op.f("ck_series_secondes_valides"),
        ),
        sa.ForeignKeyConstraint(
            ["promotion_id"],
            ["promotions.id"],
            name=op.f("fk_series_promotion_id_promotions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_series")),
    )
    op.create_index(op.f("ix_series_promotion_id"), "series", ["promotion_id"], unique=False)
    op.create_table(
        "questions",
        sa.Column("serie_id", sa.Uuid(), nullable=False),
        sa.Column("rang", sa.SmallInteger(), nullable=False),
        sa.Column("enonce", sa.Text(), nullable=False),
        sa.Column("choix", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("bonnes", postgresql.ARRAY(sa.SmallInteger()), nullable=False),
        sa.Column("explication", sa.Text(), server_default="", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["serie_id"],
            ["series.id"],
            name=op.f("fk_questions_serie_id_series"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_questions")),
        sa.UniqueConstraint("serie_id", "rang", name="uq_questions_rang"),
    )
    op.create_table(
        "tentatives",
        sa.Column("serie_id", sa.Uuid(), nullable=False),
        sa.Column("inscription_id", sa.Uuid(), nullable=False),
        sa.Column("ordre", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("commencee_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("terminee_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("score", sa.Integer(), server_default="0", nullable=False),
        sa.Column("duree_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["inscription_id"],
            ["inscriptions.id"],
            name=op.f("fk_tentatives_inscription_id_inscriptions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["serie_id"],
            ["series.id"],
            name=op.f("fk_tentatives_serie_id_series"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tentatives")),
        sa.UniqueConstraint("serie_id", "inscription_id", name="uq_tentatives_etudiant"),
    )
    op.create_index(
        op.f("ix_tentatives_inscription_id"), "tentatives", ["inscription_id"], unique=False
    )
    op.create_table(
        "reponses",
        sa.Column("tentative_id", sa.Uuid(), nullable=False),
        sa.Column("question_id", sa.Uuid(), nullable=False),
        sa.Column("servie_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("repondue_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("choix", postgresql.ARRAY(sa.SmallInteger()), nullable=False),
        sa.Column("correcte", sa.Boolean(), nullable=False),
        sa.Column("hors_delai", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["questions.id"],
            name=op.f("fk_reponses_question_id_questions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tentative_id"],
            ["tentatives.id"],
            name=op.f("fk_reponses_tentative_id_tentatives"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reponses")),
        sa.UniqueConstraint("tentative_id", "question_id", name="uq_reponses_question"),
    )


def downgrade() -> None:
    op.drop_table("reponses")
    op.drop_index(op.f("ix_tentatives_inscription_id"), table_name="tentatives")
    op.drop_table("tentatives")
    op.drop_table("questions")
    op.drop_index(op.f("ix_series_promotion_id"), table_name="series")
    op.drop_table("series")
    op.drop_index(op.f("ix_inscriptions_compte_id"), table_name="inscriptions")
    op.drop_table("inscriptions")
    op.drop_table("promotions")
    op.drop_index("ix_limites_debit_origine", table_name="limites_debit")
    op.drop_index(op.f("ix_limites_debit_expire"), table_name="limites_debit")
    op.drop_table("limites_debit")
    op.drop_index(op.f("ix_journal_audit_acteur_id"), table_name="journal_audit")
    op.drop_table("journal_audit")
