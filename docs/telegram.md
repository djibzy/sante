# Bot Telegram de Yasal Santé

Le bot sert à trois choses, construites l'une après l'autre (décision D39) :

1. **Codes de connexion** (fait) : une personne relie son compte au bot depuis « Mon compte » ;
   quand elle oublie son mot de passe, le code arrive dans Telegram, gratuitement, au lieu d'un SMS.
2. **Rappels et annonces de Campagnes** (à venir) : missions du lendemain, annonces de la direction.
3. **Mini-app de vente de Bibou** (à venir) : la boutique ouverte dans Telegram, vente seulement.

## Créer le bot (une fois, sur votre téléphone)

1. Dans Telegram, cherchez **@BotFather** (coche bleue) et ouvrez la conversation.
2. Envoyez `/newbot`, donnez un nom affiché (« Yasal Santé »), puis un identifiant qui finit par
   `bot` (par exemple `yasalsantebot`).
3. BotFather répond avec un **code secret** (le « token », de la forme `123456789:AAH…`).
   Ne le collez nulle part : ni dans une discussion, ni dans un courriel, ni dans le dépôt.

Facultatif, toujours chez @BotFather : `/setdescription` (le texte vu avant « Démarrer »),
`/setuserpic` (le logo).

## L'installer sur le serveur

Connecté au serveur, dans le dossier `sante` :

```bash
git pull
sudo bash infra/installer.sh --telegram
```

La commande demande le code secret (copiez-le depuis BotFather, collez-le : rien ne s'affiche,
c'est normal), le vérifie auprès de Telegram, l'écrit dans `infra/.env`, puis met à jour et
redémarre les services comme d'habitude.

Vérifier : ouvrez votre bot dans Telegram et appuyez sur « Démarrer » : il répond. Puis, sur le
site, « Mon compte » → « Telegram » → « Relier Telegram ».

**Code secret perdu ou montré par erreur** : chez @BotFather, `/revoke`, choisissez le bot ; il
donne un nouveau code. Relancez `sudo bash infra/installer.sh --telegram` avec celui-ci.

## Comment ça marche (pour un développeur)

- Service Comptes : `comptes/telegram.py` (client, réponses du bot, boucle de lecture),
  `comptes/routes/telegram.py` (`GET/DELETE /api/v1/auth/telegram`,
  `POST /api/v1/auth/telegram/liaison`), table `liaisons_telegram` (migration 0006).
- Lien de liaison : `https://t.me/<bot>?start=<compte>_<code>`, code à 6 chiffres de
  `comptes.codes` (objet « telegram », 15 minutes, 5 essais, 3 par heure).
- Service Compose `comptes-telegram` : `python -m comptes.telegram`, lecture par `getUpdates`
  (attente longue), donc aucune adresse publique ni webhook. Sans jeton, il attend sans rien faire.
- Réglages : `TELEGRAM_JETON`, `TELEGRAM_BOT` dans `infra/.env` (→ `COMPTES_TELEGRAM_JETON`,
  `COMPTES_TELEGRAM_BOT`).
- Interface : `web/charte/app/components/CharteTelegram.vue`, dans « Mon compte » de Bibou et de
  Campagnes.
