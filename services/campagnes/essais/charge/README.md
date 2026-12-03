# Essai de charge de Campagnes

Répond à une question précise : l'outil tient-il **1 000 bénévoles** qui agissent pendant une
campagne de plusieurs semaines, et que se passe-t-il quand 300 d'entre eux agissent à la même
seconde ? L'essai se rejoue d'une commande, sur une base jetable, avec des données fictives.

```bash
bash services/campagnes/essais/charge/lancer.sh                # campagne de 13 jours
bash services/campagnes/essais/charge/lancer.sh huit-semaines  # campagne de 8 semaines
bash services/campagnes/essais/charge/lancer.sh comptes        # créations de compte, connexions
bash services/campagnes/essais/charge/lancer.sh limites        # limites, plusieurs processus
```

Il faut PostgreSQL sur la machine (le même que pour les tests) et l'espace de travail installé
(`uv sync`). Le lanceur crée la base `campagnes_charge` (ou `comptes_charge` ; **effacée** si
elle existe), joue les migrations et le semis, lance le service sur le port 8014 avec une clé de
signature jetable, mesure, puis arrête tout. Il refuse une base dont le nom ne contient pas
« charge ».

**Jamais sur le serveur de production** : l'essai chargerait la machine qui sert les vrais
utilisateurs. **Jamais avec de vraies données** : le semis écrit des fiches inventées.

| Fichier | Rôle |
|---|---|
| `lancer.sh` | Tout l'essai, de la base jetable aux mesures |
| `semis.sql` | 1 000 fiches et accès de bénévoles, 60 activités, 13 000 missions, 10 000 relevés |
| `huit-semaines.sql` | Porte la base à 58 000 missions et 55 000 relevés |
| `cles.py` | Paire de clés jetable : elle signe les jetons à la place du service Comptes |
| `mesure.py` | Temps de réponse et poids des écrans, puis les pointes ; sort en erreur à la moindre réponse « 5xx » |
| `limites_partagees.py` | Service Comptes sur deux processus : 260 essais de connexion simultanés depuis une adresse, exactement 200 examinés ; puis, service redémarré, l'essai suivant encore refusé ; sort en erreur sinon |
| `pointe_comptes.py` | Service Comptes : créations de compte puis connexions au même instant, depuis des adresses différentes puis depuis une seule ; sort en erreur si une seule n'aboutit pas |

## Ce qui est mesuré

1. **Les écrans, un appel à la fois** : ceux du bénévole, du pilotage et de la coordination
   (médiane et pire temps sur 15 appels, poids brut et compressé).
2. **Pointe** : 300 bénévoles ouvrent leur page et choisissent une publication au même instant.
3. **Pointe** : les 300 déclarent leur relevé au même instant.
4. **Arrivées étalées** : 300 autres bénévoles font la même chose, répartis sur 30 secondes.

## Résultats de référence

Machine d'essai de 2 cœurs et 8 Go, qui porte aussi PostgreSQL et le générateur de charge ; un
seul processus par service, comme la configuration de production actuelle. Les débits sont donc
des planchers. Non mesuré : le vrai serveur, un vrai réseau mobile, de vrais téléphones.

| Mesure | 13 jours (2 décembre 2026) | 8 semaines (2 décembre 2026) |
|---|---|---|
| Base | 12 967 missions, 9 967 relevés | 57 967 missions, 54 967 relevés, 68 Mo |
| Écrans du bénévole | 6 à 16 ms | 8 à 15 ms |
| Page « missions digitales » du bénévole | 20,6 Ko (2,5 Ko compressés) | 20,6 Ko (2,5 Ko compressés) |
| Listes de la coordination (une page) | 5 à 20 ms | 5 à 72 ms |
| Bilan, synthèse digitale | 0,09 s | 0,4 s |
| À traiter, indicateurs par semaine, journal | 4 à 12 ms | 4 à 15 ms |
| 300 choix au même instant | 300 sur 300 ; 82 requêtes/s ; attente médiane 5,2 s, la pire 7,2 s | 300 sur 300 ; 79 requêtes/s ; médiane 6,0 s, la pire 7,6 s |
| 300 relevés au même instant | 300 sur 300 ; médiane 2,6 s, la pire 5,5 s | 300 sur 300 ; médiane 2,4 s, la pire 4,5 s |
| 300 arrivées étalées sur 30 secondes | médiane 34 ms, la pire 63 ms | médiane 36 ms, la pire 101 ms |
| Mémoire du service, en pointe | 175 Mo | 196 Mo |

À lire ainsi : en usage normal, tout répond en moins d'une demi-seconde, même après huit
semaines ; quand 300 personnes agissent à la même seconde, personne n'est refusé, mais chacun
attend quelques secondes (un seul processus sert tout le monde). La page du bénévole ne grossit
plus avec la durée de la campagne (elle pesait 105 Ko au bout de huit semaines avant le
1er décembre).

Les premières mesures (30 novembre 2026, avant les lots de décembre) sont dans l'analyse du
projet ; elles donnaient les mêmes ordres de grandeur.

## Le service Comptes

La création de compte et la connexion sont lentes exprès : le calcul du mot de passe (Argon2)
coûte du temps et de la mémoire à chaque essai, pour qui voudrait les deviner en masse.

| Mesure (2 décembre 2026) | Résultat |
|---|---|
| 150 créations de compte au même instant, une adresse chacune | 150 sur 150 ; 8 par seconde ; attente médiane 9,9 s, la pire 18,5 s |
| 150 connexions au même instant, une adresse chacune | 150 sur 150 ; attente médiane 9,3 s, la pire 17,3 s |
| Les mêmes depuis une seule adresse (salle, Wi-Fi commun) | 150 sur 150 créations, 150 sur 150 connexions (le 30 novembre, avant le relèvement des limites par adresse : 30 créations et 90 connexions refusées) ; de nouveau 150 sur 150 le 3 décembre, avec les limites resserrées et gardées dans la base |
| Mémoire du service, en pointe | 529 Mo (au repos : 95 Mo, mesurés le 30 novembre) |

À retenir pour le serveur : une salle entière peut créer ses comptes en même temps, mais chacun
attend jusqu'à une vingtaine de secondes ; prévoir environ 4 Go de mémoire pour l'ensemble des
services (estimation tirée de cette pointe et du nombre de services). Étaler les inscriptions
sur quelques minutes suffit à faire disparaître l'attente.

## Limites de débit sur plusieurs processus

`lancer.sh limites` lance Comptes avec deux processus (`CHARGE_PROCESSUS`), envoie depuis une
même adresse 260 essais de connexion au même instant sur des comptes inconnus, redémarre le
service, puis envoie un essai de plus.

| Mesure (3 décembre 2026, machine d'essai de 4 cœurs) | Résultat |
|---|---|
| 260 essais simultanés, deux processus | 200 examinés (401), 60 refusés par la limite (429), en 10 s |
| Le même essai avec l'ancien code (limites dans chaque processus) | 249 examinés, 11 refusés : la limite ne tenait pas |
| Un essai de plus après le redémarrage | Refusé (429) |
