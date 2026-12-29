# Règles du dépôt « sante »

Écosystème de santé Mali / AES : des produits séparés (boutique, studio, formation, portail,
campagnes, puis orientation médicale) sur un socle commun. Références :
- Dossier d'architecture consolidé : https://claude.ai/artifact/3uiNEZJkPX172JFeHChgWb
- Plan d'action et plan financier : https://claude.ai/artifact/PLemzatgVRdtA53zMcZqDS
- Dossier de projet : https://claude.ai/artifact/1RG4A9vTti9ycmD12kiJ98

## Structure

- `socle/` : paquet Python partagé (base, UUID v7, jetons, journaux, audit, fabrique d'application)
- `services/comptes/` : compte unique, connexion par téléphone, second code de connexion
  (application d'authentification), organisations, bot Telegram (liaison du compte, codes ;
  service `comptes-telegram`, `docs/telegram.md`), numéro confirmé, appareils, aide aux comptes
  (rôle `comptes:aide`, écran `/aide-comptes` de `web/accueil/`), « Écrire à l'équipe »
  (`routes/messages.py`, écrans `/ecrire` et `/messages-visiteurs`) (port 8001)
- `services/boutique/` : catalogue (saisi dans la gestion ou importé d'un fichier Excel :
  `import_catalogue/`, une colonne du fichier = une ligne de `colonnes.py`), puis commandes et
  atelier (port 8002)
- `services/prestations/` : services aux structures avec des partenaires, d'abord l'entretien du
  linge (demandes, contrats, tournée, collectes comptées, relevés ; port 8003)
- `services/campagnes/` : campagnes de sensibilisation (cadrage, plan d'action et indicateurs,
  annuaire des bénévoles, missions de terrain et digitales, fichiers, budget et partenariats,
  espaces bénévole et partenaire, messagerie (salons et messages privés, `messagerie.py`), bilan,
  journal ; port 8004 ; essai de charge rejouable dans
  `essais/charge/`)
- `services/formation/` : pilote étudiants (promotions, inscriptions, exercices et quiz relus par un
  professionnel de santé, classement, examens blancs, révision, packs payants, abonnements
  d'écoles, staffs conduits par le bot dans des groupes Telegram, fiches de cours, exercices hors ligne ;
  `docs/formation.md` ; port 8005)
- `services/professionnels/` : professionnels de santé (diplôme vérifié par un modérateur, canal privé,
  groupes anonymes, emplois et offres d'employeurs, formations continues avec inscription, carte
  professionnelle vérifiable ; photos chiffrées ; `docs/professionnels.md` ; port 8006)
- `services/marche/` : boutique de la communauté, plusieurs vendeurs dont Bibou (`docs/marche.md` ;
  port 8007)
- `services/annuaire/` : annuaire des centres de santé (fiches vérifiées par l'équipe, recherche
  publique, erreurs signalées ; `docs/annuaire.md` ; port 8008)
- `web/` : interfaces Nuxt ; `web/charte/` est la couche commune (styles, session, client des
  API, CSP), `web/boutique/` l'application Bibou, `web/prestations/` celle des prestations,
  `web/campagnes/` celle de Campagnes (port 3002 ; son `package-lock.json` reprend celui de
  `web/prestations/` : installer avec `npm ci`), `web/formation/` celle de Formation (port 3003,
  même `package-lock.json`), `web/professionnels/` celle des professionnels (port 3004, de même),
  `web/marche/` celle du marché (port 3005, de même),
  `web/accueil/` la page d'accueil de Yasal Santé, à l'adresse principale du domaine (port 3006, de même),
  `web/annuaire/` celle de l'annuaire (port 3007, de même), avec le guide des symptômes
  (`/symptomes`, éteint par défaut ; `docs/symptomes.md`)
- `infra/` : Docker Compose, Caddy, `installer.sh` (installe, met à jour ou vérifie tout d'une
  commande ; site d'essai sans nom de domaine : `docs/site-essai.md` ; second code exigé et
  accès SSH par clé avec retour arrière automatique : `docs/securiser-serveur.md`,
  `infra/securiser-ssh.sh`), `essais/repetition.py`
  (les sites derrière Caddy ; la tâche « déploiement » de l'intégration continue rejoue
  l'installation complète) ; `docs/` : décisions d'architecture, marque (`docs/marque.md`)

« Voir comme » (simulation) : un gestionnaire essaie chaque outil sous un personnage inventé, sans effet
réel (`socle/simulation.py`, `socle/personnages.py`, un `simulation.py` d'exemples par service,
`web/charte/app/composables/useSimulation.ts` ; `docs/simulation.md`).

La boutique s'appelle **Bibou**, « par Yasal Santé » (marque mère). Couleurs de Bibou dans
`web/boutique/app/assets/css/bibou.css`, celles de Yasal Santé dans la charte commune.

## Commandes

```bash
uv sync                                   # installe tout l'espace de travail
uv run ruff check . && uv run ruff format --check .
uv run mypy socle/src services/comptes/src services/boutique/src services/prestations/src \
  services/campagnes/src services/formation/src services/professionnels/src \
  services/marche/src services/annuaire/src
uv run pytest services/comptes            # un service à la fois
uv run pytest services/boutique
uv run pytest services/prestations
uv run pytest services/campagnes
uv run pytest services/formation
uv run pytest services/professionnels
uv run pytest services/marche
uv run pytest services/annuaire
cd services/<service> && uv run alembic revision --autogenerate -m "..."   # puis relire
```

Les tests utilisent une vraie base PostgreSQL 16 (`comptes_test`, `boutique_test`,
`prestations_test`, `campagnes_test`, `formation_test`, `professionnels_test`, `marche_test`, `annuaire_test` sur localhost, utilisateur `postgres`) ; les URL se changent
avec `COMPTES_TEST_DATABASE_URL`, `BOUTIQUE_TEST_DATABASE_URL`, `PRESTATIONS_TEST_DATABASE_URL`,
`CAMPAGNES_TEST_DATABASE_URL`, `FORMATION_TEST_DATABASE_URL`, `PROFESSIONNELS_TEST_DATABASE_URL`,
`MARCHE_TEST_DATABASE_URL` et `ANNUAIRE_TEST_DATABASE_URL`.

## Règles

- **Un produit, une base** : jamais de lecture dans la base d'un autre produit ; API ou événements.
- **Noms métier en français** (modèles, routes /api/v1/produits, messages d'erreur) ; la
  plomberie technique peut rester en anglais.
- **Identifiants** : `socle.uuid7()` partout ; montants en FCFA, en entiers ; téléphones en E.164.
- **Toute écriture sensible est journalisée** avec `socle.audit.journaliser`, dans la même
  transaction.
- **Données de santé interdites** hors du futur service d'orientation médicale (infrastructure
  séparée, hébergée au Mali, après autorisation de l'APDP).
- **Boutique** : un produit de catégorie « pharmaceutique » (décret n° 04-557) n'est jamais
  vendu en ligne ni affiché avec un prix ; il passe par le pharmacien partenaire.
- **Campagnes** : aucune donnée de santé, même pour un bénévole ; une fiche de bénévole a huit
  champs de coordination ; un comptage de 0 à 4 s'écrit « moins de 5 » ; tout droit se vérifie
  sur le serveur, par rôle, par campagne (`campagnes.acces`) et par espace de travail (une nouvelle
  route s'ajoute à la table de `campagnes.droits`) ; une réponse d'API est une
  projection écrite à la main (`campagnes.vues`) ; un fichier déposé n'a jamais d'adresse
  publique (seule exception : les images de la page d'accueil, `routes/accueil.py`) ; le catalogue
  public (`routes/catalogue.py`) ne donne ni lieu exact ni référent (un événement ouvert au public, `routes/evenements.py`, montre son
  lieu ; son lien ne va qu'aux inscrits, sauf un live) ; un rapport public n'a que des totaux ; chaque action journalisée a son libellé (`referentiel.LIBELLES_JOURNAL`). Voir
  `docs/campagnes-reprise.md`.
- **Professionnels** : la photo d'un diplôme ne se lit que par un `professionnels:moderateur` en
  propre ; l'ouverture est journalisée et validée en base avant l'envoi ; jamais dans un journal, un
  message ou une adresse publique ; pas de validation avant que ce modérateur ait ouvert chaque photo ;
  pas de photo dans le canal. Groupes anonymes : rien (réponse d'API, journal, limite de débit, message
  Telegram) ne relie un compte à un message ; seule l'empreinte de `professionnels.anonymat` est gardée.
- **Annuaire** : des centres, jamais une personne (ni nom ni numéro d'un soignant) tant que le juriste
  et l'APDP n'ont pas répondu ; aucune note, aucune place payante, ordre alphabétique ; aucune fiche
  inventée ; une fiche ne paraît qu'après la confirmation de ses six points. Les autres sites ne montrent
  l'annuaire que lorsqu'il a assez de centres (`useAnnuaireOuvert`) ; les visites se comptent par jour,
  sans rien garder sur la personne.
- **Accord avant mise en ligne** : une route d'équipe qui publie appelle `ACCORDS.exiger`
  (`socle.publication`) après ses vérifications et avant de rien changer ; le droit de publier seul se
  règle dans `/gestion`, jamais dans un outil. Voir `docs/espace-de-gestion.md`.
- **Guide des symptômes** : tout se calcule dans le navigateur ; une réponse n'entre ni dans une adresse,
  ni dans un stockage, ni dans un envoi (l'annuaire ne reçoit que le service cherché). Ni maladie annoncée,
  ni médicament ; un signe grave mène aux urgences ; pas de zone intime à toucher avant 18 ans. Tout
  changement de `symptomes-contenu.ts` remet `RELECTURE` à `null` jusqu'à la signature d'un soignant ;
  personne d'autre ne la remplit.
- **Simulation** : exemples visiblement inventés (« Exemple »), jamais une vraie personne ; une nouvelle
  adresse de service se nomme `url_…` et une clé est un `SecretStr`, pour être coupées dans la
  simulation ; un nouvel écran important reçoit son exemple.
- **Partage** : `ChartePartager` ne se pose que sur une page ouverte à tous, sans rien d'une personne ; la page
  s'ajoute à la liste de `essais/partage.py`. Jamais un compte, une commande, un résultat ni le guide des
  symptômes. L'aperçu d'un lien se lit sans script : le titre et l'image viennent du serveur (`useSeoMeta`).
- **Asynchrone** : relations SQLAlchemy en `lazy="raise"`, chargées explicitement
  (`selectinload`, `contains_eager`).
- **Chaque changement arrive avec ses tests** ; ruff, mypy et pytest doivent passer.
- **Migrations** générées par Alembic puis relues ; jamais modifiées une fois publiées.
- **Aucun secret dans le dépôt** ; `.env.example` documente les variables. `infra/.env`, écrit
  sur le serveur par `infra/installer.sh`, n'est jamais versionné, affiché ni envoyé.
- **Compose** : pas de variable exigée (`${X:?}`) dans un service à profil ; Compose lit tout le
  fichier et refuserait de lancer les autres. Tout changement de `infra/` passe par la répétition
  du déploiement.
- **Styles des interfaces** : un parent qui règle la racine d'un composant enfant (classe posée sur
  `<Composant class="…">`) le fait avec un sélecteur plus précis que celui de l'enfant
  (`.ligne-haute .recherche-entete`) ; l'ordre des feuilles de style change d'une version de Nuxt à
  l'autre. Monter Nuxt ou Vite : `npm install --package-lock-only` dans chaque interface, puis
  `npm ci`, typecheck, construction et parcours ; garder `vue` et `vue-router` aux versions que
  Nuxt attend (une seule copie de chacun dans `npm ls`).
- Code écrit avec Claude : petits lots, relus et compris par un développeur avant la production.
