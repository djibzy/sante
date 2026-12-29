"""Créations des outils (papeterie, objets) gardées avec la commande, articles sans prix demandés
en devis, articles préparés à publier et vérifications avant de les mettre en ligne.

Révision : 0035
Précédente : 0034
Créée le : 2026-12-29 03:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0035"
down_revision: str | None = "0034"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FAUX = sa.text("false")
PRIX_REQUIS = "categorie_reglementaire <> 'libre' OR prix_public IS NOT NULL"
# Papeterie déjà au catalogue : le document de l'outil que chaque article vend.
MODELES = {
    "ordonnancier-a5": "papeterie:ordonnance:generale",
    "registre-de-consultations": "papeterie:registre:consultations",
    "registre-de-caisse": "papeterie:registre:caisse",
    "carnet-bons-de-commande": "papeterie:commande",
    "carnet-de-recus": "papeterie:recu",
    "papier-a-en-tete": "papeterie:entete",
    "cartes-de-visite": "papeterie:visite",
}


def upgrade() -> None:
    op.add_column(
        "lignes_commande",
        sa.Column("creation", postgresql.JSONB(none_as_null=True, astext_type=sa.Text())),
    )
    op.add_column(
        "lignes_commande",
        sa.Column("a_chiffrer", sa.Boolean(), server_default=FAUX, nullable=False),
    )
    op.add_column(
        "produits", sa.Column("a_publier", sa.Boolean(), server_default=FAUX, nullable=False)
    )
    op.add_column("produits", sa.Column("a_verifier", sa.String(length=200)))
    op.add_column("produits", sa.Column("verifie_par", sa.String(length=120)))
    op.add_column(
        "produits", sa.Column("prix_sur_demande", sa.Boolean(), server_default=FAUX, nullable=False)
    )
    op.add_column(
        "produits",
        sa.Column(
            "modeles_outil",
            postgresql.ARRAY(sa.String(length=60)),
            server_default="{}",
            nullable=False,
        ),
    )
    op.create_index(
        "ix_produits_modeles_outil", "produits", ["modeles_outil"], postgresql_using="gin"
    )
    nom = op.f("ck_produits_prix_requis")
    op.drop_constraint(nom, "produits", type_="check")
    op.create_check_constraint(nom, "produits", f"{PRIX_REQUIS} OR prix_sur_demande")
    op.create_check_constraint(
        op.f("ck_produits_verifie_avant_publication"),
        "produits",
        "NOT est_actif OR a_verifier IS NULL",
    )
    lier = sa.text(
        "UPDATE produits SET modeles_outil = ARRAY[:modele]::varchar[] WHERE slug = :slug"
    )
    for slug, modele in MODELES.items():
        op.execute(lier.bindparams(slug=slug, modele=modele))


def downgrade() -> None:
    op.drop_constraint(op.f("ck_produits_verifie_avant_publication"), "produits", type_="check")
    # Sans prix, un article ne peut pas revenir à l'ancienne règle : il est retiré, comme avant.
    op.execute(f"DELETE FROM produits WHERE NOT ({PRIX_REQUIS})")
    nom = op.f("ck_produits_prix_requis")
    op.drop_constraint(nom, "produits", type_="check")
    op.create_check_constraint(nom, "produits", PRIX_REQUIS)
    op.drop_index("ix_produits_modeles_outil", table_name="produits", postgresql_using="gin")
    for colonne in ("modeles_outil", "prix_sur_demande", "verifie_par", "a_verifier", "a_publier"):
        op.drop_column("produits", colonne)
    op.drop_column("lignes_commande", "a_chiffrer")
    op.drop_column("lignes_commande", "creation")
