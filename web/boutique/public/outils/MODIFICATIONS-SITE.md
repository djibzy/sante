# Modifications du site dans les outils livrés

À refaire après chaque mise à jour des outils, sauf si la nouvelle version les contient déjà. Le
fichier touché ne correspond plus à sa ligne de `MANIFESTE.txt` : c'est attendu.

Mise à jour 1.1 (dix modèles de blouses) : elle ne touche pas `mockups/app.js`, rien n'était à refaire.

## `mockups/app.js`, fonction `modeles()` (version 1.0, 29 décembre 2026)

- **Raison** : « nullnull » s'affichait sous la liste des modèles de blouse. `replaceChildren` écrit
  « null » pour chaque élément vide, quand la blouse classique est choisie.
- **Code** : les éléments passent dans un tableau dont on retire les vides.

```js
// avant
z.replaceChildren(a, b, i ? c : null, i ? d : null);
// après
z.replaceChildren(...[a, b, i ? c : null, i ? d : null].filter(Boolean));
```

## `mockups/app.js`, fonctions `modeles()` et `resume()` (version 1.0, 29 décembre 2026)

- **Raison** : le bloc « Commande » (quantité, « Mettre au panier ») ne se montrait que pour la blouse
  réaliste. Une tasse, une gourde ou un sac dessinés ne pouvaient pas se commander.
- **Code** : le bloc se montre et se remplit pour chaque article ; le résumé porte le nom de l'article.

```js
// avant, dans modeles()
$('blocMod').hidden = $('blocCom').hidden = !p.photo; if (!p.photo) return;
// après
$('blocMod').hidden = !p.photo; $('blocCom').hidden = false; commande(); if (!p.photo) return;

// avant, dans resume()
`Modèle : ${m ? …
// après
`Modèle : ${!prod().photo ? prod().nom : m ? …
```
