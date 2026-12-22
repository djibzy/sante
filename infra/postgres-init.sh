#!/bin/sh
# Une base et un rôle par produit (jamais de base partagée). Joué par PostgreSQL à son premier
# démarrage, puis par infra/installer.sh à chaque passage : ce qui existe déjà ne change pas, et
# un produit ajouté depuis reçoit sa base.
set -e

creer() { # $1 produit, $2 mot de passe
  psql -v ON_ERROR_STOP=1 --quiet --username "${POSTGRES_USER:-postgres}" --dbname postgres \
    -v produit="$1" -v mot_de_passe="$2" <<'EOSQL'
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'produit', :'mot_de_passe')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'produit') \gexec
SELECT format('CREATE DATABASE %I OWNER %I', :'produit', :'produit')
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'produit') \gexec
EOSQL
}

creer comptes "$COMPTES_DB_MOT_DE_PASSE"
creer boutique "$BOUTIQUE_DB_MOT_DE_PASSE"
creer prestations "$PRESTATIONS_DB_MOT_DE_PASSE"
creer campagnes "$CAMPAGNES_DB_MOT_DE_PASSE"
creer formation "$FORMATION_DB_MOT_DE_PASSE"
creer professionnels "$PROFESSIONNELS_DB_MOT_DE_PASSE"
creer marche "$MARCHE_DB_MOT_DE_PASSE"
creer annuaire "$ANNUAIRE_DB_MOT_DE_PASSE"
