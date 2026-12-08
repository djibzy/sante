#!/usr/bin/env bash
# Ferme le serveur aux attaques par mot de passe, sans risquer de vous enfermer dehors.
# Mode d'emploi pas à pas : docs/securiser-serveur.md. Appelé par infra/installer.sh :
#
#   sudo bash infra/installer.sh --securiser-ssh [--utilisateur nom]
#       1. vérifie qu'un compte d'administration (pas root) a une clé SSH ;
#       2. connexion par clé seulement, root refusé, 3 essais par connexion ;
#       3. fail2ban (bannit une heure une adresse qui insiste), pare-feu (SSH, 80, 443),
#          mises à jour de sécurité automatiques ;
#       4. arme un RETOUR ARRIÈRE AUTOMATIQUE : dans 10 minutes, tout revient comme avant,
#          sauf si vous confirmez depuis une NOUVELLE connexion.
#
#   sudo bash infra/installer.sh --confirmer-ssh     depuis la nouvelle connexion : garder
#   sudo bash infra/installer.sh --annuler-ssh       revenir comme avant, tout de suite
#   sudo bash infra/installer.sh --etat-ssh          ce qui est en place
#
# Rien n'est retiré du compte root ni des clés existantes : le retour arrière remet l'accès tel
# qu'il était (y compris la connexion par mot de passe, si elle était permise).
set -euo pipefail

CONF=/etc/ssh/sshd_config.d/00-sante-securite.conf
JAIL=/etc/fail2ban/jail.d/sante-sshd.local
RETOUR=/usr/local/sbin/sante-ssh-retour
ARME=/run/sante-ssh-arme  # l'heure où le changement a été fait (secondes depuis 1970)
UNITE=sante-ssh-retour
DELAI="${SANTE_SSH_DELAI:-10min}"

dire() { printf '\n\033[1m%s\033[0m\n' "$*"; }
note() { printf '  %s\n' "$*"; }
arreter() { printf '\n\033[1;31mArrêt : %s\033[0m\n' "$*" >&2; exit 1; }

action="${1:-}"
utilisateur="${2:-}"

[ "$(id -u)" = "0" ] || arreter "à lancer avec sudo."
[ "$(uname -s)" = "Linux" ] || arreter "réservé au serveur (Linux)."

# Le port SSH réellement utilisé (22 sauf réglage contraire).
port_ssh() {
  local port
  port="$(sshd -T 2> /dev/null | awk '$1 == "port" { print $2; exit }')"
  printf '%s' "${port:-22}"
}

# La connexion SSH d'où vient cette commande : le premier processus sshd parmi ses ancêtres (le
# processus de la connexion elle-même, pas le serveur qui écoute). Lu dans /proc et non dans
# SSH_CONNECTION, que sudo efface. Affiche depuis combien de secondes il tourne.
age_connexion_ssh() {
  local pid=$$ nom
  while [ "${pid:-0}" -gt 1 ]; do
    nom="$(ps -o comm= -p "$pid" 2> /dev/null | tr -d '[:space:]')"
    case "$nom" in
      sshd | sshd-session)
        ps -o etimes= -p "$pid" | tr -d '[:space:]'
        return 0 ;;
    esac
    pid="$(ps -o ppid= -p "$pid" 2> /dev/null | tr -d '[:space:]')"
  done
  return 1
}

recharger_ssh() {
  # Les connexions ouvertes ne sont pas coupées : seule la façon d'en ouvrir de nouvelles change.
  systemctl reload ssh 2> /dev/null || systemctl reload sshd 2> /dev/null \
    || systemctl restart ssh 2> /dev/null || systemctl restart sshd
}

etat() {
  dire "Accès SSH"
  if [ -f "$CONF" ]; then note "✓ règles renforcées en place ($CONF)"; else note "✗ règles renforcées absentes"; fi
  sshd -T 2> /dev/null | awk '
    $1 == "permitrootlogin" { print "  connexion de root : " $2 }
    $1 == "passwordauthentication" { print "  connexion par mot de passe : " $2 }
    $1 == "kbdinteractiveauthentication" { print "  connexion par code clavier : " $2 }
    $1 == "port" { print "  port : " $2 }' || true
  if systemctl is-active --quiet "$UNITE.timer" 2> /dev/null; then
    note "⚠ retour arrière automatique ARMÉ : confirmez avec sudo bash infra/installer.sh --confirmer-ssh"
  fi
  if systemctl is-active --quiet fail2ban 2> /dev/null; then
    note "✓ fail2ban actif"
    fail2ban-client status sshd 2> /dev/null | sed -n 's/^.*Currently banned:[[:space:]]*/  adresses bannies en ce moment : /p' || true
  else
    note "✗ fail2ban absent ou arrêté"
  fi
  if command -v ufw > /dev/null 2>&1 && ufw status 2> /dev/null | grep -q '^Status: active'; then
    note "✓ pare-feu actif (ufw)"
  else
    note "✗ pare-feu de la machine inactif (ufw)"
  fi
}

if [ "$action" = "etat" ]; then etat; exit 0; fi

if [ "$action" = "annuler" ]; then
  [ -x "$RETOUR" ] || arreter "aucun réglage à annuler (pas de $RETOUR)."
  "$RETOUR"
  systemctl stop "$UNITE.timer" 2> /dev/null || true
  rm -f "$ARME"
  note "Accès SSH remis comme avant. fail2ban et les mises à jour automatiques restent en place."
  exit 0
fi

if [ "$action" = "confirmer" ]; then
  systemctl is-active --quiet "$UNITE.timer" 2> /dev/null \
    || arreter "aucun retour arrière n'attend (déjà confirmé, ou délai dépassé : relancez --securiser-ssh)."
  # La preuve que la nouvelle façon d'entrer marche : cette commande arrive par une connexion SSH
  # ouverte après le changement, avec le compte d'administration (pas root).
  # SSH_CONNECTION ne sert pas : sudo l'efface. On remonte aux processus de la connexion.
  age="$(age_connexion_ssh)" \
    || arreter "lancez cette commande depuis une NOUVELLE connexion SSH (pas depuis la console de l'hébergeur)."
  if [ -r "$ARME" ] && [ $(( $(date +%s) - age )) -lt "$(cat "$ARME")" ]; then
    arreter "cette fenêtre était ouverte avant le changement : elle ne prouve rien. Ouvrez une NOUVELLE connexion (ssh ${SUDO_USER:-votre-compte}@…) et lancez la commande depuis celle-là."
  fi
  [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != "root" ] \
    || arreter "connectez-vous avec votre compte d'administration (pas root), puis : sudo bash infra/installer.sh --confirmer-ssh"
  systemctl stop "$UNITE.timer" 2> /dev/null || true
  rm -f "$ARME"
  dire "Confirmé : la connexion par clé de $SUDO_USER marche, les nouvelles règles restent."
  note "Vous pouvez fermer l'ancienne fenêtre. Gardez votre clé privée en lieu sûr (et une copie)."
  exit 0
fi

[ "$action" = "securiser" ] || arreter "action inconnue : $action"

# --- 1. Le compte qui entrera désormais -----------------------------------------------------
command -v sshd > /dev/null 2>&1 || arreter "le serveur SSH (sshd) est introuvable sur cette machine."
grep -Eqi '^[[:space:]]*Include[[:space:]]+/etc/ssh/sshd_config\.d/\*\.conf' /etc/ssh/sshd_config \
  || arreter "/etc/ssh/sshd_config ne lit pas /etc/ssh/sshd_config.d/ (système trop ancien ?). Rien n'a changé."
if systemctl is-active --quiet "$UNITE.timer" 2> /dev/null; then
  arreter "un essai attend déjà sa confirmation : depuis une nouvelle connexion, sudo bash infra/installer.sh --confirmer-ssh (ou --annuler-ssh)."
fi

if [ -z "$utilisateur" ]; then
  if [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != "root" ]; then
    utilisateur="$SUDO_USER"
  else
    arreter "vous êtes connecté en root. Choisissez le nom du compte qui le remplacera, par exemple :
  sudo bash infra/installer.sh --securiser-ssh --utilisateur djibril"
  fi
fi
printf '%s' "$utilisateur" | grep -Eq '^[a-z_][a-z0-9_-]{0,31}$' \
  || arreter "nom de compte inattendu : $utilisateur (lettres minuscules, chiffres, - et _)."
[ "$utilisateur" != "root" ] || arreter "le compte d'administration ne peut pas être root."

dire "Compte d'administration : $utilisateur"
if ! id "$utilisateur" > /dev/null 2>&1; then
  adduser --disabled-password --gecos "" "$utilisateur" > /dev/null
  note "Compte créé."
fi
usermod -aG sudo "$utilisateur"
docker_groupe=""
getent group docker > /dev/null 2>&1 && docker_groupe="oui"

maison="$(getent passwd "$utilisateur" | cut -d: -f6)"
cles="$maison/.ssh/authorized_keys"
install -d -m 700 -o "$utilisateur" -g "$utilisateur" "$maison/.ssh"
touch "$cles"
# Les clés déjà autorisées pour root (souvent posées par l'hébergeur) servent aussi à ce compte.
if [ -s /root/.ssh/authorized_keys ]; then
  while IFS= read -r ligne; do
    if [ -n "$ligne" ] && ! grep -qxF -- "$ligne" "$cles"; then printf '%s\n' "$ligne" >> "$cles"; fi
  done < /root/.ssh/authorized_keys
fi
chown "$utilisateur:$utilisateur" "$cles"
chmod 600 "$cles"

valides="$(ssh-keygen -lf "$cles" 2> /dev/null | wc -l || true)"
if [ "${valides:-0}" -lt 1 ]; then
  arreter "aucune clé SSH pour $utilisateur : rien n'a changé dans l'accès. Sur votre ordinateur Windows
  (PowerShell), créez une clé puis envoyez-la ici (docs/securiser-serveur.md, étape 1) :
    ssh-keygen -t ed25519
    type \$env:USERPROFILE\\.ssh\\id_ed25519.pub | ssh root@ADRESSE \"cat >> $cles\"
  puis relancez : sudo bash infra/installer.sh --securiser-ssh --utilisateur $utilisateur"
fi
note "✓ $valides clé(s) SSH autorisée(s) pour $utilisateur :"
ssh-keygen -lf "$cles" | sed 's/^/    /'

# sudo demande le mot de passe du compte : sans mot de passe, le compte ne pourrait pas
# administrer la machine une fois root fermé.
if passwd -S "$utilisateur" 2> /dev/null | awk '{ exit !($2 == "L" || $2 == "NP") }'; then
  dire "Mot de passe de $utilisateur (demandé par sudo, jamais pour entrer par SSH)"
  [ -t 0 ] || arreter "le compte $utilisateur n'a pas de mot de passe : relancez cette commande dans un terminal pour le choisir."
  passwd "$utilisateur"
fi

# --- 2. Les règles de SSH, avec retour arrière armé AVANT tout changement --------------------
port="$(port_ssh)"
avant_ufw="inactif"
if command -v ufw > /dev/null 2>&1 && ufw status 2> /dev/null | grep -q '^Status: active'; then avant_ufw="actif"; fi

cat > "$RETOUR" << FIN
#!/bin/sh
# Écrit par infra/securiser-ssh.sh : remet l'accès SSH comme avant (règles retirées, pare-feu
# remis dans son état d'avant). Lancé tout seul si la nouvelle connexion n'est pas confirmée.
rm -f "$CONF"
systemctl reload ssh 2> /dev/null || systemctl reload sshd 2> /dev/null || systemctl restart ssh 2> /dev/null || systemctl restart sshd
if [ "$avant_ufw" = "inactif" ] && command -v ufw > /dev/null 2>&1; then ufw --force disable > /dev/null 2>&1 || true; fi
logger -t sante-ssh "Accès SSH remis comme avant (retour arrière)."
FIN
chmod 700 "$RETOUR"

systemctl reset-failed "$UNITE.timer" "$UNITE.service" 2> /dev/null || true
systemd-run --quiet --unit="$UNITE" --on-active="$DELAI" --timer-property=AccuracySec=1s "$RETOUR" \
  || arreter "impossible d'armer le retour arrière automatique : rien n'a changé."

dire "Règles de SSH"
date +%s > "$ARME"
cat > "$CONF" << FIN
# Écrit par infra/securiser-ssh.sh (docs/securiser-serveur.md). Lu avant les autres fichiers
# de ce dossier : pour SSH, la première valeur lue l'emporte.
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitEmptyPasswords no
PubkeyAuthentication yes
AuthenticationMethods publickey
MaxAuthTries 3
LoginGraceTime 30
X11Forwarding no
FIN
chmod 644 "$CONF"

if ! sshd -t 2> /tmp/sante-sshd.err; then
  cat /tmp/sante-sshd.err >&2
  "$RETOUR"; systemctl stop "$UNITE.timer" 2> /dev/null || true
  arreter "réglage refusé par sshd (voir ci-dessus). Tout est remis comme avant."
fi
effectif="$(sshd -T -C "user=$utilisateur,host=verification,addr=192.0.2.1" 2> /dev/null || true)"
for attendu in "permitrootlogin no" "passwordauthentication no" "pubkeyauthentication yes"; do
  if ! printf '%s\n' "$effectif" | grep -qx "$attendu"; then
    "$RETOUR"; systemctl stop "$UNITE.timer" 2> /dev/null || true
    arreter "après le changement, sshd ne dit pas « $attendu » (un autre réglage l'emporte ?). Tout est remis comme avant."
  fi
done
if printf '%s\n' "$effectif" | grep -Eq '^(allowusers|allowgroups) '; then
  printf '%s\n' "$effectif" | grep -Eq "^allowusers .*\\b$utilisateur\\b|^allowgroups " \
    || { "$RETOUR"; systemctl stop "$UNITE.timer" 2> /dev/null || true
         arreter "une règle AllowUsers existante n'admet pas $utilisateur. Tout est remis comme avant."; }
fi
recharger_ssh
note "✓ connexion par clé seulement, root refusé, 3 essais par connexion (port $port)"

# --- 3. fail2ban, pare-feu, mises à jour de sécurité ----------------------------------------
dire "fail2ban, pare-feu et mises à jour de sécurité"
export DEBIAN_FRONTEND=noninteractive
paquets=""
for paquet in fail2ban ufw unattended-upgrades; do
  dpkg -s "$paquet" > /dev/null 2>&1 || paquets="$paquets $paquet"
done
if [ -n "$paquets" ]; then
  # shellcheck disable=SC2086 # une liste de noms de paquets
  apt-get update -qq && apt-get install -y -qq $paquets > /dev/null
fi

install -d /etc/fail2ban/jail.d
cat > "$JAIL" << FIN
# Écrit par infra/securiser-ssh.sh : une adresse qui rate 5 fois en 10 minutes est bannie 1 heure.
[sshd]
enabled = true
port = $port
backend = systemd
maxretry = 5
findtime = 10m
bantime = 1h
FIN
systemctl enable --now fail2ban > /dev/null 2>&1 || true
systemctl restart fail2ban > /dev/null 2>&1 || note "fail2ban n'a pas redémarré : journalctl -u fail2ban"

# Le port SSH d'abord, puis le web ; « limit » freine une adresse qui ouvre 6 connexions en 30 s.
ufw limit "$port/tcp" comment "SSH" > /dev/null
ufw allow 80/tcp comment "HTTP (certificats)" > /dev/null
ufw allow 443/tcp comment "HTTPS" > /dev/null
ufw allow 443/udp comment "HTTPS (HTTP/3)" > /dev/null
ufw default deny incoming > /dev/null
ufw default allow outgoing > /dev/null
ufw --force enable > /dev/null
note "✓ pare-feu : SSH ($port), 80 et 443 ouverts, le reste fermé"
note "✓ fail2ban : 5 essais ratés en 10 minutes, 1 heure de bannissement"

cat > /etc/apt/apt.conf.d/20auto-upgrades << FIN
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
FIN
note "✓ mises à jour de sécurité installées chaque jour"

if [ -n "$docker_groupe" ]; then
  note "Docker : $utilisateur passe par sudo (sudo docker …), comme pour installer.sh."
fi

installateur="$(cd "$(dirname "$0")" && pwd)/installer.sh"
adresse="$(hostname -I 2> /dev/null | awk '{ print $1 }')"
cat << FIN

$(printf '\033[1;33m')  À FAIRE MAINTENANT, SANS FERMER CETTE FENÊTRE :$(printf '\033[0m')
  1. Ouvrez une NOUVELLE fenêtre PowerShell sur votre ordinateur et connectez-vous :
       ssh $utilisateur@${adresse:-ADRESSE-DU-SERVEUR}$( [ "$port" = 22 ] || printf ' -p %s' "$port")
  2. Dans cette nouvelle fenêtre :
       sudo bash $installateur --confirmer-ssh

  Sans confirmation, dans $DELAI, tout revient comme avant automatiquement.
  Si la nouvelle connexion échoue : ne fermez pas cette fenêtre-ci et tapez
       sudo bash $installateur --annuler-ssh
FIN
