# Bot Telegram de Yasal Santé

Le bot sert à quatre choses, construites l'une après l'autre (décision D39) :

1. **Codes de connexion** (fait) : une personne relie son compte au bot depuis « Mon compte » ;
   quand elle oublie son mot de passe, le code arrive dans Telegram, gratuitement, au lieu d'un SMS.
2. **Rappels et annonces de Campagnes** (fait) : chaque matin à 10 h, l'heure où les missions
   ouvrent, les publications du jour
   sont annoncées aux bénévoles qui n'en ont pas encore pris ; chaque soir à 18 h, chaque bénévole relié reçoit
   ses missions du lendemain ; la coordination envoie une annonce aux bénévoles ou à l'équipe
   d'une campagne (onglet « Missions », bouton « Envoyer une annonce par Telegram »).
3. **Mini-app de vente de Bibou** (fait) : le bouton « Boutique » du bot (et la commande
   `/boutique`) ouvre Bibou dans Telegram, pour la vente seulement.
4. **Staffs de Formation** : il annonce et conduit les séances dans les groupes Telegram des étudiants
   (voir « Groupes des staffs » plus bas et [formation.md](formation.md)).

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

### Rappels et annonces (Campagnes)

- Le bot appartient à Comptes, seul à savoir quel compte est relié à quelle conversation.
  Campagnes lui confie des messages par compte : `POST /interne/v1/telegram/messages`, sur le
  réseau interne (`http://comptes:8000`), avec la clé `CLE_SERVICES` (tirée au hasard par
  `installer.sh`) dans l'en-tête `X-Cle-Service`. Caddy répond 404 à `/interne/*` depuis
  l'extérieur. La réponse ne donne que des nombres (reliés, non reliés).
- Un service écrit aussi à sa propre équipe : `POST /interne/v1/telegram/equipe`, avec un de ses rôles
  (le marché : `marche:admin`). Sans personne dans ce rôle, les administrateurs reçoivent le message.
- Comptes met les messages dans sa boîte d'envoi (`messages_telegram`, migration 0007) ; le
  service `comptes-telegram` les remet, 20 par seconde au plus ; une personne qui a bloqué le bot
  est déliée. Les messages sont effacés après 7 jours et figurent dans « Mes données ».
- Annonce : `POST /api/v1/campagnes/{reference}/annonces` (propriétaire, direction, responsable
  des bénévoles), 500 caractères, aux bénévoles, à l'équipe ou à tous ; le texte n'est pas gardé
  dans Campagnes, le journal note qui, à qui et combien.
- Rappels : service `campagnes-rappels` (`python -m campagnes.rappels`), à `HEURE_RAPPELS`
  (18 par défaut, heure de Bamako) ; une fois par jour (réglage `rappels_telegram`) ; ni mission
  refusée ou annulée, ni campagne close.
- Message du matin : même service, à `HEURE_RAPPEL_MATIN` (10 par défaut, l'heure d'ouverture
  des missions) : « les publications
  du jour sont prêtes », aux bénévoles d'une campagne qui a un plan digital publié ce jour-là
  (avec au moins un texte validé) et qui n'y ont encore rien pris ; lien vers « Missions
  digitales » (`https://campagnes.<domaine>`) ; une fois par jour (réglage
  `rappels_matin_telegram`). Tant qu'aucune mission n'est publiée, rien ne part et le service
  réessaie toutes les cinq minutes jusqu'à `HEURE_RAPPELS` : une mission lancée à la main à
  10 h 05 est annoncée quand même. Une mission déjà fermée (22 h passées) ne l'est pas.
- Preuves manquantes : même service, à `HEURE_RAPPELS` ; seules les publications dont la mission
  accepte encore les rapports sont rappelées (par défaut jusqu'au lendemain à 10 h).

### Menu de tous les outils

- `/start` et `/menu` montrent un bouton par outil : Bibou, le marché et l'espace étudiants
  s'ouvrent dans Telegram (mini-apps) ; Campagnes, Professionnels et Prestations s'ouvrent dans le
  navigateur (`COMPTES_TELEGRAM_SITE_CAMPAGNES`, `…_PROFESSIONNELS`, `…_PRESTATIONS`). Un outil
  sans adresse réglée n'a pas de bouton.
- « Trouver un soin » paraît quand l'annuaire a assez de centres ([annuaire.md](annuaire.md)). On écrit
  un besoin, une commune ou un nom, et le bot répond avec les centres (`COMPTES_URL_ANNUAIRE`). Le bot
  ne garde pas ces messages.
- « Écrire à l'équipe (WhatsApp) » paraît quand `WHATSAPP` est réglé dans `infra/.env`.
- La page d'accueil montre les mêmes boutons ; un test compare les deux listes.

### Créer son compte, ou retrouver son mot de passe, par Telegram

- Code : `comptes/acces.py`, `comptes/routes/acces.py` (`/api/v1/auth/telegram/acces`), table
  `acces_telegram` (migration 0012). Écran : `web/charte/app/components/CharteAccesTelegram.vue`, dans
  l'inscription et le mot de passe oublié de chaque site. Essai : `web/formation/essais/compte_telegram.py`.
- La personne écrit son numéro Telegram sur le site, ouvre le bot par le lien, partage son numéro,
  reçoit un code à 6 chiffres, puis choisit son mot de passe sur le site. Un compte neuf est créé avec
  un numéro confirmé et ce Telegram relié ; un compte existant change de mot de passe.
- **Un bot ne peut pas écrire le premier.** La première fois passe donc par le lien. Ensuite, le code
  d'un compte relié part tout de suite. L'envoi à n'importe quel numéro existe chez Telegram (Telegram
  Gateway), mais chaque code y est payant : il n'est pas utilisé.
- Dans une mini-app, le bot écrit directement dans la conversation. La mini-app rouverte retrouve la
  demande (`/reprise`).
- **Deux numéros, un compte.** Le numéro du Telegram, une fois partagé, est gardé sur la liaison et
  ouvre le compte comme le numéro du compte : connexion, mot de passe oublié. Délier Telegram le retire.
- Refusé : un compte de l'équipe qui n'est pas relié à ce Telegram, et un compte relié à un autre
  Telegram. Le second code reste demandé s'il est actif.
- Limites : 10 demandes par heure et par numéro, 3 codes par demande, 5 essais par code, 15 minutes.

### Confirmer un numéro par Telegram

« Mon compte » → « Confirmer ce numéro » ouvre le bot, qui demande « Partager mon numéro ». Telegram
donne alors lui-même le numéro de la personne : c'est une preuve gratuite, sans SMS. Un contact
transféré, ou le numéro de quelqu'un d'autre, est refusé. Sert aussi à changer de numéro.

### Mini-app de vente (Bibou)

- Adresse : `https://boutique.<domaine>/telegram` (`COMPTES_TELEGRAM_MINI_APP`). Le bot la règle
  lui-même comme bouton de menu (`setChatMenuButton`) à chaque démarrage, et l'offre avec
  `/start` et `/boutique`. Telegram exige une adresse HTTPS publique : elle ne marche pas avec
  `essai.localhost`.
- Telegram ouvre la page avec ses données signées après `#` (`tgWebAppData`). Le script de
  Telegram n'est pas chargé : la politique de sécurité de Bibou reste sans script d'un autre site.
  Ces données sont lues avant le routeur, qui réécrit l'adresse en la décodant et casserait la
  signature (`plugins/telegram.client.ts` ; essai : `web/boutique/essais/telegram.py`).
- `POST /api/v1/auth/telegram/mini-app` (Comptes) vérifie la signature (HMAC-SHA256, clé dérivée
  du jeton du bot, données de moins d'une heure) et ouvre la session du compte relié à ce
  Telegram. Refusé pour un compte de l'équipe ou protégé par un second code (connexion habituelle).
  Sans compte relié : achat sans compte, ou connexion, après laquelle
  `POST /api/v1/auth/telegram/mini-app/liaison` relie ce Telegram sans lien à ouvrir.
- Vente seulement : les pages de l'équipe (`/gestion`, `/atelier`, `/commande-equipe`) renvoient
  à l'accueil dans la mini-app ; le pied de page n'y montre ni l'espace de l'équipe ni les autres
  services. Paiement et livraison : ceux du site.
- Telegram sur le web affiche la mini-app dans un cadre : les pages de Bibou autorisent
  `https://web.telegram.org` (`frame-ancestors`, réglage `cadresParents`) et Caddy n'envoie pas
  `X-Frame-Options` pour Bibou. Les autres sites et toutes les API restent non encadrables.

### Inscription et connexion

- `/inscription` et `/connexion` demandent le statut : étudiant avec un code de classe, étudiant qui
  rejoint le groupe de son année, professionnel de santé. Chaque bouton ouvre l'espace concerné ; un
  espace sans adresse réglée n'a pas de bouton.
- Le mot de passe se saisit dans la page, jamais dans la conversation.
- Un Telegram déjà relié est reconnu : le bot dit à quel compte et ouvre l'espace.

### Mode test (`/test`)

- Réservé au rôle `admin`, vérifié à la commande et à chaque bouton ; pour les autres, la commande
  n'existe pas. Elle n'est pas dans le menu du bot.
- Modes : étudiant de 1re, 2e ou 3e année, professionnel, utilisateur standard. Chacun est un vrai
  compte sans rôle (`comptes/essai.py`, table `comptes_essai`), créé la première fois. Son numéro est
  réservé à la fiction : aucun SMS ne part chez quelqu'un.
- Changer de mode relie la conversation à ce compte : mini-app, groupes et messages suivent. Le
  propriétaire ne reçoit plus ses propres codes ici tant qu'il n'est pas revenu à son compte.
- Le mode ne remplit rien à la place de la personne : l'étudiant de test choisit son année et attend
  d'être accepté, comme les autres. Il compte donc dans les listes et les statistiques.

### Espace étudiants (Formation)

- Adresse : `https://formation.<domaine>/telegram` (`COMPTES_TELEGRAM_MINI_APP_FORMATION`), ouverte
  par `/etudiants` et par le menu. Le bouton de menu reste celui de la boutique.
- Même vérification que Bibou. La première fois, l'étudiant crée son compte ou se connecte, et ce
  Telegram y est relié.
- Les données de Telegram se lisent dans un plugin placé avant le routeur : celui-ci réécrit
  l'adresse en la décodant, ce qui les tronque.

### Groupes des staffs (Formation)

- `comptes/groupes.py`, table `groupes_telegram` (migration 0009). Dans un groupe, le bot ne répond à
  aucune discussion. Il ne transmet à Formation (`COMPTES_URL_FORMATION`,
  `/interne/v1/telegram/evenements`) que : le code qui relie le groupe, une demande d'entrée, un
  bouton appuyé. Formation ne reçoit jamais un numéro Telegram.
- Formation agit par `/interne/v1/telegram/groupes/{id}/actions` : message, parole du groupe, parole
  de l'exposant, lien d'entrée, sortie, message désépinglé.
- Droits du bot dans un groupe de staffs : restreindre, inviter, épingler, ajouter des
  administrateurs (dans un groupe fermé, seuls les administrateurs écrivent : l'exposant le devient
  le temps de parler, sans pouvoir sur les autres). À l'entrée de la communauté : épingler seulement.
- Fermer la parole garde les réglages du groupe et les rend ensuite tels quels.
- Groupe à sujets : le bot n'écrit que dans le sujet où le code a été envoyé. Un nouveau code envoyé
  ailleurs le déplace.

### Boutique de la communauté (le marché)

- Adresse : `https://marche.<domaine>/telegram` (`COMPTES_TELEGRAM_MINI_APP_MARCHE`), ouverte par
  `/marche` et par le menu. Le bouton de menu reste celui de Bibou.
- On achète sans compte. Pour vendre, ou recevoir ici « commande prête », la personne se connecte
  une fois : ce Telegram est alors relié à son compte.

## Relais SMS des rappels (pour qui n'a pas Telegram)

Les rappels de Campagnes (missions du lendemain, publication du jour) peuvent aussi partir par
SMS aux comptes qui ne sont pas reliés au bot. Éteint par défaut, parce qu'un SMS coûte.

1. Ouvrir le compte SMS (Orange Developer) et le régler dans `infra/.env` (`SMS_FOURNISSEUR`,
   `SMS_EXPEDITEUR`, `ORANGE_CLIENT_ID`, `ORANGE_CLIENT_SECRET`).
2. Mettre `SMS_RELAIS=true` (et, si besoin, `SMS_RELAIS_PAR_JOUR`, 2 par défaut), puis relancer
   `sudo bash infra/installer.sh`.

Ce qui part : un texte court, le même pour tous (« Yasal Campagnes. Votre publication du jour
est prête : <lien> »), ni titre, ni lieu, ni information de santé. Le service Comptes le met dans
la boîte `messages_sms` (au plus `SMS_RELAIS_PAR_JOUR` par compte sur 24 heures), le service
`comptes-telegram` l'envoie (`comptes.relais_sms`), cinq essais au plus. Le numéro est lu sur le
compte au moment de l'envoi. Les lignes s'effacent après sept jours ; la personne les voit dans
« Télécharger mes données » et elles partent avec la suppression du compte.
