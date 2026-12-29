# Voir comme un autre utilisateur (simulation)

Un gestionnaire ouvre un outil comme un client, un vendeur, un bénévole, un étudiant… Il voit les
mêmes écrans et essaie les mêmes actions jusqu'au bout. Les personnes et les chiffres sont inventés,
et rien ne sort : ni commande, ni inscription, ni message, ni total.

## S'en servir

1. Ouvrir l'adresse principale du domaine, page `/simulation` (lien « Voir comme un autre
   utilisateur » au bas de chaque site, une fois connecté).
2. Choisir un personnage. Son site s'ouvre dans un nouvel onglet, avec un bandeau violet
   « Simulation » et un cadre autour de la page.
3. Dans le bandeau : changer de personnage, « Recommencer » pour remettre les exemples de cet outil,
   « Quitter ».

Les exemples sont partagés entre les gestionnaires et refaits chaque jour, au premier usage. Une
commande passée comme acheteur se retrouve chez le vendeur de la simulation.

## Qui y a droit

Le rôle `admin` pour tous les outils ; le gestionnaire d'un outil (`marche:admin`,
`campagnes:proprietaire`…) pour le sien. Le service Comptes relit le rôle dans sa base à chaque
ouverture, applique la règle du second code et écrit `simulation.ouverte` dans son journal.

## Comment les vraies données sont protégées

- `POST /api/v1/auth/simulation` donne un jeton de 15 minutes, au nom du personnage, avec une audience
  à part (`sante-simulation`) : toutes les vraies routes le refusent.
- Dans chaque service, `socle.simulation.Aiguillage` envoie les requêtes qui portent ce jeton à une
  seconde instance de la même application. Son `search_path` ne contient que le schéma `simulation` :
  une table absente est une erreur, jamais une lecture dans `public`.
- Ses réglages sont coupés par leur nom : toute adresse `url_…` est vide, tout `SecretStr` aussi, les
  SMS vont au journal, les fichiers dans un sous-dossier. Les tâches de fond ne lisent que `public`.
- Dans le navigateur, `useSimulation` remplace `fetch` pour l'onglet. Sans jeton de simulation, rien
  ne part. Le panier et les brouillons vivent dans la mémoire de l'onglet. Les liens WhatsApp,
  Telegram, téléphone et SMS sont retenus ; un lien vers un autre site s'ouvre à part.

## Ajouter un personnage, un exemple, un outil

- Personnage : une ligne dans `socle/src/socle/personnages.py` (un nom vide : sans compte).
- Exemple : la fonction `remplir` de `services/<service>/src/<service>/simulation.py`, par la base
  (`graine.session()`) ou par l'API au nom d'un personnage (`graine.appeler`). Des noms qui se voient
  inventés, des numéros de `numero_fictif`.
- Outil : `avec_simulation` dans la fabrique du service, `outil` dans le `nuxt.config.ts` du site.
- Test : `services/<service>/tests/test_simulation.py` ouvre au moins un écran par personnage et
  vérifie que les vraies tables n'ont pas bougé.

## Limites

- Le bot Telegram n'est pas simulé ici : il a son propre mode d'essai (`comptes.essai`).
- « Mon compte » (mot de passe, second code, numéro) ne se change pas dans la simulation.
- Dans Bibou, les outils de dessin (papeterie, mockups) gardent la simulation : `outils/reglages.js`
  met leur mémoire dans l'onglet et affiche le bandeau. Le mode aperçu du vrai compte n'y entre pas.
  Une photo importée par Excel ou un message vocal enregistré dans la simulation y reste, mais ne
  s'affiche pas.
- Ce que l'on publie dans la simulation y reste : publier pour de vrai se fait avec son propre compte.
