/**
 * Les images de Campagnes, dessinées dans le code : un même style partout, la couleur de la
 * campagne (`--campagne`) sur les tenues et les banderoles, rien à télécharger. Ces textes SVG sont
 * les nôtres, jamais une donnée saisie : ils peuvent aller dans `v-html` (ImageScene).
 */
export type Scene = 'stand' | 'causerie' | 'formation' | 'direct' | 'creation' | 'marche' | 'publier' | 'ensemble' | 'partenaire' | 'equipe' | 'fini'

const C = 'var(--campagne, var(--primaire))'
const OR = '#e2a83c'
const BANCO = '#3a2f27'
const PEAUX = ['#6b4229', '#8a5636', '#54321f', '#7a4a2d']

interface Allure { peau?: number; habit?: string; tete?: 'foulard' | 'bonnet' | 'court' | 'tresses'; foulard?: string; bras?: [number, number][]; taille?: number; assis?: boolean }

/** Une personne debout, de face ; (x, y) est le point entre ses pieds. `bras` : où vont ses mains. */
function personne(x: number, y: number, { peau = 0, habit = C, tete = 'court', foulard = OR, bras = [[-22, -48], [22, -48]], taille = 1, assis = false }: Allure = {}): string {
  const p = PEAUX[peau % PEAUX.length]!
  const h = assis ? 66 : 100 // la hauteur des épaules
  const e = -h + 8
  const corps = assis
    ? `<path d="M-20 ${-h + 14}q2-14 20-14t20 14l8 44q2 22-28 22t-28-22z" fill="${habit}"/>`
    : `<path d="M-19 ${-h + 14}q2-14 19-14t19 14l9 74q0 6-28 6t-28-6z" fill="${habit}"/><path d="M-9-7v7M9-7v7" stroke="${p}" stroke-width="8" stroke-linecap="round"/>`
  const membres = bras.map(([mx, my], i) => {
    const s = i ? 16 : -16
    const cx = (s + mx) / 2 + (i ? 7 : -7)
    const cy = (e + 6 + my) / 2 + 6
    return `<path d="M${s} ${e + 7}Q${cx} ${cy} ${mx} ${my}" fill="none" stroke="${habit}" stroke-width="13" stroke-linecap="round"/><path d="M${s} ${e + 7}Q${cx} ${cy} ${mx} ${my}" fill="none" stroke="#000" stroke-opacity=".1" stroke-width="13" stroke-linecap="round"/><circle cx="${mx}" cy="${my}" r="6.5" fill="${p}"/>`
  }).join('')
  const ty = -h - 15
  const coiffe = {
    foulard: `<path d="M-16 ${ty}q-3-20 16-20t16 20q-16-10-32 0z" fill="${foulard}"/><circle cx="13" cy="${ty - 15}" r="7.5" fill="${foulard}"/><path d="M-14 ${ty - 6}q14-9 28 0" fill="none" stroke="#fff" stroke-opacity=".5" stroke-width="2.5"/>`,
    bonnet: `<path d="M-14 ${ty - 4}v-9q0-7 14-7t14 7v9q-14-6-28 0z" fill="${foulard}"/><path d="M-14 ${ty - 6}q14-6 28 0" fill="none" stroke="#fff" stroke-opacity=".6" stroke-width="2.5" stroke-dasharray="3 3"/>`,
    court: `<path d="M-14.5 ${ty - 1}q-2-16 14.5-16t14.5 16q-14-9-29 0z" fill="#1f1713"/>`,
    tresses: `<path d="M-15 ${ty + 13}q-5-30 15-31t15 31q-3-16-15-17t-15 17z" fill="#1f1713"/>`,
  }[tete]
  return `<g transform="translate(${x} ${y}) scale(${taille})">${corps}<path d="M-7 ${-h}q7 10 14 0v18h-14z" fill="${OR}" fill-opacity=".85"/><rect x="-5.5" y="${-h - 6}" width="11" height="12" rx="5" fill="${p}"/><circle cy="${ty}" r="14.5" fill="${p}"/>${coiffe}<path d="M-5 ${ty + 5}q5 5 10 0" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/><path d="M-5.5 ${ty}v.1M5.5 ${ty}v.1" stroke="#1f1713" stroke-width="3.2" stroke-linecap="round"/>${membres}</g>`
}

const arbre = (x: number, y: number, s = 1) => `<g transform="translate(${x} ${y}) scale(${s})"><path d="M-9 0q6-40-2-74l12 12 14-16q-10 38-2 78z" fill="#7b5334"/><ellipse cx="-24" cy="-92" rx="38" ry="27" fill="#4f8a55"/><ellipse cx="28" cy="-96" rx="42" ry="29" fill="#5d9a60"/><ellipse cx="2" cy="-116" rx="40" ry="27" fill="#6fae6c"/></g>`
const maisons = `<g fill="#dcb27b"><path d="M0 170v-54h44v54zM52 170v-74h38v74zM300 170v-62h46v62zM354 170v-44h46v44z"/></g><g fill="#b98951"><path d="M14 134h12v14h-12zM64 112h12v14h-12zM64 138h12v14h-12zM314 124h12v14h-12zM370 140h12v14h-12z"/></g><path d="M52 96l5-9 5 9 5-9 5 9 5-9 5 9 4-9 4 9z" fill="#dcb27b"/>`
const plein = (ciel: string, sol: string, y = 170) => `<path d="M0 0h400v220H0z" fill="${ciel}"/><path d="M0 ${y}h400v${220 - y}H0z" fill="${sol}"/>`
const dehors = plein('#fbe6bd', '#e9bd7c') + `<circle cx="336" cy="44" r="25" fill="#f5b942"/>`
const dedans = plein('#f7ead6', '#d9b48a', 178)
const coeur = (x: number, y: number, s = 1, f = C) => `<path transform="translate(${x} ${y}) scale(${s})" d="M0 9C-15-1-9-13 0-6 9-13 15-1 0 9z" fill="${f}"/>`
const bulle = (x: number, y: number, dans: string, l = 54) => `<g transform="translate(${x} ${y})"><path d="M${-l / 2} -20q0-9 9-9h${l - 18}q9 0 9 9v16q0 9-9 9h${-l / 2 + 12}l-9 10v-10h${-l / 2 + 15}q-9 0-9-9z" fill="#fff"/>${dans}</g>`
const lignes = '<path d="M-16-17h32M-16-8h20" stroke="#cbbba5" stroke-width="4" stroke-linecap="round"/>'
const telephone = (x: number, y: number, dans: string, s = 1) => `<g transform="translate(${x} ${y}) scale(${s})"><rect x="-34" y="-68" width="68" height="136" rx="12" fill="${BANCO}"/><rect x="-28" y="-60" width="56" height="120" rx="6" fill="#fff"/>${dans}</g>`
const megaphone = (x: number, y: number, r = 0, s = 1) => `<g transform="translate(${x} ${y}) rotate(${r}) scale(${s})"><path d="M0-7L34-22v44L0 7z" fill="${OR}"/><rect x="-11" y="-8" width="14" height="16" rx="4" fill="${BANCO}"/><ellipse cx="34" rx="5" ry="22" fill="#fff"/><path d="M47-13l10-7M50 0h12M47 13l10 7" stroke="${BANCO}" stroke-width="4" stroke-linecap="round"/></g>`

const SCENES: Record<Scene, string> = {
  stand: dehors + maisons
    + `<path d="M118 60v116M282 60v116" stroke="#7b5334" stroke-width="6"/>`
    + personne(172, 205, { tete: 'foulard', peau: 1, bras: [[-20, -54], [30, -62]] })
    + personne(232, 205, { peau: 0, habit: C, bras: [[-26, -60], [22, -54]] })
    + `<path d="M104 62l14-34h164l14 34z" fill="${C}"/><path d="M137 28l-8 34h28l5-34zM187 28l-2 34h30l-2-34zM238 28l5 34h28l-8-34z" fill="#fff" fill-opacity=".85"/><path d="M104 62h192v5q-12 11-24 0-12 11-24 0-12 11-24 0-12 11-24 0-12 11-24 0-12 11-24 0-12 11-24 0-12 11-24 0z" fill="${C}"/>`
    + `<rect x="112" y="138" width="176" height="56" rx="4" fill="#fff"/><path d="M112 138h176v12H112z" fill="${OR}"/>${coeur(200, 174, 1.5)}<g><rect x="130" y="124" width="24" height="15" rx="2" fill="${C}"/><rect x="158" y="128" width="24" height="11" rx="2" fill="#fff" stroke="#cbbba5"/><rect x="248" y="120" width="13" height="19" rx="2" fill="#2f7fb0"/><rect x="265" y="120" width="13" height="19" rx="2" fill="#2f7fb0"/></g>`
    + personne(60, 206, { peau: 2, habit: '#2f7fb0', tete: 'foulard', foulard: '#d96f4a', bras: [[-20, -50], [34, -64]] })
    + personne(342, 206, { peau: 3, habit: '#f7f1e6', tete: 'bonnet', foulard: '#2f7fb0', bras: [[-32, -62], [20, -50]] }),
  causerie: dehors + maisons + arbre(200, 182, 1.45)
    + personne(200, 196, { tete: 'foulard', bras: [[-36, -82], [34, -66]], peau: 1 })
    + personne(62, 208, { assis: true, peau: 2, habit: '#2f7fb0', tete: 'foulard', foulard: '#f3d9a0', bras: [[-12, -26], [12, -26]] })
    + personne(122, 214, { assis: true, peau: 0, habit: '#d96f4a', tete: 'bonnet', foulard: '#fff', bras: [[-12, -26], [12, -26]] })
    + personne(278, 214, { assis: true, peau: 3, habit: '#8a5aa3', tete: 'tresses', bras: [[-12, -26], [12, -26]] })
    + personne(340, 208, { assis: true, peau: 1, habit: '#e2a83c', tete: 'foulard', foulard: '#2f7fb0', bras: [[-12, -26], [24, -72]] }),
  formation: dedans
    + `<rect x="96" y="22" width="150" height="96" rx="6" fill="#fff" stroke="#7b5334" stroke-width="6"/><path d="M116 46h62M116 62h44M116 78h54" stroke="#cbbba5" stroke-width="6" stroke-linecap="round"/><path d="M116 98l8 7 14-16" fill="none" stroke="${C}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>${coeur(212, 70, 2.2)}`
    + personne(290, 192, { tete: 'foulard', peau: 1, bras: [[-52, -92], [22, -54]] })
    + personne(60, 216, { assis: true, peau: 2, habit: '#2f7fb0', bras: [[-12, -26], [12, -26]] })
    + personne(124, 220, { assis: true, peau: 3, habit: '#d96f4a', tete: 'tresses', bras: [[-12, -26], [26, -80]] })
    + personne(190, 220, { assis: true, peau: 0, habit: '#e2a83c', tete: 'bonnet', foulard: '#fff', bras: [[-12, -26], [12, -26]] })
    + `<path d="M344 178v-26q-16-6-14-24 14 4 16 16 0-18 14-24 6 20-8 32v26z" fill="#5d9a60"/><path d="M334 178h30l-4 24h-22z" fill="#c9723f"/>`,
  direct: dedans
    + `<circle cx="262" cy="96" r="74" fill="#fff" fill-opacity=".7"/><circle cx="262" cy="96" r="52" fill="none" stroke="${OR}" stroke-width="9"/>`
    + personne(262, 204, { tete: 'tresses', peau: 1, bras: [[-34, -78], [36, -84]], taille: 1.15 })
    + `<path d="M118 150l-24 58M118 150l24 58M118 150v58" stroke="${BANCO}" stroke-width="6" stroke-linecap="round"/>`
    + telephone(118, 92, `<circle cy="-4" r="17" fill="${C}"/><path d="M-5-13l15 9-15 9z" fill="#fff"/><rect x="-22" y="-54" width="24" height="12" rx="6" fill="#d02038"/><path d="M-18 40h36" stroke="#cbbba5" stroke-width="5" stroke-linecap="round"/>`, .95)
    + coeur(172, 58, 1.3) + coeur(186, 28, .9, OR) + coeur(64, 48, 1.1, OR) + bulle(344, 62, lignes),
  creation: dedans
    + `<rect x="118" y="26" width="164" height="104" rx="6" fill="${BANCO}"/><rect x="126" y="34" width="148" height="88" rx="3" fill="#fff"/><path d="M134 42h60v72h-60z" fill="${C}"/>${coeur(164, 80, 1.7, '#fff')}<path d="M206 52h58M206 66h44M206 80h52" stroke="#cbbba5" stroke-width="6" stroke-linecap="round"/><rect x="206" y="96" width="40" height="13" rx="6.5" fill="${OR}"/><path d="M200 130v22" stroke="${BANCO}" stroke-width="10"/>`
    + personne(66, 206, { peau: 1, tete: 'foulard', bras: [[44, -92], [-20, -50]] })
    + personne(334, 206, { peau: 2, habit: '#2f7fb0', tete: 'bonnet', foulard: '#fff', bras: [[-34, -78], [20, -52]] })
    + `<path d="M60 152h280q8 0 8 8v10H52v-10q0-8 8-8z" fill="#a8713f"/><path d="M52 170h296v50H52z" fill="#8f5d32"/><path d="M146 140h34v12h-34z" fill="#fff"/><path d="M222 152v-16h20v16z" fill="${OR}"/><path d="M226 136l-3-16M232 136v-20M238 136l4-15" stroke="${C}" stroke-width="4" stroke-linecap="round"/><g transform="translate(288 120)"><rect x="-20" y="-13" width="40" height="28" rx="5" fill="${BANCO}"/><circle cy="1" r="9" fill="#fff"/><circle cy="1" r="5" fill="${C}"/></g>`,
  marche: dehors + maisons + arbre(368, 176, .8)
    + `<path d="M34 26q86 14 172 0v36q-86 14-172 0z" fill="${C}"/><path d="M60 46q58 7 116 0" stroke="#fff" stroke-width="7" stroke-linecap="round" fill="none"/>`
    + `<path d="M36 20v160M204 20v160" stroke="#7b5334" stroke-width="6" stroke-linecap="round"/>`
    + personne(58, 206, { peau: 2, tete: 'foulard', bras: [[-22, -92], [22, -54]] })
    + personne(120, 210, { peau: 1, tete: 'bonnet', foulard: '#fff', habit: '#2f7fb0' })
    + personne(182, 206, { peau: 3, tete: 'tresses', bras: [[-22, -54], [22, -92]] })
    + personne(262, 208, { peau: 0, bras: [[-22, -52], [34, -110]] }) + megaphone(302, 92, -12),
  publier: `<path d="M0 0h400v220H0z" fill="#fbe6bd"/><circle cx="200" cy="112" r="96" fill="#fff" fill-opacity=".55"/>`
    + telephone(200, 112, `<rect x="-28" y="-60" width="56" height="60" fill="${C}"/>${coeur(0, -30, 1.7, '#fff')}<path d="M-20 14h40M-20 26h28" stroke="#cbbba5" stroke-width="5" stroke-linecap="round"/><rect x="-20" y="38" width="40" height="13" rx="6.5" fill="${C}"/>`, 1.28)
    + personne(82, 214, { peau: 1, tete: 'foulard', bras: [[-20, -52], [42, -88]] })
    + personne(322, 214, { peau: 2, habit: '#2f7fb0', tete: 'bonnet', foulard: '#fff', bras: [[-40, -84], [20, -52]] })
    + bulle(126, 48, coeur(0, -12, 1.2)) + bulle(284, 52, lignes) + coeur(52, 48, 1.1, OR) + coeur(350, 58, 1),
  ensemble: dehors + maisons
    + personne(58, 212, { peau: 2, habit: '#2f7fb0', tete: 'bonnet', foulard: '#fff', bras: [[-20, -50], [28, -112]] })
    + personne(128, 208, { peau: 1, tete: 'foulard', bras: [[-34, -112], [34, -112]] })
    + personne(200, 212, { peau: 0, habit: '#f7f1e6', bras: [[-34, -112], [34, -112]], taille: 1.05 })
    + personne(272, 208, { peau: 3, tete: 'tresses', bras: [[-34, -112], [34, -112]] })
    + personne(342, 212, { peau: 1, habit: '#d96f4a', tete: 'foulard', foulard: '#2f7fb0', bras: [[-28, -112], [20, -50]] })
    + coeur(164, 46, 1.5) + coeur(236, 40, 1.1, OR) + coeur(94, 52, 1, OR),
  partenaire: dedans
    + `<path d="M26 178V70h84v108z" fill="#dcb27b"/><path d="M18 70l50-34 50 34z" fill="${C}"/><path d="M42 90h16v18H42zM78 90h16v18H78zM42 122h16v18H42zM78 122h16v18H78z" fill="#fff"/><path d="M58 178v-26h20v26z" fill="#7b5334"/>`
    + personne(176, 208, { peau: 1, tete: 'foulard', bras: [[-20, -52], [46, -66]] })
    + personne(268, 208, { peau: 2, habit: '#2f4858', bras: [[-46, -66], [20, -52]] })
    + `<rect x="312" y="96" width="62" height="82" rx="5" fill="#fff" stroke="#7b5334" stroke-width="5"/><path d="M326 118h34M326 132h24" stroke="#cbbba5" stroke-width="5" stroke-linecap="round"/><path d="M328 156l8 7 14-15" fill="none" stroke="${C}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>` + coeur(222, 74, 1.7),
  equipe: dedans
    + `<rect x="116" y="18" width="168" height="80" rx="6" fill="#fff" stroke="#7b5334" stroke-width="5"/><path d="M140 82V62M164 82V48M188 82V56M212 82V36" stroke="${C}" stroke-width="13"/><path d="M236 42h28M236 56h20M236 70h26" stroke="#cbbba5" stroke-width="5" stroke-linecap="round"/>`
    + personne(104, 200, { peau: 1, tete: 'foulard', bras: [[-18, -56], [30, -56]] })
    + personne(200, 196, { peau: 0, habit: '#2f7fb0', bras: [[-26, -56], [26, -56]] })
    + personne(296, 200, { peau: 3, tete: 'tresses', bras: [[-30, -56], [18, -56]] })
    + `<path d="M44 152h312q8 0 8 8v10H36v-10q0-8 8-8z" fill="#a8713f"/><path d="M36 170h328v50H36z" fill="#8f5d32"/><rect x="146" y="140" width="42" height="13" rx="2" fill="#fff"/><path d="M214 152v-20h44v20z" fill="${BANCO}"/><rect x="68" y="138" width="13" height="14" rx="3" fill="${OR}"/>`,
  fini: `<path d="M0 0h400v220H0z" fill="#fbe6bd"/><circle cx="200" cy="236" r="128" fill="#f5b942" fill-opacity=".55"/><path d="M0 184h400v36H0z" fill="#e9bd7c"/>` + arbre(330, 192, .95)
    + `<path d="M60 206q0-34 34-34h64q34 0 34 34" fill="#7b5334" fill-opacity=".25"/>`
    + personne(126, 206, { assis: true, peau: 1, tete: 'foulard', bras: [[-12, -26], [24, -44]], taille: 1.2 })
    + `<path d="M150 146h20l-3 14h-14z" fill="#fff"/><path d="M156 140q-3-6 0-10M164 140q-3-6 0-10" stroke="#fff" stroke-width="3" fill="none" stroke-linecap="round"/>` + coeur(196, 96, 1.2, C),
}

export const dessin = (scene: Scene) => SCENES[scene]

const MOTS: [RegExp, Scene][] = [
  [/stand|march[ée]|foire|kermesse|distribution/i, 'stand'],
  [/caus|d[ée]bat|discussion|[ée]change|grin|lyc[ée]e|[ée]cole|s[ée]ance|th[ée][âa]tre/i, 'causerie'],
  [/form|atelier|briefing|r[ée]union/i, 'formation'],
  [/direct|live|radio|[ée]mission/i, 'direct'],
]
/** L'image d'une mission de terrain : sa nature d'abord, puis les mots de son titre. */
export function sceneDeMission(titre: string, nature = ''): Scene {
  if (/formation/i.test(nature)) return 'formation'
  if (/direct/i.test(nature)) return 'direct'
  if (/cr[ée]ation/i.test(nature)) return 'creation'
  if (/publication/i.test(nature)) return 'publier'
  return MOTS.find(([mots]) => mots.test(titre))?.[1] ?? 'marche'
}
/** L'image d'une campagne, selon ce qu'elle fait : terrain, digital, ou les deux. */
export const sceneDeCampagne = (mode: string): Scene => mode === 'physique' ? 'marche' : mode === 'digitale' ? 'publier' : 'ensemble'
