# Sécurité : revue de novembre 2026

Revue du socle, du service Comptes, de la boutique Bibou et du déploiement, à la fin de la
semaine 4. Elle sera refaite avant l'ouverture au public, puis à chaque nouveau produit.

## Ce qui est en place

| Domaine | Mesure |
| --- | --- |
| Connexion | Mots de passe Argon2 ; compte verrouillé 15 minutes après 5 échecs ; limite de 200 essais par 10 minutes et par adresse IP, commune à tous les processus du service |
| Droits des personnes | « Mon compte » : télécharger toutes ses données (compte, consentements, journal, commandes, avis) ; supprimer son compte (mot de passe demandé) : compte anonymisé et numéro libéré, sessions coupées, commandes terminées anonymisées, commandes facturées détachées (gardées 10 ans), avis effacés ; impossible tant qu'une commande est attendue |
| Mot de passe oublié | Code à 6 chiffres par SMS : seule son empreinte est gardée, 10 minutes, 5 essais, 3 codes par heure et par compte ; même réponse qu'un compte existe ou non (SMS envoyé après la réponse) ; nouveau mot de passe = toutes les sessions coupées ; 12 caractères au moins pour les comptes de l'équipe |
| Numéro | Confirmé par un code SMS ou par le numéro que Telegram partage lui-même ; un numéro ne change qu'une fois le nouveau prouvé, avec le mot de passe et le second code s'il est actif |
| Appareils | « Mes appareils » : voir où le compte est ouvert et déconnecter un appareil (accès fermé en 15 minutes au plus) |
| Aide aux comptes | Rôle `comptes:aide`, second code obligatoire ; chaque geste dit comment la personne a été reconnue, est tracé et annoncé à la personne par le bot ; jamais sur un compte de l'équipe, sauf l'administrateur ; 30 gestes par heure |
| Messages des visiteurs | Clé de 256 bits rendue une fois, gardée en empreinte SHA-256, envoyée dans le corps des requêtes et jamais dans une adresse ; même réponse pour une clé fausse et une conversation effacée ; envois limités par adresse IP ; lecture et réponse réservées à `comptes:aide` avec le second code, chaque ouverture tracée ; alerte du bot sans nom ni texte ; effacés après 90 jours. Pas de chiffrement de bout en bout : l'équipe et l'exploitant du serveur peuvent les lire |
| Jetons | Accès de 15 minutes signé Ed25519 (émetteur et audience vérifiés) ; rafraîchissement à usage unique, stocké en empreinte, dans un cookie httpOnly, Secure, SameSite=Lax ; réutilisation d'un jeton remplacé = toutes les sessions coupées |
| Droits | Rôles vérifiés par l'API à chaque appel : `boutique:admin` (gestion), `boutique:atelier` (file de fabrication, sans téléphone des clients), `boutique:partenaire` (atelier extérieur : seulement les commandes qui lui sont confiées, sans téléphone, adresse ni montant ; son accès se ferme aussitôt que la gestion le retire), `boutique:pro` (prix professionnel, accordé par Professionnels à une personne au diplôme vérifié qui le demande, retiré à la suspension) ; attribués en ligne de commande, ou par la gestion depuis « Équipe et partenaires » (la boutique appelle la route interne de Comptes avec la clé partagée, qui n'accepte que les rôles de la boutique) ; journalisés des deux côtés. Dans la gestion, un poste (« Équipe et postes ») restreint `boutique:admin` aux autorisations cochées, vérifiées par l'API à chaque appel (`boutique.equipe.autorisations.exiger`) ; une personne de la gestion sans poste a tous les droits ; personne ne crée, ne modifie ni ne donne un poste avec une autorisation qu'il n'a pas, ni ne touche une personne qui en a plus que lui ou son propre poste |
| Suivi sans compte | Clé de 128 bits tirée par l'appareil, stockée en empreinte SHA-256 ; même réponse pour une référence inconnue et une mauvaise clé ; la clé ne part pas vers les autres sites (Referrer-Policy) |
| Abus | Limites par adresse IP (commandes, devis, suivi, connexion, inscription), assez larges pour une salle de 150 personnes derrière une même adresse (opérateurs mobiles, Wi-Fi commun) : 200 créations de compte par heure, 200 essais de connexion par 10 minutes. Compteurs gardés dans la base de chaque service, donc communs à tous ses processus et gardés après un redémarrage (`socle.limites`) ; 5 demandes non traitées au plus par numéro sur 24 heures |
| Données | Aucune donnée de santé dans la boutique ; rappel « n'indiquez aucune information médicale » dans les champs libres ; journal d'audit sans nom ni téléphone ; numéros masqués dans les journaux d'envoi des SMS |
| Montants | Prix toujours recalculés par le serveur ; contraintes en base (totaux cohérents, montants positifs) ; factures numérotées sans trou ni doublon |
| Paiement en ligne | Montant fixé par le serveur (reste à payer) ; statut et montant toujours relus auprès de CinetPay avec notre clé, jamais pris dans la notification ; crédit sous verrou, une seule fois ; montant ou devise différents = « à vérifier », rien de crédité ; aucun nom ni téléphone transmis à l'agrégateur, ni la clé du lien de suivi ; 10 tentatives par commande et par heure ; mode simulation refusé en production |
| Avis clients | Réservés aux commandes livrées (un par produit et par commande) ; publiés seulement après relecture par l'équipe, qui refuse toute information médicale ; prénom et initiale du nom, jamais le téléphone ; note du produit recomptée sous verrou |
| Hors ligne | Le service worker ne garde que l'application, le catalogue public et les photos vues ; jamais le suivi des commandes, le compte, l'espace de l'équipe ni un envoi. Une commande préparée sans réseau reste sur le téléphone jusqu'à son envoi, puis en est effacée ; sa clé empêche tout doublon. Campagnes : un « J'ai publié » fait sans réseau garde sur le téléphone l'identifiant de la mission et l'heure, rien d'autre, sept jours au plus, effacé à l'envoi et à la déconnexion ; l'API refuse un second relevé pour la même mission |
| Navigateur | HTTPS automatique, HSTS, `nosniff`, Referrer-Policy, Permissions-Policy, interdiction d'affichage dans un cadre (`X-Frame-Options`, `frame-ancestors`) ; aucun `v-html` dans les interfaces ; politique de sécurité du contenu (CSP) sur chaque page : scripts du site et scripts en ligne marqués d'un nonce par réponse, appels limités à l'API et au service Comptes |
| Serveur | Seul Caddy est exposé (ports 80 et 443) ; une base et un rôle PostgreSQL par produit ; conteneurs sans droits root ; aucun secret dans le dépôt |
| Sauvegardes | `pg_dump` de chaque base et archive des photos chaque nuit, 14 jours gardés (service `sauvegarde`) ; copie chiffrée (age) hors du serveur avec rclone, 90 jours, dès qu'un stockage est renseigné ; essai de restauration outillé |
| Photos | Format vérifié, image réencodée en WebP (aucune métadonnée, ni position GPS), 8 Mo et 8 photos par produit au plus |
| Campagnes | Cinq rôles vérifiés par l'API à chaque appel, par campagne : le propriétaire (`campagnes:proprietaire`, donné dans Comptes ; le rôle `admin` ne le remplace pas), et quatre habilitations locales données sur une demande acceptée (notice lue, accord daté, version et empreinte gardées). Une campagne hors périmètre est « inconnue ». Le bénévole ne reçoit que sa fiche et ses missions, le partenaire que les activités partagées et les totaux relus (réponses écrites champ par champ). Fiche de bénévole : huit champs, un seul compte nommé pour l'écrire. Schémas fermés, textes de 200 caractères, aucun nombre de 0 à 4 (« moins de 5 », en base aussi), liens publics sans jeton ni paramètre de suivi. Révision par fiche (conflit dit, rien n'est écrasé). Journal d'audit sans le contenu des fiches. Aucune réponse mise en cache (`no-store`). Le numéro du compte demandeur, lu dans son jeton, se voit à l'examen d'une demande. Limites de débit par compte. Chaque personne télécharge et efface elle-même ses données (« Mon compte »). Session fermée après 15 minutes sans activité pour le propriétaire, la direction et le responsable des bénévoles (dans le navigateur, entre onglets, et à la réouverture d'une page ; fermée aussi sur le serveur). Journal d'audit lu à l'écran par le propriétaire seul, sans adresse IP, jamais modifiable |
| Intégration continue | Style, types, tests sur une vraie base PostgreSQL, construction des images ; audit des dépendances (informatif) |

## Corrigé pendant cette revue

- Limites de débit ajoutées sur les actions du lien de suivi (annuler, accepter, PDF).
- En-têtes contre le détournement de clic (`X-Frame-Options`, `frame-ancestors 'none'`).
- Sauvegarde nocturne des bases, qui manquait.
- Audit des dépendances Python et npm dans l'intégration continue.
- Un livreur actif ne peut pas être créé deux fois avec le même numéro.

Corrigé après l'analyse du 30 novembre 2026 (mesures à 1 000 bénévoles) :

- Deux écritures simultanées de la même fiche : réponse « 409 » claire au lieu d'une erreur
  interne (socle, tous les services).
- Une erreur de base n'écrit plus les valeurs envoyées (noms, numéros) dans les journaux ; les
  journaux de chaque service sont bornés (3 × 10 Mo).
- Campagnes : limites de débit par compte (une salle derrière un même Wi-Fi ne se bloque plus),
  message d'attente exact ; listes des demandes et des accès paginées ; le jeton porte le numéro
  du compte, montré à qui examine une demande ; suppression du compte et des données par la
  personne elle-même, depuis Campagnes comme depuis Bibou.
- Comptes : code de secours pour un mot de passe oublié, sans SMS (ligne de commande, tracé).

Corrigé le 3 décembre 2026 :

- **Limites de débit partagées** : les appels acceptés sont notés dans la base PostgreSQL du
  service (table `limites_debit`, une par service), et non plus dans la mémoire de chaque
  processus. Plusieurs processus d'un même service partagent donc la même limite, et un
  redémarrage ne la remet plus à zéro. Même règle qu'avant (fenêtre glissante exacte, attente
  annoncée exacte, un refus n'est pas compté) ; un verrou de transaction par limite et par
  origine empêche deux processus de prendre la même dernière place. Une ligne ne garde que le
  nom de la limite, l'adresse IP ou l'identifiant du compte et l'heure ; elle est effacée une fois
  sa fenêtre passée (au plus tard dix minutes après). Aucun service ajouté (ni Redis ni autre) :
  quatre requêtes courtes par appel limité.
- **Limites resserrées** sur les deux routes les plus exposées de Comptes, en gardant de quoi
  laisser passer une salle de 150 personnes derrière une même adresse (mesuré) : création de
  compte 200 par heure (au lieu de 300 par 10 minutes, soit 1 800 par heure) ; connexion 200
  par 10 minutes (au lieu de 150 par minute, soit 9 000 par heure). Une seconde salle de plus de
  50 personnes qui crée ses comptes depuis la même adresse dans l'heure sera freinée : le
  message dit combien de minutes attendre.
- **Vérifié** : tests du socle (plusieurs processus, redémarrage, 40 appels simultanés dont
  exactement 10 passent, effacement), suites des quatre services ; essai de charge
  `lancer.sh limites` (deux processus : 260 essais de connexion simultanés depuis une adresse,
  exactement 200 examinés et 60 refusés ; après un redémarrage, l'essai suivant est encore
  refusé ; avec l'ancien code, 249 passaient) ; `lancer.sh comptes` (150 créations et 150
  connexions simultanées depuis une même adresse : toutes acceptées).

## Campagnes : ce qui s'est ajouté en décembre 2026

| Sujet | Règle |
| --- | --- |
| Entrée des bénévoles en nombre | Lien d'inscription par campagne ; la personne propose sa fiche, le responsable de l'annuaire la valide ; charte et majorité datées avec leur version ; le numéro du compte se voit à l'examen (il n'est pas encore vérifié par SMS : le rappeler avant d'accepter) ; import d'une liste par le seul responsable de l'annuaire |
| Fichiers | Déposés par le pilotage seul, avec une attestation (les personnes qu'on voit ont accepté d'y apparaître ; ni liste de noms ni feuille de présence ; ni information de santé sur une personne) ; type reconnu sur les premiers octets, jamais sur le nom ; images réenregistrées sans métadonnées (lieu, appareil) ; 20 Mo par fichier, 200 fichiers et 300 Mo par campagne ; aucune adresse publique : chaque téléchargement passe par l'API (rôle, campagne, étape de la campagne), en pièce jointe, `nosniff` ; un fichier joint à un contenu fait partie de sa version validée ; ramassage des fichiers orphelins chaque nuit ; sauvegardés avec les bases |
| Signalements | Lus par le propriétaire et la direction seulement, pas par le référent du bénévole (le problème peut le concerner) ; 200 caractères ; effacés avec les données nominatives de la campagne ; le journal dit qu'un signalement existe et sa nature, jamais son texte |
| Avis des bénévoles | Gardés en totaux par question, sans lien avec la personne (seule la marque « a répondu » est gardée) ; lisibles à partir de 5 réponses |
| Attestations, feuilles de présence | PDF produits à la demande ; le numéro d'une attestation est journalisé. Une feuille de présence imprimée porte des noms : elle se range et se détruit comme un document nominatif, hors de l'outil |
| Indicateurs | Des totaux seulement ; « moins de 5 » pour un comptage de personnes ; un libellé qui nomme un résultat, un diagnostic ou un statut est refusé ; aucun indicateur de santé préréglé |
| Budget, partenariats | Montants déclarés, lus et écrits par le pilotage ; un partenaire ne voit que le soutien de sa propre structure |
| Export d'une campagne | Archive ZIP sans rien de nominatif (ni fiches, ni missions, ni relevés par personne) ; journalisé |
| Saisie retrouvée | Le cadrage en cours de saisie reste dans le navigateur (par compte, 7 jours au plus), effacé à l'enregistrement et à la déconnexion ; aucune fiche nominative n'est gardée ainsi |
| Journal d'audit | Chaque action a son libellé ; un test relit le code et refuse une action sans libellé. L'écran « Journal » est réservé au propriétaire, sans adresse IP ; aucune route ne modifie le journal |

## Second code de connexion (décembre 2026)

Chaque compte peut ajouter à son mot de passe le code à 6 chiffres d'une application
d'authentification (TOTP, RFC 6238), dans « Mon compte » de Bibou ou de Campagnes, ou depuis
l'écran de l'équipe de Bibou et des prestations quand il est exigé. Ni SMS ni réseau : le code se
calcule sur le téléphone.

| Point | Règle |
| --- | --- |
| Activation | Mot de passe demandé pour recevoir la clé (code QR, lien, clé à recopier), donnée une seule fois ; rien ne change avant la vérification d'un premier code ; à l'activation, les autres sessions du compte sont fermées |
| Connexion | Le mot de passe d'abord, puis le code ; un code faux compte comme un mot de passe faux (5 essais, compte verrouillé 15 minutes) ; un code ne sert qu'une fois ; le pas précédent et le suivant sont admis (horloge du téléphone) |
| Mot de passe oublié | Le code reçu par SMS (ou le code de secours de l'exploitant) ne suffit pas : le second code est demandé aussi ; le code SMS n'est consommé qu'ensuite, et brûle après 5 seconds codes faux |
| Session | Le jeton d'accès dit comment la session a été ouverte (revendication `amr` : `pwd`, `otp`) ; chaque produit peut l'exiger (réglage `…_SECOND_FACTEUR_EXIGE`, désactivé par défaut). Campagnes le fait pour ses rôles de coordination (`CAMPAGNES_SECOND_FACTEUR_EXIGE=true`) : sans second code, leurs écrans sont fermés, « Mon compte » reste ouvert pour l'activer. Bibou (`BOUTIQUE_SECOND_FACTEUR_EXIGE`) et les prestations (`PRESTATIONS_SECOND_FACTEUR_EXIGE`) le font pour tous leurs rôles d'équipe (gestion, atelier ; gestion, agents de collecte, et le rôle `admin` du socle) : la vérification vit dans `socle.security` (`exiger_role`, `exiger_un_role`), donc sur chaque route d'équipe ; le refus porte le code `second_facteur_exige` et l'écran de l'équipe propose aussitôt d'activer le second code. Les clients (y compris le rôle `boutique:pro`) et les pages publiques ne sont pas concernés |
| Retrait | Par la personne : mot de passe et code du moment. Téléphone perdu : par l'exploitant, depuis le serveur, après vérification (`comptes.outils retirer-second-facteur`), journalisé ; les sessions sont fermées |
| Clé au repos | La clé partagée doit être relue pour vérifier un code : elle ne se hache pas. Elle est chiffrée dans la base de Comptes (AES-256-GCM, nonce tiré à chaque écriture, identifiant du compte lié au chiffrement : recopiée sur un autre compte, elle ne se déchiffre pas) avec `COMPTES_SECOND_FACTEUR_CLE`, 32 octets tirés au hasard par `infra/installer.sh` dans `infra/.env` (ajoutée une fois à une installation plus ancienne, sans toucher aux autres secrets). Une copie de la base seule ne donne plus les clés. La migration 0005 chiffre les clés existantes : personne n'a à refaire son second code. Obligatoire en production ; hors production, une clé de développement connue de tous |
| Limites connues | La clé de chiffrement vit sur le même serveur que la base : elle protège une copie de la base (sauvegarde, export, accès en lecture à PostgreSQL), pas un serveur entièrement compromis. Elle ne se change pas encore : perdue ou changée, plus aucun second code ne se vérifie (retrait compte par compte avec `--sans-second-code`) ; elle se garde avec la copie de `infra/.env`. Pas de codes de récupération : le retrait passe par l'exploitant. Le verrou d'inactivité et l'exigence du second code s'appuient sur l'interface et sur le jeton ; un jeton d'accès volé reste valable 15 minutes |

## Accès SSH au serveur (décembre 2026)

`sudo bash infra/installer.sh --securiser-ssh --utilisateur nom` (`infra/securiser-ssh.sh`,
pas à pas pour le fondateur : `docs/securiser-serveur.md`, partie B).

| Point | Règle |
| --- | --- |
| Entrer | Par clé seulement (`PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `AuthenticationMethods publickey`), jamais en root (`PermitRootLogin no`), 3 essais par connexion, 30 s pour s'identifier. Fichier `/etc/ssh/sshd_config.d/00-sante-securite.conf` : lu avant `50-cloud-init.conf` (qui rouvre souvent les mots de passe), la première valeur lue l'emporte ; vérifié avec `sshd -t` puis `sshd -T` avant de recharger |
| Compte d'administration | Créé si besoin, dans le groupe `sudo`, avec les clés déjà posées pour root ; refus de continuer sans au moins une clé valide ; mot de passe demandé pour `sudo` seulement |
| Ne pas s'enfermer dehors | Un retour arrière (`/usr/local/sbin/sante-ssh-retour`) est armé par une minuterie systemd **avant** tout changement : sans `--confirmer-ssh` dans les 10 minutes, depuis une nouvelle connexion SSH du compte d'administration (vérifié : un processus `sshd` parmi les ancêtres de la commande, démarré après le changement, et `SUDO_USER` ; pas `SSH_CONNECTION`, que `sudo` efface), les règles sont retirées et le pare-feu remis dans son état d'avant. `--annuler-ssh` le fait tout de suite. Les connexions ouvertes ne sont jamais coupées (rechargement, pas redémarrage) |
| fail2ban | Prison `sshd` (journal systemd) : 5 échecs en 10 minutes, 1 heure de bannissement |
| Pare-feu (ufw) | Entrées fermées sauf SSH (`limit` : 6 connexions en 30 s par adresse), 80/tcp, 443/tcp et 443/udp. Docker publie lui-même ses ports (80 et 443 de Caddy seulement) |
| Mises à jour | `unattended-upgrades` : correctifs de sécurité d'Ubuntu chaque jour |
| Vérifié | Sur Ubuntu 24.04 (OpenSSH 9.6) avec un `50-cloud-init.conf` qui permet les mots de passe : entrée par clé acceptée, mot de passe et root refusés ; confirmation refusée hors SSH ou en root ; annulation qui rend l'état d'avant ; arrêt sans changement quand le compte n'a pas de clé |

## Bot Telegram (décembre 2026)

- Le jeton du bot donne la main sur le bot : il n'est que dans `infra/.env` (écrit par
  `installer.sh --telegram`, lu sans écho, jamais sur une ligne de commande), jamais dans un
  journal (les journaux d'httpx sont réduits aux avertissements ; une erreur de Telegram ne
  recopie pas l'adresse d'appel). S'il fuit : `/revoke` auprès de @BotFather, puis
  `installer.sh --telegram` avec le nouveau.
- Le lien qui relie un compte porte un code à 6 chiffres à usage unique (15 minutes, 5 essais,
  3 liens par heure) : quiconque l'ouvre relie *son* Telegram au compte. « Mon compte » montre le
  nom du Telegram relié, et se délie d'un geste ; chaque liaison est journalisée.
- Les codes « mot de passe oublié » d'un compte relié vont dans Telegram : un Telegram pris vaut
  une carte SIM prise. Le second code de connexion reste demandé à la réinitialisation.
- Les autres services écrivent par le bot via `/interne/v1/telegram/messages` (réseau interne,
  clé `CLE_SERVICES` tirée au hasard ; Caddy ferme `/interne/*` depuis l'extérieur). Rappels et
  annonces passent par les serveurs de Telegram : ils ne portent ni information de santé ni
  donnée sur une autre personne (l'écran d'annonce le rappelle) ; Comptes les efface après 7 jours.
- Mini-app de Bibou : la session d'un compte relié s'ouvre sur la signature de Telegram (moins
  d'une heure), jamais pour un compte de l'équipe ou protégé par un second code. Les pages de
  Bibou peuvent être encadrées par `https://web.telegram.org` seulement.
- Groupes des staffs : administrateur, le bot reçoit tous les messages du groupe ; il les ignore et
  n'en garde rien. Formation ne garde que les présences et les réponses données par boutons. Un code
  de liaison vaut une heure, une seule fois. À l'entrée de la communauté, le bot n'a aucun pouvoir
  sur les membres.
- Compte créé ou mot de passe choisi par Telegram (`comptes.acces`) : il faut la demande, restée dans le
  navigateur, et le code, reçu dans Telegram ; seules leurs empreintes sont gardées, un jour. La réponse
  ne dit pas si un numéro a un compte avant que le code soit donné. Le numéro partagé ne suffit ni pour
  un compte de l'équipe, ni pour un compte relié à un autre Telegram.
- Seuls le numéro de la conversation, le nom affiché par Telegram et, s'il a été partagé, le numéro de
  ce Telegram sont gardés ; ils partent avec
  la suppression du compte et figurent (le nom et le numéro du Telegram) dans « Mes données ».

## Diplômes des professionnels (décembre 2026)

- Photos chiffrées (AES-256-GCM) avec `PROFESSIONNELS_CLE_DIPLOMES`, qui n'est ni dans la base ni dans
  ses sauvegardes : une copie de la base seule ne montre aucun diplôme. Gardez cette clé avec la copie
  de `infra/.env`.
- Lues par les seuls modérateurs désignés, ouverture journalisée avant l'envoi, effacées 30 jours
  après la décision. Détail et limites : [professionnels.md](professionnels.md).
- Demandes fermées à l'installation : à n'ouvrir qu'après l'accord du juriste et la déclaration à
  l'APDP.

## Reste à faire, par priorité

1. **Avant l'ouverture** : renseigner la copie chiffrée hors du serveur (`SAUVEGARDE_*` et
   `S3_*` dans `.env`, clé « age » créée hors du serveur), puis lancer l'essai de restauration
   chaque mois (outils prêts, voir « Exploitation »).
2. **Avant l'ouverture** : renseigner les mentions légales (RCCM, NIF, régime de TVA) avec le
   comptable ; déclarer le traitement des données clients à l'APDP (loi n° 2013-015).
3. **Comptes de l'équipe** : 12 caractères exigés à chaque nouveau mot de passe (fait) ;
   second facteur : fait, sans SMS (code d'une application d'authentification, voir « Second
   code de connexion » ci-dessous). Reste au fondateur : activer le sien, puis
   `sudo bash infra/installer.sh --exiger-second-code` (les trois réglages
   `…_SECOND_FACTEUR_EXIGE` à `true` d'un coup ; un membre de l'équipe qui n'a pas encore le sien
   l'active sur place). Pas à pas : `docs/securiser-serveur.md`, partie A.
4. **Politique de sécurité du contenu (CSP)** : en place pour les scripts (nonce par
   réponse, plugin Nitro `web/charte/server/plugins/securite-contenu.ts`, commun aux
   interfaces) ; les styles restent permis en
   ligne (attributs `style` des composants) : à resserrer avec des nonces si besoin.
5. **Durées de conservation** : appliquées chaque nuit (boutique.entretien, comptes.entretien) :
   commandes facturées anonymisées après 10 ans (obligation comptable OHADA), commandes sans
   suite après 3 ans, SMS effacés après 3 ans, avis refusés après 30 jours, tentatives de
   paiement abandonnées après 90 jours, conversations avec l'équipe 90 jours après le dernier
   message, codes SMS le lendemain, sessions fermées après
   30 jours, adresses IP du journal après un an. Prestations (prestations.conservation) :
   demandes classées sans suite et SMS effacés après un an, adresses IP du journal après un
   an ; contrats et collectes gardés pour les relevés et la facturation. Campagnes
   (campagnes.conservation) : demandes d'espace refusées ou sans décision et accès retirés
   effacés après 30 jours ; à la fin de la conservation d'une campagne (sa fin + 30 jours, ou la date fixée),
   missions, relevés, accès des bénévoles qui n'avaient qu'elle et fiches sans autre mission ni
   accès effacés, bilan figé juste avant ; adresses IP du journal après un an. Reste à les
   écrire dans la politique de confidentialité.
10. **Liens secrets de Prestations** (contrat, facture, partenaire, projet) : clé tirée au hasard,
   gardée en base sous forme d'empreinte ; refaire un lien ferme l'ancien ; essais limités par
   adresse IP ; pages lues dans le navigateur, hors des moteurs de recherche et des caches.
   Téléphone de l'agent : la tournée du jour (structures, contacts) et les saisies en attente y
   restent, la tournée est effacée à la déconnexion ; aucun prix, aucun mot de passe.
8. **Prestations** : l'équipe de terrain (rôle `prestations:terrain`) voit adresses et
   téléphones des structures, jamais les prix ni les relevés ; les comptes du linge ne portent
   aucune donnée de santé (rappel sur chaque champ d'observation). Le linge souillé des
   structures relève de leur protocole d'hygiène : à décrire dans chaque contrat avec la
   blanchisserie partenaire (tri, sacs, température de lavage).
9. **Campagnes** : (a) notice, charte du bénévole et page « Vos données » à faire valider par
   un juriste et par la direction, traitement à déclarer à l'APDP, responsable et contact à
   renseigner (`CAMPAGNES_RESPONSABLE_TRAITEMENT`, `CAMPAGNES_CONTACT_DONNEES`,
   `CAMPAGNES_CHARTE_VALIDEE`) ; (a bis) le numéro d'un compte n'est pas vérifié par SMS à sa
   création : avant d'accepter une demande, rappeler le numéro affiché ; la vérification par
   code attend le compte SMS ; (b) verrou d'inactivité : fait (15 minutes, rôles de
   coordination ; il agit dans le navigateur et protège un poste laissé ouvert, pas un jeton
   volé) ; (c) essai sur de vrais téléphones sous chaque rôle ; (d) écran de lecture du journal
   d'audit : fait (« Journal », propriétaire seul) ; (e) second facteur pour le propriétaire, la direction et le
   responsable des bénévoles : fait, à activer puis à exiger (voir le point 3) ; (f) vérifier chaque mois, dans les journaux du service
   `campagnes-entretien`, que l'effacement à l'échéance a bien tourné.
6. **Limites partagées** : fait le 3 décembre 2026 (dans PostgreSQL, voir plus haut). Reste :
   les limites comptent par adresse IP vue par Caddy ; derrière un autre intermédiaire (tunnel,
   répartiteur), vérifier que l'adresse réelle arrive bien au service.
7. **Rotation des clés** : procédure écrite pour changer la clé de signature des jetons
   (publier la nouvelle clé dans le JWKS avant de signer avec elle).

## Exploitation

- Donner un rôle : `docker compose exec comptes python -m comptes.outils attribuer-role
  --telephone "76…" --role boutique:admin` (retirer : `retirer-role`).
  Les rôles de la boutique se donnent aussi depuis la gestion, page « Équipe et postes » ;
  le premier compte de la gestion se crée toujours en ligne de commande.
- Sauvegarde immédiate : `docker compose exec sauvegarde env UNE_FOIS=1 sh /sauvegarde.sh`.
- Essai de restauration (chaque mois) : `docker compose exec sauvegarde sh
  /essai-restauration.sh` restaure la dernière sauvegarde de chaque base dans une base
  temporaire, compte tables et lignes, relit l'archive des photos, puis efface la base d'essai.
- Restaurer une base : arrêter le service concerné, puis `docker compose exec sauvegarde
  pg_restore --clean --dbname=boutique /sauvegardes/boutique-AAAA-MM-JJ.dump`.
- Restaurer depuis la copie distante : `rclone copy distant:… .`, puis
  `age --decrypt -i cle-privee.txt -o boutique.dump boutique-AAAA-MM-JJ.dump.age`.
- Les journaux des services sont en JSON sur la sortie standard (`docker compose logs`).
