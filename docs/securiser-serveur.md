# Sécuriser le serveur : second code de l'équipe et accès SSH

Pour le fondateur. Deux gestes, à faire une fois le site installé (`docs/site-essai.md`). Aucun
des deux ne peut vous enfermer dehors si vous suivez l'ordre ci-dessous.

## A. Exiger le second code de l'équipe (5 minutes)

Le second code est le code à 6 chiffres d'une application d'authentification sur votre
téléphone (Google Authenticator, Microsoft Authenticator, Aegis…). Une fois exigé, le
propriétaire, la direction et le responsable des bénévoles de Campagnes, la gestion et l'atelier
de Bibou, la gestion et les agents de Prestations, la gestion et les relecteurs de Formation,
la gestion et les modérateurs de Professionnels ne peuvent plus ouvrir leurs écrans avec le seul
mot de passe. Les bénévoles, partenaires et clients ne sont pas concernés.

1. **Activez le vôtre d'abord** : sur Campagnes, **Mon compte → Second code de connexion**.
   Scannez le code QR avec l'application, tapez le code affiché. Déconnectez-vous puis
   reconnectez-vous : le site vous demande maintenant le code après le mot de passe.
2. **Sur le serveur** :

   ```bash
   sudo bash infra/installer.sh --exiger-second-code
   ```

3. **L'équipe** : quiconque n'a pas encore son second code voit, à sa prochaine connexion, un
   écran qui lui demande de l'activer sur place. Personne n'est enfermé dehors.

- Téléphone perdu : `sudo bash infra/installer.sh --sans-second-code "76 12 34 56"` retire le
  second code de ce compte (après avoir vérifié que c'est bien la personne).
- Revenir au mot de passe seul : `sudo bash infra/installer.sh --ne-plus-exiger-second-code`.
- `sudo bash infra/installer.sh --etat` dit si le second code est exigé.

## B. Fermer SSH aux mots de passe (20 minutes)

Aujourd'hui, n'importe qui sur Internet peut essayer des mots de passe sur le compte `root` du
serveur, des milliers de fois par jour. Après cette étape : on n'entre plus qu'avec une **clé**
gardée sur votre ordinateur, jamais en `root` ; une adresse qui insiste est bannie une heure
(fail2ban) ; seuls SSH, le web (80) et HTTPS (443) restent ouverts ; les correctifs de sécurité
d'Ubuntu s'installent chaque jour.

**Le filet de sécurité** : la commande arme d'abord un **retour arrière automatique**. Si vous
n'avez pas confirmé dans les 10 minutes, depuis une nouvelle connexion, que vous entrez bien avec
la clé, tout revient exactement comme avant. Et la fenêtre déjà ouverte n'est jamais coupée.

**En dernier recours** : votre hébergeur offre une « console » dans son espace client (souvent
« Console », « VNC » ou « KVM »), qui ne passe pas par SSH. Repérez-la avant de commencer.

### Étape 1 : créer votre clé, sur votre ordinateur Windows

Ouvrez **PowerShell** (menu Démarrer, tapez « PowerShell ») :

```powershell
ssh-keygen -t ed25519
```

Appuyez sur Entrée pour l'emplacement proposé, puis choisissez une **phrase de passe** (elle
protège la clé si l'ordinateur est volé ; elle ne s'affiche pas quand vous la tapez). Deux
fichiers sont créés dans `C:\Users\<vous>\.ssh\` : `id_ed25519` (la clé privée : ne la donnez
jamais, gardez-en une copie sur une clé USB rangée) et `id_ed25519.pub` (la partie publique, qui
va sur le serveur).

### Étape 2 : choisir le nom de votre compte et y poser la clé

Remplacez `203.0.113.10` par l'adresse de votre serveur et `djibril` par le nom voulu (lettres
minuscules). Toujours dans PowerShell :

```powershell
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh root@203.0.113.10 "mkdir -p /root/.ssh && cat >> /root/.ssh/authorized_keys"
```

(Le mot de passe actuel de `root` est demandé une dernière fois.) La commande de l'étape 3
recopie cette clé sur votre nouveau compte.

### Étape 3 : lancer la sécurisation, sur le serveur

Connectez-vous comme d'habitude (`ssh root@203.0.113.10`), allez dans le dossier du projet, puis :

```bash
cd sante
sudo bash infra/installer.sh --securiser-ssh --utilisateur djibril
```

La commande crée le compte `djibril` s'il n'existe pas, lui donne les droits d'administration
(`sudo`), vous demande de lui choisir un **mot de passe** (demandé par `sudo` seulement, jamais
pour entrer par SSH), vérifie qu'il a bien une clé, puis applique les règles. Elle s'arrête sans
rien changer s'il manque quelque chose, et dit quoi faire.

### Étape 4 : vérifier, depuis une NOUVELLE fenêtre

**Ne fermez pas la première fenêtre.** Ouvrez une seconde fenêtre PowerShell :

```powershell
ssh djibril@203.0.113.10
```

Vous entrez sans mot de passe (seule la phrase de passe de la clé est demandée). Puis, dans
cette nouvelle fenêtre, la commande exacte affichée à la fin de l'étape 3, par exemple :

```bash
sudo bash /root/sante/infra/installer.sh --confirmer-ssh
```

« Confirmé » : c'est fini, vous pouvez fermer l'ancienne fenêtre.

La commande vérifie elle-même qu'elle arrive par une connexion SSH ouverte **après** le
changement (elle remonte aux processus de la connexion : rien à ajouter devant `sudo`). Lancée
depuis l'ancienne fenêtre, ou depuis la console de l'hébergeur, elle refuse et le dit.

**Si la nouvelle connexion échoue** : ne paniquez pas. Dans la première fenêtre, toujours ouverte :
`sudo bash infra/installer.sh --annuler-ssh` remet tout comme avant. Ou attendez simplement
10 minutes : le retour est automatique.

### Ensuite

- Vous entrez avec `ssh djibril@ADRESSE`, puis `sudo` devant les commandes d'administration
  (`sudo bash /root/sante/infra/installer.sh --etat`). Le projet reste dans `/root/sante` ;
  pour le mettre à jour : `sudo git -C /root/sante pull && sudo bash /root/sante/infra/installer.sh`.
- `sudo bash infra/installer.sh --etat-ssh` montre ce qui est en place (et combien d'adresses
  sont bannies).
- **Autre ordinateur** : créez-y une clé (étape 1), puis ajoutez sa ligne `.pub` dans
  `/home/djibril/.ssh/authorized_keys` depuis un ordinateur qui entre déjà.
- **Ordinateur perdu** : par la console de l'hébergeur, retirez sa ligne de
  `/home/djibril/.ssh/authorized_keys`.
- Le pare-feu de l'hébergeur (`docs/site-essai.md`, étape 2) reste utile : il s'ajoute à celui
  de la machine.
