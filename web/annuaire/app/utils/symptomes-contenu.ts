/**
 * Le contenu du guide des symptômes : ce que le public lit, et rien d'autre. Un soignant le relit en
 * entier (page /symptomes/relecture) ; le guide ne s'ouvre pas sur le vrai site tant que RELECTURE est
 * vide. Tout changement d'une question ou d'un niveau se fait relire : remettre RELECTURE à null.
 *
 * Règles d'écriture : aucune maladie annoncée, aucun médicament conseillé, et dans le doute le niveau
 * le plus haut.
 */
export type Niveau = 'urgence' | 'jour' | 'semaine'
export type Sexe = 'femme' | 'homme'
export type Age = 'nourrisson' | 'petit' | 'enfant' | 'ado' | 'adulte' | 'aine'
export type Grossesse = 'oui' | 'peut-etre' | 'non'
export type Corpulence = 'tres-maigre' | 'mince' | 'moyenne' | 'forte' | 'obese'
export type Zone = 'tete' | 'cou' | 'poitrine' | 'ventre' | 'dos' | 'bras' | 'jambes' | 'intime' | 'partout'

/** À qui un signe ou un symptôme s'adresse ; sans condition, à tout le monde. */
export interface Condition { ages?: Age[], sexe?: Sexe, enceinte?: true }
export interface Signe extends Condition { texte: string, niveau: 'urgence' | 'jour' }
export interface Symptome extends Condition {
  code: string
  nom: string
  zones: Zone[]
  /** Code d'un service de l'annuaire (services/annuaire/src/annuaire/referentiel.py). */
  service: 'consultation' | 'maternite' | 'dents' | 'yeux' | 'depistage'
  base: Niveau
  /** Niveau quand la douleur ou la gêne est très forte ; « jour » si rien n'est dit. */
  fort?: 'urgence'
  /** Niveau de départ chez une femme enceinte, ou qui l'est peut-être. */
  siEnceinte?: 'urgence'
  /** Chez une personne obèse, à voir le jour même : tension, sucre ou cœur à contrôler. */
  siObese?: 'jour'
  /** Chez un enfant très maigre, une urgence même sans autre signe. */
  siEnfantMaigre?: 'urgence'
  signes: Signe[]
  conseil?: string
}

/** Qui a relu tout ce fichier, et quand. Exemple : { nom: 'Dr …', metier: 'Médecin', le: '2027-01-15' } */
export const RELECTURE: { nom: string, metier: string, le: string } | null = null

/** Numéros publiés par le ministère de la Santé (sante.gov.ml, lu le 29 décembre 2026). */
export const URGENCES = [
  { nom: 'Protection civile', numero: '122' },
  { nom: 'Numéro vert Santé', numero: '36061' },
]

export const AGES: { code: Age, nom: string }[] = [
  { code: 'nourrisson', nom: 'Moins de 3 mois' },
  { code: 'petit', nom: '3 mois à 4 ans' },
  { code: 'enfant', nom: '5 à 11 ans' },
  { code: 'ado', nom: '12 à 17 ans' },
  { code: 'adulte', nom: '18 à 64 ans' },
  { code: 'aine', nom: '65 ans ou plus' },
]
export const MAJEURS: Age[] = ['adulte', 'aine']
const MINEURS: Age[] = ['nourrisson', 'petit', 'enfant', 'ado']
const FECONDES: Age[] = ['ado', 'adulte']
const DES_12_ANS: Age[] = ['ado', 'adulte', 'aine']

/** Ce que l'on voit, sans balance : la personne choisit le corps le plus proche du sien. */
export const CORPULENCES: { code: Corpulence, nom: string, aide: string }[] = [
  { code: 'tres-maigre', nom: 'Très maigre', aide: 'on voit les os' },
  { code: 'mince', nom: 'Mince', aide: '' },
  { code: 'moyenne', nom: 'Moyenne', aide: '' },
  { code: 'forte', nom: 'Forte', aide: 'du poids en trop' },
  { code: 'obese', nom: 'Très forte', aide: 'obésité' },
]
/** Ajouté sous la réponse, selon la corpulence. */
export const CONSEILS_CORPULENCE: Partial<Record<Corpulence, { adulte: string, enfant: string }>> = {
  'tres-maigre': {
    adulte: 'Demandez à être pesé, et dites depuis quand vous maigrissez.',
    enfant: 'Demandez que l\'on pèse l\'enfant, que l\'on mesure son bras et que l\'on regarde si ses pieds sont gonflés.',
  },
  'forte': {
    adulte: 'Demandez que l\'on mesure votre tension et le sucre dans votre sang.',
    enfant: 'Demandez que l\'on pèse et que l\'on mesure l\'enfant.',
  },
  'obese': {
    adulte: 'Demandez que l\'on mesure votre tension et le sucre dans votre sang.',
    enfant: 'Demandez que l\'on pèse et que l\'on mesure l\'enfant.',
  },
}

export const ZONES: { code: Zone, nom: string }[] = [
  { code: 'tete', nom: 'Tête, yeux, bouche' },
  { code: 'cou', nom: 'Gorge, cou' },
  { code: 'poitrine', nom: 'Poitrine' },
  { code: 'ventre', nom: 'Ventre' },
  { code: 'dos', nom: 'Dos' },
  { code: 'bras', nom: 'Bras, mains' },
  { code: 'jambes', nom: 'Jambes, pieds' },
  { code: 'intime', nom: 'Parties intimes' },
  { code: 'partout', nom: 'Partout, ou je ne sais pas où' },
]

export const NIVEAUX: Record<Niveau, { titre: string, texte: string }> = {
  urgence: {
    titre: 'Allez-y maintenant',
    texte: 'Ces signes peuvent être graves. Appelez les secours, ou partez tout de suite aux urgences les plus proches. Ne restez pas seul.',
  },
  jour: {
    titre: 'Voyez un soignant aujourd\'hui',
    texte: 'Un soignant doit examiner la personne dans la journée, même si elle se sent un peu mieux.',
  },
  semaine: {
    titre: 'Voyez un soignant dans les prochains jours',
    texte: 'Rien dans vos réponses ne montre une urgence. Prenez quand même un avis, et plus tôt si cela dure ou s\'aggrave.',
  },
}

/** Lus après toute réponse qui n'est pas une urgence. */
export const PARTIR_SI = [
  'la personne respire mal',
  'elle devient très faible, confuse ou difficile à réveiller',
  'elle ne peut plus boire, ou vomit tout',
  'la douleur devient très forte',
]

/** Demandés avant tout le reste : un seul suffit pour partir. */
export const DANGERS: (Condition & { texte: string })[] = [
  { texte: 'Respire très mal, ou s\'étouffe' },
  { texte: 'Ne se réveille pas, ou devient confus' },
  { texte: 'Convulsions aujourd\'hui (le corps se raidit et tremble)' },
  { texte: 'Saigne beaucoup, et cela ne s\'arrête pas' },
  { texte: 'Visage tordu, bras faible ou parole difficile, venus d\'un coup' },
  { texte: 'Douleur qui serre ou écrase la poitrine', ages: MAJEURS },
  { texte: 'Accident grave, grande brûlure, ou produit dangereux avalé' },
  { texte: 'Morsure de serpent' },
  { texte: 'Ne boit plus, ne tète plus, ou vomit tout', ages: ['nourrisson', 'petit'] },
  { texte: 'Fièvre, ou corps froid, chez un bébé de moins de 3 mois', ages: ['nourrisson'] },
  { texte: 'Enceinte : saigne, perd les eaux, ou ne sent plus le bébé bouger', enceinte: true },
  { texte: 'Enceinte : très mal à la tête, avec la vue trouble', enceinte: true },
  { texte: 'Veut mourir ou se faire du mal', ages: DES_12_ANS },
]

const FIEVRE: Signe = { texte: 'Fièvre', niveau: 'jour' }
const SOIXANTE_DOUZE_HEURES = 'Allez-y tout de suite, avant 72 heures : un traitement peut empêcher l\'infection par le VIH, mais seulement s\'il commence vite.'

export const SYMPTOMES: Symptome[] = [
  // --- Tête, yeux, oreilles, bouche
  {
    code: 'mal-de-tete', nom: 'Mal de tête', zones: ['tete'], service: 'consultation', base: 'semaine', siObese: 'jour',
    signes: [
      { texte: 'Venu d\'un coup, plus fort que jamais', niveau: 'urgence' },
      { texte: 'Nuque raide', niveau: 'urgence' },
      { texte: 'Vomissements qui se répètent', niveau: 'urgence' },
      { texte: 'Commencé après un coup sur la tête', niveau: 'urgence' },
      { texte: 'Vue trouble, ou visage et mains gonflés', niveau: 'urgence', enceinte: true },
      FIEVRE,
    ],
  },
  {
    code: 'coup-tete', nom: 'Coup ou chute sur la tête', zones: ['tete'], service: 'consultation', base: 'jour', fort: 'urgence',
    signes: [
      { texte: 'A perdu connaissance, même un instant', niveau: 'urgence' },
      { texte: 'Vomit, dort trop ou se comporte autrement', niveau: 'urgence' },
      { texte: 'Sang ou liquide clair par le nez ou l\'oreille', niveau: 'urgence' },
    ],
  },
  {
    code: 'vertiges', nom: 'Vertiges, malaise', zones: ['tete', 'partout'], service: 'consultation', base: 'semaine', siObese: 'jour',
    signes: [
      { texte: 'A perdu connaissance', niveau: 'urgence' },
      { texte: 'Douleur dans la poitrine, ou cœur qui bat très vite', niveau: 'urgence' },
      { texte: 'Selles noires, ou saignement', niveau: 'urgence' },
    ],
  },
  {
    code: 'oeil-rouge', nom: 'Œil rouge ou douloureux', zones: ['tete'], service: 'yeux', base: 'semaine',
    signes: [
      { texte: 'Produit ou objet entré dans l\'œil', niveau: 'urgence' },
      { texte: 'Voit moins bien de cet œil', niveau: 'jour' },
      { texte: 'Ne supporte pas la lumière', niveau: 'jour' },
    ],
  },
  {
    code: 'vue', nom: 'Vue qui baisse', zones: ['tete'], service: 'yeux', base: 'semaine', siObese: 'jour',
    signes: [
      { texte: 'Voit mal quand la nuit tombe', niveau: 'jour' },{ texte: 'Venue d\'un coup, ou en quelques heures', niveau: 'urgence' }],
  },
  {
    code: 'oreille', nom: 'Mal d\'oreille, ou entend moins', zones: ['tete'], service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Gonflement douloureux derrière l\'oreille', niveau: 'urgence' },
      { texte: 'Liquide ou pus qui coule', niveau: 'jour' },
      FIEVRE,
    ],
  },
  {
    code: 'nez-saigne', nom: 'Nez qui saigne', zones: ['tete'], service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Saigne encore après 15 minutes, nez pincé et tête penchée en avant', niveau: 'urgence' },
      { texte: 'Saigne aussi des gencives, ou a des taches rouges sur la peau', niveau: 'urgence' },
      FIEVRE,
    ],
    conseil: 'Penchez la tête en avant, pas en arrière, et pincez le bas du nez pendant 15 minutes.',
  },
  {
    code: 'dent', nom: 'Mal de dent ou de gencive', zones: ['tete'], service: 'dents', base: 'semaine',
    signes: [
      { texte: 'A du mal à avaler, à respirer ou à ouvrir la bouche', niveau: 'urgence' },
      { texte: 'Joue gonflée', niveau: 'jour' },
      FIEVRE,
    ],
  },
  {
    code: 'bouche', nom: 'Plaies ou taches dans la bouche', zones: ['tete'], service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'N\'arrive plus à boire', niveau: 'urgence' },
      { texte: 'N\'arrive plus à manger', niveau: 'jour' },
      FIEVRE,
    ],
  },
  // --- Gorge, cou
  {
    code: 'gorge', nom: 'Mal de gorge', zones: ['cou'], service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'N\'arrive plus à avaler sa salive, ou bave', niveau: 'urgence' },
      { texte: 'Cou très gonflé', niveau: 'urgence' },
      FIEVRE,
    ],
  },
  {
    code: 'nuque', nom: 'Nuque raide ou douloureuse', zones: ['cou'], service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Fièvre, ou très mal à la tête', niveau: 'urgence' },
      { texte: 'Après une chute ou un accident', niveau: 'urgence' },
      { texte: 'Bras ou jambes faibles ou engourdis', niveau: 'urgence' },
    ],
  },
  {
    code: 'boule-cou', nom: 'Boule ou gonflement au cou', zones: ['cou'], service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Gêne pour respirer ou avaler', niveau: 'urgence' },
      FIEVRE,
    ],
  },
  // --- Poitrine
  {
    code: 'poitrine', nom: 'Douleur dans la poitrine', zones: ['poitrine'], service: 'consultation', base: 'jour', fort: 'urgence',
    signes: [
      { texte: 'Cela serre ou écrase', niveau: 'urgence' },
      { texte: 'La douleur va vers le bras, le dos ou la mâchoire', niveau: 'urgence' },
      { texte: 'Essoufflement, sueurs ou malaise', niveau: 'urgence' },
    ],
  },
  {
    code: 'toux', nom: 'Toux', zones: ['poitrine', 'cou'], service: 'consultation', base: 'semaine', siEnfantMaigre: 'urgence',
    signes: [
      { texte: 'Respire vite, ou avec effort', niveau: 'urgence' },
      { texte: 'Crache du sang', niveau: 'jour' },
      { texte: 'Tousse depuis plus de deux semaines, ou maigrit', niveau: 'jour' },
      FIEVRE,
    ],
    conseil: 'Couvrez la bouche en toussant, et aérez la pièce.',
  },
  {
    code: 'souffle', nom: 'Essoufflement', zones: ['poitrine'], service: 'consultation', base: 'jour', siEnfantMaigre: 'urgence', fort: 'urgence',
    signes: [
      { texte: 'Essoufflé même au repos, ou ne finit pas ses phrases', niveau: 'urgence' },
      { texte: 'Lèvres bleues ou grises', niveau: 'urgence' },
      { texte: 'Douleur dans la poitrine', niveau: 'urgence' },
    ],
  },
  {
    code: 'coeur', nom: 'Cœur qui bat trop vite', zones: ['poitrine'], service: 'consultation', base: 'semaine', siObese: 'jour',
    signes: [
      { texte: 'Malaise, essoufflement ou douleur dans la poitrine', niveau: 'urgence' },
      { texte: 'Bat vite en ce moment, au repos', niveau: 'jour' },
    ],
  },
  {
    code: 'sein', nom: 'Douleur ou boule au sein', zones: ['poitrine'], ages: DES_12_ANS, sexe: 'femme', service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Sein rouge et chaud', niveau: 'jour' },
      FIEVRE,
    ],
    conseil: 'Une boule se fait toujours examiner, même sans douleur.',
  },
  // --- Ventre
  {
    code: 'ventre', nom: 'Mal au ventre', zones: ['ventre'], service: 'consultation', base: 'semaine', fort: 'urgence', siEnceinte: 'urgence',
    signes: [
      { texte: 'Ventre dur, ou douleur qui empêche de marcher', niveau: 'urgence' },
      { texte: 'Vomit du sang, ou selles noires ou pleines de sang', niveau: 'urgence' },
      { texte: 'Ventre gonflé, ni gaz ni selles', niveau: 'urgence' },
      { texte: 'Règles en retard', niveau: 'urgence', ages: FECONDES, sexe: 'femme' },
      { texte: 'La douleur est en bas à droite', niveau: 'jour' },
      FIEVRE,
    ],
  },
  {
    code: 'diarrhee', nom: 'Diarrhée', zones: ['ventre'], service: 'consultation', base: 'semaine', siEnfantMaigre: 'urgence',
    signes: [
      { texte: 'Selles comme de l\'eau, très nombreuses', niveau: 'urgence' },
      { texte: 'Yeux creux, bouche sèche, ou n\'urine presque plus', niveau: 'urgence' },
      { texte: 'Sang dans les selles', niveau: 'jour' },
      FIEVRE,
    ],
    conseil: 'Faites boire souvent, par petites gorgées. Continuez l\'allaitement.',
  },
  {
    code: 'vomissements', nom: 'Vomissements', zones: ['ventre'], service: 'consultation', base: 'jour', siEnfantMaigre: 'urgence',
    signes: [
      { texte: 'Vomit tout, même l\'eau', niveau: 'urgence' },
      { texte: 'Sang, ou liquide vert, dans les vomissements', niveau: 'urgence' },
      { texte: 'Très mal à la tête ou au ventre', niveau: 'urgence' },
    ],
    conseil: 'Faites boire par petites gorgées. Continuez l\'allaitement.',
  },
  {
    code: 'constipation', nom: 'Constipation', zones: ['ventre'], service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Ventre gonflé et vomissements', niveau: 'urgence' },
      { texte: 'Sang dans les selles', niveau: 'jour' },
    ],
  },
  {
    code: 'urines', nom: 'Brûlure en urinant, ou urines anormales', zones: ['ventre'], service: 'consultation', base: 'jour',
    signes: [
      { texte: 'N\'urine plus du tout', niveau: 'urgence' },
      { texte: 'Fièvre avec frissons, ou douleur dans le dos', niveau: 'urgence' },
    ],
  },
  {
    code: 'regles', nom: 'Règles trop fortes, douloureuses ou en retard', zones: ['ventre'], ages: FECONDES, sexe: 'femme', service: 'maternite', base: 'semaine',
    signes: [
      { texte: 'Une protection pleine en une heure, plusieurs heures de suite', niveau: 'urgence' },
      { texte: 'Retard de règles, avec saignement ou mal au ventre', niveau: 'urgence' },
      { texte: 'Malaise ou grande fatigue', niveau: 'jour' },
    ],
  },
  {
    code: 'grossesse', nom: 'Inquiétude pour la grossesse', zones: ['ventre', 'partout'], enceinte: true, service: 'maternite', base: 'jour', fort: 'urgence',
    signes: [
      { texte: 'Saignement, même léger', niveau: 'urgence' },
      { texte: 'Le bébé bouge moins que d\'habitude', niveau: 'urgence' },
      { texte: 'Contractions avant la date prévue', niveau: 'urgence' },
      { texte: 'Visage et mains gonflés, ou vue trouble', niveau: 'urgence' },
      { texte: 'Fièvre', niveau: 'urgence' },
    ],
  },
  // --- Dos, bras, jambes
  {
    code: 'dos', nom: 'Mal au dos', zones: ['dos'], service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Jambes faibles, ou ne retient plus ses urines ou ses selles', niveau: 'urgence' },
      { texte: 'Après une chute ou un accident', niveau: 'urgence' },
      FIEVRE,
    ],
  },
  {
    code: 'bras', nom: 'Douleur au bras, à l\'épaule ou à la main', zones: ['bras'], service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Gêne dans la poitrine, ou essoufflement', niveau: 'urgence' },
      { texte: 'Bras déformé, ou impossible à bouger après un coup', niveau: 'urgence' },
      { texte: 'Rouge, chaud et gonflé', niveau: 'jour' },
      FIEVRE,
    ],
  },
  {
    code: 'faiblesse', nom: 'Bras ou jambe faible ou engourdi', zones: ['bras', 'jambes'], service: 'consultation', base: 'jour',
    signes: [
      { texte: 'Venu d\'un coup', niveau: 'urgence' },
      { texte: 'Visage tordu ou parole difficile', niveau: 'urgence' },
      { texte: 'La faiblesse monte ou s\'étend', niveau: 'urgence' },
    ],
  },
  {
    code: 'jambe', nom: 'Douleur à la jambe, au genou ou au pied', zones: ['jambes'], service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Jambe déformée, ou ne peut plus poser le pied', niveau: 'urgence' },
      { texte: 'Jambe froide et pâle', niveau: 'urgence' },
      { texte: 'Un seul mollet gonflé, avec essoufflement', niveau: 'urgence' },
      { texte: 'Un mollet ou un genou gonflé et chaud', niveau: 'jour' },
      { texte: 'Plaie au pied chez une personne diabétique', niveau: 'jour' },
      FIEVRE,
    ],
  },
  {
    code: 'jambes-gonflees', nom: 'Pieds ou jambes gonflés', zones: ['jambes'], service: 'consultation', base: 'semaine', siObese: 'jour',
    signes: [
      { texte: 'Essoufflement', niveau: 'urgence' },
      { texte: 'Mal à la tête ou vue trouble', niveau: 'urgence', enceinte: true },
      { texte: 'Les deux pieds gonflés chez un enfant', niveau: 'urgence', ages: ['nourrisson', 'petit', 'enfant'] },
      { texte: 'Urine peu', niveau: 'jour' },
    ],
  },
  // --- Parties intimes : adultes seulement. Un mineur a une seule entrée, sans détail.
  {
    code: 'intime-mineur', nom: 'Problème à un endroit intime', zones: ['intime'], ages: MINEURS, service: 'consultation', base: 'jour', fort: 'urgence',
    signes: [
      { texte: 'Cela saigne, ou n\'arrive plus à uriner', niveau: 'urgence' },
      { texte: 'Quelqu\'un lui a fait mal à cet endroit', niveau: 'urgence' },
    ],
    conseil: 'Parlez-en à un soignant : c\'est son métier, et ce n\'est pas une honte. Si quelqu\'un a touché ou blessé l\'enfant, ce n\'est pas sa faute.',
  },
  {
    code: 'pertes', nom: 'Pertes, brûlures ou démangeaisons', zones: ['intime'], ages: MAJEURS, service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Mal dans le bas du ventre', niveau: 'jour' },
      FIEVRE,
    ],
    conseil: 'Votre partenaire doit souvent être soigné aussi.',
  },
  {
    code: 'bouton-intime', nom: 'Plaie, bouton ou boule', zones: ['intime'], ages: MAJEURS, service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Boule dure et très douloureuse', niveau: 'urgence' },
      FIEVRE,
    ],
  },
  {
    code: 'testicule', nom: 'Douleur ou gonflement d\'un testicule', zones: ['intime'], ages: MAJEURS, sexe: 'homme', service: 'consultation', base: 'jour', fort: 'urgence',
    signes: [{ texte: 'Venu d\'un coup, ou avec vomissements', niveau: 'urgence' }, FIEVRE],
  },
  {
    code: 'anus', nom: 'Douleur ou saignement en allant à la selle', zones: ['intime'], ages: MAJEURS, service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Beaucoup de sang, ou malaise', niveau: 'urgence' },
      FIEVRE,
    ],
  },
  {
    code: 'rapport', nom: 'Rapport non protégé, ou préservatif déchiré', zones: ['intime'], ages: MAJEURS, service: 'depistage', base: 'jour',
    signes: [], conseil: SOIXANTE_DOUZE_HEURES,
  },
  {
    code: 'violence', nom: 'Violence sexuelle', zones: ['intime'], ages: MAJEURS, service: 'consultation', base: 'urgence',
    signes: [], conseil: `Ce n'est pas votre faute. ${SOIXANTE_DOUZE_HEURES}`,
  },
  // --- Partout
  {
    code: 'fievre', nom: 'Fièvre', zones: ['partout', 'tete'], service: 'consultation', base: 'jour', siEnfantMaigre: 'urgence', siEnceinte: 'urgence',
    signes: [
      { texte: 'Nuque raide, ou convulsions', niveau: 'urgence' },
      { texte: 'Très faible, confus, ou ne tient plus assis', niveau: 'urgence' },
      { texte: 'Respire vite', niveau: 'urgence' },
      { texte: 'Urines très foncées, ou yeux jaunes', niveau: 'urgence' },
      { texte: 'Saigne du nez ou des gencives, ou taches rouges sur la peau', niveau: 'urgence' },
    ],
    conseil: 'Une fièvre se fait examiner et tester le jour même. Faites boire souvent.',
  },
  {
    code: 'fatigue', nom: 'Grande fatigue', zones: ['partout'], service: 'consultation', base: 'semaine', siObese: 'jour',
    signes: [
      { texte: 'Essoufflé au moindre effort', niveau: 'jour' },
      { texte: 'Paumes ou intérieur des paupières très pâles', niveau: 'jour' },
      { texte: 'Très soif, et urine beaucoup', niveau: 'jour' },
      { texte: 'Maigrit sans le vouloir', niveau: 'jour' },
      FIEVRE,
    ],
  },
  {
    code: 'peau', nom: 'Boutons, taches ou démangeaisons', zones: ['partout', 'bras', 'jambes', 'dos'], service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Lèvres, visage ou gorge qui gonflent', niveau: 'urgence' },
      { texte: 'Taches rouges ou violettes qui ne s\'effacent pas quand on appuie', niveau: 'urgence' },
      { texte: 'Boutons remplis de liquide', niveau: 'jour' },
      FIEVRE,
    ],
  },
  {
    code: 'plaie', nom: 'Plaie ou brûlure', zones: ['partout', 'bras', 'jambes', 'dos', 'tete'], service: 'consultation', base: 'jour', fort: 'urgence',
    signes: [
      { texte: 'Saigne encore après 10 minutes d\'appui', niveau: 'urgence' },
      { texte: 'Plaie profonde ou grande ouverte', niveau: 'urgence' },
      { texte: 'Brûlure plus grande que la main de la personne, ou au visage', niveau: 'urgence' },
      { texte: 'Brûlure par l\'électricité ou un produit', niveau: 'urgence' },
    ],
    conseil: 'Plaie : lavez à l\'eau propre et au savon, puis appuyez avec un linge propre. Brûlure : faites couler de l\'eau fraîche 20 minutes, sans rien étaler dessus. Demandez si le vaccin contre le tétanos est à jour.',
  },
  {
    code: 'animal', nom: 'Morsure ou griffure d\'un animal', zones: ['partout', 'bras', 'jambes'], service: 'consultation', base: 'jour',
    signes: [
      { texte: 'L\'animal est un serpent', niveau: 'urgence' },
      { texte: 'Morsure à la tête, au cou ou à la main', niveau: 'urgence' },
      { texte: 'Plaie profonde', niveau: 'urgence' },
    ],
    conseil: 'Chien, chat ou singe : lavez tout de suite à l\'eau et au savon pendant 15 minutes, et allez-y même pour une petite plaie. Serpent : ne coupez pas, ne sucez pas, n\'attachez rien, et bougez le moins possible.',
  },
  {
    code: 'scorpion', nom: 'Piqûre de scorpion', zones: ['partout', 'bras', 'jambes'], service: 'consultation', base: 'urgence',
    signes: [],
  },
  {
    code: 'jaune', nom: 'Yeux ou peau jaunes', zones: ['partout', 'tete'], service: 'consultation', base: 'jour', siEnceinte: 'urgence',
    signes: [
      { texte: 'Confus, ou dort trop', niveau: 'urgence' },
      { texte: 'Bébé de moins de 3 mois', niveau: 'urgence', ages: ['nourrisson'] },
      { texte: 'Fièvre', niveau: 'urgence' },
    ],
  },
  {
    code: 'drepanocytose', nom: 'Crise de drépanocytose', zones: ['partout', 'bras', 'jambes'], service: 'consultation', base: 'jour', fort: 'urgence', siEnceinte: 'urgence',
    signes: [
      { texte: 'Fièvre', niveau: 'urgence' },
      { texte: 'Douleur dans la poitrine, ou essoufflement', niveau: 'urgence' },
      { texte: 'Très pâle ou très faible', niveau: 'urgence' },
    ],
    conseil: 'Faites boire beaucoup, et gardez la personne au chaud.',
  },
  {
    code: 'enfant-mange-pas', nom: 'Enfant qui ne mange pas, maigrit ou grandit mal', zones: ['partout', 'ventre'], ages: ['nourrisson', 'petit', 'enfant'], service: 'consultation', base: 'jour',
    signes: [
      { texte: 'Ne boit plus, ou ne tète plus', niveau: 'urgence' },
      { texte: 'Les deux pieds sont gonflés', niveau: 'urgence' },
      { texte: 'Très faible, ne joue plus', niveau: 'urgence' },
      { texte: 'Bande du bras dans le rouge : moins de 11,5 cm (entre 6 mois et 5 ans)', niveau: 'jour', ages: ['petit'] },
      { texte: 'Bande du bras dans le jaune : de 11,5 à 12,5 cm (entre 6 mois et 5 ans)', niveau: 'jour', ages: ['petit'] },
      { texte: 'Cheveux devenus roux ou cassants, ou peau qui pèle', niveau: 'jour' },
      { texte: 'Bien plus petit que les enfants de son âge', niveau: 'jour' },
      { texte: 'Voit mal quand la nuit tombe', niveau: 'jour', ages: ['petit', 'enfant'] },
      { texte: 'Fièvre, diarrhée ou vomissements', niveau: 'jour' },
    ],
    conseil: 'Continuez le sein et les repas, peu à la fois et souvent. Demandez que l\'on pèse l\'enfant et que l\'on mesure son bras.',
  },
  {
    code: 'maigreur', nom: 'Maigreur, ou perte de poids', zones: ['partout'], ages: DES_12_ANS, service: 'consultation', base: 'jour',
    signes: [
      { texte: 'Ne peut plus manger ni boire', niveau: 'urgence' },
      { texte: 'Trop faible pour se lever', niveau: 'urgence' },
      { texte: 'Les deux pieds sont gonflés', niveau: 'jour' },
      { texte: 'Tousse depuis plus de deux semaines, ou fièvre', niveau: 'jour' },
      { texte: 'Très soif, et urine beaucoup', niveau: 'jour' },
      { texte: 'Se prive de manger, ou se fait vomir', niveau: 'jour' },
    ],
  },
  {
    code: 'obesite', nom: 'Poids trop élevé, obésité', zones: ['partout'], ages: ['enfant', 'ado', 'adulte', 'aine'], service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Essoufflement au repos, ou douleur dans la poitrine', niveau: 'urgence' },
      { texte: 'Très soif, et urine beaucoup', niveau: 'jour' },
      { texte: 'Souvent mal à la tête, ou vertiges', niveau: 'jour' },
      { texte: 'Ronfle fort, et s\'endort dans la journée', niveau: 'jour' },
      { texte: 'Les deux pieds sont gonflés', niveau: 'jour' },
    ],
    conseil: 'Pas de régime brutal ni de produit pour maigrir sans l\'avis d\'un soignant.',
  },
  {
    code: 'moral', nom: 'Tristesse, peur ou sommeil difficile', zones: ['partout', 'tete'], ages: DES_12_ANS, service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Pense à mourir ou à se faire du mal', niveau: 'urgence' },
      { texte: 'Entend ou voit des choses que les autres ne perçoivent pas', niveau: 'jour' },
      { texte: 'Ne mange plus ou ne se lève plus', niveau: 'jour' },
    ],
    conseil: 'Parlez-en aujourd\'hui à une personne de confiance. Ce n\'est pas une faiblesse, et cela se soigne.',
  },
  {
    code: 'autre', nom: 'Autre chose', zones: ['tete', 'cou', 'poitrine', 'ventre', 'dos', 'bras', 'jambes', 'partout'], service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Cela s\'aggrave vite', niveau: 'jour' },
      FIEVRE,
    ],
  },
  {
    code: 'autre-intime', nom: 'Autre chose', zones: ['intime'], ages: MAJEURS, service: 'consultation', base: 'semaine',
    signes: [
      { texte: 'Cela s\'aggrave vite', niveau: 'jour' },
      FIEVRE,
    ],
  },
]
