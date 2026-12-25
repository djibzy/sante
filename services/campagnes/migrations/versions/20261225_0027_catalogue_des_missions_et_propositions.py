"""La description d'une mission, lue dans le catalogue, la création de contenu, et ce que les partenaires
proposent.

Révision : 0027
Précédente : 0026
Créée le : 2026-12-25 16:29:05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0027"
down_revision: str | None = "0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "propositions",
        sa.Column("genre", sa.String(length=14), nullable=False),
        sa.Column("structure_id", sa.Uuid(), nullable=False),
        sa.Column("compte_id", sa.Uuid(), nullable=True),
        sa.Column("activite_id", sa.Uuid(), nullable=True),
        sa.Column("campagne_id", sa.Uuid(), nullable=True),
        sa.Column("nature", sa.String(length=14), nullable=False),
        sa.Column("apport", sa.String(length=200), nullable=False),
        sa.Column("nom", sa.String(length=200), nullable=False),
        sa.Column("theme", sa.String(length=200), nullable=False),
        sa.Column("objectif", sa.String(length=200), nullable=False),
        sa.Column("public", sa.String(length=200), nullable=False),
        sa.Column("commune", sa.String(length=100), nullable=False),
        sa.Column("debut_le", sa.Date(), nullable=True),
        sa.Column("fin_le", sa.Date(), nullable=True),
        sa.Column("statut", sa.String(length=12), nullable=False),
        sa.Column("reponse", sa.String(length=200), nullable=False),
        sa.Column("decide_par", sa.Uuid(), nullable=True),
        sa.Column("decide_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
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
            "(genre = 'participation') = (activite_id IS NOT NULL)",
            name=op.f("ck_propositions_mission_nommee"),
        ),
        sa.CheckConstraint(
            "genre IN ('participation', 'campagne')", name=op.f("ck_propositions_genre_valide")
        ),
        sa.CheckConstraint(
            "nature IN ('financier', 'materiel', 'technique', 'communication', 'lieu', 'autre')",
            name=op.f("ck_propositions_nature_valide"),
        ),
        sa.CheckConstraint(
            "statut IN ('en_attente', 'acceptee', 'declinee', 'retiree')",
            name=op.f("ck_propositions_statut_valide"),
        ),
        sa.ForeignKeyConstraint(
            ["activite_id"],
            ["activites.id"],
            name=op.f("fk_propositions_activite_id_activites"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_propositions_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["structure_id"],
            ["structures.id"],
            name=op.f("fk_propositions_structure_id_structures"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_propositions")),
    )
    op.create_index(
        op.f("ix_propositions_campagne_id"), "propositions", ["campagne_id"], unique=False
    )
    op.create_index(op.f("ix_propositions_compte_id"), "propositions", ["compte_id"], unique=False)
    op.create_index("ix_propositions_statut", "propositions", ["statut", "cree_le"], unique=False)
    op.create_index(
        "uq_propositions_mission",
        "propositions",
        ["structure_id", "activite_id"],
        unique=True,
        postgresql_where=sa.text("statut IN ('en_attente', 'acceptee')"),
    )
    op.add_column(
        "activites",
        sa.Column("description", sa.String(length=600), server_default="", nullable=False),
    )
    op.drop_constraint(op.f("ck_activites_nature_valide"), "activites", type_="check")
    op.create_check_constraint(
        op.f("ck_activites_nature_valide"),
        "activites",
        "nature IN ('terrain', 'formation', 'creation', 'direct')",
    )


def downgrade() -> None:
    # Une création de contenu redevient un travail en ligne ; ses missions ne se perdent pas.
    op.execute("UPDATE activites SET nature = 'direct' WHERE nature = 'creation'")
    op.drop_constraint(op.f("ck_activites_nature_valide"), "activites", type_="check")
    op.create_check_constraint(
        op.f("ck_activites_nature_valide"),
        "activites",
        "nature IN ('terrain', 'formation', 'direct')",
    )
    op.drop_column("activites", "description")
    op.drop_index(
        "uq_propositions_mission",
        table_name="propositions",
        postgresql_where=sa.text("statut IN ('en_attente', 'acceptee')"),
    )
    op.drop_index("ix_propositions_statut", table_name="propositions")
    op.drop_index(op.f("ix_propositions_compte_id"), table_name="propositions")
    op.drop_index(op.f("ix_propositions_campagne_id"), table_name="propositions")
    op.drop_table("propositions")
