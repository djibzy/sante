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
- Le poids compte (voir plus bas).
- Aucune maladie annoncée, aucun médicament conseillé.

## Le poids et la malnutrition

La personne choisit, sans balance, le corps le plus proche du sien : très maigre, mince, moyen, fort, très
fort (obésité). Avant 18 ans, le choix se fait avec des mots, sans image. Il ne fait que monter le niveau :

- très maigre : « aujourd'hui » au moins ; « maintenant » avant 3 mois, ou avant 12 ans avec un signe coché,
  une très forte gêne, une fièvre, une diarrhée, des vomissements, une toux ou un essoufflement ;
- obésité : « aujourd'hui » pour un mal de tête, des vertiges, une vue qui baisse, un cœur rapide, des
  jambes gonflées ou une grande fatigue.

Les formes reconnues par l'OMS sont couvertes : maigreur et pieds gonflés, retard de croissance, carences
(paumes pâles, vue qui baisse la nuit), surpoids et obésité. Les seuils de la bande du bras (115 et 125 mm)
viennent du protocole national du Mali (2017). **Les niveaux restent une proposition**, à valider par un
soignant sur la fiche de relecture.

Sources : [OMS, malnutrition](https://www.who.int/News-Room/Fact-Sheets/Detail/Malnutrition) ;
[protocole national de prise en charge de la malnutrition aiguë, Mali, 2017](https://www.unicef.org/mali/rapports/protocole-de-prise-en-charge-intégrée-de-la-malnutrition-aiguë-au-mali-version-révisée) ;
[MSF, malnutrition aiguë sévère](https://medicalguidelines.msf.org/viewport/CG/francais/malnutrition-aigue-severe-16689430.html).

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
Chaque corpulence est la même photo, élargie ou amincie par `outils/corps.py`, qui écrit aussi
`app/utils/corps-formes.ts` : les zones à toucher suivent le corps choisi. Pour une nouvelle corpulence,
ajouter une ligne au script et à `CORPULENCES`, puis le relancer.

## Essais

```bash
cd web/annuaire && npm run essais          # les règles, pour chaque âge, sexe et grossesse
python web/annuaire/essais/symptomes.py    # le parcours dans un navigateur
```

## Pas encore là

Un mannequin 3D (un kit existe, essayé le 29 décembre 2026 : ses corps forts font des plis), les voix en bambara, les noms de médecins (l'annuaire n'a que des centres), et un assistant relié à Claude :
il enverrait des données de santé hors du Mali et attend le juriste et l'APDP.
