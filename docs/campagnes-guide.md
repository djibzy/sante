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

Chaque personne crée son compte, lit la notice, coche son accord et envoie sa demande
(**Ma demande**). Rien ne lui est ouvert avant votre décision. L'outil n'envoie aucun message :
prévenez-la par votre canal habituel une fois sa demande acceptée.

Dans **Accès → Demandes**, « Examiner » puis :

| Pour | Rôle | À préciser | Ce qu'il voit |
|---|---|---|---|
| Un bénévole | Bénévole | Ses campagnes ; sa fiche (créée sur place par le responsable de l'annuaire, ou choisie dans l'annuaire) | Sa fiche, ses missions, les publications proposées, ses propres relevés |
| Qui organise le terrain | Responsable bénévoles | Ses campagnes, ou toutes | Le cadrage, les activités, les missions, l'annuaire de ses campagnes, les plans publiés |
| Qui décide avec vous | Direction | Ses campagnes, ou toutes | Tout ce qui précède, plus les accords, les contenus, les plans, la relecture, le bilan ; avec « toutes les campagnes », elle gère aussi les accès |
| Un partenaire | Partenaire | Sa structure (à créer dans Structures) et ses campagnes | Les activités que vous partagez et les totaux relus, si l'espace partenaire de la campagne est ouvert |

Un accès se modifie, reçoit une échéance ou se retire dans **Accès → Accès donnés**. Personne ne
décide de sa propre demande ni ne modifie son propre accès.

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
aussi, avec sa demande. Une personne peut
aussi demander l'effacement de sa fiche : **Bénévoles → Modifier → Effacer cette fiche** (possible
tant qu'elle n'a ni mission ni accès actif ; sinon sa fiche part avec sa campagne).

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
| Notifications (SMS, messages) | Prévenir les bénévoles par votre canal habituel |
| Supports en fichiers (visuels, vidéos) | Un lien public dans le contenu ou dans l'offre |
| Effacer la fiche d'un bénévole qui a déjà des missions, avant la fin de sa campagne | Retirer son accès, passer sa fiche en « Refusée » ; elle s'efface avec la campagne |
| Export complet d'une campagne (archive) | Le bilan et son export CSV |
| Plan d'action, budget, partenariats, attestations, hors ligne | Outils habituels ; lots suivants (`docs/campagnes-reprise.md`) |
| Notice validée par un juriste, déclaration à l'APDP | La notice se présente comme un projet : essais seulement, pas de collecte réelle à grande échelle |
