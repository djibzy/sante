# Outils de création de Bibou

Des pages statiques, livrées à part et servies telles quelles par la boutique, dans
`web/boutique/public/outils/` : `papeterie/` (documents à son en-tête) et `mockups/` (son nom et
son logo sur les blouses et les objets). Le troisième outil livré, `carnet/` (carnet « La relève »),
n'est pas dans le dépôt tant qu'un soignant n'a pas relu son contenu médical.

- **Liens** : la fiche d'un article en ligne montre toujours « Personnaliser ». Les liens généraux
  (`LienOutil.vue` : rayons, services, broderie) se montrent à tous si `OUTILS_OUVERTS=true` dans
  `infra/.env`, et toujours au propriétaire en mode aperçu.
- **Article et modèle** : `Produit.modeles_outil` (`papeterie:visite`, `papeterie:registre:caisse`,
  `mockups:tasse`, `mockups:photo:4`), réglé dans la fiche de gestion. Le plus précis gagne ; s'il est
  caché, rien ne se vend à sa place.
- **Hors ligne** : `/outils/` est exclu du service worker (`nuxt.config.ts`, `sw/modele.js`).
- **Ne pas modifier** `papeterie/`, `mockups/` ni `pont.js` : une mise à jour les remplace. Une
  correction inévitable se note dans `public/outils/MODIFICATIONS-SITE.md`, pour la refaire.
  `reglages.js` appartient au site ; il porte aussi ce que le site change, comme la case
  « Numéro vérifié par l'équipe », cachée aux clients.
- **Vérifier les fichiers** : dans `public/outils/`, `sha256sum --ignore-missing -c MANIFESTE.txt`
  (la liste compte aussi les fichiers du carnet, absents ici). Seul `mockups/app.js` diffère.

## Du dessin à la commande

1. `pont.js` garde la création dans le navigateur, puis ouvre `/reprise-outil`.
2. La page trouve l'article (`GET /api/v1/creations/article?modele=…`), montre le dessin en clair, le
   fil et l'écriture les plus proches, envoie le logo, puis met la ligne au panier avec `creation`.
3. `boutique.creations` refuse toute image dans le dessin et force `verifie` à faux. La commande, le
   suivi, la gestion et le partenaire lisent son résumé ; l'entretien l'efface avec la commande.
4. Un article sans prix (`prix_sur_demande`), ou un dessin que le prix ne couvre pas (deux logos, un
   texte ajouté), se demande en devis : « Prix donné avant de commencer ». L'équipe doit saisir un
   prix avant d'envoyer ce devis. Aucun prix n'est inventé.

## Les fiches du kit

Gestion, Réglages, « Papeterie, objets et blouses à personnaliser » prépare les fiches
(`articles_du_kit.py`) : cachées, sans prix, vues par le propriétaire en mode aperçu. Catalogue, état
« À publier », les met en ligne une par une. Contenu médical, facture et calendrier demandent d'abord
« Vérifié par » : le serveur et la base refusent la publication sans ce nom.

Les images (`web/boutique/public/articles/`) viennent des outils, avec des noms inventés. Les
mannequins sont des images faites par IA (D71).

`essais/creations.py` rejoue tout : publication, tasse en devis, carte de visite au panier, certificat
refusé, mode aperçu où rien ne part.
