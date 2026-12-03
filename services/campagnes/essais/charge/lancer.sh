#!/usr/bin/env bash
# Essai de charge de Campagnes, rejouable d'une seule commande, sur une base JETABLE :
#
#     bash services/campagnes/essais/charge/lancer.sh                # 13 jours de campagne
#     bash services/campagnes/essais/charge/lancer.sh huit-semaines  # 58 000 missions
#     bash services/campagnes/essais/charge/lancer.sh comptes        # créations et connexions
#     bash services/campagnes/essais/charge/lancer.sh limites        # limites, deux processus
#
# Il crée la base « campagnes_charge » (ou « comptes_charge » ; elle est EFFACÉE si elle existe),
# y joue les migrations et le semis, lance le service sur un port à part avec une clé de
# signature jetable, mesure, puis arrête le service. Il ne touche à aucune autre base ; ne le
# lancez pas sur le serveur de production (il chargerait la machine qui sert les vrais
# utilisateurs).
#
# Réglages : CHARGE_POSTGRES (postgresql://postgres@localhost:5432), CHARGE_BASE
# (campagnes_charge ou comptes_charge), CHARGE_PORT (8014), CHARGE_BENEVOLES (300 en pointe),
# CHARGE_PERSONNES (150 créations de compte), CHARGE_PROCESSUS (2 en mode « limites »).
set -euo pipefail
ici="$(cd "$(dirname "$0")" && pwd)"
cd "$ici/../../../.."

mode="${1:-}"
postgres="${CHARGE_POSTGRES:-postgresql://postgres@localhost:5432}"
case "$mode" in comptes | limites) produit=comptes ;; *) produit=campagnes ;; esac
base="${CHARGE_BASE:-${produit}_charge}"
port="${CHARGE_PORT:-8014}"
case "$base" in
  *charge*) ;;
  *) echo "Refus : la base de l'essai doit porter « charge » dans son nom ($base)." >&2; exit 2 ;;
esac

temporaire="$(mktemp -d)"
service=""
nettoyer() {
  etat=$?
  [ -n "$service" ] && kill "$service" 2>/dev/null || true
  if [ "$etat" -ne 0 ] && [ -s "$temporaire/service.log" ]; then
    echo "--- Dernières lignes du journal du service ---" >&2
    tail -n 30 "$temporaire/service.log" >&2
  fi
  rm -rf "$temporaire"
}
trap nettoyer EXIT

echo "Base jetable « $base » : migrations…"
psql "$postgres/postgres" -q -c "DROP DATABASE IF EXISTS \"$base\"" -c "CREATE DATABASE \"$base\""
adresse_base="postgresql+asyncpg://${postgres#postgresql://}/$base"
# Une clé jetable signe les jetons de l'essai, à la place de celle du service Comptes.
uv run python "$ici/cles.py" "$temporaire"

if [ "$produit" = "comptes" ]; then
  export COMPTES_DATABASE_URL="$adresse_base" COMPTES_COOKIE_SECURISE=false
  COMPTES_JWT_CLE_PRIVEE="$(cat "$temporaire/privee.pem")"
  export COMPTES_JWT_CLE_PRIVEE
else
  export CAMPAGNES_DATABASE_URL="$adresse_base" CAMPAGNES_DOSSIER_FICHIERS="$temporaire/fichiers"
  CAMPAGNES_JWT_CLE_PUBLIQUE="$(cat "$temporaire/publique.pem")"
  export CAMPAGNES_JWT_CLE_PUBLIQUE
fi
(cd "services/$produit" && uv run alembic upgrade head > /dev/null 2>&1)
if [ "$produit" = "campagnes" ]; then
  echo "Semis : 1 000 bénévoles, 13 000 missions, 10 000 relevés…"
  psql "$postgres/$base" -q -f "$ici/semis.sql"
  if [ "$mode" = "huit-semaines" ]; then
    psql "$postgres/$base" -q -f "$ici/huit-semaines.sql"
  fi
fi

# Un seul processus, derrière un serveur frontal, comme la configuration de production actuelle ;
# plusieurs en mode « limites », pour vérifier que les limites de débit leur sont communes.
commande="uvicorn $produit.main:creer_app --factory --port $port"
if [ "$mode" = "limites" ]; then commande="$commande --workers ${CHARGE_PROCESSUS:-2}"; fi
demarrer() {
  uv run $commande --proxy-headers --forwarded-allow-ips='*' --log-level warning \
    >> "$temporaire/service.log" 2>&1 &
  service=$!
  for _ in $(seq 40); do
    curl -sf "localhost:$port/sante" > /dev/null && break
    sleep 0.5
  done
  curl -sf "localhost:$port/sante" > /dev/null || { cat "$temporaire/service.log"; exit 1; }
}
demarrer

# La mémoire du service, relevée deux fois par seconde pendant tout l'essai : on garde la pointe.
(
  while kill -0 "$service" 2> /dev/null; do
    pgrep -f "$commande" | xargs -r ps -o rss= -p | awk '{ total += $1 } END { print total + 0 }'
    sleep 0.5
  done > "$temporaire/memoire.txt"
) &

echo
if [ "$mode" = "limites" ]; then
  export CHARGE_API_COMPTES="http://localhost:$port/api/v1"
  uv run python "$ici/limites_partagees.py"
  echo "Redémarrage du service…"
  kill "$service"
  wait "$service" 2> /dev/null || true
  service=""
  for _ in $(seq 40); do
    curl -sf "localhost:$port/sante" > /dev/null || break
    sleep 0.5
  done
  demarrer
  uv run python "$ici/limites_partagees.py" apres-redemarrage
elif [ "$produit" = "comptes" ]; then
  CHARGE_API_COMPTES="http://localhost:$port/api/v1" \
    uv run python "$ici/pointe_comptes.py" "${CHARGE_PERSONNES:-150}"
else
  CHARGE_API="http://localhost:$port/api/v1" CHARGE_CLE_PRIVEE="$temporaire/privee.pem" \
    uv run python "$ici/mesure.py" "${CHARGE_BENEVOLES:-300}"
fi
echo
pointe=$(sort -n "$temporaire/memoire.txt" | tail -n 1)
echo "Mémoire du service : $(( ${pointe:-0} / 1024 )) Mo en pointe"
