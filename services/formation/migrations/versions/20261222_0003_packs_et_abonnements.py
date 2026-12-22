"""Packs, abonnements d'écoles, examens blancs et révision.

Révision : 0003
Précédente : 0002
Créée le : 2026-12-22 01:57:11.483160
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "abonnements",
        sa.Column("ecole", sa.String(length=160), nullable=False),
        sa.Column("places", sa.Integer(), nullable=False),
        sa.Column("prix_par_etudiant_fcfa", sa.Integer(), nullable=False),
        sa.Column("fin", sa.Date(), nullable=False),
        sa.Column("note", sa.Text(), server_default="", nullable=False),
        sa.Column("code_responsable", sa.String(length=12), nullable=True),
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
        sa.CheckConstraint("places > 0", name=op.f("ck_abonnements_places_positives")),
        sa.CheckConstraint("prix_par_etudiant_fcfa >= 0", name=op.f("ck_abonnements_prix_valide")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_abonnements")),
        sa.UniqueConstraint("code_responsable", name=op.f("uq_abonnements_code_responsable")),
    )
    op.create_table(
        "responsables",
        sa.Column("abonnement_id", sa.Uuid(), nullable=False),
        sa.Column("compte_id", sa.Uuid(), nullable=False),
        sa.Column("nom", sa.String(length=120), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["abonnement_id"],
            ["abonnements.id"],
            name=op.f("fk_responsables_abonnement_id_abonnements"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_responsables")),
        sa.UniqueConstraint("abonnement_id", "compte_id", name="uq_responsables_personne"),
    )
    op.create_index(op.f("ix_responsables_compte_id"), "responsables", ["compte_id"], unique=False)
    op.create_table(
        "paiements",
        sa.Column("inscription_id", sa.Uuid(), nullable=True),
        sa.Column("abonnement_id", sa.Uuid(), nullable=True),
        sa.Column("promotion_id", sa.Uuid(), nullable=True),
        sa.Column("montant_fcfa", sa.Integer(), nullable=False),
        sa.Column("moyen", sa.String(length=20), nullable=False),
        sa.Column("reference", sa.String(length=80), server_default="", nullable=False),
        sa.Column("jours", sa.Integer(), server_default="0", nullable=False),
        sa.Column("enregistre_le", sa.DateTime(timezone=True), nullable=False),
        sa.Column("annule_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "(moyen = 'offert' AND montant_fcfa = 0) OR (moyen <> 'offert' AND montant_fcfa > 0)",
            name=op.f("ck_paiements_montant_valide"),
        ),
        sa.CheckConstraint(
            "moyen IN ('orange_money', 'moov_money', 'wave', 'especes', 'virement', 'offert')",
            name=op.f("ck_paiements_moyen_valide"),
        ),
        sa.ForeignKeyConstraint(
            ["abonnement_id"],
            ["abonnements.id"],
            name=op.f("fk_paiements_abonnement_id_abonnements"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["inscription_id"],
            ["inscriptions.id"],
            name=op.f("fk_paiements_inscription_id_inscriptions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["promotion_id"],
            ["promotions.id"],
            name=op.f("fk_paiements_promotion_id_promotions"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_paiements")),
    )
    op.create_index(
        op.f("ix_paiements_abonnement_id"), "paiements", ["abonnement_id"], unique=False
    )
    op.create_index(
        op.f("ix_paiements_inscription_id"), "paiements", ["inscription_id"], unique=False
    )
    op.create_index(op.f("ix_paiements_promotion_id"), "paiements", ["promotion_id"], unique=False)
    op.create_index(
        "uq_paiements_reference",
        "paiements",
        ["moyen", "reference"],
        unique=True,
        postgresql_where=sa.text("reference <> '' AND annule_le IS NULL"),
    )
    op.create_table(
        "revisions",
        sa.Column("inscription_id", sa.Uuid(), nullable=False),
        sa.Column("question_id", sa.Uuid(), nullable=False),
        sa.Column("palier", sa.SmallInteger(), nullable=False),
        sa.Column("revoir_le", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["inscription_id"],
            ["inscriptions.id"],
            name=op.f("fk_revisions_inscription_id_inscriptions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["questions.id"],
            name=op.f("fk_revisions_question_id_questions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("inscription_id", "question_id", name=op.f("pk_revisions")),
    )
    op.create_index(op.f("ix_revisions_question_id"), "revisions", ["question_id"], unique=False)
    op.add_column("inscriptions", sa.Column("expire_le", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "promotions",
        sa.Column("genre", sa.String(length=20), server_default="classe", nullable=False),
    )
    op.add_column("promotions", sa.Column("abonnement_id", sa.Uuid(), nullable=True))
    op.add_column(
        "promotions", sa.Column("titre", sa.String(length=120), server_default="", nullable=False)
    )
    op.add_column(
        "promotions", sa.Column("description", sa.Text(), server_default="", nullable=False)
    )
    op.add_column("promotions", sa.Column("prix_fcfa", sa.Integer(), nullable=True))
    op.add_column("promotions", sa.Column("duree_jours", sa.Integer(), nullable=True))
    op.add_column(
        "promotions", sa.Column("comment_payer", sa.Text(), server_default="", nullable=False)
    )
    op.create_index(
        op.f("ix_promotions_abonnement_id"), "promotions", ["abonnement_id"], unique=False
    )
    op.create_foreign_key(
        op.f("fk_promotions_abonnement_id_abonnements"),
        "promotions",
        "abonnements",
        ["abonnement_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.add_column("series", sa.Column("duree_minutes", sa.SmallInteger(), nullable=True))
    op.add_column(
        "series",
        sa.Column("est_libre", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column("tentatives", sa.Column("meilleur_score", sa.Integer(), nullable=True))
    # Alembic ne compare pas les contraintes CHECK : écrites à la main.
    op.create_check_constraint(
        op.f("ck_promotions_genre_valide"), "promotions", "genre IN ('classe', 'pack')"
    )
    op.create_check_constraint(
        op.f("ck_promotions_pack_complet"),
        "promotions",
        "genre <> 'pack' OR (titre <> '' AND prix_fcfa IS NOT NULL AND prix_fcfa >= 0 AND duree_jours IS NOT NULL AND duree_jours > 0 AND abonnement_id IS NULL)",
    )
    op.drop_constraint(op.f("ck_series_type_valide"), "series", type_="check")
    op.create_check_constraint(
        op.f("ck_series_type_valide"), "series", "type IN ('exercice', 'quiz', 'examen')"
    )
    op.create_check_constraint(
        op.f("ck_series_examen_chronometre"),
        "series",
        "type <> 'examen' OR duree_minutes IS NOT NULL",
    )
    op.create_check_constraint(
        op.f("ck_series_duree_valide"),
        "series",
        "duree_minutes IS NULL OR duree_minutes BETWEEN 5 AND 300",
    )


def downgrade() -> None:
    # Refuse de revenir en arrière tant qu'il reste des examens blancs.
    op.drop_constraint(op.f("ck_series_duree_valide"), "series", type_="check")
    op.drop_constraint(op.f("ck_series_examen_chronometre"), "series", type_="check")
    op.drop_constraint(op.f("ck_series_type_valide"), "series", type_="check")
    op.create_check_constraint(
        op.f("ck_series_type_valide"), "series", "type IN ('exercice', 'quiz')"
    )
    op.drop_constraint(op.f("ck_promotions_pack_complet"), "promotions", type_="check")
    op.drop_constraint(op.f("ck_promotions_genre_valide"), "promotions", type_="check")
    op.drop_column("tentatives", "meilleur_score")
    op.drop_column("series", "est_libre")
    op.drop_column("series", "duree_minutes")
    op.drop_constraint(
        op.f("fk_promotions_abonnement_id_abonnements"), "promotions", type_="foreignkey"
    )
    op.drop_index(op.f("ix_promotions_abonnement_id"), table_name="promotions")
    op.drop_column("promotions", "comment_payer")
    op.drop_column("promotions", "duree_jours")
    op.drop_column("promotions", "prix_fcfa")
    op.drop_column("promotions", "description")
    op.drop_column("promotions", "titre")
    op.drop_column("promotions", "abonnement_id")
    op.drop_column("promotions", "genre")
    op.drop_column("inscriptions", "expire_le")
    op.drop_index(op.f("ix_revisions_question_id"), table_name="revisions")
    op.drop_table("revisions")
    op.drop_index(
        "uq_paiements_reference",
        table_name="paiements",
        postgresql_where=sa.text("reference <> '' AND annule_le IS NULL"),
    )
    op.drop_index(op.f("ix_paiements_promotion_id"), table_name="paiements")
    op.drop_index(op.f("ix_paiements_inscription_id"), table_name="paiements")
    op.drop_index(op.f("ix_paiements_abonnement_id"), table_name="paiements")
    op.drop_table("paiements")
    op.drop_index(op.f("ix_responsables_compte_id"), table_name="responsables")
    op.drop_table("responsables")
    op.drop_table("abonnements")
