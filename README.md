# Yasal Santé : écosystème de santé (Mali, puis AES)

Information, formation et équipement de santé, en produits séparés reliés par un socle commun.
Ce dépôt contient, pour commencer, le socle, le service de comptes, **Bibou**, la boutique
(tenues brodées, imprimés, kits et matériel), les **prestations** aux structures de santé, à
commencer par l'entretien du linge avec des blanchisseries partenaires, et **Campagnes**, l'outil
des campagnes de sensibilisation (bénévoles, missions, partenaires, bilan). Marque et logos :
[docs/marque.md](docs/marque.md).

| Dossier | Contenu | Port local |
| --- | --- | --- |
| `socle/` | Code partagé : base de données, identifiants, jetons, journaux, audit | |
| `services/comptes/` | Compte unique : inscription et connexion par téléphone, organisations | 8001 |
| `services/boutique/` | Catalogue, panier, commandes, devis PDF, paiements, zones de livraison | 8002 |
| `services/prestations/` | Services aux structures : demandes, contrats, tournée, collectes comptées, factures, projets du studio | 8003 |
| `services/campagnes/` | Campagnes de sensibilisation : accès par rôle, cadrage, annuaire des bénévoles, missions, relevés digitaux, bilan | 8004 |
| `services/formation/` | Formation : promotions d'étudiants, exercices et quiz relus, classement | 8005 |
| `services/professionnels/` | Professionnels de santé : diplômes vérifiés, canal privé, emplois, formations continues | 8006 |
| `services/marche/` | Le marché : boutique de la communauté, plusieurs vendeurs dont Bibou | 8007 |
| `services/annuaire/` | Annuaire des centres de santé, vérifiés un par un par l'équipe | 8008 |
| `web/boutique/` | Interface de Bibou (Nuxt), avec la charte commune de `web/charte/` | 3000 |
| `web/prestations/` | Offre aux structures et espace de l'équipe des prestations (Nuxt) | 3001 |
| `web/campagnes/` | Campagnes : espaces de la coordination, du bénévole et du partenaire (Nuxt) | 3002 |
| `web/formation/` | Formation : espace de l'étudiant et de l'équipe (Nuxt) | 3003 |
| `web/professionnels/` | Professionnels : espace du professionnel et de l'équipe (Nuxt) | 3004 |
| `web/marche/` | Le marché : achats, espace vendeur, équipe (Nuxt), aussi dans Telegram | 3005 |
| `web/annuaire/` | L'annuaire : recherche publique, fiches, vérification par l'équipe (Nuxt) | 3007 |
| `web/accueil/` | Page d'accueil de Yasal Santé (Nuxt), à l'adresse principale : mène à chaque espace | 3006 |
| `infra/` | Mise en production : Docker Compose, Caddy, PostgreSQL | |

Documents de référence : [dossier de projet](https://claude.ai/artifact/1RG4A9vTti9ycmD12kiJ98),
[plan d'action et financier](https://claude.ai/artifact/PLemzatgVRdtA53zMcZqDS),
[dossier d'architecture](https://claude.ai/artifact/3uiNEZJkPX172JFeHChgWb),
[décisions](docs/decisions.md), [sécurité](docs/securite.md). Campagnes :
[mode d'emploi du pilote](docs/campagnes-guide.md), [reprise de l'outil existant](docs/campagnes-reprise.md),
[vision](docs/campagnes.md). Formation : [pilote étudiants](docs/formation.md). Professionnels :
[diplômes, canal et annonces](docs/professionnels.md). Le marché :
[boutique de la communauté](docs/marche.md). L'annuaire :
[centres de santé vérifiés](docs/annuaire.md).

## Lancer en local

Prérequis : [uv](https://docs.astral.sh/uv/), PostgreSQL 16 (utilisateur `postgres` sans mot de
passe sur localhost, bases `comptes`, `boutique`, `prestations`, `campagnes`, `formation`, `professionnels`, `marche` et `annuaire`), Node.js 22.

```bash
uv sync
uv run python -m comptes.outils generer-cles        # copier les lignes dans un fichier .env
(cd services/comptes && uv run alembic upgrade head)
(cd services/boutique && uv run alembic upgrade head)
(cd services/prestations && uv run alembic upgrade head)
(cd services/campagnes && uv run alembic upgrade head)
(cd services/formation && uv run alembic upgrade head)
(cd services/professionnels && uv run alembic upgrade head)
(cd services/marche && uv run alembic upgrade head)
(cd services/annuaire && uv run alembic upgrade head)
uv run python -m boutique.donnees_demo               # catalogue de démonstration
uv run python -m prestations.donnees_demo            # partenaires et contrats fictifs

uv run uvicorn comptes.main:creer_app --factory --port 8001
uv run uvicorn boutique.main:creer_app --factory --port 8002
uv run uvicorn prestations.main:creer_app --factory --port 8003
uv run uvicorn campagnes.main:creer_app --factory --port 8004
uv run uvicorn formation.main:creer_app --factory --port 8005
uv run uvicorn professionnels.main:creer_app --factory --port 8006
uv run uvicorn marche.main:creer_app --factory --port 8007
uv run uvicorn annuaire.main:creer_app --factory --port 8008
cd web/boutique && npm install && npm run dev        # http://localhost:3000
cd web/prestations && npm install && npm run dev     # http://localhost:3001
cd web/campagnes && npm ci && npm run dev            # http://localhost:3002
cd web/formation && npm ci && npm run dev            # http://localhost:3003
cd web/professionnels && npm ci && npm run dev        # http://localhost:3004
cd web/marche && npm ci && npm run dev               # http://localhost:3005
cd web/annuaire && npm ci && npm run dev             # http://localhost:3007
cd web/accueil && npm ci && npm run dev              # http://localhost:3006
```

Pour que les interfaces parlent aux API en local, ajouter au `.env` :
`COMPTES_COOKIE_SECURISE=false`,
`COMPTES_CORS_ORIGINES=["http://localhost:3000", "http://localhost:3001", "http://localhost:3002", "http://localhost:3003", "http://localhost:3004", "http://localhost:3005"]`,
`BOUTIQUE_CORS_ORIGINES=["http://localhost:3000"]`, `PRESTATIONS_CORS_ORIGINES=["http://localhost:3001"]`,
`CAMPAGNES_CORS_ORIGINES=["http://localhost:3002", "http://localhost:3006"]`,
`FORMATION_CORS_ORIGINES=["http://localhost:3003", "http://localhost:3006"]`,
`PROFESSIONNELS_CORS_ORIGINES=["http://localhost:3004", "http://localhost:3006"]`,
`MARCHE_CORS_ORIGINES=["http://localhost:3005"]` et la clé publique de Comptes dans
`BOUTIQUE_JWT_CLE_PUBLIQUE`, `PRESTATIONS_JWT_CLE_PUBLIQUE`, `CAMPAGNES_JWT_CLE_PUBLIQUE`,
`FORMATION_JWT_CLE_PUBLIQUE`, `PROFESSIONNELS_JWT_CLE_PUBLIQUE` et `MARCHE_JWT_CLE_PUBLIQUE`.

Documentation des API : http://localhost:8001/docs, http://localhost:8002/docs,
http://localhost:8003/docs, http://localhost:8004/docs, http://localhost:8005/docs,
http://localhost:8006/docs et http://localhost:8007/docs.

## Vérifier

```bash
uv run ruff check . && uv run ruff format --check .
uv run mypy socle/src services/comptes/src services/boutique/src services/prestations/src \
  services/campagnes/src services/formation/src services/professionnels/src \
  services/marche/src services/annuaire/src
uv run pytest services/comptes
uv run pytest services/boutique
uv run pytest services/prestations
uv run pytest services/campagnes
uv run pytest services/formation
uv run pytest services/professionnels
uv run pytest services/marche
uv run pytest services/annuaire
```

Les tests utilisent les bases `comptes_test`, `boutique_test`, `prestations_test`, `campagnes_test`,
`formation_test`, `professionnels_test`, `marche_test` et `annuaire_test`. L'intégration continue (GitHub Actions) lance tout cela à chaque envoi, parcourt
les interfaces dans un vrai navigateur (`web/*/essais/`), puis construit les images Docker.

## Mettre en ligne : site d'essai, puis production

Une commande installe, met à jour ou vérifie tout sur une machine Ubuntu (Docker, réglages avec
mots de passe et clé tirés au hasard, images, démarrage, attente du HTTPS). Pas à pas pour une
personne qui n'est pas développeuse : [docs/site-essai.md](docs/site-essai.md).

```bash
sudo bash infra/installer.sh --email vous@exemple.com                  # site d'essai, sans nom de domaine
sudo bash infra/installer.sh --email vous@exemple.com --domaine exemple.ml   # avec votre domaine
sudo bash infra/installer.sh --domaine essai.localhost                 # sur cet ordinateur seulement
sudo bash infra/installer.sh                                           # mise à jour, après « git pull »
sudo bash infra/installer.sh --etat                                    # vérification
sudo bash infra/installer.sh --equipe "76 12 34 56"                    # rôles de l'équipe pour un compte
```

Sans nom de domaine, l'adresse se déduit de celle de la machine (`campagnes.203-0-113-10.sslip.io`).
Un site d'essai porte un bandeau sur chaque page, demande aux moteurs de recherche de ne pas
l'indexer, et se remet à zéro (`--remise-a-zero`). L'intégration continue rejoue cette
installation complète à chaque changement (tâche « Répétition du déploiement » : Compose, Caddy
en HTTPS, les trois sites dans un navigateur, parcours de Campagnes, sauvegarde et restauration).

À la main, sur un serveur avec Docker et les sous-domaines `comptes.`, `boutique.`,
`prestations.` et `campagnes.` pointés vers lui :

```bash
cd infra
cp .env.example .env      # remplir : domaine, mots de passe, clés, numéro WhatsApp
docker compose up -d --build
docker compose exec comptes python -m comptes.outils creer-admin --telephone "76…" --nom "…"
# Équipe de la boutique (gestion des commandes) et soignants vérifiés (prix professionnel) :
docker compose exec comptes python -m comptes.outils attribuer-role --telephone "76…" --role boutique:admin
docker compose exec comptes python -m comptes.outils attribuer-role --telephone "66…" --role boutique:pro
docker compose exec comptes python -m comptes.outils attribuer-role --telephone "65…" --role boutique:atelier
# Prestations : la gestion (demandes, contrats, partenaires, relevés) et les agents de collecte.
docker compose exec comptes python -m comptes.outils attribuer-role --telephone "76…" --role prestations:admin
docker compose exec comptes python -m comptes.outils attribuer-role --telephone "77…" --role prestations:terrain
# Campagnes : le propriétaire seulement (son compte doit déjà exister ; il se reconnecte ensuite).
# Direction, responsables, bénévoles et partenaires reçoivent leur accès dans Campagnes même.
docker compose exec comptes python -m comptes.outils attribuer-role --telephone "76…" --role campagnes:proprietaire
```

Un serveur déjà installé avant l'arrivée d'un produit n'a pas encore sa base : la créer une fois
(`PRESTATIONS_DB_MOT_DE_PASSE` ou `CAMPAGNES_DB_MOT_DE_PASSE` ajouté au `.env`), puis relancer
`docker compose up -d --build` :

```bash
docker compose exec postgres psql -U postgres \
  -c "CREATE ROLE prestations LOGIN PASSWORD '…'" -c "CREATE DATABASE prestations OWNER prestations"
docker compose exec postgres psql -U postgres \
  -c "CREATE ROLE campagnes LOGIN PASSWORD '…'" -c "CREATE DATABASE campagnes OWNER campagnes"
```

Campagnes : la notice lue par chaque bénévole cite le responsable du traitement et le contact
« données » (`CAMPAGNES_RESPONSABLE_TRAITEMENT`, `CAMPAGNES_CONTACT_DONNEES`) ; tant qu'ils sont
vides, elle se présente comme un projet réservé aux essais. Premiers pas dans l'outil :
[docs/campagnes-guide.md](docs/campagnes-guide.md).

Avant le premier devis, renseigner dans `.env` l'adresse de la boutique (`BOUTIQUE_COORDONNEES`)
et les mentions légales (`BOUTIQUE_MENTIONS_LEGALES` : RCCM, NIF, régime fiscal).

Caddy obtient les certificats HTTPS tout seul. Les migrations s'appliquent au démarrage de
chaque service. Le service `boutique-envoi` expédie les SMS (fournisseur `journal` par défaut :
rien n'est envoyé tant que le compte Orange n'est pas configuré, voir `SMS_*` et `ORANGE_*` dans
`.env`) ; le service Comptes envoie avec le même compte les codes « mot de passe oublié » ; le
service `sauvegarde` sauvegarde les bases chaque nuit.

Le paiement mobile en ligne reste éteint (`BOUTIQUE_PAIEMENT_MOBILE=aucun`) tant que le compte
marchand CinetPay n'est pas ouvert : le client paie à la livraison. Pour l'ouvrir, renseigner
`BOUTIQUE_PAIEMENT_MOBILE=cinetpay`, `BOUTIQUE_CINETPAY_APIKEY` et `BOUTIQUE_CINETPAY_SITE_ID`,
puis faire un premier paiement réel de 100 FCFA. En local, `simulation` accepte tout paiement
sans argent réel (refusé en production).

Les articles faits à la demande (postes `broderie` et `impression` de l'atelier, ou tout article
personnalisé) demandent un acompte non remboursable de `BOUTIQUE_ACOMPTE_POURCENT` % de leur
prix (50 par défaut, 0 pour n'en demander aucun) ; la page des conditions de vente cite ce taux.
Le service `boutique-envoi` envoie en journée un rappel SMS quand l'acompte est attendu depuis 2
puis 7 jours (`BOUTIQUE_RELANCES_ACOMPTE_JOURS`), quand un devis sans réponse expire dans 3
jours (`BOUTIQUE_RELANCE_DEVIS_JOURS`), et quand une commande prête attend son retrait à la
boutique depuis 3 puis 7 jours (`BOUTIQUE_RELANCES_RETRAIT_JOURS`).

## État d'avancement

- [x] Socle, comptes, organisations, catalogue, interface de consultation, déploiement
- [x] Vitrine de tenues médicales : menu par métier et par type, filtres et facettes, pastilles de couleur, guide des tailles, broderie, nos autres services
- [x] Panier, commande, suivi par lien, devis PDF, paiement à la livraison, gestion (semaine 2)
- [x] File d'atelier sur tablette, capacité des postes, dates promises selon la charge, stock (semaine 3)
- [x] Livreurs et feuille de route, factures sans trou, SMS aux clients, revue de sécurité (semaine 4)
- [x] Paiement mobile en ligne par CinetPay (Orange Money, Moov Money), éteint jusqu'à l'ouverture du compte marchand
- [x] Avis clients vérifiés : réservés aux clients livrés, relus par l'équipe avant publication, note moyenne sur les fiches et les cartes
- [x] Mode hors ligne : application et catalogue enregistrés sur le téléphone, pages déjà vues, commande préparée sans réseau et envoyée à son retour
- [x] Mot de passe oublié (code par SMS) et « Mon compte » (changement du mot de passe)
- [x] Messagerie de Bibou : un fil sécurisé par commande ou devis (messages, images privées, propositions à accepter), voir D26
- [x] Préparation du pilote : préproduction, alerte de panne par SMS, vérification des types du front en CI (docs/exploitation.md, D27)
- [x] Messagerie de Prestations : un fil par contrat, lien de suivi secret par SMS (D28)
- [x] Campagnes (D29, D30) : l'outil existant analysé puis reconstruit sur le socle ; accès par rôle et par campagne (propriétaire, direction, responsable des bénévoles, bénévole, partenaire) sur demande acceptée, cadrage et accords avant lancement, annuaire à huit champs, missions de terrain et réponse du bénévole, contenus validés par version, plan du jour et relevés digitaux déclarés puis relus, espaces du bénévole et du partenaire, bilan ; aucune donnée de santé, jamais un nombre de 0 à 4
- [x] Campagnes, conservation : chaque nuit, demandes refusées ou sans suite effacées après 30 jours ; à la fin de la conservation d'une campagne, missions, relevés, accès et fiches de ses bénévoles effacés, bilan figé ; fiche effacée à la demande de la personne
- [x] Campagnes, lots de décembre : entrée des bénévoles en nombre (lien d'inscription, fiche préremplie, charte, import, acceptation en lot), formations, présences et attestation, signalements, plan d'action et risques, calendrier des publications, indicateurs par semaine, rapport PDF, fichiers remis par rôle, budget, partenariats, export ZIP, « Mon compte », journal du propriétaire, session fermée après 15 minutes sans activité, installation sur le téléphone ; essai de charge rejouable (`services/campagnes/essais/charge`)
- [x] Second code de connexion (application d'authentification, sans SMS) pour tous les comptes ; Campagnes peut l'exiger de ses rôles de coordination (docs/securite.md)
- [ ] Campagnes, suite : notifications et numéro vérifié par SMS, recherche de partenaires et de campagnes (après le pilote), hors ligne, version audio
- [x] Tableau de bord de l'équipe : ventes, encaissements, délais, devis, avis, meilleures ventes, alertes du jour
- [x] Durées de conservation appliquées chaque nuit (anonymisation, effacement), alertes SMS à l'équipe
- [x] Droits des personnes : téléchargement de ses données et suppression du compte
- [x] Projets de conditions de vente, politique de confidentialité et mentions légales (à faire valider)
- [x] Découverte visuelle : page « Explorer par couleur » (mur de couleurs, familles, métier, type, coupe), articles dessinés dans leur vraie couleur en attendant les photos, photo qui suit la couleur choisie
- [x] Recherche par la couleur d'une photo (calculée sur le téléphone, la photo n'est pas envoyée) ou d'une couleur choisie
- [x] Idées de tenues composées par l'équipe (« la tenue du bloc »…), sur la page Explorer et dans le composeur, gérées dans « Tenues proposées »
- [x] « Composer ma tenue » : haut, pantalon, blouse, chaussures et calot sur un mannequin, couleurs assorties, toute la tenue au panier, partage par WhatsApp
- [x] Mannequin photographié, femme ou homme, de face et de dos : l'article se voit porté, le nom et le logo se posent sur la poitrine, la manche ou le dos (`web/boutique/outils/mannequin.py` découpe les vêtements)
- [x] « Trouver une tenue en photo » (`/ma-photo`) : pièces de la boutique de même forme et de même couleur, avec leur prix ; sinon la tenue se demande. La photo est lue sur l'appareil et ne part qu'avec l'accord du client
- [x] Exports CSV pour le comptable (factures, encaissements, commandes), depuis le tableau de bord
- [x] Codes promo : saisis au panier (motif affiché s'ils ne s'appliquent pas), vérifiés de nouveau à la commande, gérés par l'équipe (utilisations, remises accordées)
- [x] Correction des articles d'une commande par l'équipe avant la fabrication (taille, quantité, ajout, retrait) : prix d'origine gardé, tarif professionnel repris, total, acompte et code promo recalculés, trop-perçu signalé
- [x] Remboursements enregistrés (trop-perçu, annulation) : onglet « À rembourser », alerte du tableau de bord, SMS au client, sorties de caisse dans l'export des encaissements
- [x] Lien de paiement à envoyer à un proche (WhatsApp, partage, copie) : il voit le montant et les articles, ni téléphone ni adresse, et paie en ligne ; un nouveau lien remplace l'ancien
- [x] Tableau de bord : tailles (toute la gamme, zéros compris) et couleurs commandées sur la période, pour couper d'avance et réassortir
- [x] « Commander à nouveau » depuis une commande remise ou annulée : les articles encore proposés reviennent au panier (même broderie), le reste est signalé avec sa raison
- [x] Page d'une commande (équipe) : les autres commandes du même numéro (remises, annulées, montant, depuis quand)
- [x] Reçu par SMS de chaque paiement enregistré par l'équipe (espèces, transfert, chèque), preuve écrite pour l'argent remis en main propre
- [x] Atelier : étiquettes de fabrication en PDF (huit par page A4), une par pièce de la file, taille et couleur sur leur ligne, texte à broder ou à imprimer en entier
- [x] Taille habituelle retenue par rayon sur le téléphone, proposée d'office sur les autres articles du rayon
- [x] « Votre structure à vos couleurs » : le logo (lu sur le téléphone) donne la palette, la peinture RAL la plus proche pour les murs (façade dessinée) et l'équipe habillée à ces couleurs, logo brodé ; rendu partageable par lien, projet envoyé par WhatsApp
- [x] Rappels SMS automatiques : acompte attendu, devis bientôt expiré, commande prête pas retirée
- [x] Taille conseillée d'après ses mesures (fiche produit et guide des tailles) ; plan du site et robots.txt
- [x] Commande pour une équipe : le même article brodé au nom de chacun (liste saisie ou collée depuis un tableur), puis commande ou devis
- [x] Acompte non remboursable des articles faits à la demande : demandé à la confirmation, payé en ligne ou à la boutique, il lance la fabrication (clause à faire valider : acompte ou arrhes)
- [x] Prestations aux structures, d'abord l'entretien du linge avec des blanchisseries partenaires : demande en ligne avec estimation des volumes, contrat (jours de collecte propres à chaque structure ou sur appel, formule à la pièce ou au forfait), tournée du jour, linge compté à l'enlèvement et au retour avec un SMS de bon de collecte, pièces manquantes signalées, relevé mensuel PDF et marge par partenaire
- [x] Nouvelle interface de Bibou sur téléphone : barre d'onglets en bas (accueil, rayons, favoris, commandes, panier), recherche toujours visible, accueil refait (nom brodé en direct, achat par métier, couleurs, structures, WhatsApp), deux articles par rangée, aperçu du texte brodé sur la tenue et barre d'achat fixe sur la fiche produit, commande sans distraction
- [x] Papeterie professionnelle (ordonnanciers, registres, carnets à souches, en-têtes), imprimée par l'imprimeur partenaire ; prix dégressifs par paliers de quantité, réglés par la gestion produit par produit
- [x] Papeterie : en-tête et numérotation saisis à la commande (gardés sur l'appareil, repris par « commander à nouveau », la numérotation à la suite) ; numéro d'inscription à l'Ordre d'un ordonnancier vérifié par l'équipe avant toute fabrication ; l'imprimeur partenaire voit l'en-tête et la plage de numéros
- [x] Papeterie : épreuve à valider par le client avant impression
- [x] Papeterie : en-têtes retrouvés sur le compte du client (« Vos en-têtes déjà commandés »), avec le numéro qui suit la dernière série
- [x] Studio de communication dans Prestations : offre (pages et réseaux, contenus, site web, identité visuelle) et demande en ligne ; contrats mensuels et validation des contenus à venir
- [x] Prestations, suites du guide (D77) : prorata et suspension du forfait, passages non faits, tournée sans réseau, pièces manquantes suivies, factures numérotées et paiements, liens de la structure et du partenaire, projets du studio de l'offre au bilan, équipe et réglages à l'écran
- [ ] Pharmacien partenaire (janvier 2027)
