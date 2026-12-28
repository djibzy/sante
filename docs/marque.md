# Marque : Bibou, par Yasal Santé

Yasal Santé est la marque mère ; **Bibou** est le nom de la boutique. Les fichiers d'origine
sont dans `docs/marque/` (PNG transparents, grande taille) ; les déclinaisons pour le web sont
générées dans `web/boutique/public/` et `web/charte/public/marque/`.

## Logo principal de Bibou : le bleu, papillon et nom

`bibou-bleu.png`. Choisi parce que :

- c'est la version la plus lisible sur un téléphone, même en plein soleil : le bleu `#1000d0`
  offre un contraste de 10,9:1 sur fond blanc (le vert `#90b840` n'en offre que 2,3:1) ;
- il distingue la boutique de la marque mère, verte et rouge ;
- l'orange du sourire ressort sur le bleu comme sur le blanc.

| Usage | Fichier |
| --- | --- |
| Site, réseaux sociaux, documents en couleur | `bibou-bleu.png` |
| Une seule couleur : broderie, tampon, facture imprimée en noir | `bibou-noir.png` |
| Sur fond foncé ou sur une photo | `bibou-blanc.png` |
| Icône d'application, favicon, photo de profil WhatsApp | `bibou-papillon-bleu.png` |
| Usage saisonnier ou décoratif, jamais pour un petit texte | versions vertes |

## Couleurs

| Nom | Valeur | Emploi |
| --- | --- | --- |
| Bleu Bibou | `#1000d0` | couleur principale, boutons, liens |
| Bleu nuit | `#0b0096` | survol, appui |
| Orange sourire | `#f89800` | aplats et décor ; texte foncé dessus, jamais de texte orange sur blanc |
| Encre | `#17153a` | texte |
| Vert Yasal Santé | `#38b070` (`#177a4a` pour un fond de bouton) | marque mère |
| Rouge Yasal Santé | `#d02038` | marque mère |

### Thème « Signature Bamako » (Bibou, Campagnes, Prestations)

Le bleu et l'orange restent les couleurs de Bibou, le vert et le rouge celles de Yasal Campagnes ;
le thème les pose sur des tons de matière locale, définis dans `web/boutique/app/assets/css/bibou.css`
`web/campagnes/app/assets/css/campagnes.css` et `web/prestations/app/assets/css/prestations.css`
(le site des prestations garde le vert et le rouge de Yasal Santé). Dans Campagnes, chaque campagne garde sa propre
couleur et son logo (le Relais Rouge reste rouge).

| Nom | Valeur | Emploi |
| --- | --- | --- |
| Coton | `#faf7f1` | fond des pages et de l'en-tête |
| Sable | `#efe7da` | fonds doux, encarts |
| Banco | `#1d1a17` | texte, bandeau d'annonce, pied de page |
| Argile | `#6a5f55` | texte secondaire |
| Or du Mali | `#c98a1b` | motif bogolan, détails ; jamais pour un petit texte sur fond clair |
| Or clair | `#e8b95a` | liens et accents sur le pied de page foncé |

Deux motifs : le « fil de couture » (ligne pointillée sous l'en-tête, rappel de la broderie) et
une bordure bogolan en haut du pied de page.

### Images de Yasal Campagnes

Les images sont dessinées dans le code (`web/campagnes/app/utils/scenes.ts`, affichées par
`ImageScene`) : dix scènes dans un même style plat, sur les tons du thème, sans fichier à télécharger.
La couleur de la campagne habille les volontaires, les banderoles et les cœurs. Une mission de terrain
prend sa scène selon sa nature, puis les mots de son titre (stand, causerie, formation, direct). Une
image est un décor : tout ce qu'elle montre est aussi écrit. Les personnes n'y portent aucun signe de
maladie ni de statut.

## Règles

- Le logo garde ses proportions et un espace libre autour de lui au moins égal à la hauteur de
  la lettre « o ».
- Pas d'ombre, de contour ni de déformation ; pas de logo bleu sur fond vert ou rouge.
- Comme « from Meta » : le logo de Bibou paraît seul dans l'en-tête. La dernière ligne du pied de page
  de chaque site porte le logo, « Bibou by Yasal » (de même « Formation by Yasal »…) et le copyright :
  `CharteSignature`, dans la charte. Le nom et « Yasal » sont des liens, comme les autres outils au-dessus.
  Le pied de page touche le bas de l'écran, même quand la page est courte. Les devis et les factures
  gardent « une marque de Yasal Santé ».
- Le texte reste en police du système (aucun téléchargement : forfaits data coûteux). Seule
  exception : les titres de Bibou, de Campagnes et des prestations en Fraunces 600, un seul fichier de 35 Ko,
  latin, servi par chaque site (`public/polices/`, licence OFL jointe), avec Georgia en secours.

## Icônes d'application de Yasal Campagnes

`web/campagnes/public/` : `icone-192.png` et `icone-512.png` (le disque vert sur fond blanc),
`icone-512-masquable.png` et `apple-touch-icon.png` (le Y sur un fond vert plein, dans la zone
sûre : le téléphone découpe l'icône en rond ou en carré arrondi). Elles viennent de
`docs/marque/yasal-sante-icone.png`, posé sur son fond à sa taille d'origine puis réduit. Le
fichier `site.webmanifest` les déclare, avec le nom « Yasal Campagnes » et le vert `#177a4a`.
