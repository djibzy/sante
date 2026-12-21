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

## Règles tenues par le serveur

- **Le temps** : une question n'est servie qu'une fois ; recharger la page ne redonne pas de temps.
  Une réponse est encore acceptée `FORMATION_GRACE_SECONDES` (3) après la limite, pour le réseau.
- **Pas de fuite** : ni les bonnes réponses, ni le score d'un quiz ouvert ne sortent de l'API.
- **Une promotion ne voit pas l'autre** : ses séries et son classement répondent « introuvable ».
- **Relecture** : obligatoire, en propre, et perdue dès qu'une question change.
- **Données** : aucune donnée de santé. L'étudiant télécharge et efface les siennes dans son compte.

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

## Avant l'ouverture au public

- [ ] Mise en ligne : `infra/` (Docker Compose, Caddy, base, sauvegarde) ne connaît pas encore Formation.
- [ ] Suppression du compte Yasal depuis Bibou ou Campagnes : elle n'efface pas encore les données de
  Formation (l'étudiant peut le faire dans Formation, écran « Compte »).
- [ ] La notice (`web/formation/app/pages/confidentialite.vue`) : la faire relire, et y ajouter le
  responsable du traitement, son contact et la durée de conservation.
- [ ] Une école, un professionnel de santé relecteur et les premières questions.
