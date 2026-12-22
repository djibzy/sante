# Professionnels de santé : diplômes vérifiés, canal privé, emplois, formations

Décision D57. Deuxième temps du dossier d'architecture, après les étudiants : `services/professionnels`
(port 8006), `web/professionnels` (port 3004), base `professionnels`, adresse
`professionnels.<domaine>`.

## Comment ça marche

1. Le professionnel ouvre un compte Yasal, indique son métier et son lieu de travail, et envoie une à
   trois photos de son diplôme.
2. Un modérateur (`professionnels:moderateur`) ouvre la photo, puis valide ou refuse avec un motif.
   Refusée, la personne corrige et renvoie. Validée, elle reçoit un identifiant (`YP-26-0001`).
3. Son espace s'ouvre : offres d'emploi, formations continues, canal privé, lien du groupe Telegram.
4. Elle peut proposer une annonce ; la gestion (`professionnels:admin`) la relit et la publie. Les
   professionnels du métier visé qui l'ont demandé sont prévenus par le bot.

Un modérateur peut suspendre un accès, puis le rétablir. Il traite les messages signalés du canal.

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
l'adresse, qui se partage. Pas d'inscription ni de paiement ici : le contact ou le lien de
l'organisateur. Le bouton « Proposer une formation » attend l'ouverture des demandes.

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

## Avant de recevoir le premier vrai diplôme

Les demandes sont **fermées** à l'installation. La gestion les ouvre dans « Réglages », une fois le
responsable des données et son contact renseignés.

- [ ] Faire confirmer par un juriste la collecte de diplômes et la notice
  (`web/professionnels/app/pages/confidentialite.vue`), et faire la déclaration à l'APDP
  (loi n° 2013-015).
- [ ] Faire confirmer par le juriste que relayer des offres d'emploi est permis sans autorisation.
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
