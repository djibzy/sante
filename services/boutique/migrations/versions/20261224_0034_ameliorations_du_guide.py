"""Améliorations du guide de la boutique : fil et écriture brodés, coût des articles, régions
payées d'avance, poste de couture, cartes cadeaux, parrainage, favoris du compte, questions et
coffrets modifiables, visites additionnées par jour.

Révision : 0034
Précédente : 0033
Créée le : 2026-12-24 01:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from socle.ids import uuid7

revision: str = "0034"
down_revision: str | None = "0033"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MOYENS = "'especes', 'orange_money', 'moov_money', 'mobile_money', 'virement', 'cheque'"


def _moyens(valeurs: str) -> None:
    for table in ("paiements", "remboursements"):
        nom = op.f(f"ck_{table}_moyen_valide")
        op.drop_constraint(nom, table, type_="check")
        op.create_check_constraint(nom, table, f"moyen IN ({valeurs})")


def upgrade() -> None:
    op.create_table(
        "cartes_cadeaux",
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("montant", sa.Integer(), nullable=False),
        sa.Column("solde", sa.Integer(), nullable=False),
        sa.Column("acheteur", sa.String(length=120), nullable=False),
        sa.Column("beneficiaire", sa.String(length=120), server_default="", nullable=False),
        sa.Column("moyen", sa.String(length=20), nullable=False),
        sa.Column("reference", sa.String(length=80), nullable=True),
        sa.Column("expire_le", sa.Date(), nullable=True),
        sa.Column("est_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("vendue_par", sa.Uuid(), nullable=True),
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
            "moyen IN ('especes', 'orange_money', 'moov_money', 'mobile_money', 'virement', 'cheque', 'carte_cadeau')",
            name=op.f("ck_cartes_cadeaux_moyen_valide"),
        ),
        sa.CheckConstraint("code = upper(code)", name=op.f("ck_cartes_cadeaux_code_majuscules")),
        sa.CheckConstraint("montant > 0", name=op.f("ck_cartes_cadeaux_montant_positif")),
        sa.CheckConstraint(
            "solde >= 0 AND solde <= montant", name=op.f("ck_cartes_cadeaux_solde_valide")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cartes_cadeaux")),
        sa.UniqueConstraint("code", name=op.f("uq_cartes_cadeaux_code")),
    )
    op.create_table(
        "coffrets_boutique",
        sa.Column("cle", sa.String(length=60), nullable=True),
        sa.Column("nom", sa.String(length=80), nullable=False),
        sa.Column("texte", sa.String(length=200), nullable=False),
        sa.Column("teinte", sa.String(length=20), nullable=False),
        sa.Column("articles", postgresql.ARRAY(sa.String(length=120)), nullable=False),
        sa.Column("position", sa.Integer(), server_default="0", nullable=False),
        sa.Column("est_visible", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_coffrets_boutique")),
        sa.UniqueConstraint("cle", name=op.f("uq_coffrets_boutique_cle")),
    )
    op.create_table(
        "questions_boutique",
        sa.Column("cle", sa.String(length=60), nullable=True),
        sa.Column("groupe", sa.String(length=60), nullable=False),
        sa.Column("question", sa.String(length=200), nullable=False),
        sa.Column("reponse", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), server_default="0", nullable=False),
        sa.Column("est_visible", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_questions_boutique")),
        sa.UniqueConstraint("cle", name=op.f("uq_questions_boutique_cle")),
    )
    op.create_table(
        "visites_jour",
        sa.Column("jour", sa.Date(), nullable=False),
        sa.Column("page", sa.String(length=140), nullable=False),
        sa.Column("vues", sa.Integer(), server_default="0", nullable=False),
        sa.Column("sorties", sa.Integer(), server_default="0", nullable=False),
        sa.PrimaryKeyConstraint("jour", "page", name=op.f("pk_visites_jour")),
    )
    op.create_table(
        "favoris",
        sa.Column("client_id", sa.Uuid(), nullable=False),
        sa.Column("produit_id", sa.Uuid(), nullable=False),
        sa.Column("rang", sa.Integer(), server_default="0", nullable=False),
        sa.ForeignKeyConstraint(
            ["produit_id"],
            ["produits.id"],
            name=op.f("fk_favoris_produit_id_produits"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("client_id", "produit_id", name=op.f("pk_favoris")),
    )
    op.add_column(
        "codes_promo",
        sa.Column("origine", sa.String(length=12), server_default="equipe", nullable=False),
    )
    op.add_column("codes_promo", sa.Column("client_id", sa.Uuid(), nullable=True))
    op.add_column("codes_promo", sa.Column("telephone", sa.String(length=20), nullable=True))
    op.add_column("codes_promo", sa.Column("filleul_commande_id", sa.Uuid(), nullable=True))
    op.create_index(op.f("ix_codes_promo_client_id"), "codes_promo", ["client_id"], unique=False)
    op.create_unique_constraint(
        op.f("uq_codes_promo_filleul_commande_id"), "codes_promo", ["filleul_commande_id"]
    )
    op.create_foreign_key(
        op.f("fk_codes_promo_filleul_commande_id_commandes"),
        "codes_promo",
        "commandes",
        ["filleul_commande_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.add_column(
        "commandes",
        sa.Column(
            "empreintes_partage",
            postgresql.ARRAY(sa.String(length=64)),
            server_default="{}",
            nullable=False,
        ),
    )
    op.add_column("lignes_commande", sa.Column("cout_unitaire", sa.Integer(), nullable=True))
    op.add_column("lignes_commande", sa.Column("fil", sa.String(length=20), nullable=True))
    op.add_column("lignes_commande", sa.Column("ecriture", sa.String(length=20), nullable=True))
    op.add_column("ordres_fabrication", sa.Column("fil", sa.String(length=20), nullable=True))
    op.add_column("ordres_fabrication", sa.Column("ecriture", sa.String(length=20), nullable=True))
    op.add_column("produits", sa.Column("prix_revient", sa.Integer(), nullable=True))
    op.add_column(
        "zones_livraison",
        sa.Column("payee_d_avance", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "zones_livraison",
        sa.Column("precisions", sa.String(length=200), server_default="", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_codes_promo_origine_valide"),
        "codes_promo",
        "origine IN ('equipe', 'parrainage', 'recompense')",
    )
    op.create_check_constraint(
        op.f("ck_produits_revient_positif"), "produits", "prix_revient IS NULL OR prix_revient >= 0"
    )
    _moyens(f"{MOYENS}, 'carte_cadeau'")
    # Poste de couture : 10 pièces par jour pour commencer, à régler dans l'atelier.
    postes = sa.table(
        "postes_atelier",
        sa.column("id", sa.Uuid()),
        sa.column("code", sa.String()),
        sa.column("nom", sa.String()),
        sa.column("capacite_jour", sa.Integer()),
    )
    op.bulk_insert(
        postes, [{"id": uuid7(), "code": "couture", "nom": "Couture", "capacite_jour": 10}]
    )


def downgrade() -> None:
    # Refuse de revenir en arrière si des articles sont déjà cousus par ce poste ou des paiements
    # déjà faits par carte cadeau : la base le dit, rien n'est effacé en silence.
    op.execute("DELETE FROM postes_atelier WHERE code = 'couture'")
    _moyens(MOYENS)
    op.drop_constraint(op.f("ck_produits_revient_positif"), "produits", type_="check")
    op.drop_constraint(op.f("ck_codes_promo_origine_valide"), "codes_promo", type_="check")
    op.drop_column("zones_livraison", "precisions")
    op.drop_column("zones_livraison", "payee_d_avance")
    op.drop_column("produits", "prix_revient")
    op.drop_column("ordres_fabrication", "ecriture")
    op.drop_column("ordres_fabrication", "fil")
    op.drop_column("lignes_commande", "ecriture")
    op.drop_column("lignes_commande", "fil")
    op.drop_column("lignes_commande", "cout_unitaire")
    op.drop_column("commandes", "empreintes_partage")
    op.drop_constraint(
        op.f("fk_codes_promo_filleul_commande_id_commandes"), "codes_promo", type_="foreignkey"
    )
    op.drop_constraint(op.f("uq_codes_promo_filleul_commande_id"), "codes_promo", type_="unique")
    op.drop_index(op.f("ix_codes_promo_client_id"), table_name="codes_promo")
    op.drop_column("codes_promo", "filleul_commande_id")
    op.drop_column("codes_promo", "telephone")
    op.drop_column("codes_promo", "client_id")
    op.drop_column("codes_promo", "origine")
    op.drop_table("favoris")
    op.drop_table("visites_jour")
    op.drop_table("questions_boutique")
    op.drop_table("coffrets_boutique")
    op.drop_table("cartes_cadeaux")
