"""Chaînes et Bibliothèque : qui publie, qui a déposé, ce qui est retiré.

`contenus.structure_id` et `plans_digitaux.structure_id` : la chaîne (une structure partenaire ;
vide pour la chaîne de YASAL). `contenus.depose_par` : le compte qui l'a mis dans la Bibliothèque.
`contenus.retire_le`, `retire_par` : retiré de la Bibliothèque par son auteur ou le propriétaire.

Révision : 0020
Précédente : 0019
Créée le : 2026-12-15 23:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("contenus", sa.Column("structure_id", sa.Uuid(), nullable=True))
    op.add_column("contenus", sa.Column("depose_par", sa.Uuid(), nullable=True))
    op.add_column("contenus", sa.Column("retire_le", sa.DateTime(timezone=True), nullable=True))
    op.add_column("contenus", sa.Column("retire_par", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_contenus_structure_id_structures"),
        "contenus",
        "structures",
        ["structure_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.add_column("plans_digitaux", sa.Column("structure_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_plans_digitaux_structure_id_structures"),
        "plans_digitaux",
        "structures",
        ["structure_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("fk_plans_digitaux_structure_id_structures"), "plans_digitaux", type_="foreignkey"
    )
    op.drop_column("plans_digitaux", "structure_id")
    op.drop_constraint(op.f("fk_contenus_structure_id_structures"), "contenus", type_="foreignkey")
    op.drop_column("contenus", "retire_par")
    op.drop_column("contenus", "retire_le")
    op.drop_column("contenus", "depose_par")
    op.drop_column("contenus", "structure_id")
