# Campagnes : mode d'emploi du pilote

Pour le fondateur et l'équipe qui mènent la première campagne avec l'outil. Ce qui est décrit ici
est construit et vérifié de bout en bout dans un navigateur (`web/campagnes/essais/parcours.py`).
Ce qui manque encore est listé à la fin.

## 1. Une fois, à l'installation

1. Installer le service et son interface (README, « Mettre en production ») : sous-domaine
   `campagnes.`, base `campagnes`, puis `docker compose up -d --build`.
2. Créer votre compte sur `https://campagnes.<domaine>/inscription` (le même compte que Bibou si
   vous en avez déjà un), puis vous donner le rôle de propriétaire depuis le serveur :
   `docker compose exec comptes python -m comptes.outils attribuer-role --telephone "76…" --role campagnes:proprietaire`
3. Vous reconnecter. L'accueil vous demande qui tient l'annuaire des bénévoles : cliquez
   « Je tiens l'annuaire », ou nommez quelqu'un plus tard dans **Accès → Responsable de l'annuaire**.
   Tant que personne n'est nommé, aucune fiche de bénévole ne peut être créée.

Le propriétaire est le seul rôle donné depuis le serveur. Tous les autres se donnent dans l'outil.

## 2. Préparer la campagne

| Étape | Où | Ce que l'outil exige |
|---|---|---|
| Ouvrir la campagne | Campagnes → Ouvrir une campagne | Le nom suffit ; elle naît en brouillon, invisible des bénévoles |
| Cadrer | Vue d'ensemble → Modifier le cadrage | Objectif et public, dates, lieux (terrain), canaux (digital) |
| Planifier le terrain | Activités | Au moins une activité avec son lieu |
| Consigner les accords | Vue d'ensemble → Accords obtenus | L'accord de la direction, la relecture par un professionnel nommé si les messages parlent de santé, la référence écrite de ces décisions |
| Écrire les messages | Contenus | Un texte de 200 caractères au plus, puis « Valider cette version » (direction, relecteur, référence) |
| Lancer | Vue d'ensemble → Déclarer prête, puis Lancer | Tous les points de « Avant le lancement » cochés |

Corriger un texte déjà validé crée une nouvelle version : elle n'est plus remise aux bénévoles
tant qu'elle n'est pas validée de nouveau.

## 3. Faire entrer l'équipe, les bénévoles, les partenaires

**Ouvrir le recrutement.** Dans la vue d'ensemble de la campagne, « Ouvrir le recrutement » donne
son lien d'inscription et un message prêt à copier (WhatsApp, SMS). Toute personne qui a ce lien
crée son compte, lit la notice et envoie sa demande (**Ma demande**). Un bénévole y propose sa
fiche (prénom, nom, zone, disponibilités), lit la **charte du bénévole** et déclare avoir 18 ans
ou plus ; son numéro est celui de son compte, il ne le retape pas. Rien ne lui est ouvert avant
votre décision. L'outil n'envoie aucun message : prévenez-le par votre canal habituel une fois sa
demande acceptée.

**Examiner.** Dans **Accès → Demandes**, les demandes en attente se lisent dans leur ordre
d'arrivée, par page de 25, avec un filtre par campagne et une recherche par nom. Chaque demande
montre le **numéro du compte** : avant d'accepter quelqu'un que vous ne connaissez pas,
rappelez-le. « Examiner », puis :

| Pour | Rôle | À préciser | Ce qu'il voit |
|---|---|---|---|
| Un bénévole | Bénévole | Ses campagnes (celle qu'il a nommée est proposée) ; sa fiche : celle de l'annuaire qui porte son numéro, sinon créée à partir de sa demande par le responsable de l'annuaire | Sa fiche, ses missions, les publications proposées, ses propres relevés |
| Qui organise le terrain | Responsable bénévoles | Ses campagnes, ou toutes | Le cadrage, les activités, les missions, l'annuaire de ses campagnes, les plans publiés |
| Qui décide avec vous | Direction | Ses campagnes, ou toutes | Tout ce qui précède, plus les accords, les contenus, les plans, la relecture, le bilan ; avec « toutes les campagnes », elle gère aussi les accès |
| Un partenaire | Partenaire | Sa structure (à créer dans Structures) et ses campagnes | Les activités que vous partagez et les totaux relus, si l'espace partenaire de la campagne est ouvert |

**En nombre.** Deux moyens évitent de retaper mille fiches :

- **Accepter en lot** : cochez les demandes de bénévoles affichées (ou toutes), puis « Accepter
  ces N bénévoles ». Chacun reçoit la campagne qu'il a nommée, et la fiche de l'annuaire qui porte
  son numéro ; à défaut, sa fiche est créée à partir de sa demande, si vous tenez l'annuaire. Une
  demande qui ne passe pas est rendue avec sa raison ; les autres entrent.
- **Importer une liste** (Bénévoles → Importer une liste, pour le responsable de l'annuaire) :
  collez les lignes d'un tableur ou choisissez un fichier CSV (prénom, nom, téléphone, zone,
  équipe, disponibilités, rôle ; 500 lignes par envoi). Les lignes valides entrent, les autres
  sont rendues avec leur numéro de ligne. Quand une de ces personnes demandera son espace, sa
  fiche sera reconnue par son numéro (« Déjà dans l'annuaire »).

Un accès se modifie, reçoit une échéance ou se retire dans **Accès → Accès donnés** (recherche
par nom). Personne ne décide de sa propre demande ni ne modifie son propre accès.

**Mot de passe oublié.** Avec un compte SMS, la personne reçoit un code. Sans, l'exploitant du
serveur lui lit un code de secours (`docs/exploitation.md`) : elle choisit « J'ai déjà un code ».

## 4. Pendant la campagne

**Sur le terrain.** Dans **Missions**, « Confier une mission » : un bénévole, une activité, ce
qu'il fait, le jour, l'heure, le référent. Le bénévole la voit dans **Mes missions** et confirme
ou décline. Changer le jour, l'heure ou l'activité lui redemande sa confirmation. Après
l'activité : « Modifier, noter la présence » (réalisée, présent, heures), et dans **Activités**,
le comptage observé avec sa preuve (la feuille de comptage, pas une liste de noms).

**Sur les réseaux.** Dans **Digital**, « Composer un plan » pour un jour : une offre par réseau
et par format, chacune avec un contenu validé ; un bénévole prend une offre, ou plusieurs si vous
le permettez. « Publié » ouvre le choix, « Fermé » l'arrête. Le bénévole, dans **Missions
digitales**, prend une publication, copie le texte, publie sur son propre compte, puis déclare
ses compteurs (heure de publication, lien public, vues, réactions…). Dans **Relevés**, vous
ouvrez le lien, puis « Confirmer ce relevé » ou « Ne pas retenir » avec un motif.

Trois règles que l'outil applique seul :

- un compteur de 0 à 4 s'écrit « moins de 5 » ; un total qui en contient est donné « au moins N » ;
- une même publication ne compte qu'une fois (le lien sert à cela) ;
- un nouveau relevé remplace le précédent (les compteurs des réseaux sont cumulatifs), et seul
  ce que vous avez confirmé entre dans la colonne « Relu ».

## 5. Mesurer et clore

**Digital** montre, par réseau, format et compteur : la cible (« Fixer les cibles »), le déclaré
et le relu. **Bilan** rassemble le terrain (activités, participations prévues et observées), les
bénévoles (missions, heures) et le digital ; il s'imprime et son tableau digital s'exporte en CSV.

« Clôturer la campagne » arrête toute modification ; « Archiver » la range. Les missions et les
relevés restent modifiables jusqu'à la fin de conservation (30 jours après la fin de la
campagne, ou la date fixée dans le cadrage). Le lendemain, la nuit, l'outil efface ce qui
désigne des bénévoles dans cette campagne : missions, relevés, accès des bénévoles qui n'avaient
qu'elle (avec leur demande), fiches de ceux qui n'ont plus ni mission ni accès ailleurs. Le bilan
est figé juste avant et reste lisible ; la direction, le responsable et le partenaire gardent
leur accès à la campagne close. Une campagne sans date de fin n'est jamais effacée : donnez-lui
des dates.

Une demande refusée, ou restée sans décision, est effacée 30 jours plus tard ; un accès retiré
aussi, avec sa demande ; une fiche sans mission ni accès que personne n'a reprise, 90 jours plus
tard. Les sauvegardes chiffrées gardent encore une copie jusqu'à 90 jours, puis sont écrasées.

**Le droit de s'effacer.** Chaque personne a une page **Mon compte** : elle y télécharge ce que
l'outil garde sur elle et peut supprimer son compte elle-même. Sa demande, son accès et sa fiche
sont alors effacés, ses missions à venir annulées ; les missions déjà tenues restent comptées,
sans son nom (« Fiche effacée »). Le responsable de l'annuaire fait de même à la demande d'une
personne : **Bénévoles → Modifier → Effacer cette fiche** (un accès actif se retire d'abord).

**Ce qui se supprime.** Ce qui a été créé par erreur et n'a pas servi : une campagne en
brouillon (sans mission, ni accès, ni demande en attente), une activité sans mission ni
comptage, un contenu que ni un plan ni une publication ne cite, un plan où personne n'a choisi,
une structure que rien ne cite. Le reste se clôture, s'annule ou se ferme.

## 6. Ce que l'équipe doit savoir

- Jamais d'information de santé, sur personne : ni dans un nom d'activité, ni dans une consigne,
  ni dans le mot écrit à une personne refusée. L'outil refuse les champs imprévus et limite les
  textes, il ne lit pas ce que vous écrivez.
- Jamais de capture d'écran, de mot de passe ni d'accès au compte d'un bénévole : un relevé est
  une déclaration.
- Une vue n'est pas une personne ; les totaux de deux réseaux ne s'additionnent pas.
- Un message d'erreur « Cette fiche a changé depuis votre lecture » veut dire que quelqu'un
  d'autre a enregistré entre-temps : rien n'est perdu chez lui, votre saisie est à refaire.

## 7. Ce que l'outil ne fait pas encore

| Manque | En attendant |
|---|---|
| Notifications (SMS, messages) | Le message prêt à copier de la campagne ; prévenir les bénévoles par votre canal habituel |
| Numéro vérifié par SMS à la création du compte | Rappeler le numéro du compte avant d'accepter une demande |
| Supports en fichiers (visuels, vidéos) | Un lien public dans le contenu ou dans l'offre |
| Export complet d'une campagne (archive) | Le bilan et son export CSV |
| Plan d'action, budget, partenariats, attestations, hors ligne | Outils habituels ; lots suivants (`docs/campagnes-reprise.md`) |
| Notice et charte validées, déclaration à l'APDP | Elles se présentent comme des projets : essais seulement, pas de collecte réelle à grande échelle |
