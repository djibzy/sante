# Le marché : la boutique de la communauté

Décision D60. Les pharmacies, magasins et marchands du quartier vendent au même endroit ; Bibou est
l'un d'eux. Site : `marche.<domaine>`. Dans Telegram : la commande `/marche` du bot.

## Comment ça marche

1. Une personne crée son compte Yasal et remplit la fiche de sa boutique (« Espace vendeur »).
2. L'équipe (`marche:admin`) l'appelle, contrôle ses papiers, puis l'ouvre dans « Équipe ». La marque
   « Boutique vérifiée » se donne au même endroit, avec la trace du contrôle (RCCM, visite, par qui).
3. Le vendeur ajoute ses produits avec une photo, ou importe un tableau (nom ; prix ; stock ; rayon ;
   description). L'équipe relit chaque nouveau produit avant sa vente ; elle peut l'arrêter pour une
   boutique de confiance (« Ce que nous avons vérifié »).
4. Un client commande à une ou plusieurs boutiques, avec ou sans compte. Chaque boutique reçoit sa
   part, la prépare, la livre ou la remet, et l'encaisse.

## Règles tenues par le serveur

- **Prix et stock** : le téléphone n'envoie que des identifiants et des quantités. Si le total a
  changé depuis l'affichage, la commande est refusée et le panier se relit.
- **Une seule commande par envoi** : la clé tirée au sort par le téléphone reste la même tant que la
  réponse n'est pas arrivée. Elle ouvre aussi le suivi ; seule son empreinte est gardée.
- **Aucun médicament**, même d'une pharmacie (D10). Une liste de substances et de marques
  (`marche.referentiel`) les refuse ; un texte douteux (dosage, gélules, « guérit ») attend toujours
  l'équipe. Changer le nom, la description ou la photo redemande la relecture. Un client peut signaler
  un produit.
- **Pas de vente sans photo** : un produit sans photo reste dans la liste du vendeur, invisible des
  clients. Un tableau importé crée des produits sans photo : ils attendent la leur.
- **Une boutique ne voit pas l'autre** : elle ne reçoit que sa part de la commande. Un mois après la
  fin, elle ne voit plus le nom, le numéro ni l'adresse du client.
- **Données** : aucune donnée de santé. Coordonnées effacées 36 mois après la fin
  (`MARCHE_CONSERVATION_MOIS`), ou à la demande dans « Mon compte ». La position reste sur le
  téléphone.

## Les commandes

- **Recevoir** : le client choisit la livraison ou le retrait boutique par boutique. Une boutique peut
  donner un prix par zone ; le client choisit la sienne. L'adresse ne va qu'à qui livre.
- **États** : reçue, prête, en livraison (si elle est livrée), remise ; ou annulée, avec un motif.
- **Un produit manque** : le vendeur le retire, le client garde le reste et paie moins. Le stock du
  produit tombe à zéro. Le dernier produit ne se retire pas : on annule.
- **Prévenir le client** : par le bot s'il a relié Telegram, par SMS s'il a un compte et que le relais
  est allumé (`docs/telegram.md`), et toujours par le bouton WhatsApp du vendeur, message déjà écrit.
- **Commande oubliée** : rappel au vendeur après 2 h, alerte à l'équipe après 24 h, ou tout de suite si
  le vendeur ne reçoit aucun message ; entre 8 h et 20 h (`MARCHE_RAPPEL_HEURES`,
  `MARCHE_ALERTE_HEURES`).
- **Note** : de 1 à 5, par un client servi seulement ; la moyenne se montre à partir de trois avis.

## L'équipe

Elle est prévenue par le bot d'une nouvelle boutique, de produits à relire, d'un signalement et d'une
commande oubliée : les comptes `marche:admin` qui ont relié Telegram (sans aucun, les
administrateurs). « Commandes et activité » retrouve une commande par sa référence (chaque ouverture
est journalisée) et montre l'activité de chaque boutique.

## Bibou dans le marché

`python -m marche.taches` relit le catalogue de Bibou toutes les 30 minutes (`MARCHE_BIBOU_MINUTES`) ;
« Équipe » a aussi un bouton pour le faire tout de suite. La première personne qui l'utilise reçoit
les messages des commandes de Bibou.

- Bibou arrive fermée, sans numéro, retrait seulement : l'équipe règle sa fiche, puis l'ouvre.
- Restent sur Bibou : les articles brodés ou imprimés à la demande (acompte) et la papeterie à en-tête.
- Un vêtement sans photo se montre sur le mannequin de Bibou, dans sa couleur (`marche.mannequin`) ; la
  page le dit. Le reste garde son pictogramme.
- Une commande passée ici se prépare ici, dans l'espace vendeur. Ce qui s'y vend, ou s'y
  annule, est dit au stock de Bibou dans la minute (seulement pour un article dont le stock est
  compté là-bas) ; si Bibou ne répond pas, le marché réessaie jusqu'à y arriver.

## Mettre en route

```bash
uv run python -m comptes.outils attribuer-role --telephone "76…" --role marche:admin
```

En production, `infra/installer.sh` fait le reste. Il faut créer avant l'enregistrement DNS `marche`
(voir [site-essai.md](site-essai.md)).

## Avant l'ouverture au public

- [ ] Règles de vente (`web/marche/app/pages/regles.vue`) et page « Vos données » relues par un juriste.
- [ ] Bibou : numéro, frais de livraison, ouverture.
- [ ] Trois ou quatre boutiques prêtes, avec leurs vraies photos.
- [ ] Liste des médicaments (`marche.referentiel`) relue par un pharmacien.
- [ ] Relais SMS : compte chez un opérateur, puis réglage (`docs/telegram.md`).
- [ ] Essai avec le vrai bot : seules des données signées comme les siennes ont été essayées.

## Plus tard

- **Chercher avec une photo** : demande un service payant de reconnaissance d'images. En attendant,
  la page d'un produit dit qui d'autre le vend, le moins cher ou le plus proche.
- **Payer en ligne** : Yasal Santé encaisserait puis reverserait aux vendeurs. À voir avec
  l'agrégateur et le juriste.
