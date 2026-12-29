# Le guide des symptômes

Décision D82. Une personne montre où cela fait mal, répond à quelques questions, puis lit **quand**
consulter, **quel soin** chercher, et les centres de l'annuaire qui le proposent. Adresse :
`annuaire.<domaine>/symptomes`. **Éteint par défaut.**

## L'ouvrir

1. Un soignant lit la fiche de relecture (`/symptomes/relecture` sur un site d'essai, à imprimer) et la signe.
2. Un développeur reporte ses corrections dans `web/annuaire/app/utils/symptomes-contenu.ts`, puis
   remplit `RELECTURE` avec son nom, son métier et la date.
3. Avant d'ouvrir : avis du juriste et de l'APDP, appel aux numéros affichés (122 et 36061), et assez de
   centres dans l'annuaire.
4. Sur le serveur :

```bash
cd sante && git pull
sudo bash infra/installer.sh
sudo bash infra/installer.sh --ouvrir-guide
```

Un problème ? `sudo bash infra/installer.sh --fermer-guide` l'éteint en quelques secondes.

| | Site d'essai | Vrai site |
|---|---|---|
| Réglage vide | éteint | éteint |
| Allumé, pas relu | ouvert, avec un avertissement sur chaque écran | **éteint** |
| Allumé, relu | ouvert | ouvert |

Éteint, ses pages répondent « page introuvable » et aucun lien n'y mène.

## Comment il décide

Des règles écrites, sans intelligence artificielle (`app/utils/symptomes.ts`). Trois niveaux : maintenant,
aujourd'hui, dans les prochains jours. On garde toujours le plus haut.

- Les signes de danger se demandent en premier ; un seul arrête les questions et montre les secours.
- Chaque symptôme a un niveau de départ, et des signes qui le montent.
- Avant 5 ans, à partir de 65 ans et pendant une grossesse, même possible : « aujourd'hui » au moins.
- Aucune maladie annoncée, aucun médicament conseillé.

## Vie privée

Les réponses vivent dans la page ouverte. Elles n'entrent ni dans l'adresse, ni dans le stockage du
téléphone, ni dans un envoi. L'annuaire reçoit le service cherché (« dents ») et la commune, comme pour
toute recherche. `essais/symptomes.py` le vérifie en lisant tout ce que la page envoie.

## Mineurs et zones intimes

L'âge est déclaré, pas vérifié. Avant 18 ans, la zone intime ne se touche pas sur le corps ; la liste garde
une seule entrée, « Un endroit intime », sans détail, qui mène à un soignant : un enfant peut avoir un
vrai problème à cet endroit, ou avoir subi une violence. Les images sont habillées pour tous.

## Les images

`public/corps/` : la femme et l'homme de Bibou (D71), générés par IA, aucune personne réelle.

## Essais

```bash
cd web/annuaire && npm run essais          # les règles, pour chaque âge, sexe et grossesse
python web/annuaire/essais/symptomes.py    # le parcours dans un navigateur
```

## Pas encore là

Les voix en bambara, les noms de médecins (l'annuaire n'a que des centres), et un assistant relié à Claude :
il enverrait des données de santé hors du Mali et attend le juriste et l'APDP.
