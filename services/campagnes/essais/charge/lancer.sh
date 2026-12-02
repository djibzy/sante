#!/usr/bin/env bash
# Essai de charge de Campagnes, rejouable d'une seule commande, sur une base JETABLE :
#
#     bash services/campagnes/essais/charge/lancer.sh                # 13 jours de campagne
#     bash services/campagnes/essais/charge/lancer.sh huit-semaines  # 58 000 missions
#
# Il crée la base « campagnes_charge » (elle est EFFACÉE si elle existe), y joue les migrations
# et le semis, lance le service sur un port à part avec une clé de signature jetable, mesure,
# puis arrête le service. Il ne touche à aucune autre base ; ne le lancez pas sur le serveur de
# production (il chargerait la machine qui sert les vrais utilisateurs).
#
# Réglages : CHARGE_POSTGRES (postgresql://postgres@localhost:5432), CHARGE_BASE
# (campagnes_charge), CHARGE_PORT (8014), CHARGE_BENEVOLES (300 en pointe).
set -euo pipefail
ici="$(cd "$(dirname "$0")" && pwd)"
cd "$ici/../../../.."

postgres="${CHARGE_POSTGRES:-postgresql://postgres@localhost:5432}"
base="${CHARGE_BASE:-campagnes_charge}"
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

echo "Base jetable « $base » : migrations, puis semis…"
psql "$postgres/postgres" -q -c "DROP DATABASE IF EXISTS \"$base\"" -c "CREATE DATABASE \"$base\""
export CAMPAGNES_DATABASE_URL="postgresql+asyncpg://${postgres#postgresql://}/$base"
(cd services/campagnes && uv run alembic upgrade head > /dev/null 2>&1)
psql "$postgres/$base" -q -f "$ici/semis.sql"
if [ "${1:-}" = "huit-semaines" ]; then
  psql "$postgres/$base" -q -f "$ici/huit-semaines.sql"
fi

# Une clé jetable signe les jetons de l'essai, à la place du service Comptes.
uv run python "$ici/cles.py" "$temporaire"
CAMPAGNES_JWT_CLE_PUBLIQUE="$(cat "$temporaire/publique.pem")"
export CAMPAGNES_JWT_CLE_PUBLIQUE
export CAMPAGNES_DOSSIER_FICHIERS="$temporaire/fichiers"
# Un seul processus, comme la configuration de production actuelle.
uv run uvicorn campagnes.main:creer_app --factory --port "$port" --log-level warning \
  > "$temporaire/service.log" 2>&1 &
service=$!
for _ in $(seq 40); do
  curl -sf "localhost:$port/sante" > /dev/null && break
  sleep 0.5
done
curl -sf "localhost:$port/sante" > /dev/null || { cat "$temporaire/service.log"; exit 1; }

echo
CHARGE_API="http://localhost:$port/api/v1" CHARGE_CLE_PRIVEE="$temporaire/privee.pem" \
  uv run python "$ici/mesure.py" "${CHARGE_BENEVOLES:-300}"
echo
memoire=$(pgrep -f "uvicorn campagnes.main:creer_app --factory --port $port" \
  | xargs -r ps -o rss= -p | awk '{ total += $1 } END { printf "%d", total / 1024 }')
echo "Mémoire du service en fin d'essai : ${memoire} Mo"
