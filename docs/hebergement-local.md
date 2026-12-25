# Héberger Bibou chez soi pour les essais réels

But : faire essayer Bibou, Prestations et Campagnes à de vraies personnes avant l'ouverture,
depuis un ordinateur à vous, sans louer de serveur.

**La voie la plus simple est un petit serveur loué**, installé d'une commande et sans nom de
domaine : [site-essai.md](site-essai.md). C'est elle qui est répétée à chaque changement du code.
Cette page-ci décrit l'autre voie, depuis chez soi, qui demande un nom de domaine et un tunnel :
elle n'a jamais été déroulée de bout en bout, et la partie « tunnel » dépend du fournisseur.

## Ce qu'il faut

- Un ordinateur qui reste allumé et connecté (Linux conseillé ; Windows ou Mac avec Docker
  Desktop marchent aussi), 4 Go de mémoire au moins, et **Docker**.
- Un onduleur ou une prise protégée si l'électricité est instable : une coupure en pleine
  écriture est le principal risque pour la base.
- Un nom de domaine (quelques milliers de FCFA par an) : sans lui, pas de HTTPS, et sans HTTPS
  le téléphone refuse d'installer l'application et d'enregistrer le catalogue hors ligne.

## Mettre en ligne depuis chez soi (sans toucher au routeur)

Les box et les forfaits mobiles n'ont pas d'adresse fixe et bloquent souvent les connexions
entrantes. La solution la plus simple est un **tunnel** : un petit programme sur votre ordinateur
ouvre une liaison sortante vers un service qui présente votre site sur Internet en HTTPS
(Cloudflare Tunnel, gratuit pour cet usage, demande un domaine géré chez eux). Les visiteurs vont
sur `boutique.votre-domaine.ml`, le tunnel amène la demande à votre ordinateur.

1. Cloner le dépôt, puis `sudo bash infra/installer.sh --domaine votre-domaine.ml --email vous@exemple.com --essai`
   (mots de passe et clé tirés au hasard, tout construit et lancé). La vérification finale du
   HTTPS se fait sur l'ordinateur : derrière un tunnel, elle peut échouer tant que le tunnel
   n'est pas en place.
2. Installer le tunnel et lui indiquer les adresses (le domaine seul pour la page d'accueil, `comptes.`, `boutique.`,
   `prestations.`, `campagnes.`, `formation.`, `marche.`, `annuaire.`). Suivre la documentation du fournisseur du tunnel : ses écrans
   changent. Point d'attention : Caddy renvoie toute demande HTTP (port 80) vers le HTTPS
   (port 443). Un tunnel qui parle en HTTP au port 80 ferait donc tourner la page en boucle : le
   faire parler au port 443, avec le nom du site.
3. Créer votre compte sur le site, puis `sudo bash infra/installer.sh --equipe "votre numéro"`.
   Les autres comptes de l'équipe : README, « Mettre en production ».
4. Sur un téléphone, ouvrir `https://boutique.votre-domaine.ml` (Bibou) ou
   `https://campagnes.votre-domaine.ml` (Campagnes, voir [campagnes-guide.md](campagnes-guide.md)).

Variante pour une toute première démonstration, sans domaine ni tunnel : sur l'ordinateur seul,
`sudo bash infra/installer.sh --domaine essai.localhost` ([site-essai.md](site-essai.md),
section 8). Les sites ne se voient alors que depuis cet ordinateur, pas depuis un téléphone.

## Avant de faire essayer de vraies personnes

- Réglages d'essai : `BOUTIQUE_PAIEMENT_MOBILE=aucun` (le client paie à la livraison, CinetPay
  n'est pas nécessaire pour le pilote), `SMS_FOURNISSEUR=journal` tant que le compte SMS n'est
  pas ouvert (aucun SMS ne part : les messages restent dans la boîte d'envoi).
- Les textes « Conditions de vente », « Confidentialité » et « Mentions légales » sont à
  compléter et à faire relire avant d'inviter des inconnus, puis `TEXTES_JURIDIQUES_VALIDES=true`.
  Rien ne le dit au public ; l'équipe voit ce qui manque dans Gestion, Réglages (Bibou).
- Dès qu'un vrai client laisse son nom et son numéro, ce sont des données personnelles : limiter
  l'essai à des proches ou à des clients prévenus, et vérifier la déclaration à l'APDP.
- **Sauvegardes** : `infra/sauvegarde.sh` (chaque nuit) et une copie sur un disque ou un cloud
  qui n'est pas l'ordinateur. Essayer une restauration (`infra/essai-restauration.sh`).
- **Surveillance** : le service d'alerte par SMS (docs/exploitation.md) doit tourner sur une
  autre machine que celle qui héberge.
- Passer à un hébergeur quand l'essai devient une vraie ouverture : même commande, une autre
  machine ([site-essai.md](site-essai.md), section 7). Aucune ligne de code ne change.
