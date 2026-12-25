# Formation : pilote étudiants

Décision D54. But du pilote : une seule promotion, quelques semaines, pour savoir si les étudiants
reviennent s'entraîner.

## Comment ça marche

1. La gestion (`formation:admin`) crée la promotion et donne son code à la classe.
2. L'étudiant ouvre un compte Yasal, entre le code et choisit un pseudonyme. La gestion compare
   son nom à la liste de la classe et l'accepte : il reçoit un matricule et voit le lien du groupe
   Telegram.
3. La gestion écrit une série. Le professionnel de santé (`formation:relecteur`) lit chaque question
   et sa réponse, puis valide. La gestion publie ; les étudiants reliés au bot sont prévenus.
4. Les étudiants font l'exercice ou le quiz. À la fermeture du quiz : correction et classement.

## Le reste de l'espace

- **Exposés** : planifiés par la gestion, avec leurs orateurs ; notés sur 20 après la séance. La
  promotion voit le programme, seuls les orateurs voient la note.
- **Questions des étudiants** : la gestion retient ou refuse. Retenue, la question entre dans un
  brouillon, dont la relecture est alors à refaire.
- **Grand exercice du mois** : une case dans l'éditeur ; la série est mise en avant et annoncée.
- **Progression** : la sienne pour l'étudiant, celle de la promotion pour la gestion (CSV).
- **Tableau de questions** (CSV) : modèle dans l'éditeur ; une ligne incomplète est signalée.
- **Copie** d'une série vers une autre promotion : un brouillon, à relire de nouveau.
- **Question fausse déjà publiée** : la gestion ou le relecteur la retire (« Lire les questions »).
  Elle ne se pose plus, les notes déjà données sont refaites sans elle, les étudiants touchés sont
  prévenus et lisent le motif. Une copie à corriger attend dans un brouillon.
- **Remarques du relecteur** : question par question, montrées dans l'éditeur de la gestion.
- **Saisie gardée** : un brouillon pas encore enregistré reste dans le navigateur de la gestion.
- **Une question peut porter** un thème, un cas pratique (ses étapes se suivent toujours), une image
  (décrite), une explication parlée en français et en bambara, une fiche de cours. Rien d'un vrai
  patient. **Réserve** : les questions déjà relues se cherchent et se reprennent.
- **Fiches de cours** : relues comme les questions, ouvertes depuis la correction.
- **Liste de la classe** : collée, comparée aux demandes, jamais gardée ; acceptation groupée.
- **Fin d'année** : une classe s'archive. Ses places se libèrent, ses étudiants révisent encore.
- **Note par orateur**, pour un exposé comme pour un staff.
- **Classement** de l'année ou d'un mois. **Attestation** de participation aux staffs (PDF).
- **Relance** : un message du bot après sept jours sans exercice, une fois ; se coupe dans le compte.
- **Hors ligne** (`/hors-ligne`) : un exercice se garde sur le téléphone avec son corrigé ; les
  réponses partent au retour du réseau, la note se calcule sur le serveur. Jamais un quiz ni un
  examen. L'application ne s'installe (`web/formation/sw/modele.js`) qu'au premier exercice gardé.
- **Tableau de bord** (`/equipe`) : ce qui attend, qui travaille, combien reviennent en troisième
  semaine, les questions ratées par plus de la moitié.
- **Réglages** (`/equipe/reglages`) : état du bot et message d'essai, responsable des données,
  contact, conservation, conditions de vente, en-tête des factures.
- **Équipe** (`/equipe/membres`) : la gestion donne les deux rôles, par Comptes ; personne ne change
  les siens. Le premier rôle se donne en ligne de commande.

## Staffs : la communauté dans Telegram

Décision D70. Une séance de 35 minutes au plus, dans un groupe Telegram, conduite par le bot :
exposé (5 min), questions (5), exercice (15 au plus, 3 par question), correction (10). Un groupe par
année, ouvert à toutes les écoles ; une classe peut aussi avoir les siens.

1. **Ouvrir** (`/equipe/communaute`) : la gestion ouvre l'année, crée le groupe Telegram et y ajoute
   le bot avec le lien donné. La communauté existante se relie comme « entrée » : le bot y annonce,
   rien de plus. Groupe à sujets : envoyer la commande dans le sujet où il doit écrire. Canal : y
   publier le lien d'invitation montré à l'écran.
2. **Entrer** : l'étudiant s'inscrit sur `/staffs` (année, école, filière), l'équipe l'accepte. Il
   touche le lien du groupe ; le bot n'accepte que les inscrits acceptés dont Telegram est relié.
3. **Proposer** un exposé (plan en trois points) ou un exercice. L'équipe retient à une date,
   demande une correction ou refuse. L'étudiant écrit de 3 à 5 questions, à une seule bonne
   réponse ; le professionnel de santé les valide. Sans relecture, la séance se fait sans exercice.
4. **La veille** : annonce dans le groupe et à l'entrée. L'exposant confirme d'un bouton ; sans
   réponse trois heures avant, l'équipe est prévenue. Sans confirmation, rien ne commence.
5. **La séance** (`formation/conduite.py`, dans le service `formation-rappels`) : « Je suis là »
   quinze minutes avant ; seul l'exposant écrit pendant l'exposé ; réponses privées, par boutons ;
   correction puis groupe ouvert. L'équipe peut passer à la suite, prolonger ou arrêter
   (`/equipe/promotions/<id>/staffs`). Plus de dix minutes de panne : la séance s'arrête, la parole
   revient au groupe, l'équipe est prévenue.
6. **Après** : chacun reçoit son résultat en privé ; l'exercice est à refaire dans l'espace ;
   l'équipe note l'exposé, que seul l'exposant voit.

Le nom, l'école et la filière d'un exposant sont annoncés dans le groupe et à l'entrée ; le formulaire le dit
avant l'envoi. Jamais le cas d'un vrai patient : rappelé à l'entrée et dans l'exercice, et tenu par
l'équipe et la relecture, car le bot ne lit pas ce qui s'écrit dans le groupe.

Parcours rejouable, avec un Telegram imité : `web/formation/essais/staffs.py`.

## Pack examen et abonnement école

Décision D56. Les prix proposés (5 000 et 2 000 FCFA) sont à tester ; tout se change à l'écran.

**Un pack** (`/equipe`, « Nouveau pack ») se vend à chaque étudiant.
1. La gestion le crée, y écrit ses examens blancs et ses exercices, les fait relire et les publie.
   Une série cochée « Extrait gratuit » s'ouvre avant le paiement.
2. Elle écrit « Comment payer », puis met le pack en vente : il paraît sur `/packs`.
3. L'étudiant fait sa demande et paie hors du site. L'argent arrivé, la gestion note le paiement avec
   sa référence : l'accès s'ouvre pour la durée du pack. Payer de nouveau prolonge.
   L'étudiant peut aussi toucher « J'ai payé » et donner la référence du transfert : la gestion la
   vérifie, puis confirme ou répond. Rien ne s'ouvre sur sa seule parole.
4. Le bot prévient à l'ouverture, puis sept jours avant la fin.
5. Parrainage, si la gestion offre des jours : le code d'un étudiant qui a payé en donne à lui et à
   son ami, au premier vrai paiement de l'ami.

Un pack payant ne se met pas en vente sans conditions de vente ; l'étudiant les accepte avant sa
demande.

**Un abonnement** (`/equipe/abonnements`) se vend à une école : nombre de places, prix par étudiant,
dernier jour. On y rattache des classes ; les places se comptent sur l'ensemble. Le code remis à la
personne désignée par l'école ne sert qu'une fois ; elle voit ses classes sur `/ecole`. Devis et factures se
téléchargent en PDF ; une facture émise garde son numéro (`YSF-2027-0001`) et ses montants.

**Examen blanc** : toute la copie, une durée. Sans date de fermeture, chacun le passe quand il veut et
peut le refaire (la meilleure note reste). Avec une fermeture, un seul essai, correction pour tous à
la fin.

**Révision** : les questions des exercices ouverts, des quiz fermés et des examens rendus.

Pas encore là : le paiement en ligne (il faut un compte chez un agrégateur mobile money).

## Règles tenues par le serveur

- **Le temps** : une question n'est servie qu'une fois ; recharger la page ne redonne pas de temps.
  Une réponse est encore acceptée `FORMATION_GRACE_SECONDES` (3) après la limite, pour le réseau.
- **Pas de fuite** : ni les bonnes réponses, ni le score d'un quiz ouvert ne sortent de l'API.
- **Une promotion ne voit pas l'autre** : ses séries et son classement répondent « introuvable ».
- **Accès payé** : `acces.est_ouvert` est la seule règle (inscription acceptée, pack non expiré,
  abonnement en cours). Un pack ne s'ouvre pas sans paiement noté, même « offert ».
- **Révision** : une question n'y entre que si l'étudiant a déjà droit à sa correction.
- **Relecture** : obligatoire, en propre, et perdue dès qu'une question change.
- **Données** : aucune donnée de santé. L'étudiant télécharge et efface les siennes dans son compte.
  Un paiement reste dans la comptabilité, sans lien avec la personne.

Ce que le pilote n'empêche pas : deux étudiants côte à côte qui se parlent. Le classement sert à
motiver, pas à délivrer un diplôme.

## Mettre en route

Voir « Lancer en local » dans le README. Les rôles se donnent en ligne de commande :

```bash
uv run python -m comptes.outils attribuer-role --telephone "76…" --role formation:admin
uv run python -m comptes.outils attribuer-role --telephone "76…" --role formation:relecteur
```

Annonces Telegram : `FORMATION_URL_COMPTES`, `FORMATION_CLE_SERVICES` (la même clé que
`COMPTES_CLE_SERVICES`) et `FORMATION_URL_PUBLIQUE`. Vides, rien n'est envoyé.

Rappels : `uv run python -m formation.rappels`, à laisser tourner à côté de l'API (ouverture,
fermeture proche, correction, exposé du lendemain ; chacun une seule fois). Réglage
`FORMATION_RAPPEL_FERMETURE_HEURES` (3).

Dans Telegram : `COMPTES_TELEGRAM_MINI_APP_FORMATION=https://formation.<domaine>/telegram` ajoute au
bot la commande `/etudiants`. Vide, le bot ne change pas. Voir [telegram.md](telegram.md).

## Avant l'ouverture au public

- [x] Installation (`infra/`) : site, base, sauvegarde, rappels, bot. Une fois la branche fusionnée, la
  prochaine mise à jour du serveur met Formation en ligne avec le reste.
- [ ] Essai avec le vrai bot : seules des données signées comme les siennes ont été essayées.
- [x] Supprimer son compte Yasal depuis Bibou ou Campagnes efface aussi les données de Formation.
- [ ] La notice (`web/formation/app/pages/confidentialite.vue`) : la faire relire par un juriste, et
  écrire dans les réglages le responsable du traitement, son contact et la durée de conservation.
- [ ] Staffs : mettre cette version en ligne **avant** d'ajouter le bot à un groupe (l'ancienne y
  répondrait à chaque message). Commencer par une année et quatre exposés, avec un vrai groupe :
  seul un Telegram imité a été essayé.
- [ ] Avant de vendre un pack : assez de questions relues, le numéro où payer, et les conditions de
  vente (remboursement, durée) dans les réglages.
- [ ] Une école, un professionnel de santé relecteur et les premières questions.
