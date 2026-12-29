# Professionnels de santé : diplômes vérifiés, canal privé, emplois, formations

Décisions D57, D65 (catalogue) et D78 (améliorations du guide). Deuxième temps du dossier d'architecture, après les étudiants : `services/professionnels`
(port 8006), `web/professionnels` (port 3004), base `professionnels`, adresse
`professionnels.<domaine>`.

## Comment ça marche

1. Le professionnel ouvre un compte Yasal, indique son métier et son lieu de travail, et envoie une à
   trois photos de son diplôme.
2. Un modérateur (`professionnels:moderateur`) ouvre la photo, puis valide ou refuse avec un motif.
   Le serveur refuse une validation si lui-même n'a pas ouvert chaque photo de cet envoi.
   Refusée, la personne corrige et renvoie. Validée, elle reçoit un identifiant (`YP-26-0001`).
3. Son espace s'ouvre : offres d'emploi, formations continues, canal privé, lien du groupe Telegram.
4. Elle peut proposer une annonce ; la gestion (`professionnels:admin`) la relit et la publie. Les
   professionnels du métier visé qui l'ont demandé sont prévenus par le bot.

Un modérateur peut suspendre un accès, puis le rétablir. Il traite les messages signalés du canal.

## La vie d'un membre

- **Carte professionnelle** : nom, métier, identifiant et code à scanner. Le code ouvre `/verifier`, où
  toute personne peut demander si un identifiant et un nom vont ensemble (`POST /api/v1/verification`).
  La réponse est « oui » et le métier, ou un même « non » pour un numéro inconnu, un autre nom ou un accès
  suspendu. Dans le lien, le nom est après le « # » : il n'arrive dans aucun journal de serveur.
- **Nouveau diplôme** : un membre qui change de métier ou de nom l'envoie depuis sa fiche. Son espace
  reste ouvert ; la fiche ne change qu'une fois le diplôme validé.
- **Je cherche un poste** : un accord à part, retiré d'un geste, qui s'éteint après 90 jours. La gestion
  voit la liste (« Membres ») ; elle appelle la personne avant de la nommer à un employeur.
- **Annonces** : les garder, être rappelé trois jours avant la date limite, corriger puis renvoyer une
  annonce refusée.
- **Canal** : des discussions avec réponses et sujet, rangées par métier, avec une recherche. Un salon
  de métier range, il ne cache rien : tout membre vérifié peut le lire. Pas de photo : celle d'une plaie
  est une donnée de santé, interdite ici.

## Les groupes anonymes

`/groupes` : des professionnels vérifiés s'entraident sans se nommer. Le canal, lui, reste sous son nom.
Aucun groupe n'existe à l'installation : un modérateur ouvre le premier dans « Équipe », « Groupes ». Un
membre peut en proposer un.

- **Un numéro, pas un nom.** « Membre 2 » vaut dans une seule discussion : on ne suit personne d'une
  discussion à l'autre. Le métier ne se montre que si la personne le veut et si cinq membres au moins
  l'exercent.
- **Aucun patient.** On pose une question générale, on ne raconte pas un cas. Chaque message demande de
  le confirmer ; le serveur refuse un téléphone, une adresse e-mail, une date précise ou « Mme X ». Ce
  filtre attrape un oubli, pas toute allusion.
- **Signaler.** « Il parle d'un patient » cache le message tout de suite ; un autre motif, au troisième
  signalement. Un modérateur le garde ou le retire. Il ne voit ni l'auteur, ni qui signale.
- **Exclure.** Depuis un message, pour 7 jours, 30 jours ou sans fin. L'auteur lit le motif et ne peut
  plus écrire ; le modérateur n'apprend pas qui il est. Un modérateur ne décide pas de son propre message.
- Une discussion s'efface un an après sa dernière réponse. « Effacer mes données » retire aussi ses
  messages anonymes ; les réponses des autres restent, et une exclusion en cours aussi.

**Ce que cela garantit.** Aucun écran et aucune ligne du journal ne relie un nom à un message.
La base garde une empreinte du compte (`professionnels.anonymat`), calculée avec une clé tirée de
`PROFESSIONNELS_CLE_DIPLOMES`, hors de la base : une sauvegarde volée, sans `infra/.env`, ne nomme
personne. Les réponses ne donnent pas d'alerte Telegram : elle dirait à Comptes qui suit quoi.

**Ce que cela ne garantit pas.** Les messages ne sont pas chiffrés de bout en bout : ils se lisent dans la
base. Qui administre le serveur a la clé et la base, et peut retrouver un auteur ; les journaux
techniques gardent aussi l'adresse IP et l'heure de chaque appel. Un style, un détail ou un petit nombre
de membres suffit parfois à reconnaître quelqu'un. Un écran se photographie. Changer la clé des diplômes
coupe le lien : les anciennes exclusions tombent et chacun perd la main sur ses anciens messages.

## L'équipe

- Chaque onglet montre ce qui attend. Les modérateurs reçoivent un message Telegram pour une nouvelle
  demande et un message signalé, la gestion pour une annonce proposée. Aucun nom dans ces messages.
- « Membres » donne les nombres par métier et par ville, et les emplois pourvus.
- Le journal remonte au-delà des 200 dernières lignes et précise chaque décision.
- La règle de vérification s'écrit dans « Réglages » et s'affiche à côté de chaque diplôme.
- L'écran « Équipe » lit les rôles dans Comptes (`GET /interne/v1/roles`) : un rôle donné en ligne de
  commande y paraît aussi.

## Les employeurs

`/employeurs` : une clinique ou une pharmacie dépose une offre avec un simple compte, sans diplôme. Elle
la suit, la corrige et la ferme. La gestion relit tout. **Fermé à l'installation** : à ouvrir dans
« Réglages » quand le juriste a confirmé que relayer des offres d'emploi est permis.

## Le catalogue public des formations

`/formations`, sans compte (décision D65). Une formation y entre si la gestion l'a publiée et si la
case « catalogue public » est cochée ; elle a alors un thème, une ville ou « en ligne », et un début.
Les annonces écrites avant le catalogue restent entre membres : leur contact n'était pas donné pour
être public. Un emploi n'y entre jamais. Le nom de la personne qui propose n'est pas montré.

| État | Quand |
| --- | --- |
| Bientôt | la case « inscriptions pas encore ouvertes » est cochée |
| Ouvert | on peut répondre, jusqu'à la date limite comprise |
| Inscriptions closes | date limite passée, ou formation marquée complète, avant le début |
| En cours | du début à la fin (un seul jour si la fin est vide) |
| Terminé | après la fin ; la formation reste un an dans le catalogue |

L'état se calcule à la lecture (`professionnels.routes.catalogue`), rien n'est à changer à la main,
sauf pour ouvrir les inscriptions. Les filtres (état, mois, thème, métier, ville, prix) sont dans
l'adresse, qui se partage. Aucun paiement ici. Le bouton « Proposer une formation » attend l'ouverture des demandes.

**S'inscrire ici** : si l'organisateur coche la case, la fiche porte un court formulaire (nom, numéro, un
mot), sans compte. Lui et la gestion lisent la liste ; elle est effacée 60 jours après la formation.

**Mise en avant** : la gestion place une formation publique en tête jusqu'à une date, avec la mention
« Annonce payée ». L'argent se règle hors du site. Jamais un emploi, jamais une place pour un membre.

## La photo du diplôme

- Réencodée à l'arrivée (JPEG, sans les données cachées de l'appareil, 2 200 pixels au plus), puis
  chiffrée (AES-256-GCM) dans la base. La clé `PROFESSIONNELS_CLE_DIPLOMES` est hors de la base.
- Aucune adresse publique : seul un modérateur désigné la reçoit, par l'API, sans copie en cache. Ni
  la gestion, ni l'administrateur général ne la voient.
- Chaque ouverture est notée au journal, avant l'envoi de l'image. La personne la voit dans ses
  données.
- Effacée 30 jours après la décision. Une demande refusée et sans suite part après 90 jours, les
  adresses IP du journal après un an (`python -m professionnels.entretien`, chaque nuit).
- Personne ne décide de sa propre demande.

## Ce que le système n'empêche pas

- Une photo ne prouve pas un diplôme : en cas de doute, appeler l'école ou l'Ordre.
- Un modérateur peut photographier son écran : le journal dit qui a ouvert quoi, pas plus.
- Un lien de groupe Telegram se recopie : le créer avec « Demander l'approbation d'un
  administrateur ». Un accès suspendu sur le site se retire à la main dans Telegram.

## Mettre en route

```bash
uv run python -m comptes.outils attribuer-role --telephone "76…" --role professionnels:admin
uv run python -m comptes.outils attribuer-role --telephone "76…" --role professionnels:moderateur
```

Sur le serveur, `installer.sh --equipe` donne la gestion ; elle désigne ensuite les modérateurs à
l'écran (« Équipe »). Messages Telegram : `PROFESSIONNELS_URL_COMPTES`, `PROFESSIONNELS_CLE_SERVICES`
(la même clé que `COMPTES_CLE_SERVICES`) et `PROFESSIONNELS_URL_PUBLIQUE`. Vides, rien n'est envoyé.

La réponse à une demande de vérification part aussi par SMS à qui n'a pas relié Telegram, si le relais SMS
de Comptes est ouvert (`SMS_RELAIS=true`, `docs/telegram.md`) : un SMS se paie, il est fermé par défaut.
Les autres messages restent sur Telegram. Les rappels partent avec l'entretien, au lancement du conteneur
puis toutes les 24 heures : le lancer dans la journée évite un rappel de nuit.

## Avant de recevoir le premier vrai diplôme

Les demandes sont **fermées** à l'installation. La gestion les ouvre dans « Réglages », une fois le
responsable des données et son contact renseignés.

- [ ] Faire confirmer par un juriste la collecte de diplômes et la notice
  (`web/professionnels/app/pages/confidentialite.vue`), et faire la déclaration à l'APDP
  (loi n° 2013-015).
- [ ] Faire confirmer par le juriste que relayer des offres d'emploi est permis sans autorisation, puis
  ouvrir le dépôt aux employeurs.
- [ ] Écrire la règle de vérification dans « Réglages » (un modèle est proposé, à adapter).
- [ ] Faire relire par le juriste les groupes anonymes (qui répond d'un message, réponse à une
  réquisition) avant d'en ouvrir un.
- [ ] Désigner au moins deux modérateurs, professionnels de santé, et les engager à la discrétion.
- [ ] Exiger le second code de l'équipe (`installer.sh --exiger-second-code`).
- [ ] Créer l'enregistrement `professionnels` chez le vendeur du nom de domaine, puis mettre à jour.
- [ ] Créer le groupe Telegram et trouver les premières annonces.

## Prix professionnel chez Bibou

Une personne vérifiée le demande dans « Mon espace ». Ce service appelle Comptes
(`POST /interne/v1/prix-professionnel`, clé partagée), qui met le rôle `boutique:pro` sur le compte
commun et le trace : Bibou sait que le compte a droit au prix, rien d'autre. Une suspension ou
l'effacement de la fiche le retire ; `professionnels.entretien` rejoue le retrait chaque nuit pour les
fiches suspendues. Une structure sans diplôme passe par un devis, ou par
`python -m comptes.outils attribuer-role`.
