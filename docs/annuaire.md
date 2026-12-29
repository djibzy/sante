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
- **Recherche** : les mots tapés ne sont pas gardés. Un besoin choisi (« Maternité, Commune IV ») est
  compté par jour, avec la réponse trouvée ou non ; rien ne dit qui, ni depuis quel appareil.

## Ce que comprend la recherche

- Un mot de besoin (« dentiste », « dépistage VIH »), une commune (« commune 4 »), la nuit ou la garde
  (« pharmacie de garde »). La nuit se lit dans les horaires ; le tour de garde des pharmacies change
  chaque semaine et n'est pas dans l'annuaire : la page le dit et invite à appeler.
- « Près de moi » trie du plus proche au plus loin. Le calcul se fait dans le téléphone : la position
  n'est jamais envoyée.
- Une pause de midi et les jours fériés comptent dans « ouvert maintenant ». Les fêtes à date fixe sont
  dans `annuaire/feries.py` ; celles qui changent se saisissent dans « Fêtes et voix ».

## La carte et l'itinéraire

**Éteinte par défaut**, à la demande du fondateur (29 décembre 2026) : le public garde l'annuaire d'avant, sans
bouton « Carte », ni plan, ni itinéraire dans la liste. Pour l'allumer : `CARTE_ANNUAIRE=true` dans
`infra/.env`, puis `sudo bash infra/installer.sh`. L'équipe place ses centres dans les deux cas.

- **Carte** (`/?vue=carte`) : le même résultat que la liste, avec les mêmes filtres. Des centres trop
  proches se regroupent sous un nombre ; toucher un repère montre le centre, « Itinéraire » et « Appeler ».
- **Itinéraire**, dans la liste, sur la carte et sur la fiche : un lien vers Google Maps, qui s'ouvre
  dans l'application si elle est installée. Ni clé, ni compte, ni frais. Seule la place du centre est
  dans le lien ; c'est Maps, chez la personne, qui connaît son départ.
- **Le fond de carte est chez nous** (`web/annuaire/public/carte`, 1,5 Mo pour Bamako) : aucun autre
  serveur ne sait quel endroit est regardé. Le parcours de contrôle échoue si une page demande quelque
  chose ailleurs. Il se refait une ou deux fois par an avec `web/annuaire/outils/carte.py`. Les rues
  viennent d'OpenStreetMap (licence ODbL) : la mention « © OpenStreetMap » reste sur la carte.
- **Placer un centre**, trois façons pour l'équipe : « Je suis devant », toucher la carte, ou coller un
  lien Google Maps. Une position hors de Bamako est refusée, comme deux nombres inversés dans un fichier.
- Un centre sans position reste dans la liste, et l'équipe lit « pas encore sur la carte ».
- Une autre ville : élargir l'emprise dans `referentiel.py`, `utils/carte.ts` et `outils/carte.py`,
  puis refaire le fond.

## Quand l'annuaire s'ouvre partout

L'accueil, le bot et le bas des sites montrent « Trouver un soin » quand **chaque commune a au moins
trois centres en ligne** (`ANNUAIRE_CENTRES_PAR_COMMUNE`). Rien à régler : chaque site le demande à
l'annuaire toutes les dix minutes.

## Outils de l'équipe

- **Importer une liste** (Excel ou CSV) : le modèle se télécharge à l'écran. Chaque ligne devient un
  brouillon, à appeler et à vérifier ; un centre déjà connu est laissé de côté.
- **Historique** d'une fiche : qui a changé quoi, et quand.
- **Alerte par le bot** quand le public signale une erreur, aux membres reliés à Telegram.
- **Affichette** : la fiche à imprimer, avec un code à scanner, à coller dans le centre.
- **Visites** : portes ouvertes sur l'accueil, besoins cherchés, besoins restés sans réponse.
- **Fêtes et voix** : jours fériés, et le nom de chaque besoin dit en bambara (MP3, M4A ou OGG, 1 Mo).
- Une personne qui supprime son compte quitte l'équipe aussitôt : Comptes prévient l'annuaire
  (`/interne/v1/comptes/{id}`, réseau interne seulement).

## Communes

La loi n° 2023-005 parle de sept arrondissements à Bamako ; les gens disent encore « Commune IV ». La
fiche garde la commune et le quartier. La liste est dans `annuaire/referentiel.py`.

## Le guide des symptômes

`/symptomes` aide à savoir quel soin chercher. Il est éteint par défaut : [symptomes.md](symptomes.md).
