# Site d'essai : mettre le projet en ligne pour l'essayer avant l'ouverture

Pour le fondateur. Le but : avoir les trois sites (Bibou, Prestations, Campagnes) en ligne, en
HTTPS, sur une machine à vous, pour les essayer avec de vrais téléphones avant d'ouvrir. Une seule
commande installe tout ; aucun nom de domaine n'est nécessaire pour commencer.

Un site d'essai se reconnaît : un bandeau jaune « Site d'essai » en haut de chaque page, et les
moteurs de recherche sont priés de ne pas le montrer. On peut le remettre à zéro autant de fois
qu'on veut.

## 1. Ce qu'il faut

- **Un serveur loué** (souvent appelé « VPS ») : Ubuntu 24.04, 2 cœurs, 4 Go de mémoire, 40 Go
  de disque, avec une adresse IPv4 publique. N'importe quel hébergeur convient.
- **Une adresse électronique** : l'autorité qui délivre le certificat HTTPS la demande.
- **Une demi-heure**, dont quelques minutes à un quart d'heure où la machine travaille seule.

Pas besoin de nom de domaine : l'adresse du site se déduit de l'adresse de la machine. Pour une
machine dont l'adresse est `203.0.113.10`, les sites seront `https://campagnes.203-0-113-10.sslip.io`,
`https://boutique.203-0-113-10.sslip.io` et `https://prestations.203-0-113-10.sslip.io`.

## 2. Installer

1. **Louer la machine** chez l'hébergeur, en choisissant Ubuntu 24.04. Notez son adresse (quatre
   nombres séparés par des points) et le moyen de s'y connecter (mot de passe ou clé).
2. **Ouvrir les portes** dans le pare-feu de l'hébergeur (selon lui : « pare-feu », « groupe de
   sécurité » ou « liste de sécurité ») : les ports **22**, **80** et **443**, en TCP, depuis
   partout. Chez certains hébergeurs tout est déjà ouvert ; chez d'autres il faut ajouter la règle.
   Sans les ports 80 et 443, le certificat HTTPS ne peut pas être délivré.
3. **Se connecter** depuis votre ordinateur (Terminal sur Mac ou Linux, PowerShell sur Windows),
   avec l'identifiant donné par l'hébergeur (`root` ou `ubuntu`) et l'adresse de la machine :

   ```bash
   ssh root@203.0.113.10
   ```

4. **Installer**, en remplaçant l'adresse électronique par la vôtre :

   ```bash
   sudo apt-get update && sudo apt-get install -y git
   git clone https://github.com/djibzy/sante.git
   cd sante
   sudo bash infra/installer.sh --email vous@exemple.com --demo
   ```

   `--demo` charge le catalogue de démonstration de Bibou (à retirer si vous ne voulez essayer que
   Campagnes). La commande installe Docker, tire au hasard les mots de passe et la clé de
   signature, construit et lance tout, attend que le HTTPS réponde, puis affiche les trois
   adresses. Elle s'arrête avec un message clair si quelque chose manque.

Les mots de passe et la clé sont dans le fichier `infra/.env` de la machine. Il ne quitte jamais
la machine et n'est jamais dans le dépôt : ne l'envoyez à personne. Relancer la commande ne les
change pas.

## 3. Votre compte, puis l'équipe

1. Sur votre téléphone ou votre ordinateur, ouvrez l'adresse de Campagnes affichée par
   l'installation, puis **Créer un compte** (mot de passe de 12 caractères au moins).
2. Sur la machine, donnez à ce compte la direction (tous les rôles, et
   l'[espace de gestion](espace-de-gestion.md)) :

   ```bash
   sudo bash infra/installer.sh --direction "76 12 34 56"
   ```

3. Déconnectez-vous du site puis reconnectez-vous : les écrans de l'équipe apparaissent.
4. La suite est dans [campagnes-guide.md](campagnes-guide.md) : tenir l'annuaire, ouvrir la
   campagne, faire entrer la direction, les bénévoles et les partenaires. Ces rôles-là se donnent
   dans l'outil, pas sur la machine.

Ensuite, sécurisez : second code exigé de l'équipe, et SSH fermé aux mots de passe, sans
risque de vous enfermer dehors : [securiser-serveur.md](securiser-serveur.md).

## 4. Quoi essayer

Le plus utile est ce qu'aucun contrôle automatique ne peut faire à votre place : de vraies
personnes, de vrais téléphones, le réseau mobile.

- **Vous, sur un ordinateur** : la campagne de décembre de bout en bout (cadrage, plan, accords,
  lancement, plan du jour, relecture des relevés, bilan), en suivant le guide.
- **Un bénévole, sur son téléphone, en données mobiles** : le lien d'inscription de la campagne,
  la notice, la charte, sa fiche, sa première mission, un relevé. Regardez-le faire sans l'aider
  et notez où il hésite.
- **La direction et un responsable des bénévoles** : ce que chacun voit et ne voit pas.
- **Un partenaire** : sa demande d'espace, ce qui lui est partagé.
- **Le second code de connexion** (Mon compte) sur votre compte, puis une connexion avec.
- **Un mot de passe oublié** : sans compte SMS, c'est vous qui donnez un code (section 5).
- **Bibou et Prestations**, si vous voulez les essayer aussi : une commande avec un article brodé
  (paiement à la livraison), une demande d'entretien du linge.

## 5. Au quotidien

Toutes ces commandes se lancent sur la machine, dans le dossier `sante`.

| Besoin | Commande |
|---|---|
| Vérifier que tout répond | `sudo bash infra/installer.sh --etat` |
| Recevoir une nouvelle version | `git pull && sudo bash infra/installer.sh` |
| Donner la direction (accords, espace de gestion) | `sudo bash infra/installer.sh --direction "76 12 34 56"` |
| Donner les rôles de l'équipe à un autre compte | `sudo bash infra/installer.sh --equipe "76 12 34 56"` |
| Mot de passe oublié : un code à lire à la personne | `sudo bash infra/installer.sh --code-de-secours "76 12 34 56"` |
| Téléphone perdu : retirer le second code d'un compte | `sudo bash infra/installer.sh --sans-second-code "76 12 34 56"` |
| Tout effacer et repartir d'un site vide | `sudo bash infra/installer.sh --remise-a-zero` |
| L'adresse de la machine a changé | `sudo bash infra/installer.sh --domaine auto` |
| Revoir le mode d'emploi | `bash infra/installer.sh --aide` |

Le code de secours vaut 30 minutes et une seule fois. La personne ouvre « Mot de passe oublié »,
saisit son numéro et choisit **« J'ai déjà un code »**. Ne le donnez qu'à quelqu'un que vous
reconnaissez : ce code ouvre le compte (détail dans [exploitation.md](exploitation.md)).

La remise à zéro demande de taper `EFFACER`. Elle supprime les comptes, les commandes, les
campagnes, les fichiers et les sauvegardes de la machine, ainsi que les mots de passe des bases et
la clé qui signe les connexions : la relance en tire de nouveaux, pour que ceux de l'essai ne
deviennent jamais ceux du vrai site. Elle garde les certificats HTTPS et vos autres réglages de
`infra/.env` ; une copie de l'ancien fichier reste à côté (`infra/.env.avant-remise-…`, lisible
par l'administrateur seul : effacez-la quand vous n'en avez plus besoin). Elle est refusée sur un
site qui n'est pas marqué « site d'essai ».

## 6. Ce qu'un site d'essai ne fait pas

- **Aucun SMS ne part** : pas de code « mot de passe oublié » par SMS, pas d'alerte de panne.
- **Pas de paiement mobile** : Bibou propose le paiement à la livraison.
- **Les sauvegardes restent sur la machine** (chaque nuit, 14 jours) : suffisant pour des données
  d'essai, pas pour de vraies données.
- **Ce n'est pas un endroit pour de vraies données de personnes.** Essayez d'abord entre membres
  de l'équipe. Dès qu'une personne extérieure saisit son nom et son numéro, ce sont des données
  personnelles : prévenez-la que c'est un essai, et restez dans le cadre vu avec votre juriste
  (la notice est encore un projet, le traitement n'est pas déclaré à l'APDP). Aucune donnée de
  santé, jamais, comme sur le vrai site.
- **L'adresse n'est pas secrète** : tout certificat HTTPS est inscrit dans des registres publics,
  et des robots visitent les nouvelles adresses. Gardez des mots de passe solides.
- **L'adresse en `sslip.io` dépend d'un service gratuit tenu par un tiers**, et tous ses
  utilisateurs partagent un même quota de certificats. Le jour où ce quota est épuisé, Caddy essaie
  une seconde autorité, ce qui peut retarder le HTTPS. Si le certificat ne vient pas, la voie sûre
  est votre propre domaine (section 7).

## 7. Avec votre nom de domaine, puis l'ouverture

Dès que le domaine est acheté, créez chez le vendeur huit enregistrements de type A vers
l'adresse de la machine. Pour continuer les essais sous votre nom : `essai` (la page d'accueil), `comptes.essai`,
`boutique.essai`, `prestations.essai`, `campagnes.essai`, `formation.essai`,
`professionnels.essai`, `marche.essai` et `annuaire.essai`, puis

```bash
sudo bash infra/installer.sh --domaine essai.votre-domaine.ml
```

Le jour de l'ouverture, les huit enregistrements sont le nom du domaine lui-même (souvent noté `@` :
la page d'accueil), `comptes`, `boutique`, `prestations`, `campagnes`, `formation`, `professionnels`, `marche` et `annuaire`, et l'ordre compte :

```bash
sudo bash infra/installer.sh --remise-a-zero                               # efface les données et les secrets d'essai
sudo bash infra/installer.sh --domaine votre-domaine.ml --production      # vrai site, sans bandeau
```

Site déjà en ligne sous votre nom, installé avant Formation, Professionnels, le marché ou l'annuaire : créez
les enregistrements `formation`, `professionnels`, `marche` et `annuaire` avant la mise à jour, sinon l'installation signale que ce site ne répond pas (les autres marchent).
Leurs bases et leurs mots de passe se créent tout seuls.

Site installé avant la page d'accueil : faites aussi mener l'adresse principale (`@`, ou `essai` pour un
site d'essai) à la machine. Tant que ce n'est pas fait, la page d'accueil seule ne s'ouvre pas, et
l'installation le signale sans s'arrêter.

Changer d'adresse ferme les sessions ouvertes : chacun se reconnecte. Avant d'inviter le public, il
reste à régler dans `infra/.env` ce que `infra/.env.example` décrit (compte SMS, coordonnées,
copie chiffrée des sauvegardes hors de la machine, textes validés par le juriste), puis à relancer
`sudo bash infra/installer.sh`. La liste complète est dans [securite.md](securite.md) et
[exploitation.md](exploitation.md).

## 8. Sur un seul ordinateur, sans serveur

Pour voir le tout tourner sur un ordinateur sous Linux, sans rien louer :

```bash
sudo bash infra/installer.sh --domaine essai.localhost --demo
```

Les sites ne sont visibles que depuis cet ordinateur (`https://campagnes.essai.localhost`), pas
depuis un téléphone. Le certificat est signé par l'ordinateur lui-même : le navigateur affiche un
avertissement à accepter une fois pour chacune des quatre adresses, en commençant par
`https://comptes.essai.localhost/sante` (sans cela, la connexion échoue sans explication). Ce
mode est vérifié sous Linux seulement. Pour faire essayer d'autres personnes depuis chez soi, voir
[hebergement-local.md](hebergement-local.md).

## 9. En cas de souci

| Ce que vous voyez | Quoi faire |
|---|---|
| « ✗ … ne répond pas en HTTPS » à la fin de l'installation | Vérifier les ports 80 et 443 chez l'hébergeur, attendre quelques minutes, puis `--etat`. Pour lire ce que dit Caddy : `cd infra && sudo docker compose logs --tail 50 caddy` |
| Le téléphone parle de connexion non sécurisée | Le certificat n'est pas encore délivré : même démarche |
| Les écrans de l'équipe n'apparaissent pas | `--equipe` avec votre numéro, puis se déconnecter et se reconnecter |
| « La construction de … a échoué » | Le message montre la cause ; le plus souvent le réseau, ou le disque plein (`df -h`). Relancer la commande reprend où elle s'était arrêtée |
| La machine a redémarré | Les services repartent seuls ; vérifier avec `--etat` |
| Le site ne répond plus depuis l'extérieur, mais `--etat` dit que tout va bien | L'adresse de la machine a peut-être changé : `--domaine auto` |
| Un service précis pose problème | `cd infra && sudo docker compose logs --tail 50 campagnes` (ou `comptes`, `boutique`, `prestations`) |

## 10. Ce qui est vérifié, ce qui ne l'est pas

À chaque changement du code, l'intégration continue rejoue ce déploiement sur une machine vierge
(Ubuntu 24.04) : installation par la commande unique, relance sans changement des mots de passe ni
de la clé, HTTPS à travers Caddy, compte et rôles de l'équipe, les trois sites dans un navigateur
(une seule connexion pour les trois, écrans d'équipe, déconnexion partagée), le parcours complet
de Campagnes sous chaque rôle, une sauvegarde et sa restauration d'essai, la remise à zéro
(`.github/workflows/ci.yml`, tâche « Répétition du déploiement »).

Cette répétition utilise des adresses internes à la machine, avec un certificat signé sur place.
Restent donc à vérifier sur votre serveur, parce qu'ils ne peuvent l'être que là : le certificat
public sur une adresse en `sslip.io` ou sur votre domaine, le pare-feu de l'hébergeur, de vrais
téléphones sur le réseau mobile, et une machine à processeur ARM si vous en choisissez une.
