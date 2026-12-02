# Campagnes : reprise de l'outil existant

Analyse du 16 novembre 2026 du dossier de remise « YASAL Campagnes » (version V7.2, recette 13),
puis plan de reconstruction sur le socle (FastAPI, PostgreSQL, Nuxt). Décision D30.

Le code et les documents remis ne sont **pas** dans ce dépôt, qui est public : ils restent chez le
fondateur. Ce document décrit ce qui a été compris, vérifié, repris, changé et laissé de côté.

## 1. Ce qui a été remis

| Élément | Contenu |
|---|---|
| Sept documents de reprise | Fonctions et règles, architecture existante et cible, problèmes connus, guide du repreneur, revue du dossier d'architecture du 7 novembre, adaptations de livraison |
| Serveur | Un Worker JavaScript (Cloudflare Workers), 23 modules, environ 500 Ko de source ; base D1 (SQLite), fichiers R2 ; identité fournie par ChatGPT Sites |
| Interface | HTML, CSS et JavaScript sans cadre de construction, environ 1 Mo ; 41 rubriques pour le Propriétaire |
| Données | 6 migrations SQL, 17 tables ; le cadrage des campagnes reste un document JSON unique, les bénévoles, missions, relevés et choix sont en tables depuis la V7.2 |
| Tests | 36 suites automatiques (SQLite en mémoire), un serveur de démonstration à cinq rôles fictifs |
| Modèles | Dossiers « Parlons VIH » et « Novembre Bleu » (projet, partenariat, pilotage, identité, kit éditorial, fiches terrain) |
| Absents, à dessein | Base vivante, comptes réels, fichiers privés, secrets, sauvegardes nominatives |

## 2. Ce qui a été vérifié ici

| Vérification | Résultat |
|---|---|
| Reconstruction du Worker depuis les sources | Réussie, même taille que le fichier livré (12 445 284 octets) |
| Les 36 suites de tests | Rejouées le 16 novembre : 36 réussies, 17 690 assertions (Node 22.23, la remise citait Node 24) |
| Démonstration V7.2 dans un vrai navigateur | Les 41 rubriques du Propriétaire et les espaces des quatre autres rôles s'ouvrent, après correction d'un défaut ci-dessous |
| Défaut trouvé | Le serveur de démonstration envoie deux en-têtes `Content-Length` ; un navigateur refuse alors la page. C'est ce qui avait empêché le contrôle des pages à la remise. Une ligne à corriger, dans l'outil de démonstration seulement |
| Données personnelles dans les textes | Aucune adresse ni numéro réels (adresses `example.invalid`, numéros à zéros). Des prénoms de l'équipe sont écrits en dur dans le code et les guides : ils ne sont pas repris |

Non vérifié ici : le service hébergé, les téléphones réels, la base et les fichiers réels, les
droits de réutilisation des fichiers binaires, la conformité juridique.

## 3. Ce que fait l'outil

Préparer, coordonner et documenter une campagne de sensibilisation physique, digitale ou mixte.
Cinq rôles actifs : Propriétaire, Direction, Responsable bénévoles, Bénévole, Partenaire.

| Domaine | Fonctions |
|---|---|
| Campagnes | Portefeuille, constructeur en 4 étapes, cadrage, cycle de vie (Brouillon, Prêt, En cours, Clôturée, Archivée), prérequis de lancement, revue de clôture |
| Préparer | Plan d'action, contenus et diffusion avec validation (direction, relecture clinique), identité visuelle, documents et modèles, calendrier |
| Terrain | Activités (lieu, date, prévu / observé), préparation terrain, annuaire des bénévoles (8 champs), missions physiques, réponse du bénévole |
| Digital | Plan du jour, offres par réseau et format (7 réseaux), choix unique ou multiple, kit et texte validés, relevés de compteurs déclarés puis relus |
| Mesurer | Résultats et suivi par période, bilan (prévu, déclaré, relu), exports |
| Financer | Budget, opérations, partenariats (demandé, promis, état), livrables et portail partenaire |
| Administrer | Demandes d'espace avec notice et accord, accès par rôle et par campagne, demandes de modification, historique, journal, sauvegarde et purge |
| Références | Répertoire des journées et campagnes mondiales, simulateur national (gelé) |

## 4. Ce qui est solide et se garde

- **Les règles de données.** Aucune donnée de santé individuelle, aucun bénéficiaire nominatif,
  y compris pour les bénévoles. Un profil = 8 champs de coordination. Textes libres limités à
  200 caractères, avec l'avertissement. Comptages de 0 à 4 enregistrés « moins de 5 », jamais la
  valeur. Les vues ne sont pas des personnes.
- **Les droits vérifiés sur le serveur**, par rôle, par campagne et par périmètre : le bénévole ne
  reçoit que sa fiche et ses missions, le partenaire seulement ce qui lui est partagé.
- **L'éditeur unique de l'annuaire**, nommé explicitement ; un suppléant demande une relève explicite.
- **Les révisions par fiche** : une ancienne saisie n'écrase jamais une version plus récente ; le
  conflit est montré.
- **Le circuit digital** : contenu validé par version, relevé cumulatif qui remplace le précédent,
  « déclaré » distinct de « relu », une publication ne compte qu'une fois.
- **La demande d'espace** : notice lue avant le formulaire, accord décoché au départ, version et
  empreinte de la notice gardées, aucune habilitation sans décision.
- **La méthode** : phases et responsabilités du guide UNICEF de sélection des outils numériques
  pour les campagnes de santé (planifier, préparer, réaliser, corriger), qui complète les normes
  de `docs/campagnes.md`.

## 5. Problèmes

| Gravité | Constat | Traitement dans la reconstruction |
|---|---|---|
| Bloquant | Chaque personne doit avoir un compte ChatGPT autorisé sur le Site : impraticable pour des bénévoles | Compte commun YASAL (téléphone et mot de passe), habilitations gardées dans Campagnes |
| Bloquant | L'identité vient d'en-têtes HTTP : hors de la passerelle d'origine, n'importe qui pourrait les forger | Jeton signé du service Comptes, vérifié à chaque requête ; aucun en-tête d'identité accepté |
| Bloquant | Un recomptage complet avant chaque insertion a fait échouer la restauration de 13 000 missions ; la grande restauration est suspendue | Compteurs mis à jour dans la transaction, à coût constant ; plus d'« époques » ni de restauration par copie |
| Important | Le cadrage est un seul document JSON pour toutes les campagnes (900 Ko au plus) ; toute écriture le réécrit | Tables PostgreSQL par objet, révision par fiche |
| Important | Dates et plafonds du pilote écrits dans le code (Bamako, 13–25 novembre, 25 décembre 2026, 30 / 100 / 3) | Réglages et dates par campagne ; plafonds configurables |
| Important | Application en ligne seulement ; une saisie non confirmée peut se perdre | Inchangé dans ce lot ; le hors ligne est un lot à part |
| Important | Sauvegarde ZIP liée au Site d'origine, non chiffrée, non portable | Sauvegardes PostgreSQL chiffrées et essai de restauration, déjà dans `infra/` |
| Moyen | Interface d'un seul bloc, textes très longs, 41 rubriques | Pages Nuxt par rôle, charte commune ; parcours court pour le bénévole |
| Moyen | Prénoms de l'équipe et campagne du pilote écrits dans le code | L'équipe et les campagnes sont des données |
| À faire valider | Notice, responsable de traitement, durées de conservation, transferts | Emplacements prévus ; textes à faire valider par un juriste avant toute collecte réelle |

## 6. Décisions de reprise

Réponse à la première question posée au repreneur : ce qui est repris à l'identique, ce qui
change, ce qui n'est pas construit.

**Repris à l'identique (règles et contrats)** : les cinq rôles et leurs périmètres ; les 8 champs
du profil ; les états d'une mission (Proposée, Acceptée, Briefée, Réalisée, Annulée) et de la
présence ; la réponse du bénévole ; le catalogue digital (réseaux, formats, compteurs admis par
format) ; les règles du relevé (date de publication du jour du plan, observation postérieure,
lien public du bon réseau sans paramètre de suivi, cumul qui remplace, revue distincte) ; le
choix borné par plan ; « moins de 5 » ; les textes de 200 caractères ; l'éditeur unique ; la
notice et son reçu d'accord ; les conflits de révision explicites.

**Changé, par décision écrite ici** :

| Avant | Maintenant | Pourquoi |
|---|---|---|
| Identité ChatGPT Sites | Compte commun YASAL | Des bénévoles sans compte ChatGPT ; un seul compte pour tous les produits |
| Propriétaire fixé dans la base du Site | Rôle `campagnes:proprietaire` donné dans Comptes | Reprise possible sans le compte personnel du fondateur |
| Session propre de 15 minutes sans activité et 8 heures | Session du compte commun (jeton de 15 minutes, renouvelé) | Une seule connexion pour tous les produits ; un verrou d'inactivité pour les rôles de pilotage reste à ajouter |
| Un relevé non retenu efface ce qui était approuvé | La dernière version relue d'une publication reste comptée ; la déclaration écartée sort du « déclaré » | Écarter une nouvelle déclaration ne doit pas retirer ce que la direction avait déjà confirmé ; un doublon écarté ne gonfle pas le « déclaré » |
| Le responsable des bénévoles partage une activité avec les partenaires | Seul le pilotage décide de ce que voient les partenaires | Ce qui sort vers un tiers est une décision de direction |
| Document JSON et « époques » | Tables et transactions PostgreSQL | Capacité, simplicité, sauvegardes standard |
| Recomptage par insertion | Compteur transactionnel | La panne constatée |
| Plafonds 30 / 100 / 3 du pilote | Plafonds configurables (défaut 1 000 profils, 100 000 missions) | Le pilote de décembre choisit ses limites |
| Date de fin de conservation dans le code | Date de fin de conservation par campagne | Réutilisable pour d'autres périodes ; la durée reste à valider |
| Noms anglais dans le code | Noms métier en français | Règle du dépôt |

**Non repris dans les premiers lots** (annoncé, pas oublié) : plan d'action, budget et
opérations, partenariats (suivi des demandes), identité visuelle et studio, documents et modèles,
calendrier commun, clôture, demandes de modification, brouillons conservés, journal des problèmes,
répertoire des journées mondiales, sauvegarde ZIP et purge, hors ligne. Le simulateur national
reste gelé : sa méthode n'est pas validée.

**Jamais repris** : tout champ ou événement qui ferait entrer une donnée de santé nominative.

## 7. Correspondances

| Existant | Reconstruction |
|---|---|
| `owner`, `director`, `volunteer_manager`, `volunteer`, `partner` | `proprietaire`, `direction`, `responsable_benevoles`, `benevole`, `partenaire` |
| `app_members`, `app_membership_requests` | `membres` (+ `membres_campagnes`), `demandes_acces` |
| `campaign_workspace` (JSON) | `campagnes`, `activites`, `contenus`, `structures` |
| `coordination_profiles` | `profils` |
| `coordination_assignments`, `coordination_claims` | `affectations` (unicité bénévole / offre) |
| `digitalPlans`, offres, `digitalTargets` | `plans_digitaux`, `offres_digitales`, `objectifs_digitaux` |
| `coordination_reports` | `releves_digitaux` |
| `app_events`, `coordination_history` | `journal_audit` (socle) |
| Déclencheurs de capacité | `compteurs` |
| Variable d'environnement de l'éditeur d'annuaire | `reglages` (changement journalisé) |

## 8. Lots

| Lot | Contenu | État |
|---|---|---|
| 0 | Analyse, décisions, correspondances | Fait (ce document) |
| 1 | Service séparé, identité du compte commun, cinq rôles, demandes d'accès, habilitations | Fait (30 novembre) |
| 2 | Campagnes, activités, contenus validés, annuaire, missions | Fait (30 novembre) |
| 3 | Missions digitales, espaces bénévole et partenaire, bilan | Fait (30 novembre) |
| 4 | Interface Nuxt par rôle, parcours de bout en bout dans un navigateur | Fait (30 novembre) |
| 5 | Effacement à l'échéance, chaque nuit (demandes refusées ou sans suite après 30 jours ; missions, relevés, accès et fiches des bénévoles d'une campagne à la fin de sa conservation, avec un bilan figé) ; effacement d'une fiche à la demande | Fait (30 novembre) |
| 5 bis | Export complet d'une campagne, supports en fichiers | Fait (2 décembre, lot 66) |
| 6 | Plan d'action, budget, partenariats, livrables, clôture | Fait (1er et 2 décembre, lots 65 et 66) |
| 7 | Recherche de partenaires et de campagnes à soutenir (demande du fondateur du 15 novembre) | À faire, après le pilote |
| 8 | Hors ligne, puis montée en charge mesurée | Montée en charge : mesurée, listes paginées, essai rejouable (`services/campagnes/essais/charge`). Hors ligne : à faire |

Lots de décembre, après l'analyse du 30 novembre (« ce qui manque ») :

| Lot | Contenu | État |
|---|---|---|
| 60 | Durcissement : conflit dit clairement quand deux envois se croisent, journaux du serveur sans les valeurs envoyées, limites de débit par compte, code de secours sans SMS | Fait (1er décembre) |
| 61 à 63 | Listes paginées, page du bénévole bornée aux jours récents, plafond de missions relevé, « Mon compte » (télécharger, effacer soi-même), brouillons supprimables ; entrée en nombre : lien d'inscription par campagne, fiche préremplie, charte et majorité datées, import d'une liste, acceptation en lot | Fait (1er décembre) |
| 64 | Engagements du bénévole : formations et directs, équipe et présences, feuille de présence, attestation, signalement, avis anonyme | Fait (1er décembre) |
| 65 | Pilotage : plan d'action, risques, calendrier des publications, indicateurs par semaine, évaluation, rapport PDF | Fait (1er décembre) |
| 66 | Moyens : fichiers, budget, partenariats, export ZIP ; sauvegarde des fichiers | Fait (2 décembre) |
| 67 | Session fermée après 15 minutes sans activité, journal lu par le propriétaire, installation sur le téléphone, saisie retrouvée, recherche d'une rubrique ; second code de connexion (service Comptes), exigible de la coordination | Fait (2 décembre) |
| 68 | Essai de charge rejouable, veille hors du serveur (livrée éteinte), documentation | Fait (2 décembre) |

Restent hors de ces lots, par décision ou faute de moyen : l'ouverture à d'autres structures et
la recherche de partenaires (après le pilote), le hors ligne complet, la version audio en bambara
(enregistrement humain), les notifications et la vérification du numéro par SMS (compte SMS), les
totaux du partenaire de santé (décision du fondateur et du juriste).

La reprise des données réelles (campagnes et bénévoles du pilote de novembre) est un travail
séparé, par un circuit privé : inventaire, accords, rapprochement des comptes à la main, import en
brouillon. Rien n'est importé automatiquement.

## 9. Les trois questions au repreneur

1. **Repris, changé, non construit** : section 6.
2. **Comment prouver qu'un bénévole ou un partenaire ne reçoit que son périmètre** : par des tests
   automatiques qui se connectent sous chaque rôle et vérifient ce qui est refusé (autre campagne,
   autre bénévole, annuaire, preuves), rejoués à chaque changement par l'intégration continue ;
   puis par un essai sur de vrais téléphones, qui reste à faire.
3. **Reconstruire et restaurer sans le compte personnel du fondateur** : le dépôt, Docker Compose,
   les migrations et les sauvegardes suffisent à remonter le service ; les rôles se donnent dans
   Comptes par une commande d'administration. Restent personnels tant que le fondateur ne les
   partage pas : le serveur, le domaine, le compte de sauvegarde externe.
