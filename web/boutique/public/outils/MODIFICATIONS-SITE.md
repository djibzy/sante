# Modifications du site dans les outils livrés

À refaire après chaque mise à jour des outils, sauf si la nouvelle version les contient déjà. Le
fichier touché ne correspond plus à sa ligne de `MANIFESTE.txt` : c'est attendu.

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
