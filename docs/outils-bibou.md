# Outils de création de Bibou

Des pages statiques, livrées à part et servies telles quelles par la boutique, dans
`web/boutique/public/outils/` : `papeterie/` (documents à son en-tête) et `mockups/` (son nom et
son logo sur les blouses et les objets). Le troisième outil livré, `carnet/` (carnet « La relève »),
n'est pas dans le dépôt tant qu'un soignant n'a pas relu son contenu médical.

- **Liens** : `LienOutil.vue`, montré seulement si `OUTILS_OUVERTS=true` dans `infra/.env`. À
  laisser vide tant que le panier n'est pas relié : une commande passée dans l'outil reste dans le
  navigateur du client. Les adresses directes, elles, répondent toujours.
- **Produit vers document** : la table de `app/utils/outils.ts`.
- **Hors ligne** : `/outils/` est exclu du service worker (`nuxt.config.ts`, `sw/modele.js`).
- **Ne pas modifier** `papeterie/`, `mockups/` ni `pont.js` : une mise à jour les remplace. Une
  correction inévitable se note dans `public/outils/MODIFICATIONS-SITE.md`, pour la refaire.
  `reglages.js` appartient au site ; il porte aussi ce que le site change, comme la case
  « Numéro vérifié par l'équipe », cachée aux clients.
- **Vérifier les fichiers** : dans `public/outils/`, `sha256sum --ignore-missing -c MANIFESTE.txt`
  (la liste compte aussi les fichiers du carnet, absents ici). Seul `mockups/app.js` diffère.
