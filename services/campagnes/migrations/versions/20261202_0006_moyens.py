"""Moyens d'une campagne : ses fichiers (supports, scripts, logos), son budget par poste, ses
partenariats (demandé, promis, reçu).

Révision : 0006
Précédente : 0005
Créée le : 2026-12-02 01:03:44.889798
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
        "lignes_budget",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("poste", sa.String(length=200), nullable=False),
        sa.Column("categorie", sa.String(length=16), nullable=False),
        sa.Column("prevu", sa.BigInteger(), nullable=False),
        sa.Column("engage", sa.BigInteger(), nullable=False),
        sa.Column("paye", sa.BigInteger(), nullable=False),
        sa.Column("note", sa.String(length=200), nullable=False),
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
            "categorie IN ('communication', 'impression', 'deplacements', 'materiel', 'restauration', 'location', 'prestations', 'defraiements', 'imprevus', 'autre')",
            name=op.f("ck_lignes_budget_categorie_valide"),
        ),
        sa.CheckConstraint(
            "prevu >= 0 AND engage >= 0 AND paye >= 0",
            name=op.f("ck_lignes_budget_montants_positifs"),
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_lignes_budget_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lignes_budget")),
    )
    op.create_index(
        "ix_lignes_budget_campagne", "lignes_budget", ["campagne_id", "position"], unique=False
    )
    op.create_table(
        "partenariats",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("structure_id", sa.Uuid(), nullable=False),
        sa.Column("nature", sa.String(length=14), nullable=False),
        sa.Column("objet", sa.String(length=200), nullable=False),
        sa.Column("montant_demande", sa.BigInteger(), nullable=True),
        sa.Column("montant_promis", sa.BigInteger(), nullable=True),
        sa.Column("montant_recu", sa.BigInteger(), nullable=True),
        sa.Column("statut", sa.String(length=12), nullable=False),
        sa.Column("prochaine_action", sa.String(length=200), nullable=False),
        sa.Column("echeance", sa.Date(), nullable=True),
        sa.Column("contrepartie", sa.String(length=200), nullable=False),
        sa.Column("contrepartie_rendue", sa.Boolean(), nullable=False),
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
            "nature IN ('financier', 'materiel', 'technique', 'communication', 'lieu', 'autre')",
            name=op.f("ck_partenariats_nature_valide"),
        ),
        sa.CheckConstraint(
            "statut IN ('a_contacter', 'demande', 'promis', 'recu', 'refuse', 'clos')",
            name=op.f("ck_partenariats_statut_valide"),
        ),
        sa.CheckConstraint(
            "(montant_demande IS NULL OR montant_demande >= 0) AND (montant_promis IS NULL OR montant_promis >= 0) AND (montant_recu IS NULL OR montant_recu >= 0)",
            name=op.f("ck_partenariats_montants_positifs"),
        ),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_partenariats_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["structure_id"],
            ["structures.id"],
            name=op.f("fk_partenariats_structure_id_structures"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_partenariats")),
    )
    op.create_index("ix_partenariats_campagne", "partenariats", ["campagne_id"], unique=False)
    op.create_index("ix_partenariats_structure", "partenariats", ["structure_id"], unique=False)
    op.create_table(
        "fichiers",
        sa.Column("campagne_id", sa.Uuid(), nullable=False),
        sa.Column("contenu_id", sa.Uuid(), nullable=True),
        sa.Column("categorie", sa.String(length=14), nullable=False),
        sa.Column("nom", sa.String(length=160), nullable=False),
        sa.Column("type_mime", sa.String(length=40), nullable=False),
        sa.Column("extension", sa.String(length=5), nullable=False),
        sa.Column("taille", sa.Integer(), nullable=False),
        sa.Column("empreinte", sa.String(length=64), nullable=False),
        sa.Column("pour_benevoles", sa.Boolean(), nullable=False),
        sa.Column("pour_partenaires", sa.Boolean(), nullable=False),
        sa.Column("depose_par", sa.Uuid(), nullable=False),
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
            "categorie IN ('support', 'script', 'quiz', 'questionnaire', 'identite', 'analyse', 'preuve', 'rapport', 'autre')",
            name=op.f("ck_fichiers_categorie_valide"),
        ),
        sa.CheckConstraint("taille > 0", name=op.f("ck_fichiers_taille_positive")),
        sa.ForeignKeyConstraint(
            ["campagne_id"],
            ["campagnes.id"],
            name=op.f("fk_fichiers_campagne_id_campagnes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["contenu_id"],
            ["contenus.id"],
            name=op.f("fk_fichiers_contenu_id_contenus"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fichiers")),
    )
    op.create_index("ix_fichiers_campagne", "fichiers", ["campagne_id"], unique=False)
    op.create_index("ix_fichiers_contenu", "fichiers", ["contenu_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_fichiers_contenu", table_name="fichiers")
    op.drop_index("ix_fichiers_campagne", table_name="fichiers")
    op.drop_table("fichiers")
    op.drop_index("ix_partenariats_structure", table_name="partenariats")
    op.drop_index("ix_partenariats_campagne", table_name="partenariats")
    op.drop_table("partenariats")
    op.drop_index("ix_lignes_budget_campagne", table_name="lignes_budget")
    op.drop_table("lignes_budget")
