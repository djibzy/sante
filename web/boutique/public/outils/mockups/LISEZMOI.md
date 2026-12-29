# Mockups personnalisables : notes pour l'intégration dans la boutique

Page autonome : `index.html`, à servir depuis un serveur web (les modèles sont chargés par `fetch`). Seules les polices viennent de Google Fonts.

- `produits.js` : les 10 produits (couleurs, vues, emplacements, marquages de départ, coutures). Mesures en mètres, dans le repère du patron.
- `moteur3d.js` : affichage 3D (three.js 0.159). La lumière et les plis sont précalculés dans `modeles/*.jpg` ; le texte et le logo sont posés dans le repère du patron, puis éclairés avec le tissu.
- `app.js` : interface. L'état complet (nom, fonction, logo, couleurs, positions et tailles réelles) est dans `localStorage`, clé `mockups-bibou-1` : c'est ce qu'il faut joindre à une commande.
- `modeles/` : pour chaque produit, le maillage (`.json`), la lumière (`.jpg`), l'ombre au sol (`_sol.jpg`) et la vignette.
- `fabrication/` : scripts Python (Blender 5.3, module `bpy`) qui ont créé les modèles. `gar.py` coupe et fait tomber les vêtements, `vet.py` ajoute cols, poches et boutons, `obj.py` dessine les objets, `mod.py` calcule la lumière.

## Blouse réaliste (photos)

- `photos/<vue>.jpg` : la photo. `photos/<vue>_zones.png` : contour de la blouse (rouge), devant ou dos (vert), manche (bleu). `photos/reperes.json` : position de chaque point de la blouse en centimètres.
- Les cinq photos ont été générées par IA dans Canva. Les personnes n'existent pas.
- Taille : la photo représente la taille choisie. L'échelle vient de la largeur d'épaules, 47 cm étant la référence des photos.
- Largeurs d'épaules PROVISOIRES, à remplacer par les vraies : S 44, M 46, L 48, XL 50, XXL 52, 3XL 54 cm (`tailles` dans `produits.js`, ou dans la page).
- Mettre une vraie photo de blouse : la placer dans le dossier source, relever sa largeur d'épaules en pixels, puis adapter et relancer `fabrication/photos.py`.

Ajouter un objet : une fonction dans `obj.py`, puis une entrée dans `produits.js`.

Polices : 89 écritures dans `POLICES` (`produits.js`), servies par Google Fonts, toutes sous licence libre (OFL, Apache ou Ubuntu) : vente et broderie autorisées. « Importer une police » accepte un fichier .ttf ou .otf ; sa licence est à vérifier par l'utilisateur.

Droits : tous les modèles 3D sont originaux. Aucun fichier de mockupworld.co n'est utilisé. three.js est sous licence MIT, les polices sous licence OFL.

## Modèles de blouses et mannequins

- Images Canva d'origine : `modeles-blouses/images/`. Points relevés : `fabrication/modeles.json`. Script : `fabrication/modeles.py` (écrit `photos/<n>.jpg`, `_zones.png`, `.json`, `_vignette.jpg` et `modeles.js`).
- Mannequins créés par IA. Tailles liées : S, L, XXL, 3XL.
