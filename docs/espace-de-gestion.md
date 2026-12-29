# Espace de gestion

`https://<domaine>/gestion` (page `web/accueil/app/pages/gestion.vue`) : la direction y voit ce qui
attend son accord, ce qui est à vérifier, les brouillons à finir, les tâches, et décide de ce que
chacun met en ligne seul. Un membre de l'équipe y trouve ses tâches et la réponse à ses demandes.

## Qui est la direction

Le rôle `admin`, en propre. Sur le serveur, pour un compte déjà créé sur le site :

```bash
sudo bash infra/installer.sh --direction "76 12 34 56"
```

Puis se déconnecter et se reconnecter. `--equipe` donne les rôles des outils, sans celui-ci.
Campagnes suit son propre rôle : ses missions sont approuvées par `campagnes:proprietaire`
(`--direction` le donne aussi).

## Ce qui attend l'accord

| Droit | Ce qui est gardé jusqu'à l'accord |
|---|---|
| `annuaire:fiche` | une fiche vérifiée, première mise en ligne ou nouvelle vérification |
| `professionnels:annonce` | publier une annonce, corriger une annonce en ligne, la mettre en avant |
| `formation:serie` | publier un exercice, un quiz ou un examen déjà relu |
| `formation:fiche` | publier une fiche de cours déjà relue |
| `campagnes:mission` | publier une mission pour les bénévoles, valider son texte |

Sans le droit, l'API garde le geste dans `demandes_publication` et répond 403 `accord_demande` ; rien
ne change en ligne, pas même une correction. À l'accord, la route d'origine est rejouée au nom de
l'auteur, avec toutes ses règles. Si le contenu a changé depuis la lecture, l'accord est refusé et la
page se recharge. Un renvoi demande un motif, que l'auteur lit.

**Par défaut, tout attend.** L'équipe déjà en place à la mise à jour garde ce qu'elle publiait dans
l'Annuaire, Professionnels et Formation : décocher ses droits dans l'onglet « Équipe » pour que son
travail attende. La direction de Campagnes attend dès la mise à jour. Un changement vaut au prochain
jeton, un quart d'heure au plus. Au besoin, en ligne de commande (la liste remplace la précédente) :

```bash
docker compose exec comptes python -m comptes.outils autoriser-publication \
  --telephone "76 12 34 56" --genre annuaire:fiche
```

**Pas encore couverts :** Bibou, le marché, les prestations ; dans Campagnes, les événements, les images
de la page d'accueil et les rapports publics. Retirer un contenu ne demande pas d'accord.

## Voir comme

L'onglet « Voir comme » ouvre la [simulation](simulation.md) ; le responsable d'un seul outil la trouve
sous ses tâches.

## Rappels

« Rappeler » écrit par le bot Telegram si la personne y est reliée ; sinon la page prépare un message
WhatsApp, que la direction envoie elle-même. Une nouvelle demande prévient la direction par le bot.

## Ajouter un geste

`GENRES` dans `socle/publication.py`, un `Geste` dans `<service>/accords.py`, puis
`ACCORDS.exiger(...)` dans la route, une fois la saisie vérifiée et avant de rien changer.
