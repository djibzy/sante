# Campagnes : mode d'emploi du pilote

Pour le fondateur et l'équipe qui mènent la première campagne avec l'outil. Ce qui est décrit ici
est construit et vérifié de bout en bout dans un navigateur (`web/campagnes/essais/parcours.py`).
Ce qui manque encore est listé à la fin.

## 1. Une fois, à l'installation

1. Installer les services et leurs interfaces sur le serveur, d'une commande :
   `sudo bash infra/installer.sh --email vous@exemple.com` (pas à pas, sans nom de domaine pour
   commencer : [site-essai.md](site-essai.md)).
2. Créer votre compte sur `https://campagnes.<domaine>/inscription` (le même compte que Bibou si
   vous en avez déjà un), puis vous donner les rôles de l'équipe depuis le serveur :
   `sudo bash infra/installer.sh --equipe "76 12 34 56"` (propriétaire de Campagnes, gestion de
   Bibou et de Prestations).
3. Vous reconnecter. L'accueil vous demande qui tient l'annuaire des bénévoles : cliquez
   « Je tiens l'annuaire », ou nommez quelqu'un plus tard dans **Accès → Responsable de l'annuaire**.
   Tant que personne n'est nommé, aucune fiche de bénévole ne peut être créée.
4. Protéger votre compte : **Mon compte → Second code de connexion** (une application
   d'authentification sur votre téléphone, deux minutes). Vous verrez l'annuaire de tous les
   bénévoles : votre mot de passe seul ne doit pas suffire à y entrer. Demandez-le aussi à la
   direction et au responsable des bénévoles (section 7).

Le propriétaire est le seul rôle donné depuis le serveur. Tous les autres se donnent dans l'outil.

## 2. Préparer la campagne

| Étape | Où | Ce que l'outil exige |
|---|---|---|
| Ouvrir la campagne | Campagnes → Ouvrir une campagne | Le nom suffit ; elle naît en brouillon, invisible des bénévoles. Pour une date d'appui : menu **Journées mondiales** (prochaine date, campagnes déjà faites, journées retenues par la direction), puis « Créer une campagne pour cette journée », qui reprend la journée comme thème |
| Cadrer | Cadrage → Cadrage et identité | Objectif et public, dates, lieux (terrain), canaux (digital) ; la situation de départ et ses sources se notent ici |
| Planifier | Cadrage → Plan d'action | Rien d'exigé : « Proposer un plan type » donne dix-sept actions à corriger (section 3) |
| Planifier le terrain | Bénévoles → Activités | Au moins une activité avec son lieu ; pour chacune, l'autorisation du lieu, le matériel à emporter et le repli |
| Consigner les accords | Cadrage → Accords obtenus | L'accord de la direction, la relecture par un professionnel nommé si les messages parlent de santé, la référence écrite de ces décisions |
| Écrire les messages | Cadrage → Textes | Un texte de 200 caractères au plus, puis « Valider cette version » (direction, relecteur, référence) ; le visuel ou l'audio se joint dans **Fichiers** |
| Lancer | Cadrage → Déclarer la campagne prête, puis Lancer | Tous les points de « Avant le lancement » cochés |

Corriger un texte déjà validé crée une nouvelle version : elle n'est plus remise aux bénévoles
tant qu'elle n'est pas validée de nouveau.

## 3. Piloter : plan, calendrier, indicateurs

**Le plan d'action** (**Cadrage → Plan d'action**) range les actions par étape : analyse de la situation,
stratégie, création et pré-test, mise en œuvre et suivi, évaluation. Chaque action a un
responsable, une échéance, l'action qu'elle attend, et un état. « Faite » exige une **preuve**
(un compte rendu, un document, une date de réunion) ; « Bloquée » exige de dire ce qui bloque.
Le plan type est une proposition, datée d'après le début et la fin de la campagne : corrigez-le.
La direction écrit ; le responsable des bénévoles lit. Sous le plan, les **risques** : ce qui
peut arriver, sa probabilité, sa gravité, la parade prévue, qui s'en occupe.

**Le calendrier des publications** est la liste des **Textes**, rangée par jour prévu. Un
contenu a son jour prévu, puis son jour de diffusion quand il passe à « Publié » (aujourd'hui
par défaut). Le **pré-test** se note sur le contenu : auprès de qui le message a été essayé, ce
qui a changé. Noter le pré-test ou déplacer la date ne touche pas à la version validée.

**Les indicateurs** (**Résultats → Indicateurs**) : une définition, une source, une cible, une valeur
par semaine (S1 commence le jour du début). « Proposer les indicateurs types » en crée sept :

| Indicateur | Valeurs |
|---|---|
| Publications diffusées, directs tenus, séances de proximité, participations de proximité, bénévoles formés | Calculées sur ce que l'outil sait déjà |
| Portée du compte officiel, clics vers les services | Saisies chaque semaine, d'après les statistiques du compte officiel |

Vous ajoutez les vôtres. Trois règles : un indicateur est toujours un **total** ; s'il compte des
personnes, une valeur de 0 à 4 s'écrit « moins de 5 » ; il ne compte **jamais des résultats de
test, des diagnostics ou des statuts**, même en total (l'outil refuse ces libellés). Saisir les
totaux qu'un partenaire de santé vous transmet (personnes orientées, dépistages réalisés) reste
une décision de la direction et du juriste : aucun n'est proposé d'office. Un indicateur
« partagé » montre son total aux partenaires, dans leur espace.

**Les moyens** (espace **Budget**, réservé au propriétaire et à la direction). Le **budget** :
un poste par dépense, avec son montant prévu, engagé (commandé) et payé, en FCFA. Les
**partenariats** : pour chaque structure, ce qui est demandé, promis, reçu, la prochaine action
et sa date, et ce que la campagne lui doit en retour (son logo, un rapport). En tête : ce que le
budget prévoit, ce que les partenaires couvrent, ce qui reste à trouver, et ce qui reste en
caisse (reçu moins payé). Ce sont des montants que vous déclarez : l'outil ne paie rien et
n'encaisse rien, et les pièces comptables restent dans votre comptabilité. Le partenaire qui a
un accès voit sa propre ligne dans son espace, jamais le budget ni les autres partenaires.

**Pour les bénévoles** : `docs/campagnes-benevole-en-bref.md` tient sur une page, à imprimer ou à
envoyer en photo. Le reste de ce guide est pour l'équipe.

**Les fichiers** (**Cadrage → Fichiers**). Supports à diffuser, scripts, quiz, logos, preuves en
totaux : image, PDF, audio (une version enregistrée en bambara, par exemple) ou vidéo MP4,
20 Mo au plus par fichier (200 Mo pour une vidéo), 2 Go par campagne. Seuls le propriétaire et la direction déposent,
en attestant que les personnes qu'on y voit ont accepté d'y apparaître et qu'il ne contient
aucune information de santé sur une personne : une vidéo tournée avec vos intervenants, leur
visage à l'écran, est admise ; **jamais une liste de noms ni une feuille de présence remplie**. Pour chaque fichier, vous décidez s'il est remis aux bénévoles (ils le
téléchargent dans **Moi → Textes et images à partager**) et aux partenaires (dans leur
espace). Un fichier **joint à un contenu** fait partie de sa version : le déposer ou le retirer
la remet à valider, et les bénévoles ne le reçoivent qu'une fois la version validée. Une image
est réenregistrée sans ses métadonnées (position, appareil) ; l'empreinte affichée permet de
vérifier qu'un fichier reçu est bien celui déposé. Aucun fichier n'a d'adresse publique.

**Un dossier entier, sans tri.** Choisissez tout le dossier de la semaine (**Tout un dossier,
sans le trier**), ou quelques fichiers. Le site mesure chaque fichier et propose ses réseaux :

- vertical (9:16) : TikTok, Reels Instagram et Facebook, stories, Shorts YouTube, statut WhatsApp ;
- portrait (4:5) ou carré : fils Instagram et Facebook ;
- horizontal (16:9) : Facebook, LinkedIn, YouTube, X ;
- PDF : LinkedIn.

Le nom du fichier affine la proposition (« Instagram-Facebook_STORY_… » garde les stories
d'Instagram et de Facebook ; « TikTok-Reels-…_VIDEO » garde TikTok et les Reels). Le jour de
publication se lit dans le dossier (« J16_Mer-16-dec », « 2026-12-16 », ou « J16 » compté depuis
le début de la campagne). Un fichier présent deux fois (le dossier du jour et sa copie triée) ne
part qu'une fois ; une image « COUVERTURE » devient la miniature de la vidéo de son dossier ; les
légendes et fiches en texte sont laissées de côté.

**À vérifier avant de déposer** montre un tableau : chaque réseau proposé est une pastille,
pleine s'il est retenu ; touchez-la pour l'enlever ou la remettre, ou ajoutez-en un avec
**+ autre**. Corrigez le jour si besoin, décochez un fichier à ne pas envoyer, puis **Valider et
déposer**. Les fichiers partent un par un, avec l'avancement affiché ; ceux qui échouent sont
listés. Un fichier déjà sur le site n'est pas copié une seconde fois : ce nouvel envoi complète
seulement ses réseaux et son jour s'ils manquaient. La liste des fichiers est rangée par jour.

Sans réseau retenu, un support vaut pour tous. Une mission digitale remet au bénévole la version
faite pour son réseau et son format, et dans **Supports à télécharger** il peut filtrer par son
réseau et par jour.

**Rattrapage.** Les supports déjà déposés sans réseau apparaissent dans **Supports déposés sans
réseau** : **Proposer leurs réseaux** les mesure et remplit le même tableau, à vérifier, puis
**Valider et enregistrer**. Pour leur donner leur jour, déposez de nouveau le dossier de la
semaine.

**Les vidéos et leurs miniatures.** En déposant une vidéo, ajoutez sa **miniature** (une image
PNG, JPEG ou WebP) : c'est l'aperçu que les bénévoles voient avant de la télécharger. Elle se
change ensuite avec **Changer la miniature** sur la fiche de la vidéo. Sur la vidéo d'un texte
déjà validé, changer la miniature remet le texte à valider, comme un fichier ajouté : tout ce que
voient les bénévoles et les partenaires passe par la relecture. Pour ne pas remplir le
serveur, **les vidéos et leurs miniatures sont retirées un jour après la clôture** de la
campagne (entretien de la nuit) : une fois la campagne clôturée, chaque bénévole voit jusqu'à
quand la récupérer. Les autres fichiers (affiches, PDF, logos) restent. Rouvrir la campagne
avant ce délai garde les vidéos ; le délai repart de la clôture suivante. Il se règle avec
`CAMPAGNES_VIDEOS_JOURS_APRES_CLOTURE` dans `infra/.env`.

**Le point du jour.** La vue d'ensemble s'ouvre sur **À traiter** : actions en retard ou
bloquées, activités à préparer dans les sept jours, lieux sans autorisation, contenus à valider
ou en retard, signalements, demandes de bénévoles, relevés à relire, risques, partenaires à
relancer, contreparties dues, postes du budget dépassés. C'est l'ordre du jour du point d'équipe.

## 4. Faire entrer l'équipe, les bénévoles, les partenaires

**Ouvrir le recrutement.** Dans la vue d'ensemble de la campagne, « Ouvrir le recrutement » donne
son lien d'inscription et un message prêt à copier (WhatsApp, SMS). Toute personne qui a ce lien
crée son compte, lit la notice et envoie sa demande (**Ma demande**). Un bénévole y propose sa
fiche (prénom, nom, zone, disponibilités), lit la **charte du bénévole** et déclare avoir 18 ans
ou plus ; son numéro est celui de son compte, il ne le retape pas. Rien ne lui est ouvert avant
votre décision. L'outil n'envoie aucun message : prévenez-le par votre canal habituel une fois sa
demande acceptée.

**Qui la notice cite.** Dans **Accès → Notice**, le propriétaire écrit le responsable des données
et le contact à qui chacun s'adresse pour consulter, corriger ou retirer sa demande. Tant que l'un
des deux manque, un rappel interne s'affiche dans cet onglet, jamais aux bénévoles. Faites-les relire par un juriste.
Changer ces lignes change la notice : une personne en train de lire l'ancienne la relit.

**Examiner.** Dans **Accès → Demandes**, les demandes en attente se lisent dans leur ordre
d'arrivée, par page de 25, avec un filtre par campagne et une recherche par nom. Chaque demande
montre le **numéro du compte** : avant d'accepter quelqu'un que vous ne connaissez pas,
rappelez-le. « Examiner », puis :

| Pour | Rôle | À préciser | Ce qu'il voit |
|---|---|---|---|
| Un bénévole | Bénévole | Ses campagnes (celle qu'il a nommée est proposée) ; sa fiche : celle de l'annuaire qui porte son numéro, choisie à l'examen de sa demande seule, sinon créée à partir de sa demande par le responsable de l'annuaire | Sa fiche, ses missions, les publications proposées, ses propres relevés |
| Qui organise le terrain | Responsable bénévoles | Ses campagnes, ou toutes | Le cadrage, les activités, les missions, l'annuaire de ses campagnes, les plans publiés |
| Qui décide avec vous | Direction | Ses campagnes, ou toutes | Tout ce qui précède, plus les accords, les contenus, les plans, la relecture, le bilan ; avec « toutes les campagnes », elle gère aussi les accès |
| Un partenaire | Partenaire | Sa structure (à créer dans Structures) et ses campagnes | Les activités que vous partagez et les totaux relus, si l'espace partenaire de la campagne est ouvert |

**En nombre.** Deux moyens évitent de retaper mille fiches :

- **Accepter en lot** : cochez les demandes de bénévoles affichées (ou toutes), puis « Accepter
  ces N bénévoles ». Chacun reçoit la campagne qu'il a nommée, et sa fiche est créée à partir de
  sa demande, si vous tenez l'annuaire. Une demande qui ne passe pas est rendue avec sa raison ;
  les autres entrent. Une demande dont le numéro est déjà dans l'annuaire (« Déjà dans
  l'annuaire ») n'entre jamais en lot : le numéro d'un compte n'est pas vérifié, et quelqu'un
  pourrait s'être inscrit avec celui d'un bénévole importé. Ouvrez-la seule, comparez la demande
  à la fiche, rappelez la personne en cas de doute, puis acceptez-la avec sa fiche.
- **Importer une liste** (Bénévoles → Importer une liste, pour le responsable de l'annuaire) :
  collez les lignes d'un tableur ou choisissez un fichier CSV (prénom, nom, téléphone, zone,
  équipe, disponibilités, rôle ; 500 lignes par envoi). Les lignes valides entrent, les autres
  sont rendues avec leur numéro de ligne. Quand une de ces personnes demandera son espace, sa
  fiche sera reconnue par son numéro (« Déjà dans l'annuaire »).

Un accès se modifie, reçoit une échéance ou se retire dans **Accès → Accès donnés** (recherche
par nom). Personne ne décide de sa propre demande ni ne modifie son propre accès.

**Double casquette : l'équipe publie aussi.** Un membre de la direction ou un responsable des
bénévoles peut prendre des missions sans second compte : l'onglet **Missions** (téléphone) ou
**Mon espace** (ordinateur) ouvre l'écran du bénévole, et sa fiche se crée à son premier passage.
C'est facultatif. Il garde son rôle et compte dans les rappels comme les autres bénévoles. Le
propriétaire, lui, n'a pas cette casquette : pour publier, il demande un accès de bénévole avec un
autre compte.

**Voir comme un bénévole ou un partenaire.** Sur la vue d'ensemble d'une campagne, le
propriétaire et la direction ont « Voir comme un bénévole » et « Voir comme un partenaire ».
L'écran qui s'ouvre est celui du bénévole (**Aujourd'hui**) ou de l'espace partenaire, avec les
mêmes données : les publications proposées ce jour-là et les supports remis, ou les activités
partagées, les totaux relus et les documents remis. Un bandeau rappelle qu'il s'agit d'un aperçu :
rien n'y est enregistré, « Je publie celle-ci » ne prend aucune mission. Le bénévole de l'aperçu
n'a encore rien pris ; pour le partenaire, choisissez la structure dont vous voulez voir l'espace
(chacune ne voit que sa propre ligne de soutien). Si la campagne est en brouillon ou si son espace
partenaire est fermé, le bandeau le dit : le vrai bénévole ou partenaire ne la voit pas encore.

**Mot de passe oublié.** Avec un compte SMS, la personne reçoit un code. Sans, l'exploitant du
serveur lui lit un code de secours (`docs/exploitation.md`) : elle choisit « J'ai déjà un code ».

### Les catalogues, la page d'accueil et les propositions

**Deux catalogues, lisibles sans compte.** « Campagnes » (`/decouvrir`) montre les campagnes dont les
inscriptions sont ouvertes ; chacune range ses missions. « Missions » (`/missions`) les montre toutes,
avec une recherche et des filtres (disponibilité, sur le terrain ou en ligne, type, campagne, commune).
Cinq types, toujours de la même couleur :

| Famille | Types |
|---|---|
| Sur le terrain | Action de terrain, formation |
| En ligne | Création de contenu, publication, direct |

Une activité entre au catalogue quand elle a un nombre dans **Bénévoles cherchés** (Bénévoles →
Activités) ; une publication, quand sa journée est lancée. Sans compte, on lit la commune, jamais le
lieu exact ni le nom du référent. Un bénévole déjà accepté qui s'inscrit à une mission d'une autre
campagne ouverte la rejoint aussitôt ; une personne sans espace passe par la demande.

**Ce que proposent les partenaires.** Depuis une mission, un partenaire propose d'y prendre part ;
depuis son espace, il propose sa campagne de sensibilisation. Rien ne s'ouvre sans la réponse du
propriétaire, dans **Mon espace → Propositions des partenaires** : une participation acceptée devient un
partenariat promis, une campagne acceptée s'ouvre en brouillon.

**Les événements** (`/evenements`) : webinaires, exposés et lives, en deux espaces, Sensibilisation et
Formation. Ils sont ouverts au public, à la différence des missions, qui cherchent des bénévoles. La
direction les prépare dans **Publications → Événements**. Un événement appartient à une campagne et en
suit le cadrage : il ne s'annonce qu'une fois la campagne déclarée prête, donc accordée et relue. Le
jour, le lieu, l'intervenant et les co-organisateurs se lisent sans compte : demandez l'accord de
l'intervenant. Un compte Yasal suffit pour s'inscrire, sans attendre de réponse. Le lien pour rejoindre
est donné à l'inscription ; celui d'un live est public. L'outil ne garde que le nom des inscrits, et
l'efface 30 jours après. Ensuite, la direction note combien de personnes sont venues (« moins de 5 »
de 0 à 4), ce qui s'est dit et le lien pour revoir, puis choisit l'état « Tenu ».

**Les rapports** (`/rapports`) racontent les campagnes pour que d'autres s'en servent : ce qui s'est
passé, ce que l'on a appris, ce qui peut se reprendre, et les événements à revoir. Ils s'écrivent dans
**Résultats → Rapport à publier**, dès que la campagne a commencé. Les chiffres viennent du bilan et se
figent à chaque publication ; ni nom de bénévole, ni budget. Ce rapport public se retire quand on veut ;
le rapport complet en PDF reste réservé à l'équipe.

**La page d'accueil** se compose dans **Mon espace → Page d'accueil** (propriétaire) : la grande image
du haut, les publications, les publicités (toujours marquées « Publicité »), avec image, lien et dates.
Tout y est public.

## 5. Pendant la campagne

**Cinq espaces.** Une campagne est rangée par métier. Chacun n'ouvre que ses espaces : ce qui ne le
concerne pas ne s'affiche pas, et le serveur le refuse aussi.

| Espace | Ce qu'on y fait | Rubriques |
| --- | --- | --- |
| **Cadrage** | Suivre les étapes avant le lancement, consigner les accords, lancer | Cadrage et identité, Plan d'action, Textes, Fichiers, Bibliothèque |
| **Publications** | Écrire une publication et l'envoyer ou la programmer ; voir celles qui sont ouvertes ou prévues | Envoyer un texte déjà prêt, Calendrier et cibles, Événements, Chiffres déclarés |
| **Bénévoles** | Voir qui a publié, relancer sur WhatsApp, ouvrir le recrutement, tenir le terrain | Bénévoles par niveau, Activités, Missions de terrain, Équipe et présences, Signalements |
| **Budget** | Noter les dépenses, suivre les partenaires | |
| **Résultats** | Lire les chiffres et préparer le rapport | Indicateurs, Statistiques des chaînes, Rapport à publier, Bilan détaillé |

Chaque espace commence par **À faire** : ce qui y attend, avec le bouton qui le règle. En haut, un
lien ramène d'où l'on vient. Au bas d'une rubrique, **Voir aussi** mène à celles qui la complètent.

**Qui voit quoi.**

| Personne | Ce qu'elle ouvre |
| --- | --- |
| Propriétaire | Tout. Sa vue d'ensemble montre d'abord ce qui attend sa décision, puis une porte par espace : son état et le nombre de points à traiter |
| Direction | Tous les espaces de ses campagnes, ou seulement ceux choisis dans son accès |
| Trésorier | Le budget, directement. Il peut prendre des missions s'il le veut (onglet **Missions**) |
| Responsable des bénévoles | L'espace Bénévoles, et le cadrage en lecture |
| Bénévole | Ses missions, ses messages et sa page |
| Partenaire | Ce que la direction partage avec sa structure |

Pour limiter un membre de la direction : **Accès → Accès donnés → Modifier**, puis « Ce que cette
personne voit » (Direction : tout, Trésorier, Chargé des publications, Chargé du cadrage, ou à la
carte). Un membre limité ne donne pas d'accès. Les adresses des anciens écrans mènent au bon espace.

Le bénévole a trois pages : **Aujourd'hui** (ce qu'il a à faire), **Messages** et **Moi** (son
attestation, ses réseaux, ses publications, les textes et fichiers, signaler un problème).

**Nouvelle publication** (espace Publications, propriétaire et direction) tient sur un écran : le texte
(nouveau ou déjà validé), un visuel, une vidéo ou un son si l'on veut (avec l'attestation), les
réseaux (ceux de la dernière fois sont cochés), puis **Envoyer maintenant**, que les bénévoles
voient tout de suite, ou **Programmer**, qui l'ouvre seule au jour et à l'heure choisis. Le texte
s'adapte par réseau (« Adapter »). Les réglages rares sont sous **Options** : mission ouverte
plusieurs jours, heure limite des preuves, consignes. « Enregistrer en brouillon » garde le
travail. Une heure déjà passée est refusée. Un texte déjà validé repart sans nouvelle
validation ; seul un texte nouveau ou modifié la demande.

**Les heures d'une mission**, à l'heure de Bamako, quand rien d'autre n'est choisi : elle ouvre à
la publication (ou à l'heure programmée, 10 h d'habitude), **ne prend plus de choix à 22 h** son
dernier jour, et **ses preuves sont acceptées jusqu'au lendemain à 10 h**, juste avant l'ouverture
de la mission suivante. Qui publie le soir garde donc la nuit et le début de matinée pour envoyer
sa preuve. Passé 22 h, une mission du jour ne se publie plus sans heure de fermeture : l'outil
propose de la programmer pour le lendemain. Dans « Calendrier », « Modifier » un plan permet de
choisir une autre heure de fermeture ou une autre limite pour les rapports.
Plusieurs missions peuvent couvrir le même jour. Une mission de longue durée se prend une fois par
bénévole, n'importe quel jour de sa période.

**Qui publie seul.** Le propriétaire publie sans accord : sa publication vaut validation du texte.
La direction aussi, sauf si l'organisation qui porte la campagne demande l'accord du propriétaire
(**Structures**, case « Les missions publiées par la direction de ses campagnes attendent mon
accord », que seul le propriétaire coche). Ses missions qui portent un texte nouveau ou modifié
passent alors « À valider » : le propriétaire les trouve sous **À valider**, en haut de la vue d'ensemble, ou dans
**Calendrier et cibles**, et les publie ou les renvoie en brouillon. Une mission faite d'un texte déjà
validé, à sa version validée, s'ouvre sans nouvel accord.

**Valider une fois, pas à chaque publication.** Après le lancement, la validation ne reste qu'à
trois endroits : un message de santé avant sa première publication (et après toute
modification), un relevé déclaré par un bénévole avant qu'il compte dans les chiffres, la fiche
d'un nouveau bénévole. Les prérequis et les accords du lancement se font une fois : ils
restent dans l'espace **Cadrage**, que l'équipe n'ouvre plus chaque jour. Quand la campagne exige la relecture d'un professionnel de santé,
l'auteur la coche et nomme le professionnel dans l'écran de publication.

**Les chaînes.** Chaque structure partenaire qui a un accès à la campagne a sa chaîne, comme un
vidéaste a la sienne ; YASAL a la sienne aussi. Dans son espace, le partenaire touche « Publier
une mission sur ma chaîne » : le même écran. Sa mission attend toujours l'accord
du propriétaire, qui veille à ce qu'un message de santé soit juste.

**La Bibliothèque** (Cadrage → Bibliothèque ; pour un bénévole, dans **Moi** ;
pour un partenaire, dans son espace) : les textes publiés et leurs visuels, vidéos et sons,
rangés par chaîne. Chacun les lit, copie le texte et télécharge les fichiers qui lui sont remis,
sans prendre de mission. Celui qui a déposé un texte le retire ; le propriétaire peut tout
retirer, et remettre. Un texte retiré n'est plus remis à personne et ses missions ne sont plus
proposées ; les preuves déjà reçues restent comptées. Les versions, la validation et le
calendrier des textes sont dans **Cadrage → Textes**.

**Trois natures d'activité.** Une activité est une **séance de terrain** (causerie, stand), une
**formation des bénévoles** ou un **direct en ligne** (le canal se note comme lieu). Le bilan les
compte à part : un bénévole formé ou une vue en direct n'est pas une participation de proximité.
Un bénévole noté présent à une formation compte comme formé.

**Laisser les bénévoles s'inscrire.** Dans une activité, « Bénévoles cherchés » dit combien de places
sont à prendre. Les bénévoles de la campagne la voient sous **Missions à prendre** et touchent
« Je participe » : ils sont inscrits et confirmés, jusqu'à la dernière place. Sans nombre, l'activité
ne leur est pas proposée.

**Sur le terrain.** Dans **Bénévoles → Missions de terrain**, « Confier une mission » : un bénévole, une activité, ce
qu'il fait, le jour, l'heure, le référent. Le bénévole la voit dans **Aujourd'hui** et confirme
ou décline. Changer le jour, l'heure ou l'activité lui redemande sa confirmation. Après
l'activité : « Modifier, noter la présence » (réalisée, présent, heures), et dans **Activités**,
le comptage observé avec sa preuve (la feuille de comptage, pas une liste de noms).

**En équipe.** Dans **Bénévoles → Équipe et présences** (ou « Équipe et présences » sur une
activité) :

- **confier la même mission à une équipe**, à une zone, ou à tous les bénévoles dont l'accès
  nomme la campagne (200 par envoi) ; qui a déjà une mission pour cette activité n'en reçoit pas
  une seconde ;
- **imprimer la feuille de présence** (PDF) : les bénévoles attendus, leur numéro, une case à
  cocher. Elle sert là où le réseau manque. C'est un document nominatif : son édition est
  journalisée, et il se détruit une fois les présences saisies ;
- **noter les présences d'un coup**, le jour de l'activité ou après : « Tous présents », puis
  corriger les absents et les heures. « Présent » passe la mission à « Réalisée ».

**Signalements.** Un bénévole signale un danger, un comportement déplacé, un souci de matériel
ou d'organisation depuis **Signaler un problème** (200 caractères, jamais d'information de
santé). Seuls le propriétaire et la direction le lisent, dans **Bénévoles → Signalements** de la
campagne : le référent du bénévole peut être concerné. Répondez, puis clôturez : la personne lit
la réponse dans son espace. Ce n'est pas un numéro d'urgence, et l'écran le dit.

**Rappels dans l'application et alarme.** « Mes missions » montre au bénévole
ce qu'il a à faire : ses missions d'aujourd'hui et de demain, les publications du jour prêtes (ou
l'heure à laquelle elles ouvriront), les preuves qu'il lui reste à envoyer. Ce sont les mêmes
rappels que le bot Telegram, calculés à l'ouverture : rien n'est envoyé ni gardé. Sur chaque
mission à venir, **⏰ Me prévenir** ajoute la mission à l'agenda de son téléphone avec une
alarme (à l'heure, 15 ou 30 minutes, 1 ou 2 heures avant, ou la veille) : le téléphone sonne même
application fermée et sans réseau. Une mission digitale commence à l'ouverture de son plan, sinon
à 10 h. Le rappel d'une preuve dit jusqu'à quand elle est acceptée (« avant demain 10:00 ») et
disparaît quand les rapports sont fermés.

**Ce qui reste à faire.** En haut de chaque espace, l'équipe voit ce qui y attend une action,
chaque ligne avec son bouton :
demandes d'accès, publications sans preuve sur sept jours, bénévoles à relancer, relevés à relire
(pilotage), présences à noter, jours de la semaine sans publication prévue. La vue
d'ensemble compte ces points par espace. Elle montre aussi l'état des publications du jour et celles programmées, les activités de terrain des trois prochains
jours avec le nombre de bénévoles confiés (en rouge s'il n'y en a aucun), et le nombre de
bénévoles. Aucun nom sur ce tableau : ils sont un clic plus loin.

**Bénévoles par niveau.** Dans **Bénévoles → Bénévoles par niveau**, chaque bénévole de la
campagne a un niveau calculé à partir de ce qu'il a fait : Nouveau (aucune mission), À démarrer,
Débutant, Actif, Pilier. Barème : présence notée 3 points, publication relue 3, déclarée pas
encore relue 1, absence −2, publication passée sans preuve −1. La fiabilité est la part des
missions passées tenues. « À relancer » réunit ceux qui ont une preuve en retard, deux absences,
ou moins de la moitié de leurs missions tenues ; un bouton prépare le message WhatsApp. Le
classement se filtre par activité (terrain, digital), par zone ou équipe. Rien n'est écrit sur la
fiche : le niveau disparaît avec les missions à la fin de la conservation.

**Sur les réseaux.** Dans **Publications → Calendrier et cibles**, « Composer un plan » pour un jour : une offre par réseau
et par format, chacune avec un contenu validé ; un bénévole prend une offre, ou plusieurs si vous
le permettez. « Publié » ouvre le choix, « Fermé » l'arrête. **Programmer** : donnez au plan une
heure d'ouverture et une heure de fermeture (heure du Mali) ; publié à l'avance, il reste
« Programmé » et caché aux bénévoles jusqu'à l'ouverture, puis ne prend plus de choix à la
fermeture, à 22 h si vous n'en avez pas choisi (ceux qui ont choisi déclarent toujours leur
publication, tant que les rapports sont ouverts). L'annonce Telegram du matin
dit l'heure d'ouverture d'un plan programmé plus tard dans la journée. Pour les jours suivants,
« Copier pour un autre jour » reprend les offres d'un plan sur le premier jour libre ; le contenu
prévu ce jour-là dans **Textes** (avec son lien) est mis sur chaque offre, sinon « Le même
contenu pour toutes les offres » le choisit d'un coup. Le bénévole, dans
**Aujourd'hui**, touche « Publier sur … » : l'outil prend la mission, copie le texte et ouvre le
partage du téléphone avec les fichiers. Il publie sur son propre compte, revient et touche « Oui,
c'est publié ». Dans **Moi → Mes publications et mes points**, il peut ajouter **son compte rendu** : quelques
mots (200 caractères) sur ce qui a marché ou une difficulté, jamais un nom ni une information de
santé. Il peut joindre **une capture d'écran** ; la direction l'ouvre dans **Chiffres déclarés**
(« Voir la capture d'écran »).

**« Combien de vues ? »** (dans **Aujourd'hui**, côté bénévole) : toutes les
publications dont les preuves sont ouvertes, sur un seul écran. Les chiffres de la dernière fois
sont déjà remplis (ils sont cumulatifs) ; le bénévole change ce qui a bougé, ajoute le lien s'il
manque et, s'il veut, une capture, puis touche **Envoyer** une seule fois. Le jour et l'heure de
publication viennent de « Oui, c'est publié » ; une publication pas encore marquée se coche « Je l'ai
publiée ». Rien n'est envoyé pour une publication qui n'a pas changé. Chaque soir à l'heure des rappels, le bot
Telegram rappelle à chacun ses publications restées sans preuve, tant que leur mission accepte
encore les rapports.
**Contenu complet de la mission** : un contenu a un titre, un texte, des mots-clés et mots-dièse
(validés avec le texte) et ses fichiers (vidéo, visuel, son) déposés dans **Fichiers** et
rattachés au contenu, remis aux bénévoles : la mission les propose au téléchargement, et « Copier
le texte » copie le texte avec ses mots-clés. Une publication d'un jour passé ne se
prend plus. **La preuve, elle, s'envoie tant que la mission accepte les rapports** : par défaut
jusqu'au lendemain du dernier jour du plan, à 10 h, ou jusqu'au jour et à l'heure choisis dans le
plan (« Rapports acceptés jusqu'au », que vous pouvez prolonger, ou avancer pour fermer). La
publication peut dater du jour prévu ou d'après ; la mission affiche la date limite, et après
elle le bénévole lit que les rapports sont fermés et que son référent peut les rouvrir. Avec le bot Telegram, les bénévoles qui
n'ont encore rien pris reçoivent à 10 h « les publications du jour sont prêtes » ; si la mission
est lancée un peu plus tard, le message part dès qu'elle est publiée. Dans
**Chiffres déclarés**, vous lisez le compte rendu, ouvrez le lien, puis « Confirmer ce relevé » ou « Ne
pas retenir » avec un motif. Le compte rendu n'entre ni dans les totaux, ni dans le journal, ni
dans l'export ; il s'efface avec le relevé.

Trois règles que l'outil applique seul :

- un compteur de 0 à 4 s'écrit « moins de 5 » ; un total qui en contient est donné « au moins N » ;
- une même publication ne compte qu'une fois (le lien sert à cela) ;
- un nouveau relevé remplace le précédent (les compteurs des réseaux sont cumulatifs), et seul
  ce que vous avez confirmé entre dans la colonne « Relu ».

### Messages

L'onglet **Messages** (en haut de chaque écran, avec le nombre de messages à lire) réunit les
discussions de vos campagnes :

- **trois salons par campagne**, ouverts d'office : « Équipe de coordination » (propriétaire,
  direction, responsable des bénévoles), « Bénévoles » (la coordination et les bénévoles de la
  campagne), « Partenaires » (la coordination et les partenaires, si l'espace partenaire est
  ouvert). Qui perd son accès ne lit plus les salons de la campagne ;
- **les messages privés** : la coordination écrit à toute personne habilitée sur la campagne ; un
  bénévole ou un partenaire écrit à la coordination. Deux bénévoles ne s'écrivent pas en privé
  dans l'outil ;
- répondre en citant un message, **épingler** une consigne en haut du fil (coordination),
  marquer un message **important**, **chercher** un mot dans toutes ses discussions ;
- « **Lu par** » : l'auteur et la coordination voient combien de personnes ont lu un message ;
- un salon peut être **réservé à la coordination** (salon d'annonces) : les bénévoles lisent et
  répondent en privé ;
- **Alertes** : une personne reliée au bot Telegram est prévenue d'un nouveau message, sans son
  texte, une seule fois tant qu'elle n'a pas ouvert le fil ; « Alertes » sur un fil les coupe ;
- un message ne se modifie pas : son auteur, ou la coordination, le **retire** avec un motif
  (noté au journal) ; le texte disparaît pour tout le monde.

Pas d'information de santé dans les messages, ni la sienne ni celle d'une personne rencontrée.
Les discussions s'effacent avec les données nominatives de la campagne ; une personne qui
efface ses données efface aussi le texte de ses messages.

## 6. Mesurer et clore

**Digital** montre, par réseau, format et compteur : la cible (« Fixer les cibles »), le déclaré
et le relu. **Bilan** rassemble le terrain (séances, participations prévues et observées), la
diffusion (contenus publiés, directs tenus), les bénévoles (missions, heures, bénévoles formés),
l'avis des bénévoles et le digital ; il s'imprime et son tableau digital s'exporte en CSV.

**Statistiques** (Résultats → Statistiques des chaînes) montre chaque chaîne comme un tableau de bord de
chaîne vidéo : YASAL, puis chaque partenaire qui a publié une mission. Sur 7, 28 ou 90 jours :
les vues, les réactions, partages et commentaires, les publications (dont confirmées), les
bénévoles mobilisés, les vues jour par jour, les missions qui ont le plus porté et la répartition
par réseau. Les chiffres viennent des relevés (jour de publication) ; un total qui contient un
« moins de 5 » se lit « au moins », et un nombre de publications ou de bénévoles sous 5 s'écrit
« moins de 5 ». Le partenaire voit les mêmes chiffres pour sa seule chaîne (Espace partenaire →
Statistiques de ma chaîne), jamais un nom de bénévole.

**Le rapport de campagne** (PDF, depuis la vue d'ensemble ou le bilan) rassemble le cadrage, ce
qui a été fait, les indicateurs par semaine, le plan d'action, les risques, le budget, les
partenariats, l'avis des bénévoles et l'évaluation. Il ne contient aucune fiche de bénévole : il
se remet à une structure ou à un partenaire (retirez le budget avant, si vous ne le partagez
pas).

**L'export de la campagne** (ZIP, depuis le bilan) garde hors de l'outil tout ce qui n'est pas
nominatif : cadrage, activités, contenus, plans digitaux, plan d'action, risques, indicateurs,
budget, partenariats, bilan, rapport, en fichiers qu'un tableur ouvre, et les fichiers de la
campagne si vous le demandez (60 Mo au plus). Il ne contient ni fiche de bénévole, ni mission
nommée, ni relevé, ni signalement : ces données ont leur durée de conservation et ne sortent
pas de l'outil.

**L'évaluation.** Dans la vue d'ensemble, « Évaluation » : ce que l'on retient, les suites à
donner. Elle s'écrit pendant la campagne ou après sa clôture. **Clôturer** arrête les activités,
les missions et les relevés ; le plan, les risques, les valeurs des indicateurs et l'évaluation
se complètent encore, jusqu'à l'**archivage**, qui fige tout.

**L'identité de la campagne.** Dans **Cadrage → Cadrage et identité**, rubrique « Identité et
attestations » : le logo (une image déposée, ou les initiales de la campagne), la couleur (une
teinte assez foncée pour qu'un texte blanc se lise dessus), le slogan ou le mot-dièse, et la
fonction et le nom de la personne qui signe les attestations. Ils apparaissent en tête des pages
de la campagne, sur l'écran « Mes missions » des bénévoles, dans l'espace partenaire, sur la page
de demande d'espace et sur les attestations. « Voir une attestation d'exemple » télécharge un
aperçu sans valeur.

**Les logos de l'attestation.** Juste dessous, rubrique « Logos sur l'attestation » : la
structure qui porte la campagne (en haut à droite, à la place de son nom), le symbole du thème
(le ruban, à côté du logo de la campagne) et jusqu'à quatre partenaires (en bas, « En partenariat
avec »). Chaque logo est une image des fichiers de la campagne ; un PNG transparent se lit le
mieux, et un logo blanc est posé tout seul sur une plaque sombre. Un partenaire ne s'enregistre
qu'avec son accord écrit (courrier, date) : aucun partenaire n'est affiché sans lui.

**Le kit de la campagne.** La page **/kit/CA-…**, ouverte depuis le cadrage, l'espace des
bénévoles (une fois la campagne lancée) et l'espace partenaire, propose seize modèles, rangés en
quatre groupes : cadres pour les photos (story, story à écharpe, filtre Snapchat, carré,
horizontal, photo de profil), habillage des vidéos (carton d'ouverture, bandeaux vertical et
horizontal, titre de chapitre, carton de fin), publications prêtes à partager (message en grand,
chiffre clé, couverture de page Facebook) et autocollants (badge rond, autocollant message).
Chacun existe à la couleur de la campagne, sur fond sombre ou sur fond clair, reprend le logo,
le symbole du thème et la structure porteuse, et ses deux lignes de texte s'adaptent avant le
téléchargement (PNG transparent, à superposer dans CapCut, TikTok, Reels ou WhatsApp). « Tout le
kit (ZIP) » donne tous les modèles dans les trois variantes (48 images), avec un mode d'emploi. Les images
sont dessinées à la demande : rien n'est gardé, et une nouvelle couleur ou un nouveau logo
change le kit aussitôt.

**L'attestation.** Chaque bénévole télécharge son attestation de participation (PDF) depuis
**Moi**, dès une première mission tenue ou une première publication
déclarée. Elle reprend ce que la coordination a consigné (formations suivies, missions tenues,
heures, publications), aux couleurs de la campagne, avec le signataire et, si son accord est
consigné, le professionnel qui a relu les messages. Son numéro (AT-101-3F9A2C71) reste le même
d'un téléchargement à l'autre ; le QR code imprimé mène à **/verifier**, où chacun, sans compte,
vérifie qu'elle est authentique (campagne, date, prénom et initiale du nom). Pour un bénévole sans
compte, la coordination la remet : dans **Missions**, sur une de ses missions réalisées,
« Attestation (PDF) ». **Toutes les attestations (PDF)** donne, en un fichier, une page par
bénévole qui a tenu une mission ou déclaré une publication : à imprimer, signer et tamponner.
Elle se télécharge avant la fin de conservation : ensuite, les missions sont effacées, et le
numéro reste vérifiable sans le nom.

**Quand l'attestation se débloque.** Dans **Cadrage**, rubrique « Quand l'attestation se
débloque », le pilotage fixe le nombre de jours de participation qui la débloquent (par exemple
8 pour une campagne de 15 jours ; 1 par défaut, dès une première mission). Un jour compte dès
qu'une présence est notée ou qu'une publication est déclarée, une seule fois par jour. Puis il
choisit quand le bénévole peut la télécharger : dès le seuil atteint, à la fin de la campagne, ou
quand la coordination l'ouvre (bouton « Ouvrir les téléchargements »). Le bénévole voit sa
progression dans **Mon engagement** (jours faits sur jours requis, une barre sur la durée de la
campagne), ses points, et un message qui l'encourage à aller jusqu'au bout : chaque jour de plus
figure sur l'attestation et lui donne des points. La coordination peut toujours remettre
l'attestation d'un bénévole qui a atteint le seuil, même téléchargements fermés.

**Campagne rémunérée.** Dans la même rubrique, cocher « Campagne rémunérée » (par un partenaire
ou par l'organisation) affiche dans **Bénévoles** la liste des bénévoles prioritaires : ceux de
l'annuaire qui ont le plus de points, toutes campagnes réunies, avec ceux déjà dans la campagne.
L'outil ne gère pas les paiements.

**L'avis des bénévoles.** La dernière semaine de la campagne, chaque bénévole peut répondre à
quatre questions fermées. Ses réponses s'ajoutent à des totaux : l'outil note seulement qu'il a
répondu. Le bilan les montre à partir de cinq réponses ; en dessous, « moins de 5 ».

« Mettre en pause » suspend une campagne en cours : les bénévoles ne prennent plus de nouvelle
publication et ne reçoivent plus de rappel ; la coordination continue de préparer, puis
« Réactiver la campagne ». « Clôturer la campagne » arrête toute modification ; « Rouvrir la
campagne » la remet en cours tant qu'elle n'est pas archivée et que ses données n'ont pas été
effacées ; « Archiver » la range, définitivement. Les missions et les
relevés restent modifiables jusqu'à la fin de conservation (30 jours après la fin de la
campagne, ou la date fixée dans le cadrage). Le lendemain, la nuit, l'outil efface ce qui
désigne des bénévoles dans cette campagne : missions, relevés, signalements, accès des bénévoles
qui n'avaient qu'elle (avec leur demande), fiches de ceux qui n'ont plus ni mission ni accès
ailleurs. Le bilan et le tableau des indicateurs
sont figés juste avant et restent lisibles ; la direction, le responsable et le partenaire gardent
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

## 7. Ce que l'équipe doit savoir

- Jamais d'information de santé, sur personne : ni dans un nom d'activité, ni dans une consigne,
  ni dans le mot écrit à une personne refusée. L'outil refuse les champs imprévus et limite les
  textes, il ne lit pas ce que vous écrivez.
- Jamais de mot de passe ni d'accès au compte d'un bénévole : un relevé est une déclaration. Le
  bénévole peut y joindre une capture d'écran de sa publication (image de 5 Mo au plus,
  réencodée sans métadonnée) : seuls lui et le pilotage la voient, elle s'efface avec le relevé.
- Une vue n'est pas une personne ; les totaux de deux réseaux ne s'additionnent pas.
- Un message d'erreur « Cette fiche a changé depuis votre lecture » veut dire que quelqu'un
  d'autre a enregistré entre-temps : rien n'est perdu chez lui, votre saisie est à refaire.
- **Session fermée après 15 minutes sans activité**, pour le propriétaire, la direction et le
  responsable des bénévoles : ces rôles voient l'annuaire. Un appui, une frappe ou un défilement
  compte comme une activité, dans n'importe quel onglet. Après la fermeture, la page de
  connexion ramène où vous étiez. Un bénévole ou un partenaire n'est pas concerné. Fermez quand
  même votre session (« Se déconnecter ») sur un poste partagé.
- **Saisie du cadrage retrouvée** : si la page se ferme pendant que vous remplissez le cadrage
  (fermeture pour inactivité, coupure, onglet fermé par erreur), l'outil propose au retour
  « Reprendre cette saisie ». La copie reste sur l'appareil, sept jours au plus ; elle s'efface
  à l'enregistrement et à la déconnexion. Les fiches de bénévoles ne sont jamais gardées ainsi.
- **Second code de connexion** (« Mon compte ») : en plus du mot de passe, la connexion demande
  le code à 6 chiffres d'une application d'authentification installée sur le téléphone (Google
  Authenticator, Microsoft Authenticator, Aegis…), sans SMS ni réseau. À activer par le
  propriétaire, la direction et le responsable des bénévoles ; l'installation peut ensuite
  l'exiger d'eux (`docs/exploitation.md`). Téléphone perdu : le propriétaire le retire depuis le
  serveur après avoir vérifié qui demande.
- **Journal** (propriétaire seul, dans le menu) : chaque création, modification, export ou
  effacement y laisse une ligne — qui, quoi, sur quelle fiche, quand — sans le contenu des
  fiches. Il se filtre par sujet, par campagne et par période, et ne se corrige pas.
- **Sur le téléphone** : l'outil s'installe comme une application, sans passer par un magasin.
  Android (Chrome) : menu ⋮, « Ajouter à l'écran d'accueil ». iPhone (Safari) : bouton de
  partage, « Sur l'écran d'accueil ». Il lui faut toujours le réseau.

## 8. Ce que l'outil ne fait pas encore

| Manque | En attendant |
|---|---|
| SMS pour tout | Les rappels (missions du lendemain, publication du jour) partent par SMS à qui n'a pas Telegram, une fois le compte SMS ouvert et `SMS_RELAIS=true` dans `infra/.env` (deux SMS au plus par personne et par jour, version courte : le jour et un lien, ni titre ni lieu). Les annonces et la messagerie restent sur Telegram ; pour les autres, le message prêt à copier |
| Numéro vérifié par SMS à la création du compte | Rappeler le numéro du compte avant d'accepter une demande |
| Vidéos de plus de 200 Mo | Un lien public dans le contenu ou dans l'offre ; mieux, une version allégée (une vidéo de 15 Mo se télécharge sur un petit forfait) |
| Comptabilité (pièces, paiements) | Votre comptabilité : l'outil ne garde que des montants déclarés |
| Hors ligne complet | « Oui, c'est publié » marche sans réseau : la marque reste sur le téléphone (identifiant de la mission et heure, rien d'autre) et part seule au retour du réseau, page ouverte ou rouverte. Le reste demande le réseau ; pour le terrain, la feuille de présence imprimée |
| Notice et charte validées, déclaration à l'APDP | Elles se présentent comme des projets : essais seulement, pas de collecte réelle à grande échelle |
