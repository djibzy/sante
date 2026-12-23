import type { ClePiece } from '~/utils/rubriques'

/**
 * Photos de vêtements prises par le client, préparées dans le navigateur : elles ne quittent pas
 * l'appareil (« Trouver une tenue en photo », « Composer ma tenue »).
 */
export interface PhotoDeVetement {
  adresse: string // image réduite, fond retiré quand il est uni (data:)
  hex: string // couleur du tissu
  detouree: boolean
}

export async function ouvrirPhoto(fichier: Blob, cote = 900): Promise<HTMLCanvasElement> {
  const adresse = URL.createObjectURL(fichier)
  try {
    const image = await new Promise<HTMLImageElement>((resolve, reject) => {
      const element = new Image()
      element.onload = () => resolve(element)
      element.onerror = () => reject(new Error('Cette photo ne peut pas être lue. Essayez une photo JPEG ou PNG.'))
      element.src = adresse
    })
    const [l, h] = [image.naturalWidth, image.naturalHeight]
    if (!l || !h) throw new Error('Cette photo ne peut pas être lue. Essayez une photo JPEG ou PNG.')
    const echelle = Math.min(1, cote / Math.max(l, h))
    return dessiner(image, 0, 0, l, h, l * echelle, h * echelle)
  } finally {
    URL.revokeObjectURL(adresse)
  }
}

function dessiner(source: CanvasImageSource, x: number, y: number, l: number, h: number, versL = l, versH = h): HTMLCanvasElement {
  const toile = document.createElement('canvas')
  toile.width = Math.max(1, Math.round(versL))
  toile.height = Math.max(1, Math.round(versH))
  const contexte = toile.getContext('2d', { willReadFrequently: true })
  if (!contexte) throw new Error('Photo illisible')
  contexte.drawImage(source, x, y, l, h, 0, 0, toile.width, toile.height)
  return toile
}
const enBlob = (toile: HTMLCanvasElement) => new Promise<Blob>((resolve, reject) => {
  toile.toBlob(b => (b ? resolve(b) : reject(new Error('Photo illisible'))), 'image/png')
})

/** Cadre du sujet (parts de l'image) devant un fond uni ; null si le fond ne se reconnaît pas. */
interface Cadre { x: number, y: number, l: number, h: number }

/** Retire le fond uni, en partant des bords. La toile est modifiée ; null : fond non reconnu. */
export function retirerFond(toile: HTMLCanvasElement): Cadre | null {
  const contexte = toile.getContext('2d', { willReadFrequently: true })!
  const { width: l, height: h } = toile
  const image = contexte.getImageData(0, 0, l, h)
  const d = image.data
  const bords: number[] = []
  for (let x = 0; x < l; x++) bords.push(x, (h - 1) * l + x)
  for (let y = 1; y < h - 1; y++) bords.push(y * l, y * l + l - 1)
  const mediane = [0, 1, 2].map((c) => {
    const valeurs = bords.map(i => d[i * 4 + c]!).sort((a, b) => a - b)
    return valeurs[valeurs.length >> 1]!
  })
  const proche = (i: number) => d[i * 4 + 3]! < 128
    || Math.hypot(d[i * 4]! - mediane[0]!, d[i * 4 + 1]! - mediane[1]!, d[i * 4 + 2]! - mediane[2]!) < 42
  if (bords.filter(proche).length < bords.length * 0.6) return null // décor : pas de fond uni
  const fond = new Uint8Array(l * h)
  const pile: number[] = []
  const visiter = (i: number) => {
    if (!fond[i] && proche(i)) {
      fond[i] = 1
      pile.push(i)
    }
  }
  bords.forEach(visiter)
  while (pile.length) {
    const i = pile.pop()!
    const x = i % l
    if (x > 0) visiter(i - 1)
    if (x < l - 1) visiter(i + 1)
    if (i >= l) visiter(i - l)
    if (i < l * (h - 1)) visiter(i + l)
  }
  // Une ligne ou une colonne compte dès que le sujet y tient un peu de place : pas une poussière.
  const [lignes, colonnes] = [new Uint32Array(h), new Uint32Array(l)]
  let sujet = 0
  for (let i = 0; i < fond.length; i++) {
    if (fond[i]) continue
    sujet++
    lignes[(i / l) | 0]!++
    colonnes[i % l]!++
  }
  if (sujet < l * h * 0.06 || sujet > l * h * 0.94) return null
  const bornes = (t: Uint32Array, seuil: number) => [t.findIndex(v => v > seuil), t.length - 1 - [...t].reverse().findIndex(v => v > seuil)] as const
  const [y0, y1] = bornes(lignes, l * 0.02)
  const [x0, x1] = bornes(colonnes, h * 0.02)
  if (y0 < 0 || x0 < 0) return null
  for (let i = 0; i < fond.length; i++) if (fond[i]) d[i * 4 + 3] = 0
  contexte.putImageData(image, 0, 0)
  return { x: x0 / l, y: y0 / h, l: (x1 - x0 + 1) / l, h: (y1 - y0 + 1) / h }
}

/** Un vêtement photographié seul : fond retiré, cadré au plus juste, et sa couleur. */
export async function preparerVetement(fichier: Blob): Promise<PhotoDeVetement> {
  const photo = await ouvrirPhoto(fichier, 480)
  const [l, h] = [photo.width, photo.height]
  const cadre = retirerFond(photo)
  // Fond chargé : le milieu de la photo, là où se trouve d'ordinaire le vêtement.
  const c = cadre ?? { x: 0.2, y: 0.2, l: 0.6, h: 0.6 }
  const coupe = dessiner(photo, c.x * l, c.y * h, c.l * l, c.h * h)
  const [hex] = await couleursDominantes(await enBlob(coupe), 1)
  if (!hex) throw new Error('Nous ne voyons pas de vêtement sur cette photo.')
  return { adresse: coupe.toDataURL('image/png'), hex, detouree: !!cadre }
}

export type Repere = { x: number, y: number } // parts de l'image, de 0 à 1

/** Où se trouve chaque pièce sur une personne debout : d'après sa silhouette si le fond est uni. */
export function reperesParDefaut(photo: HTMLCanvasElement): Record<ClePiece, Repere> {
  const cadre = retirerFond(dessiner(photo, 0, 0, photo.width, photo.height, photo.width * 0.4, photo.height * 0.4))
  const debout = cadre && cadre.h > 0.5 && cadre.h * photo.height > cadre.l * photo.width * 1.5
  const c = debout ? cadre : { x: 0.15, y: 0.04, l: 0.7, h: 0.92 }
  const milieu = c.x + c.l / 2
  return {
    calot: { x: milieu, y: c.y + c.h * 0.025 },
    haut: { x: milieu, y: c.y + c.h * 0.33 },
    dessus: { x: milieu - c.l * 0.2, y: c.y + c.h * 0.36 },
    bas: { x: milieu - c.l * 0.15, y: c.y + c.h * 0.62 },
    chaussures: { x: milieu - c.l * 0.17, y: c.y + c.h * 0.965 },
  }
}

/** Couleur du tissu autour d'un repère. */
export async function couleurAuRepere(photo: HTMLCanvasElement, r: Repere): Promise<string | null> {
  const cote = Math.max(8, Math.min(photo.width, photo.height) * 0.07)
  const x = Math.max(0, Math.min(photo.width - cote, r.x * photo.width - cote / 2))
  const y = Math.max(0, Math.min(photo.height - cote, r.y * photo.height - cote / 2))
  const [hex] = await couleursDominantes(await enBlob(dessiner(photo, x, y, cote, cote)), 1)
  return hex ?? null
}

/** Plusieurs photos côte à côte, en une seule image à envoyer avec une demande. */
export async function assembler(photos: Blob[]): Promise<Blob> {
  if (photos.length === 1) return photos[0]!
  const toiles = await Promise.all(photos.map(p => ouvrirPhoto(p, 800)))
  const hauteur = Math.max(...toiles.map(t => t.height))
  const planche = document.createElement('canvas')
  planche.width = toiles.reduce((somme, t) => somme + t.width, 0)
  planche.height = hauteur
  const contexte = planche.getContext('2d')!
  contexte.fillStyle = '#ffffff'
  contexte.fillRect(0, 0, planche.width, hauteur)
  let x = 0
  for (const t of toiles) {
    contexte.drawImage(t, x, 0)
    x += t.width
  }
  return new Promise((resolve, reject) => {
    planche.toBlob(b => (b ? resolve(b) : reject(new Error('Photo illisible'))), 'image/jpeg', 0.85)
  })
}
