"""Espace de gestion : ce que chacun publie seul, tâches de l'équipe

Révision : 0014
Précédente : 0012
Créée le : 2026-12-29 03:21:03.653249
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:

    op.create_table(
        "taches_equipe",
        sa.Column("compte_id", sa.Uuid(), nullable=False),
        sa.Column("titre", sa.String(length=160), nullable=False),
        sa.Column("details", sa.String(length=1000), server_default="", nullable=False),
        sa.Column("echeance", sa.Date(), nullable=True),
        sa.Column("cree_par", sa.Uuid(), nullable=True),
        sa.Column("fait_le", sa.DateTime(timezone=True), nullable=True),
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
            ["compte_id"],
            ["utilisateurs.id"],
            name=op.f("fk_taches_equipe_compte_id_utilisateurs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_taches_equipe")),
    )
    op.create_index(
        op.f("ix_taches_equipe_compte_id"), "taches_equipe", ["compte_id"], unique=False
    )
    op.add_column(
        "utilisateurs",
        sa.Column(
            "publications", sa.ARRAY(sa.String(length=40)), server_default="{}", nullable=False
        ),
    )
    # L'équipe déjà en place garde ce qu'elle fait aujourd'hui, jusqu'à ce que la direction en décide
    # dans son espace : sans cela, plus personne ne publierait le jour de la mise à jour. Un rôle
    # donné ensuite n'apporte aucun droit de publier.
    for role, genres in (
        ("annuaire:admin", ["annuaire:fiche"]),
        ("annuaire:verificateur", ["annuaire:fiche"]),
        ("professionnels:admin", ["professionnels:annonce"]),
        ("formation:admin", ["formation:serie", "formation:fiche"]),
    ):
        for genre in genres:
            op.execute(
                sa.text(
                    "UPDATE utilisateurs SET publications = array_append(publications, :genre) "
                    "WHERE :role = ANY(roles) AND NOT :genre = ANY(publications)"
                ).bindparams(
                    sa.bindparam("genre", genre, sa.String(40)),
                    sa.bindparam("role", role, sa.String(40)),
                )
            )


def downgrade() -> None:

    op.drop_column("utilisateurs", "publications")
    op.drop_index(op.f("ix_taches_equipe_compte_id"), table_name="taches_equipe")
    op.drop_table("taches_equipe")
