# Formation : pilote étudiants

Décision D54. But du pilote : une seule promotion, quelques semaines, pour savoir si les étudiants
reviennent s'entraîner.

## Comment ça marche

1. La gestion (`formation:admin`) crée la promotion et donne son code à la classe.
2. L'étudiant ouvre un compte Yasal, entre le code et choisit un pseudonyme. La gestion compare
   son nom à la liste de la classe et l'accepte : il reçoit un matricule et voit le lien du groupe
   Telegram.
3. La gestion écrit une série. Le professionnel de santé (`formation:relecteur`) lit chaque question
   et sa réponse, puis valide. La gestion publie ; les étudiants reliés au bot sont prévenus.
4. Les étudiants font l'exercice ou le quiz. À la fermeture du quiz : correction et classement.

## Le reste de l'espace

- **Exposés** : planifiés par la gestion, avec leurs orateurs ; notés sur 20 après la séance. La
  promotion voit le programme, seuls les orateurs voient la note.
- **Questions des étudiants** : la gestion retient ou refuse. Retenue, la question entre dans un
  brouillon, dont la relecture est alors à refaire.
- **Grand exercice du mois** : une case dans l'éditeur ; la série est mise en avant et annoncée.
- **Progression** : la sienne pour l'étudiant, celle de la promotion pour la gestion (CSV).
- **Tableau de questions** (CSV) : modèle dans l'éditeur ; une ligne incomplète est signalée.
- **Copie** d'une série vers une autre promotion : un brouillon, à relire de nouveau.
- **Équipe** (`/equipe/membres`) : la gestion donne les deux rôles, par Comptes ; personne ne change
  les siens. Le premier rôle se donne en ligne de commande.

## Pack examen et abonnement école

Décision D56. Les prix proposés (5 000 et 2 000 FCFA) sont à tester ; tout se change à l'écran.

**Un pack** (`/equipe`, « Nouveau pack ») se vend à chaque étudiant.
1. La gestion le crée, y écrit ses examens blancs et ses exercices, les fait relire et les publie.
   Une série cochée « Extrait gratuit » s'ouvre avant le paiement.
2. Elle écrit « Comment payer », puis met le pack en vente : il paraît sur `/packs`.
3. L'étudiant fait sa demande et paie hors du site. L'argent arrivé, la gestion note le paiement avec
   sa référence : l'accès s'ouvre pour la durée du pack. Payer de nouveau prolonge.
4. Le bot prévient à l'ouverture, puis sept jours avant la fin.

**Un abonnement** (`/equipe/abonnements`) se vend à une école : nombre de places, prix par étudiant,
dernier jour. On y rattache des classes ; les places se comptent sur l'ensemble. Le code remis à la
personne désignée par l'école ne sert qu'une fois ; elle voit ses classes sur `/ecole`.

**Examen blanc** : toute la copie, une durée. Sans date de fermeture, chacun le passe quand il veut et
peut le refaire (la meilleure note reste). Avec une fermeture, un seul essai, correction pour tous à
la fin.

**Révision** : les questions des exercices ouverts, des quiz fermés et des examens rendus.

Pas encore là : le paiement en ligne (il faut un compte chez un agrégateur mobile money).

## Règles tenues par le serveur

- **Le temps** : une question n'est servie qu'une fois ; recharger la page ne redonne pas de temps.
  Une réponse est encore acceptée `FORMATION_GRACE_SECONDES` (3) après la limite, pour le réseau.
- **Pas de fuite** : ni les bonnes réponses, ni le score d'un quiz ouvert ne sortent de l'API.
- **Une promotion ne voit pas l'autre** : ses séries et son classement répondent « introuvable ».
- **Accès payé** : `acces.est_ouvert` est la seule règle (inscription acceptée, pack non expiré,
  abonnement en cours). Un pack ne s'ouvre pas sans paiement noté, même « offert ».
- **Révision** : une question n'y entre que si l'étudiant a déjà droit à sa correction.
- **Relecture** : obligatoire, en propre, et perdue dès qu'une question change.
- **Données** : aucune donnée de santé. L'étudiant télécharge et efface les siennes dans son compte.
  Un paiement reste dans la comptabilité, sans lien avec la personne.

Ce que le pilote n'empêche pas : deux étudiants côte à côte qui se parlent. Le classement sert à
motiver, pas à délivrer un diplôme.

## Mettre en route

Voir « Lancer en local » dans le README. Les rôles se donnent en ligne de commande :

```bash
uv run python -m comptes.outils attribuer-role --telephone "76…" --role formation:admin
uv run python -m comptes.outils attribuer-role --telephone "76…" --role formation:relecteur
```

Annonces Telegram : `FORMATION_URL_COMPTES`, `FORMATION_CLE_SERVICES` (la même clé que
`COMPTES_CLE_SERVICES`) et `FORMATION_URL_PUBLIQUE`. Vides, rien n'est envoyé.

Rappels : `uv run python -m formation.rappels`, à laisser tourner à côté de l'API (ouverture,
fermeture proche, correction, exposé du lendemain ; chacun une seule fois). Réglage
`FORMATION_RAPPEL_FERMETURE_HEURES` (3).

Dans Telegram : `COMPTES_TELEGRAM_MINI_APP_FORMATION=https://formation.<domaine>/telegram` ajoute au
bot la commande `/etudiants`. Vide, le bot ne change pas. Voir [telegram.md](telegram.md).

## Avant l'ouverture au public

- [x] Installation (`infra/`) : site, base, sauvegarde, rappels, bot. Une fois la branche fusionnée, la
  prochaine mise à jour du serveur met Formation en ligne avec le reste.
- [ ] Essai avec le vrai bot : seules des données signées comme les siennes ont été essayées.
- [x] Supprimer son compte Yasal depuis Bibou ou Campagnes efface aussi les données de Formation.
- [ ] La notice (`web/formation/app/pages/confidentialite.vue`) : la faire relire, et y ajouter le
  responsable du traitement, son contact et la durée de conservation.
- [ ] Avant de vendre un pack : assez de questions relues, le numéro où payer, et les conditions de
  vente (remboursement, durée).
- [ ] Une école, un professionnel de santé relecteur et les premières questions.
