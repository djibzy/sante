# Générateur de papeterie : notes pour l'intégration dans la boutique

Ouvrir `index.html` suffit : aucun serveur, aucune ressource externe.

- `moteur.js` : dessin en SVG (mm), couleurs, mesure du texte. `modeles.js` : 29 modèles pour tous les documents (`ORDRE`) et 6 réservés à la carte de visite (`CARTES`). `documents.js` : les 18 documents.
- `types.js` : le contenu de chaque type (9 ordonnances, 7 certificats, 5 feuilles de résultats, 7 fiches, 4 cartes, 6 carnets de suivi, les registres). `blocs.js` : le moteur qui met ces contenus en page.
- Ajouter un type : une entrée dans `types.js`, sans toucher au dessin.
- `sante.js` : 12 cartes de visite santé, les pictogrammes et les textes proposés pour 14 métiers (`METIERS` : fonction, services, couleurs, modèles conseillés). Une croix n'est jamais dessinée en rouge : la croix rouge sur fond blanc est un emblème protégé.
- `feuilles.js` : planches A4, fichiers d'imprimeur, PDF, SVG. `scene.js` : mises en situation. `app.js` : interface.
- Ajouter un modèle : une entrée dans `M` (`modeles.js`) avec `cadre` et `decor`, les formes de logo conseillées (`formes`), puis son nom dans `ORDRE` ou `CARTES`. Un modèle de carte porte aussi `carte: 1`, `visite` et `base` (le modèle qui le remplace sur les autres documents).
- Ajouter un document : une entrée dans `DOCS` (`documents.js`).
- Les champs reprennent ceux de `EnTete` (`services/boutique/src/boutique/papeterie.py`) : structure, adresse, telephone, email, prescripteur, qualification, `numeroOrdre` (= `numero_ordre`).
- À régler : `window.PAPETERIE_CONFIG = { whatsapp: '223…', prix: { texte: '', creation: '', redessin: '', reproduction: '', impression: '', livre: '' } }`. Un prix vide affiche « Prix donné avant de commencer. »

- `encre.js`, `produits.js` : cachets, cartes cadeau, fidélité et membre, tickets, étiquettes, affiches, bracelets. `creations.js` : 11 cartes de visite et le logo en texte. `etudiants.js` : feuilles de soins, salle de garde, fiches d'étudiant, cahier de stage. `editions.js` : blocs-notes, calendriers, agendas, brochures, couvertures de livre. À charger dans l'ordre de `index.html`.
- Services (`SERVICES` dans `app.js`) : logo créé ou redessiné, imprimé refait, PDF à imprimer et relier, livre à préparer. La demande est gardée dans le navigateur ; pour un PDF, seuls le nom, la taille et le nombre de pages sont gardés. L'envoi réel du fichier est à brancher sur la boutique.
- Agenda : chaque exemplaire porte la semaine suivante, 53 pour l'année.

Compte (`app.js`, partie « Compte ») :
- Créer et voir est libre. `connecte('télécharger')`, `connecte('imprimer')` ou `connecte('partager')` ouvre la connexion au moment de prendre le document, puis l'action reprend sans perdre le travail.
- L'essai demande le nom et le téléphone, sans mot de passe, et n'envoie rien (`papeterie-bibou-compte-1`). Dans la boutique, remplacer par l'inscription du service `comptes` (nom, téléphone, mot de passe).
- Rappels et newsletter : deux accords séparés, décochés au départ. Garder la date de l'accord et un lien pour arrêter dans chaque message.
- Ce qui est téléchargé, imprimé ou partagé est gardé avec la nature `creation` : c'est la liste à utiliser pour le rappel « pas encore imprimé ».
- Le blocage est fait dans le navigateur, donc contournable : le serveur doit fournir le fichier final.

- Signature : `signer` (`feuilles.js`) pose « Création YASAL SANTE » en petit sur chaque feuille, et au verso des cartes. Texte réglable avec `PAPETERIE_CONFIG.signature` ; une valeur vide la retire. Absente des cachets et des plus petites étiquettes. Dans la boutique, la poser côté serveur pour qu'elle ne puisse pas être enlevée.
- Badges : 9 modèles dans `FACES_B` (`produits.js`), avec la taille de leur cadre photo. Carte de membre : photo au choix.
- Photo : recadrée dans le navigateur, gardée avec le design. C'est une donnée personnelle : prévoir son effacement côté serveur après l'impression.

Parcours : logo, document, modèle, coordonnées, commande. La forme du logo (rond, ovale, carré, large, haut) est reconnue à l'import et trie les modèles ; le client peut la corriger.

- `couleurs.js` : couleurs du logo et combinaisons. `conseils.js` : métier reconnu dans le nom, documents et modèles conseillés. `fond.js` : suppression du fond, calculée dans le navigateur (aucun service extérieur, aucune licence). Les photos très chargées demandent un geste du client ou une retouche.
- Plusieurs documents : `E.choix` (liste), `E.commun` (modèle de toute la papeterie), `E.mods` (exceptions par document). Une commande donne une ligne par document sous le même numéro.
- Dans la boutique, brancher l'import sur `services/boutique/src/boutique/logos.py` et `ChoixLogo.vue`, qui gardent déjà les logos des clients : enregistrer l'original et la version sans fond.

Commandes, pour l'essai : gardées dans le `localStorage` du navigateur (`papeterie-bibou-commandes-1`), envoyées à personne. Chaque commande garde une copie figée du design (réglages, textes, modèle, couleurs), le logo étant stocké une seule fois. Une demande de modification garde la référence de la commande d'origine.

Dans la boutique :
- `papeterie.py` garde déjà les en-têtes, les prochains numéros et « commander à nouveau ». Il manque sur la ligne de commande le logo et la copie du design (modèle, couleurs, textes), rattachés au compte du client.
- La numérotation proposée ici ne connaît que ce navigateur : reprendre celle du serveur.

À faire côté serveur avant la mise en ligne :
- La case « Numéro vérifié par l'équipe » est une simulation. La mention SPÉCIMEN est posée dans le navigateur, donc contournable : le PDF sans mention doit être produit ou autorisé par le serveur, après la vérification du numéro d'Ordre qui existe déjà.
- Le calendrier vaccinal fourni est un exemple, à faire valider.
- Feuilles de soins, partogramme et brochures santé : à faire relire par un soignant avant la vente.
- Fêtes musulmanes 2027 : dates prévues, marquées « à confirmer » et modifiables. Vérifier aussi les fériés à chaque nouvelle année.
- Épaisseur de tranche des livres : estimée, à confirmer avec l'atelier selon le papier.

Bibliothèques : jsPDF 4.2.1 et svg2pdf.js 2.9.0, qrcode-generator 2.0.4 (MIT). Polices : Asap, Lato, Playfair Display, Caveat, Fraunces (OFL).

Sources des rubriques (structures reprises, mise en page originale) :
- Registres curatif, hospitalisation, accouchement et CPN : Manuel opérationnel de procédures du SNIS du Togo, 2e édition, bureau OMS Afrique, https://files.aho.afro.who.int/afahobckpcontainer/production/files/MOP_SNIS_TOGO_2%C3%A8me_Edition_VF.pdf
- CPN, accouchement, postnatal et planification familiale : guide HCR, https://www.unhcr.org/sites/default/files/legacy-pdf/4bc873ac9.pdf
- Liste des registres : manuel du Burkina Faso, 2025, https://www.sante.gov.bf/fileadmin/manuel_procedure_gestion_info_sanitaire_avril_2025.pdf
- Carnet de l'enfant : Sénégal, 2012, https://files.givewell.org/files/DWDA%202009/Helen_Keller_International/Senegal_Child_Health_Card_2012_Version_10.pdf
- Formats d'ordonnances : catalogue Luquet et Duranton, https://luquet-duranton.fr/Catalogues/Ordonnances-securisees/catalogue-ordonnances-Luquet-et-Duranton.pdf
Aucun modèle officiel malien n'a été trouvé en ligne : à comparer avec les registres d'un CSCom.

- Partogramme : https://medicalguidelines.msf.org/fr/viewport/ONC/francais/5-2-surveillance-de-laccouchement-51416965.html
- Cahier de stage : https://www.univ-tiaret.dz/files/2412/241222-6767cd27dc83b/Cahier_Stage_Infirmier_2024-2025.pdf
- Fériés du Mali 2027 : https://qppstudio.net/publicholidays2027/mali.htm
