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
