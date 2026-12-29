#!/usr/bin/env bash
# Installe, met à jour ou vérifie tous les services sur une machine, d'une seule commande.
# Mode d'emploi pas à pas : docs/site-essai.md.
#
#   sudo bash infra/installer.sh --email vous@exemple.com
#       Site d'essai sur un serveur loué, sans nom de domaine : l'adresse se déduit de
#       l'adresse publique de la machine (comptes.203-0-113-10.sslip.io, boutique.…).
#
#   sudo bash infra/installer.sh --email vous@exemple.com --domaine exemple.ml
#       Avec votre domaine (les quatre sous-domaines doivent déjà pointer vers la machine).
#
#   sudo bash infra/installer.sh --domaine essai.localhost
#       Sur cet ordinateur seulement, sans Internet ni certificat public.
#
#   sudo bash infra/installer.sh                      mise à jour (après « git pull ») et vérification
#   sudo bash infra/installer.sh --etat               vérification seule
#   sudo bash infra/installer.sh --equipe "76 12 34 56"            rôles de l'équipe pour un compte créé sur le site
#   sudo bash infra/installer.sh --direction "76 12 34 56"         la direction : tous les rôles, et l'espace de gestion
#   sudo bash infra/installer.sh --code-de-secours "76 12 34 56"   mot de passe oublié : un code à lire à la personne
#   sudo bash infra/installer.sh --sans-second-code "76 12 34 56"  téléphone perdu : retire le second code du compte
#   sudo bash infra/installer.sh --remise-a-zero      efface TOUTES les données et les secrets (site d'essai seulement)
#   sudo bash infra/installer.sh --telegram           installe le bot Telegram (demande le code de BotFather, sans l'afficher)
#   sudo bash infra/installer.sh --exiger-second-code  l'équipe des trois produits doit entrer avec le second code
#   sudo bash infra/installer.sh --ouvrir-guide       ouvre le guide des symptômes de l'annuaire (docs/symptomes.md) ;
#                                                      --fermer-guide l'éteint en quelques secondes
#   sudo bash infra/installer.sh --securiser-ssh      SSH par clé seulement, root fermé, fail2ban, pare-feu,
#                                                      avec retour arrière automatique (docs/securiser-serveur.md)
#
# Autres options : --ne-plus-exiger-second-code (revenir au mot de passe seul), --utilisateur nom
# (avec --securiser-ssh), --confirmer-ssh, --annuler-ssh, --etat-ssh ; --demo (catalogue de démonstration de Bibou), --essai ou --production (forcer
# la marque « site d'essai »), --domaine auto (l'adresse de la machine a changé : recalculer
# l'adresse d'essai), --sans-memoire-d-appoint (ne pas créer de fichier d'échange).
#
# Ce que fait la première installation : Docker s'il manque ; un fichier infra/.env avec des mots
# de passe, une clé de signature et une clé de chiffrement tirés au hasard (jamais versionné,
# jamais affiché) ; la construction des images une par une ; le démarrage ; l'attente du HTTPS ;
# un bilan lisible. Relancer la commande ne change jamais les mots de passe ni les clés ; seule la
# remise à zéro les retire, et la relance qui la suit en tire de nouveaux.
set -euo pipefail

ici="$(cd "$(dirname "$0")" && pwd)"
cd "$ici"

PRODUITS="comptes boutique prestations campagnes formation professionnels marche annuaire"
# Une image par ligne de construction ; les services jumeaux (envoi, entretien) la réutilisent.
IMAGES="comptes boutique prestations campagnes formation professionnels marche annuaire web-boutique web-prestations web-campagnes web-formation web-professionnels web-marche web-annuaire web-accueil sauvegarde"
ROLES_EQUIPE="boutique:admin prestations:admin campagnes:proprietaire formation:admin professionnels:admin marche:admin annuaire:admin comptes:aide"

domaine="" email="" telephone="" action="installer" demo="" marque="" memoire_d_appoint="oui" telegram=""
utilisateur=""
while [ $# -gt 0 ]; do
  case "$1" in
    --domaine) domaine="${2:?--domaine attend un nom}"; shift 2 ;;
    --email) email="${2:?--email attend une adresse}"; shift 2 ;;
    --equipe) telephone="${2:?--equipe attend un numéro de téléphone}"; action="equipe"; shift 2 ;;
    --direction) telephone="${2:?--direction attend un numéro de téléphone}"; action="direction"; shift 2 ;;
    --code-de-secours) telephone="${2:?--code-de-secours attend un numéro de téléphone}"; action="code-de-secours"; shift 2 ;;
    --sans-second-code) telephone="${2:?--sans-second-code attend un numéro de téléphone}"; action="sans-second-code"; shift 2 ;;
    --etat) action="etat"; shift ;;
    --telegram) telegram="oui"; shift ;;
    --exiger-second-code) action="exiger-second-code"; shift ;;
    --ne-plus-exiger-second-code) action="ne-plus-exiger-second-code"; shift ;;
    --ouvrir-guide) action="ouvrir-guide"; shift ;;
    --fermer-guide) action="fermer-guide"; shift ;;
    --securiser-ssh) action="ssh-securiser"; shift ;;
    --utilisateur) utilisateur="${2:?--utilisateur attend un nom de compte}"; shift 2 ;;
    --confirmer-ssh) action="ssh-confirmer"; shift ;;
    --annuler-ssh) action="ssh-annuler"; shift ;;
    --etat-ssh) action="ssh-etat"; shift ;;
    --remise-a-zero) action="remise-a-zero"; shift ;;
    --demo) demo="oui"; shift ;;
    --essai) marque="true"; shift ;;
    --production) marque="false"; shift ;;
    --sans-memoire-d-appoint) memoire_d_appoint=""; shift ;;
    -h | --help | --aide) sed -n '2,/^set -euo pipefail/p' "$ici/$(basename "$0")" | sed -e '$d' -e 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Option inconnue : $1 (voir --aide)" >&2; exit 2 ;;
  esac
done

dire() { printf '\n\033[1m%s\033[0m\n' "$*"; }
note() { printf '  %s\n' "$*"; }
arreter() { printf '\n\033[1;31mArrêt : %s\033[0m\n' "$*" >&2; exit 1; }

# L'accès SSH au serveur : rien à voir avec les services, tout est dans securiser-ssh.sh.
case "$action" in
  ssh-*) exec bash "$ici/securiser-ssh.sh" "${action#ssh-}" "$utilisateur" ;;
esac

# La valeur d'un réglage simple du fichier .env (pas celle d'une clé sur plusieurs lignes).
reglage() {
  [ -f .env ] || return 0
  sed -n "/^$1=/{s/^$1=//;s/^\"\(.*\)\"\$/\1/;s/^'\(.*\)'\$/\1/;p;q;}" .env
}

# Écrit ou remplace un réglage simple du fichier .env.
regler() {
  if grep -q "^$1=" .env; then
    sed -i.avant "s|^$1=.*|$1=$2|" .env && rm -f .env.avant
  else
    printf '%s=%s\n' "$1" "$2" >> .env
  fi
}

compose() { docker compose "$@"; }

# Les secrets que l'installateur tire lui-même : mots de passe des bases, clé qui chiffre au repos
# la clé du second code, clé des photos de diplômes, clé partagée entre les services (écrire par le bot Telegram), et paire de clés qui signe les connexions (sur plusieurs lignes, entre
# guillemets).
SECRETS_TIRES="POSTGRES_PASSWORD COMPTES_DB_MOT_DE_PASSE BOUTIQUE_DB_MOT_DE_PASSE PRESTATIONS_DB_MOT_DE_PASSE CAMPAGNES_DB_MOT_DE_PASSE FORMATION_DB_MOT_DE_PASSE PROFESSIONNELS_DB_MOT_DE_PASSE MARCHE_DB_MOT_DE_PASSE ANNUAIRE_DB_MOT_DE_PASSE COMPTES_SECOND_FACTEUR_CLE PROFESSIONNELS_CLE_DIPLOMES CLE_SERVICES COMPTES_JWT_CLE_PRIVEE BOUTIQUE_JWT_CLE_PUBLIQUE"

# Le fichier de réglages donné, sans les secrets tirés par l'installateur.
sans_secrets() {
  awk -v cles="$SECRETS_TIRES" '
    BEGIN { n = split(cles, liste, " "); for (i = 1; i <= n; i++) secret[liste[i]] = 1 }
    sauter { if ($0 ~ /"[[:space:]]*$/) sauter = 0; next }
    {
      cle = $0; sub(/=.*/, "", cle)
      if ((cle in secret) && index($0, "=") > 0) {
        valeur = substr($0, index($0, "=") + 1)
        # Une valeur ouverte par un guillemet et non refermée sur cette ligne continue plus bas.
        if (valeur ~ /^"/ && (length(valeur) == 1 || valeur !~ /"[[:space:]]*$/)) sauter = 1
        next
      }
      print
    }
  ' "$1"
}

local_seulement() { case "$1" in localhost | *.localhost) return 0 ;; *) return 1 ;; esac; }

# Interroge un site depuis la machine elle-même, par son vrai nom : le certificat est donc
# vérifié comme le ferait un téléphone (sauf en local, où Caddy signe lui-même).
interroger() {
  local hote="$1" chemin="$2" options=(--silent --fail --max-time 10 --output /dev/null)
  local_seulement "$domaine" && options+=(--insecure)
  curl "${options[@]}" --resolve "$hote:443:127.0.0.1" "https://$hote$chemin"
}

verifier() {
  local attente="${1:-0}" debut manque produit
  debut=$(date +%s)
  while :; do
    manque=""
    for produit in $PRODUITS; do
      interroger "$produit.$domaine" /sante || manque="$manque $produit"
    done
    [ -z "$manque" ] && break
    [ $(( $(date +%s) - debut )) -ge "$attente" ] && break
    printf '.'
    sleep 5
  done
  [ "$attente" -gt 0 ] && printf '\n'
  for produit in $PRODUITS; do
    if interroger "$produit.$domaine" /sante; then
      note "✓ https://$produit.$domaine"
    else
      note "✗ https://$produit.$domaine ne répond pas en HTTPS"
    fi
  done
  # La page d'accueil est à l'adresse principale. Elle ne bloque pas la mise à jour d'un serveur
  # installé avant elle, dont le domaine peut encore mener ailleurs.
  if interroger "$domaine" /sante; then
    note "✓ https://$domaine (accueil)"
  else
    note "! https://$domaine (accueil) ne répond pas encore : le nom $domaine doit mener à cette machine."
  fi
  for produit in boutique prestations campagnes formation professionnels marche annuaire; do
    interroger "$produit.$domaine" / || manque="$manque page-$produit"
  done
  [ -z "$manque" ]
}

# --- Réglages déjà en place ----------------------------------------------------------------
[ ! -e .env ] || [ -r .env ] \
  || arreter "infra/.env n'est lisible que par l'administrateur de la machine : relancez la commande avec sudo."
# « --domaine auto » : oublier l'adresse réglée et la recalculer plus bas.
if [ "$domaine" = "auto" ]; then domaine=""; else [ -z "$domaine" ] && domaine="$(reglage DOMAINE)"; fi
[ -z "$email" ] && email="$(reglage EMAIL_ADMIN)"

# Clé qui chiffre au repos la clé du second code (service Comptes). Une installation plus
# ancienne la reçoit ici, une seule fois, quelle que soit l'action demandée (Compose l'exige) ;
# elle ne change jamais ensuite : changée, plus aucun second code ne se vérifierait.
if [ -f .env ] && [ -z "$(reglage COMPTES_SECOND_FACTEUR_CLE)" ]; then
  command -v openssl > /dev/null 2>&1 || arreter "openssl manque pour tirer la clé du second code : sudo apt-get install -y openssl"
  [ -w .env ] || arreter "infra/.env n'est modifiable que par l'administrateur de la machine : relancez la commande avec sudo."
  regler COMPTES_SECOND_FACTEUR_CLE "$(openssl rand -hex 32)"
  note "Clé du second code ajoutée à infra/.env (les autres réglages ne changent pas)."
fi

# --- Actions qui ne construisent rien ------------------------------------------------------
if [ "$action" != "installer" ]; then
  [ -f .env ] || arreter "rien n'est installé ici (pas de fichier infra/.env). Lancez d'abord l'installation."
fi

# Le second code de connexion exigé de l'équipe (docs/securite.md). Sans danger de se fermer
# dehors : un compte refusé faute de second code garde « Mon compte » pour l'activer sur place.
REGLAGES_SECOND_CODE="CAMPAGNES_SECOND_FACTEUR_EXIGE BOUTIQUE_SECOND_FACTEUR_EXIGE PRESTATIONS_SECOND_FACTEUR_EXIGE FORMATION_SECOND_FACTEUR_EXIGE PROFESSIONNELS_SECOND_FACTEUR_EXIGE MARCHE_SECOND_FACTEUR_EXIGE ANNUAIRE_SECOND_FACTEUR_EXIGE"
etat_second_code() {
  local nom manque=""
  for nom in $REGLAGES_SECOND_CODE; do
    [ "$(reglage "$nom")" = "true" ] || manque="$manque ${nom%%_*}"
  done
  if [ -z "$manque" ]; then
    note "✓ second code de connexion exigé de l'équipe (Campagnes, Bibou, Prestations, Formation, Professionnels, Marché, Annuaire)"
  else
    note "⚠ second code pas encore exigé :$(printf '%s' "$manque" | tr '[:upper:]' '[:lower:]')"
    note "  une fois le vôtre activé (Mon compte) : sudo bash infra/installer.sh --exiger-second-code"
  fi
}

if [ "$action" = "exiger-second-code" ] || [ "$action" = "ne-plus-exiger-second-code" ]; then
  valeur="true"; [ "$action" = "exiger-second-code" ] || valeur="false"
  [ -w .env ] || arreter "infra/.env n'est modifiable que par l'administrateur de la machine : relancez la commande avec sudo."
  for nom in $REGLAGES_SECOND_CODE; do regler "$nom" "$valeur"; done
  dire "Second code de connexion : $( [ "$valeur" = true ] && echo "exigé" || echo "plus exigé") (Campagnes, Bibou, Prestations, Formation, Professionnels, Marché, Annuaire)"
  # Seuls ces services relisent leurs réglages ; rien n'est reconstruit.
  compose up --detach campagnes boutique prestations formation professionnels marche annuaire > /dev/null \
    || arreter "réglage écrit dans infra/.env, mais les services n'ont pas redémarré : sudo bash infra/installer.sh"
  if [ "$valeur" = "true" ]; then
    note "Le propriétaire, la direction et le responsable des bénévoles (Campagnes), la gestion et"
    note "l'atelier (Bibou), la gestion et les agents (Prestations), la gestion et les relecteurs"
    note "(Formation), la gestion et les modérateurs (Professionnels), l'équipe du marché entrent"
    note "désormais avec le code de"
    note "leur application d'authentification. Qui ne l'a pas encore voit un écran pour l'activer :"
    note "personne n'est enfermé dehors. Téléphone perdu : --sans-second-code \"numéro\"."
    note "Revenir en arrière : sudo bash infra/installer.sh --ne-plus-exiger-second-code"
  fi
  exit 0
fi

# Le guide des symptômes (docs/symptomes.md) : seul le site de l'annuaire relit ce réglage.
if [ "$action" = "ouvrir-guide" ] || [ "$action" = "fermer-guide" ]; then
  valeur="true"; [ "$action" = "ouvrir-guide" ] || valeur="false"
  [ -w .env ] || arreter "infra/.env n'est modifiable que par l'administrateur de la machine : relancez la commande avec sudo."
  regler GUIDE_SYMPTOMES "$valeur"
  compose up --detach --no-deps web-annuaire > /dev/null \
    || arreter "réglage écrit dans infra/.env, mais le site de l'annuaire n'a pas redémarré : sudo bash infra/installer.sh"
  if [ "$valeur" = "true" ]; then
    dire "Guide des symptômes : allumé"
    note "https://annuaire.$domaine/symptomes"
    if [ "$(reglage SITE_ESSAI)" = "true" ]; then
      note "Site d'essai : il s'ouvre même avant la relecture, avec un avertissement."
    else
      note "S'il répond « page introuvable », son contenu n'est pas encore signé par un soignant."
    fi
  else
    dire "Guide des symptômes : éteint"
  fi
  exit 0
fi

if [ "$action" = "etat" ]; then
  dire "État des sites ($domaine)"
  compose ps --format 'table {{.Service}}\t{{.Status}}' || true
  echo
  etat_second_code
  [ "$(id -u)" = "0" ] && [ "$(uname -s)" = "Linux" ] && command -v sshd > /dev/null 2>&1 \
    && { bash "$ici/securiser-ssh.sh" etat || true; }
  echo
  verifier 0 || arreter "au moins un site ne répond pas. Journaux : cd infra && docker compose logs --tail 50 <service>"
  exit 0
fi

if [ "$action" = "equipe" ] || [ "$action" = "direction" ]; then
  dire "Rôles de l'équipe pour le compte $telephone"
  # « admin » approuve les publications et tient l'espace de gestion (docs/espace-de-gestion.md).
  if [ "$action" = "direction" ]; then ROLES_EQUIPE="$ROLES_EQUIPE admin"; fi
  for role in $ROLES_EQUIPE; do
    compose exec -T comptes python -m comptes.outils attribuer-role --telephone "$telephone" --role "$role" \
      || arreter "rôle non donné. Le compte $telephone existe-t-il ? Créez-le d'abord sur https://campagnes.$domaine/inscription. Les services tournent-ils ? sudo bash infra/installer.sh --etat"
  done
  note "Fait. Déconnectez-vous du site puis reconnectez-vous : les écrans de l'équipe apparaissent."
  if [ "$action" = "direction" ]; then note "Votre espace de gestion : https://$domaine/gestion"; fi
  exit 0
fi

# Sans compte SMS (le cas d'un site d'essai), « mot de passe oublié » n'envoie rien : ce code
# le remplace. Les deux gestes sont inscrits au journal du service Comptes.
if [ "$action" = "code-de-secours" ]; then
  dire "Code de secours pour le compte $telephone"
  compose exec -T comptes python -m comptes.outils code-de-secours --telephone "$telephone" \
    || arreter "pas de code. Le compte $telephone existe-t-il ? Les services tournent-ils ? sudo bash infra/installer.sh --etat"
  exit 0
fi

if [ "$action" = "sans-second-code" ]; then
  dire "Retrait du second code du compte $telephone"
  compose exec -T comptes python -m comptes.outils retirer-second-facteur --telephone "$telephone" \
    || arreter "rien n'a été retiré. Le compte $telephone existe-t-il ? Les services tournent-ils ? sudo bash infra/installer.sh --etat"
  exit 0
fi

if [ "$action" = "remise-a-zero" ]; then
  [ "$(reglage SITE_ESSAI)" = "true" ] \
    || arreter "ce site n'est pas marqué « site d'essai » : la remise à zéro y est refusée."
  dire "Remise à zéro du site d'essai $domaine"
  note "Tous les comptes, commandes, campagnes, fichiers et sauvegardes de cette machine seront effacés."
  printf '  Tapez EFFACER pour confirmer : '
  read -r reponse
  [ "$reponse" = "EFFACER" ] || arreter "rien n'a été effacé."
  compose down --remove-orphans
  # Les certificats HTTPS (volumes de Caddy) sont gardés : les redemander à chaque remise à zéro
  # userait vite le quota hebdomadaire des autorités de certification.
  volumes="$(docker volume ls --quiet --filter label=com.docker.compose.project=sante | grep -v caddy || true)"
  for volume in $volumes; do
    docker volume rm "$volume" > /dev/null
  done
  # Les mots de passe des bases et les clés (signature, second code) sont retirés de .env : la
  # relance en tire de nouveaux. Ceux d'un site d'essai ne doivent pas devenir ceux du vrai site
  # (le jour de l'ouverture commence par cette remise à zéro). Les autres réglages restent ; une
  # copie complète de l'ancien fichier est gardée à côté, lisible par l'administrateur seul.
  copie=".env.avant-remise-$(date +%Y%m%d-%H%M%S)"
  (umask 077 && cp .env "$copie")
  sans_secrets "$copie" > .env
  chmod 600 .env
  note "Tout est effacé. Les certificats HTTPS sont gardés ; les autres réglages de infra/.env aussi."
  note "Les mots de passe et les clés seront tirés de nouveau à la relance (ancien fichier : infra/$copie)."
  note "Pour repartir : sudo bash infra/installer.sh"
  exit 0
fi

# --- Installation ou mise à jour -----------------------------------------------------------
[ "$(uname -s)" = "Linux" ] || note "Machine non Linux : l'installation de Docker est à faire à la main (Docker Desktop)."

if ! command -v docker > /dev/null 2>&1 || ! docker compose version > /dev/null 2>&1; then
  [ "$(id -u)" = "0" ] || arreter "Docker manque : relancez avec sudo pour l'installer."
  command -v curl > /dev/null 2>&1 || { apt-get update -qq && apt-get install -y -qq curl; }
  dire "Installation de Docker (script officiel get.docker.com)"
  curl -fsSL https://get.docker.com | sh
  systemctl enable --now docker > /dev/null 2>&1 || true
fi
docker info > /dev/null 2>&1 || arreter "Docker est installé mais ne répond pas (relancez avec sudo, ou démarrez Docker)."
for outil in curl openssl; do
  command -v "$outil" > /dev/null 2>&1 || { apt-get update -qq && apt-get install -y -qq "$outil"; }
done

# Mémoire : les services demandent environ 2 Go, la construction des interfaces 2 Go de plus.
if [ -r /proc/meminfo ]; then
  memoire=$(( $(awk '/^MemTotal:/ { print $2 }' /proc/meminfo) / 1024 ))
  echange=$(( $(awk '/^SwapTotal:/ { print $2 }' /proc/meminfo) / 1024 ))
  if [ "$memoire" -lt 3400 ]; then
    note "Attention : ${memoire} Mo de mémoire. Il en faut 4 Go pour faire tourner tous les services."
  fi
  if [ "$memoire" -lt 6000 ] && [ "$echange" -lt 1000 ] && [ -n "$memoire_d_appoint" ] \
    && [ "$(id -u)" = "0" ] && [ ! -e /swapfile ]; then
    dire "Mémoire d'appoint : fichier d'échange de 2 Go (/swapfile), pour la construction"
    if fallocate -l 2G /swapfile 2> /dev/null && chmod 600 /swapfile \
      && mkswap /swapfile > /dev/null && swapon /swapfile; then
      grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
    else
      rm -f /swapfile
      note "Impossible ici : l'installation continue sans (elle peut être plus lente)."
    fi
  fi
fi

# L'adresse : celle donnée, celle déjà réglée, sinon une adresse d'essai tirée de l'adresse
# publique de la machine (sslip.io renvoie « n'importe-quoi.203-0-113-10.sslip.io » vers
# 203.0.113.10 : rien à acheter, rien à régler).
if [ -z "$domaine" ]; then
  adresse=""
  for service in https://api.ipify.org https://ifconfig.me/ip https://icanhazip.com; do
    adresse="$(curl -4 -fsS --max-time 10 "$service" 2> /dev/null | tr -d '[:space:]')" || true
    printf '%s' "$adresse" | grep -Eq '^([0-9]{1,3}\.){3}[0-9]{1,3}$' && break
    adresse=""
  done
  [ -n "$adresse" ] || arreter "adresse publique introuvable. Donnez --domaine (votre domaine, ou essai.localhost pour cet ordinateur seul)."
  case "$adresse" in
    10.* | 192.168.* | 127.* | 169.254.* | 172.1[6-9].* | 172.2[0-9].* | 172.3[01].* | 100.6[4-9].* | 100.[7-9][0-9].* | 100.1[01][0-9].* | 100.12[0-7].*)
      arreter "cette machine n'a pas d'adresse publique ($adresse). Sur un ordinateur personnel : --domaine essai.localhost" ;;
  esac
  domaine="$(printf '%s' "$adresse" | tr . -).sslip.io"
fi
domaine="$(printf '%s' "$domaine" | tr '[:upper:]' '[:lower:]')"
printf '%s' "$domaine" | grep -Eq '^[a-z0-9]([a-z0-9.-]*[a-z0-9])?$' || arreter "nom de domaine inattendu : $domaine"

if local_seulement "$domaine"; then
  [ -n "$email" ] || email="essai@exemple.org" # jamais utilisée : Caddy signe lui-même en local
else
  [ -n "$email" ] || arreter "donnez votre adresse électronique avec --email : l'autorité qui délivre le certificat HTTPS la demande (avis d'expiration)."
  printf '%s' "$email" | grep -Eq '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$' || arreter "adresse électronique inattendue : $email"
fi

# Site d'essai ou vrai site : une adresse d'essai le dit d'elle-même ; --essai et --production tranchent.
if [ -z "$marque" ]; then
  marque="$(reglage SITE_ESSAI)"
  if [ -z "$marque" ]; then
    case "$domaine" in *.sslip.io | *.nip.io | localhost | *.localhost | essai.*) marque="true" ;; *) marque="false" ;; esac
  fi
fi

if [ ! -f .env ]; then
  dire "Réglages : infra/.env (mots de passe et clé de signature tirés au hasard)"
  (umask 077 && : > .env)
  cat > .env << FIN
# Écrit par infra/installer.sh le $(date +%Y-%m-%d). Ne jamais le versionner, l'envoyer ni le montrer :
# il porte les mots de passe des bases et la clé qui signe les connexions. Gardez-en une copie
# en lieu sûr : sans lui, les sauvegardes des bases ne se relisent pas simplement.
# Les autres réglages (boutique, SMS, paiement, sauvegardes hors du serveur) sont décrits dans
# .env.example : recopiez ici ceux dont vous avez besoin, puis relancez infra/installer.sh.
DOMAINE=$domaine
EMAIL_ADMIN=$email
# « true » : bandeau « site d'essai » sur chaque interface, et remise à zéro permise.
SITE_ESSAI=$marque
# Ce que les moteurs de recherche peuvent faire du site (« all » : l'indexer).
ROBOTS="all"

SMS_FOURNISSEUR=journal
BOUTIQUE_PAIEMENT_MOBILE=aucun
FIN
fi
chmod 600 .env

# Les secrets qui manquent (première installation, ou relance après une remise à zéro) sont tirés
# au hasard ; ceux qui sont là ne changent jamais.
secret() { openssl rand -hex 24; }
tires=""
for nom in $SECRETS_TIRES; do
  case "$nom" in COMPTES_JWT_CLE_PRIVEE | BOUTIQUE_JWT_CLE_PUBLIQUE) continue ;; esac
  if ! grep -q "^$nom=" .env; then
    # Les clés du second code et des diplômes sont des clés AES-256 : 32 octets.
    case "$nom" in
      COMPTES_SECOND_FACTEUR_CLE | PROFESSIONNELS_CLE_DIPLOMES) valeur="$(openssl rand -hex 32)" ;;
      *) valeur="$(secret)" ;;
    esac
    printf '%s=%s\n' "$nom" "$valeur" >> .env
    tires="oui"
  fi
done
if ! grep -q '^COMPTES_JWT_CLE_PRIVEE=' .env; then
  grep -q '^BOUTIQUE_JWT_CLE_PUBLIQUE=' .env \
    && arreter "infra/.env a une clé publique sans sa clé privée : retirez la ligne BOUTIQUE_JWT_CLE_PUBLIQUE (et ses lignes suivantes), puis relancez."
  cle="$(openssl genpkey -algorithm ed25519)" || arreter "openssl ne sait pas créer la clé de signature (Ed25519)."
  publique="$(printf '%s\n' "$cle" | openssl pkey -pubout)"
  printf '\nCOMPTES_JWT_CLE_PRIVEE="%s"\nBOUTIQUE_JWT_CLE_PUBLIQUE="%s"\n' "$cle" "$publique" >> .env
  unset cle publique
  tires="oui"
fi
if [ -n "$tires" ]; then
  note "Mots de passe et clés tirés au hasard (jamais affichés)."
else
  note "Réglages existants gardés (infra/.env) : ni les mots de passe ni les clés ne changent."
fi
# Le bot Telegram (docs/telegram.md) : le jeton donné par BotFather est lu sans être affiché,
# vérifié auprès de Telegram (qui donne aussi l'identifiant du bot), puis écrit dans .env sans
# jamais passer sur une ligne de commande (visible des autres comptes de la machine).
if [ -n "$telegram" ]; then
  dire "Bot Telegram"
  note "Collez le code secret donné par @BotFather (il ne s'affiche pas), puis appuyez sur Entrée :"
  printf '  > '
  IFS= read -rs jeton_bot
  echo
  jeton_bot="$(printf '%s' "$jeton_bot" | tr -d '[:space:]')"
  printf '%s' "$jeton_bot" | grep -Eq '^[0-9]{5,}:[A-Za-z0-9_-]{30,}$' \
    || arreter "ce n'est pas un code de BotFather (il ressemble à 123456789:AAH…). Rien n'a changé."
  identite="$(printf 'url = "https://api.telegram.org/bot%s/getMe"\n' "$jeton_bot" | curl -sS --max-time 20 -K - || true)"
  nom_bot="$(printf '%s' "$identite" | sed -n 's/.*"username":"\([A-Za-z0-9_]*\)".*/\1/p')"
  [ -n "$nom_bot" ] || arreter "Telegram ne reconnaît pas ce code (copié en entier ?). Rien n'a changé."
  (
    umask 077
    { grep -v -e '^TELEGRAM_JETON=' -e '^TELEGRAM_BOT=' .env || true
      printf 'TELEGRAM_JETON=%s\nTELEGRAM_BOT=%s\n' "$jeton_bot" "$nom_bot"; } > .env.nouveau
  )
  mv .env.nouveau .env
  unset jeton_bot identite
  note "Bot @$nom_bot enregistré dans infra/.env (code secret non affiché)."
fi

regler DOMAINE "$domaine"
regler EMAIL_ADMIN "$email"
regler SITE_ESSAI "$marque"
if [ "$marque" = "true" ]; then regler ROBOTS '"noindex, nofollow"'; else regler ROBOTS '"all"'; fi

dire "Construction des images, une par une (de quelques minutes à un quart d'heure la première fois)"
journal="$(mktemp)"
for image in $IMAGES; do
  note "… $image"
  if ! compose build "$image" > "$journal" 2>&1; then
    tail -n 40 "$journal"
    rm -f "$journal"
    arreter "la construction de « $image » a échoué (voir ci-dessus). Souvent : réseau coupé ou disque plein (df -h)."
  fi
done

# Une base par produit. PostgreSQL les crée à son premier démarrage ; ici, un produit ajouté depuis
# reçoit la sienne, et ce qui existe ne change pas. Par l'adresse 127.0.0.1 : pendant sa toute
# première préparation, PostgreSQL n'y répond pas encore, et on attend qu'il ait fini.
dire "Bases de données"
if ! compose up --detach --quiet-pull postgres > "$journal" 2>&1; then
  tail -n 40 "$journal"
  rm -f "$journal"
  arreter "PostgreSQL n'a pas démarré (voir ci-dessus)."
fi
essais=0
until compose exec -T postgres env PGHOST=127.0.0.1 sh /docker-entrypoint-initdb.d/init.sh > "$journal" 2>&1; do
  essais=$((essais + 1))
  if [ "$essais" -ge 30 ]; then
    tail -n 20 "$journal"
    rm -f "$journal"
    arreter "les bases ne sont pas prêtes (voir ci-dessus). Journaux : cd infra && docker compose logs --tail 50 postgres"
  fi
  sleep 2
done

# « --build » : les services jumeaux (envoi, entretien) reprennent l'image qui vient d'être
# construite ; sans lui, ils garderaient l'ancienne version après une mise à jour.
dire "Démarrage (PostgreSQL et Caddy se téléchargent la première fois)"
caddy_avant="$(compose ps --quiet caddy 2> /dev/null || true)"
if ! compose up --detach --build --remove-orphans --quiet-pull > "$journal" 2>&1; then
  tail -n 40 "$journal"
  rm -f "$journal"
  arreter "le démarrage a échoué (voir ci-dessus). Souvent : un autre programme occupe déjà le port 80 ou 443 de la machine."
fi
# Compose ne voit pas qu'un fichier monté a changé, et « git pull » remplace le Caddyfile par un
# nouveau fichier que le conteneur ouvert ne lit pas : sans ceci, un produit ajouté depuis
# n'aurait ni site ni certificat. Les certificats sont dans un volume : ils restent.
if [ -n "$caddy_avant" ] && [ "$caddy_avant" = "$(compose ps --quiet caddy)" ]; then
  if ! compose up --detach --no-deps --force-recreate caddy > "$journal" 2>&1; then
    tail -n 40 "$journal"
    rm -f "$journal"
    arreter "Caddy n'a pas redémarré (voir ci-dessus). Journaux : cd infra && docker compose logs --tail 50 caddy"
  fi
fi
rm -f "$journal"

if local_seulement "$domaine"; then
  dire "Attente des services (jusqu'à 3 minutes)"
  delai=180
else
  dire "Attente des services et des certificats HTTPS (jusqu'à 10 minutes)"
  delai=600
fi
if ! verifier "$delai"; then
  echo
  compose ps --format 'table {{.Service}}\t{{.Status}}' || true
  if ! local_seulement "$domaine"; then
    note "Si les services tournent mais que le HTTPS manque : les ports 80 et 443 (TCP) doivent être"
    note "ouverts dans le pare-feu de l'hébergeur, et $domaine doit mener à cette machine."
    note "Une adresse d'essai en sslip.io partage sa limite de certificats avec le monde entier :"
    note "Caddy essaie alors une seconde autorité, ce qui peut prendre quelques minutes de plus."
  fi
  arreter "tout ne répond pas encore. Revérifiez dans quelques minutes : sudo bash infra/installer.sh --etat ; journaux : cd infra && docker compose logs --tail 50 caddy"
fi

# Les images remplacées par cette mise à jour (celles de ce projet seulement) : sans ce ménage,
# le disque d'un petit serveur se remplit au fil des versions.
docker image prune --force --filter label=com.docker.compose.project=sante > /dev/null 2>&1 || true

if [ -n "$demo" ]; then
  dire "Catalogue de démonstration de Bibou"
  compose exec -T boutique python -m boutique.donnees_demo
fi

dire "C'est en ligne"
note "Accueil Yasal Santé   https://$domaine"
note "Bibou (boutique)      https://boutique.$domaine"
note "Prestations (linge)   https://prestations.$domaine"
note "Campagnes             https://campagnes.$domaine"
note "Formation (étudiants) https://formation.$domaine"
note "Professionnels        https://professionnels.$domaine"
note "Marché (communauté)   https://marche.$domaine"
note "Annuaire (centres)    https://annuaire.$domaine"
[ "$marque" = "true" ] && note "Site d'essai : un bandeau le dit sur chaque page, les moteurs de recherche ne l'indexent pas."
cat << FIN

  Ensuite :
  1. Créez votre compte sur https://campagnes.$domaine/inscription (mot de passe de 12 caractères au moins).
  2. Donnez-lui la direction :            sudo bash infra/installer.sh --direction "votre numéro"
  3. Déconnectez-vous, reconnectez-vous, puis suivez docs/campagnes-guide.md.
  4. Activez votre second code (Mon compte), puis :   sudo bash infra/installer.sh --exiger-second-code
  5. Fermez SSH aux mots de passe :   sudo bash infra/installer.sh --securiser-ssh   (docs/securiser-serveur.md)

  Bot Telegram :         sudo bash infra/installer.sh --telegram   (docs/telegram.md)
  Vérifier plus tard :   sudo bash infra/installer.sh --etat
  Mettre à jour :        git pull && sudo bash infra/installer.sh
FIN
