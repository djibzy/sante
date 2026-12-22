# L'annuaire des centres de santé

Décision D66. Trouver un centre de santé à Bamako : téléphone, horaires, services, vérifiés un par un
par l'équipe. Site : `annuaire.<domaine>`. Chercher ne demande aucun compte.

## Comment ça marche

1. La gestion (`annuaire:admin`) choisit l'équipe dans « Équipe » ; chacun a d'abord un compte Yasal.
2. L'équipe ajoute un centre : la fiche reste invisible du public.
3. Elle appelle le centre ou s'y rend, corrige, et coche six points : nom, type, téléphone, lieu,
   horaires, services. La fiche paraît, avec la date et la façon dont elle a été vérifiée.
4. Après 90 jours (`ANNUAIRE_JOURS_DE_VALIDITE`), la fiche revient dans la file. Elle reste en ligne,
   avec l'invitation à appeler avant de se déplacer.
5. Une erreur signalée par le public met la fiche en tête de la file.

Objectif : 50 centres vérifiés depuis moins de trois mois au 31 mars 2027. Le premier écran de
l'équipe montre ce compte.

## Règles tenues par le serveur

- **Des centres, aucune personne** : la fiche n'a pas de champ pour un soignant. Le numéro est celui
  du centre. Les soignants attendent l'avis du juriste et de l'APDP.
- **Aucune note, aucune place payante** : la liste suit l'ordre alphabétique.
- **Aucune fiche inventée** : le dépôt ne contient aucun centre, vrai ou d'exemple. Les tests créent
  des centres fictifs et les retirent.
- **Six points ou rien** : la base refuse une fiche en ligne sans vérification. Une fiche en ligne ne
  se corrige qu'en la vérifiant de nouveau.
- **Pas de doublon** : un même nom dans une même commune est refusé, accents et majuscules compris.
- **Signaler une erreur** : cinq motifs à choisir, aucun texte libre ; aucune donnée de santé ne peut
  arriver par là. Dix signalements par heure et par connexion au plus.
- **Retirer une fiche** : la gestion seulement, avec un motif. Tout est journalisé.
- **Recherche** : rien n'est gardé de ce que les gens cherchent.

## Communes

La loi n° 2023-005 parle de sept arrondissements à Bamako ; les gens disent encore « Commune IV ». La
fiche garde la commune et le quartier. La liste est dans `annuaire/referentiel.py`.
