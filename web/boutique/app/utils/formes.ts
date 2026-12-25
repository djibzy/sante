/**
 * Formes des articles dessinés (vue de face, ou de profil pour les chaussures), dans un cadre de
 * 100 × 125 : utilisées seules (IllustrationArticle) ou habillant le mannequin (« Composer ma
 * tenue »). « base » est la couleur de l'article ; les autres teintes en dérivent.
 */
/** Pièce posée sur le mannequin : sa forme, sa couleur (et son nom, pour le wax). */
export interface PieceHabillee {
  forme: string
  hex: string
  couleur?: string | null
  brode?: boolean
  photo?: string | null // vêtement photographié par le client, posé dans la forme (data:)
}

export interface Trace {
  d: string
  remplissage?: 'base' | 'ombre' | 'clair' | 'col' | 'semelle' | 'cadran' | 'accent' | 'aucun'
  trait?: 'contour' | 'detail' | 'fil' | 'base' | 'aucun'
  epaisseur?: number
  pointille?: boolean
  corps?: boolean // reçoit le motif wax et le modelé
  transform?: string
}

const TUNIQUE: Trace[] = [
  { d: 'M40 17L27 21L11 43L22 52L29 45L28 104Q50 108 72 104L71 45L78 52L89 43L73 21L60 17L50 35Z', remplissage: 'base', trait: 'contour', corps: true },
  { d: 'M40 17L50 35L60 17', trait: 'detail', epaisseur: 2.6 },
  { d: 'M14 40.5L24.5 49M86 40.5L75.5 49', trait: 'detail' },
  { d: 'M58 54h11v9q-5.5 2-11 0Z', trait: 'detail' },
  { d: 'M29 97l.5 7M71 97l-.5 7', trait: 'detail' },
]
const PANTALON: Trace[] = [
  { d: 'M30 10L70 10L73 118L55 118L50 50L45 118L27 118Z', remplissage: 'base', trait: 'contour', corps: true },
  { d: 'M30 17L70 17', trait: 'detail', epaisseur: 1.6 },
  { d: 'M48 17q-1 6-3 10M52 17q1 6 3 10', trait: 'detail' },
  { d: 'M31 19q5 7 2 15M69 19q-5 7-2 15', trait: 'detail' },
  { d: 'M28 112h17M55 112h17', trait: 'detail' },
]
const CARGO: Trace[] = [
  { d: 'M29 62h10v15h-10ZM61 62h10v15h-10Z', trait: 'detail' },
  { d: 'M29 66h10M61 66h10', trait: 'detail' },
]
export const FORMES: Record<string, Trace[]> = {
  tunique: TUNIQUE,
  pantalon: PANTALON,
  'pantalon-cargo': [...PANTALON, ...CARGO],
  blouse: [
    { d: 'M41 14L26 19L13 70L24 73L31 38L27 117L73 117L69 38L76 73L87 70L74 19L59 14Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M41 14L50 48L59 14Q50 18 41 14Z', remplissage: 'col', trait: 'aucun' },
    { d: 'M41 14L35 22L44 40L50 48M59 14L65 22L56 40L50 48', remplissage: 'aucun', trait: 'contour' },
    { d: 'M50 48L50 117', trait: 'detail' },
    { d: 'M31 84h13v13h-13ZM56 84h13v13h-13ZM33 47h9', trait: 'detail' },
    { d: 'M14.5 66L25 69M85.5 66L75 69', trait: 'detail' },
    { d: 'M52.5 58v.1M52.5 72v.1M52.5 86v.1M52.5 100v.1', trait: 'detail', epaisseur: 3.2 },
  ],
  'tenue-de-bloc': [
    ...PANTALON.map(t => ({ ...t, transform: 'translate(24 52) scale(.52)' })),
    ...TUNIQUE.map(t => ({ ...t, transform: 'translate(19 -6) scale(.62)' })),
  ],
  gilet: [
    { d: 'M40 14L26 19L12 74L23 77L30 40L29 104L71 104L70 40L77 77L88 74L74 19L60 14Q50 19 40 14Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M39 9Q50 14 61 9L61 15Q50 20 39 15Z', remplissage: 'ombre', trait: 'contour' },
    { d: 'M50 18L50 104', trait: 'detail', epaisseur: 1.8 },
    { d: 'M48.8 22h2.4v6h-2.4Z', remplissage: 'ombre', trait: 'detail' },
    { d: 'M34 74l6 12M66 74l-6 12M29 99h42', trait: 'detail' },
    { d: 'M13.5 70L24 73M86.5 70L76 73', trait: 'detail' },
  ],
  polo: [
    { d: 'M40 15L27 20L12 41L22 50L29 44L29 102L71 102L71 44L78 50L88 41L73 20L60 15Q50 20 40 15Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M47.5 20h5v18h-5Z', remplissage: 'aucun', trait: 'detail' },
    { d: 'M40 15L45 27L50 21L55 27L60 15Q50 20 40 15Z', remplissage: 'clair', trait: 'contour' },
    { d: 'M50 27v.1M50 33v.1', trait: 'detail', epaisseur: 2.6 },
    { d: 'M14 38.5L24 47M86 38.5L76 47', trait: 'detail' },
  ],
  tshirt: [
    { d: 'M40 15L27 20L12 41L22 50L29 44L29 102L71 102L71 44L78 50L88 41L73 20L60 15Q50 24 40 15Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M40 15Q50 24 60 15', trait: 'detail', epaisseur: 2.4 },
    { d: 'M14 38.5L24 47M86 38.5L76 47', trait: 'detail' },
  ],
  calot: [
    { d: 'M18 74Q18 38 50 36Q82 38 82 74Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M16 70h68v10q0 2-2 2h-64q-2 0-2-2Z', remplissage: 'ombre', trait: 'contour' },
    { d: 'M80 81q8 8 6 18M77 82q4 10-1 18', trait: 'contour', epaisseur: 2.2 },
    { d: 'M50 37v33', trait: 'detail' },
  ],
  sabot: [
    { d: 'M14 74Q10 56 26 52', trait: 'contour', epaisseur: 4 },
    { d: 'M12 88L12 76Q13 60 32 56L58 50Q78 46 87 62Q91 70 89 80L89 88Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M10 87h82v7q0 3-3 3h-76q-3 0-3-3Z', remplissage: 'semelle', trait: 'contour' },
    { d: 'M60 58v.1M68 57v.1M76 60v.1M64 64v.1M72 65v.1', trait: 'detail', epaisseur: 3.4 },
  ],
  basket: [
    // De profil, pointe à droite : talon et col à gauche, languette, laçage, bout renforcé.
    { d: 'M10 89Q8 72 13 63Q15 59 20 60L33 62Q37 52 46 51Q50 51 52 54L62 61Q78 69 88 76Q93 80 92 89Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M19 61Q26 67 33 62', remplissage: 'col', trait: 'contour' },
    { d: 'M7 88h86q2 0 2 2v4q0 4-4 4h-81q-4 0-4-4v-4q0-2 1-2Z', remplissage: 'semelle', trait: 'contour' },
    { d: 'M47 57l5 4M52 59l5 4M57 61.5l5 4', trait: 'detail', epaisseur: 1.6 },
    { d: 'M76 71Q79 80 92 83M14 82h70', trait: 'detail' },
  ],
  montre: [
    { d: 'M43 18h14v18q0 3-3 3h-8q-3 0-3-3Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M50 39v7', trait: 'contour', epaisseur: 2.4 },
    { d: 'M75 71a25 25 0 1 1-50 0a25 25 0 1 1 50 0Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M68 71a18 18 0 1 1-36 0a18 18 0 1 1 36 0Z', remplissage: 'cadran', trait: 'detail' },
    { d: 'M50 56v3M50 83v3M35 71h3M62 71h3', trait: 'detail', epaisseur: 1.6 },
    { d: 'M50 71V61M50 71l7 4', trait: 'contour', epaisseur: 1.8 },
  ],
  // Objets à offrir (page « Offrir »).
  badge: [
    { d: 'M44 38h12v9h-12Z', remplissage: 'semelle', trait: 'contour' },
    { d: 'M20 46h60q4 0 4 4v32q0 4-4 4h-60q-4 0-4-4v-32q0-4 4-4Z', remplissage: 'cadran', trait: 'contour', corps: true },
    { d: 'M20 46h60q4 0 4 4v7h-68v-7q0-4 4-4Z', remplissage: 'base', trait: 'contour' },
    { d: 'M26 67h38M26 76h24', trait: 'contour', epaisseur: 3 },
    { d: 'M74 78C68 74 69 69 72 69C73.2 69 74 70 74 71C74 70 74.8 69 76 69C79 69 80 74 74 78Z', remplissage: 'accent', trait: 'aucun' },
  ],
  trousse: [
    { d: 'M34 52V28l3-6l3 6V52M46 52V24h7V52M60 52l5-28l6 1l-4 27', remplissage: 'cadran', trait: 'contour' },
    { d: 'M18 50h64q4 0 4 4l-4 42q0 4-4 4h-56q-4 0-4-4l-4-42q0-4 4-4Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M15 60h70', trait: 'contour', epaisseur: 2.2 },
    { d: 'M78 60v9', trait: 'contour', epaisseur: 3 },
    { d: 'M50 90C40 83 42 75 46.5 75C48.5 75 50 76.5 50 78.5C50 76.5 51.5 75 53.5 75C58 75 60 83 50 90Z', remplissage: 'cadran', trait: 'aucun' },
  ],
  thermometre: [
    { d: 'M30 96L24 102M70 24q6-5 11 0t0 11L46 78Q38 86 34 92L30 96L28 92Q34 84 38 74Z', remplissage: 'cadran', trait: 'contour', corps: true },
    { d: 'M66 33L73 40L57 58L50 51Z', remplissage: 'ombre', trait: 'contour' },
    { d: 'M76 29v.1', trait: 'contour', epaisseur: 5 },
  ],
  'sac-cabas': [
    { d: 'M34 52V34Q34 18 50 18Q66 18 66 34V52', trait: 'contour', epaisseur: 4 },
    { d: 'M17 44h66l5 62q0 4-4 4h-68q-4 0-4-4Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M17 50h66', trait: 'detail', pointille: true },
    { d: 'M50 92C34 81 36 67 44 67C47.5 67 50 69.5 50 73C50 69.5 52.5 67 56 67C64 67 66 81 50 92Z', remplissage: 'cadran', trait: 'aucun' },
    { d: 'M38 79h6l3-6l5 11l3-5h7', trait: 'contour', epaisseur: 1.8 },
  ],
  'sac-a-dos': [
    { d: 'M40 24Q40 14 50 14Q60 14 60 24', trait: 'contour', epaisseur: 3.6 },
    { d: 'M20 62Q12 66 13 92M80 62Q88 66 87 92', trait: 'contour', epaisseur: 4 },
    { d: 'M22 52Q22 22 50 22Q78 22 78 52V102q0 6-6 6h-44q-6 0-6-6Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M30 46Q50 38 70 46', trait: 'detail', epaisseur: 2 },
    { d: 'M29 66h42q3 0 3 3v26q0 5-5 5h-38q-5 0-5-5v-26q0-3 3-3Z', remplissage: 'ombre', trait: 'contour' },
    { d: 'M26 74h48', trait: 'contour', epaisseur: 1.6 },
    { d: 'M66 74v7', trait: 'contour', epaisseur: 3 },
  ],
  'sac-repas': [
    { d: 'M36 48V38Q36 28 50 28Q64 28 64 38V48', trait: 'contour', epaisseur: 4 },
    { d: 'M18 58l8-12h48l8 12Z', remplissage: 'ombre', trait: 'contour' },
    { d: 'M18 58h64v42q0 5-5 5h-54q-5 0-5-5Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M18 64h64', trait: 'contour', epaisseur: 1.8 },
    { d: 'M50 94Q36 92 37 82Q38 75 45 77Q50 79 55 77Q62 75 63 82Q64 92 50 94Z', remplissage: 'accent', trait: 'aucun' },
    { d: 'M50 78Q50 72 55 71', trait: 'contour', epaisseur: 2 },
  ],
  gourde: [
    { d: 'M42 14h16q3 0 3 3v10h-22v-10q0-3 3-3Z', remplissage: 'semelle', trait: 'contour' },
    { d: 'M40 27h20v5Q69 36 69 46V103q0 7-7 7h-24q-7 0-7-7V46Q31 36 40 32Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M31 98h38', trait: 'detail', epaisseur: 1.8 },
    { d: 'M50 82C39 74 41 64 46 64C48.5 64 50 66 50 68C50 66 51.5 64 54 64C59 64 61 74 50 82Z', remplissage: 'cadran', trait: 'aucun' },
  ],
  tasse: [
    { d: 'M72 58h7q9 0 9 11t-9 11h-9', trait: 'contour', epaisseur: 5 },
    { d: 'M20 48h53v38q0 14-14 14h-25q-14 0-14-14Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M37 40q-5-6 0-11t0-11M53 40q-5-6 0-11t0-11', trait: 'detail', epaisseur: 2.4 },
    { d: 'M46.5 86C35 78 37 67 42.5 67C45 67 46.5 69 46.5 71C46.5 69 48 67 50.5 67C56 67 58 78 46.5 86Z', remplissage: 'accent', trait: 'aucun' },
  ],
  carnet: [
    { d: 'M28 26h48v74h-48Z', remplissage: 'cadran', trait: 'contour' },
    { d: 'M24 22h46q4 0 4 4v72q0 4-4 4h-46Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M32 22v80', trait: 'contour', epaisseur: 1.6 },
    { d: 'M66 22v80', trait: 'contour', epaisseur: 3 },
    { d: 'M40 40h19v14h-19Z', remplissage: 'cadran', trait: 'detail' },
    { d: 'M44 47h11', trait: 'contour', epaisseur: 1.8 },
  ],
  agenda: [
    { d: 'M20 28h60q4 0 4 4v66q0 4-4 4h-60q-4 0-4-4v-66q0-4 4-4Z', remplissage: 'cadran', trait: 'contour', corps: true },
    { d: 'M20 28h60q4 0 4 4v14h-68v-14q0-4 4-4Z', remplissage: 'base', trait: 'contour' },
    { d: 'M30 21v13M43 21v13M57 21v13M70 21v13', trait: 'contour', epaisseur: 3 },
    { d: 'M26 60h8M42 60h8M58 60h8M26 74h8M42 74h8M26 88h8M58 88h8', trait: 'detail', epaisseur: 5 },
    { d: 'M65 81C57 76 58 69 62 69C64 69 65 70 65 71.5C65 70 66 69 68 69C72 69 73 76 65 81Z', remplissage: 'base', trait: 'aucun' },
  ],
  stylos: [
    { d: 'M28 34h9v56l-4.5 12l-4.5-12Z', remplissage: 'base', trait: 'contour', corps: true, transform: 'rotate(-12 32 68)' },
    { d: 'M45.5 26h9v64l-4.5 12l-4.5-12Z', remplissage: 'accent', trait: 'contour', corps: true },
    { d: 'M63 34h9v56l-4.5 12l-4.5-12Z', remplissage: 'clair', trait: 'contour', corps: true, transform: 'rotate(12 68 68)' },
    { d: 'M54.5 32h4v18', trait: 'contour', epaisseur: 1.8 },
  ],
  'porte-badge': [
    { d: 'M50 44V62', trait: 'contour', epaisseur: 1.8 },
    { d: 'M67 31a17 17 0 1 1-34 0a17 17 0 1 1 34 0Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M50 41C40 34 42 25 46 25C48.5 25 50 26.5 50 28.5C50 26.5 51.5 25 54 25C58 25 60 34 50 41Z', remplissage: 'cadran', trait: 'aucun' },
    { d: 'M30 62h40q3 0 3 3v40q0 3-3 3h-40q-3 0-3-3v-40q0-3 3-3Z', remplissage: 'cadran', trait: 'contour' },
    { d: 'M44 67h12', trait: 'contour', epaisseur: 2.4 },
    { d: 'M35 94h30M35 101h18', trait: 'detail', epaisseur: 2.4 },
    { d: 'M55 80a5 5 0 1 1-10 0a5 5 0 1 1 10 0Z', remplissage: 'ombre', trait: 'aucun' },
  ],
  'tour-de-cou': [
    { d: 'M46 84L24 38Q20 16 50 16Q80 16 76 38L54 84', trait: 'contour', epaisseur: 9 },
    { d: 'M46 84L24 38Q20 16 50 16Q80 16 76 38L54 84', trait: 'base', epaisseur: 7 },
    { d: 'M44 80h12v9h-12Z', remplissage: 'semelle', trait: 'contour' },
    { d: 'M50 89v5M55 100a5 6 0 1 1-10 0a5 6 0 1 1 10 0Z', trait: 'contour', epaisseur: 2.6 },
  ],
  organisateur: [
    { d: 'M30 50V26M30 26a4 4 0 1 1 .1 0M42 50V22h7V50M58 50V28l4-5l4 5V50', remplissage: 'cadran', trait: 'contour', epaisseur: 1.8 },
    { d: 'M22 44h56v56q0 6-6 6h-44q-6 0-6-6Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M22 66h56v34q0 6-6 6h-44q-6 0-6-6Z', remplissage: 'ombre', trait: 'contour' },
    { d: 'M41 66v40M59 66v40', trait: 'contour', epaisseur: 1.6 },
    { d: 'M26 50h48', trait: 'detail', pointille: true },
  ],
  chaussettes: [
    { d: 'M52 24h22v44q0 5-4 9L52 96q-7 7-14 1t0-14l14-15Z', remplissage: 'ombre', trait: 'contour' },
    { d: 'M34 20h22v46q0 5-4 9L33 95q-7 7-14 1t0-14l15-17Z', remplissage: 'base', trait: 'contour', corps: true },
    { d: 'M34 28h22', trait: 'contour', epaisseur: 1.8 },
    { d: 'M34 40h22M34 48h22', trait: 'fil', epaisseur: 3 },
  ],
}
/** Couleur du dessin d'un article vendu sans choix de couleur. */
export const TEINTES_OBJETS: Record<string, string> = { badge: '#1f4fa8', trousse: '#e58fa5', thermometre: '#9fd8c8', calot: '#9fc9ea' }
/** Un badge se grave, le reste se brode. */
export const seGrave = (rayon: string, slug: string) => formeArticle(rayon, slug) === 'badge'

// Broderie du nom sur la poitrine (côté cœur), selon la forme.
export const BRODERIES: Record<string, string> = {
  blouse: 'M56 46h11',
  tunique: 'M58 49h11',
  polo: 'M58 40h10',
  'tenue-de-bloc': 'M55 25h7',
  gilet: 'M55 36h10',
}

/** Place d'un article dans « Composer ma tenue », d'après sa forme. */
export const PIECE_DE_FORME: Record<string, string> = {
  tunique: 'haut',
  polo: 'haut',
  tshirt: 'haut',
  pantalon: 'bas',
  'pantalon-cargo': 'bas',
  blouse: 'dessus',
  gilet: 'dessus',
  basket: 'chaussures',
  sabot: 'chaussures',
  calot: 'calot',
}

/** Pièces d'une tenue proposée, prêtes pour le mannequin et pour l'adresse du composeur. */
export function habiller(pieces: { piece: string, produit_slug: string, rayon_slug: string, couleur: string | null, hex: string | null, personnalisable?: boolean }[]) {
  const habits: Record<string, PieceHabillee> = {}
  const requete: Record<string, string> = {}
  for (const p of pieces) {
    const forme = formeArticle(p.rayon_slug, p.produit_slug)
    if (forme) habits[p.piece] = { forme, hex: p.hex ?? '#f1f0f6', couleur: p.couleur, brode: p.personnalisable }
    requete[p.piece] = p.produit_slug
    if (p.couleur) requete[`${p.piece}_couleur`] = p.couleur
  }
  return { habits, requete }
}
