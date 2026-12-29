/**
 * L'image d'un statut WhatsApp (ou d'une story) : 1080 × 1920, aux couleurs du site, dessinée sur
 * l'appareil. Le haut et le bas restent libres : WhatsApp y pose le nom et la légende.
 */
const LARGEUR = 1080
const HAUTEUR = 1920
const MARGE = 96

async function charger(adresse: string): Promise<ImageBitmap | null> {
  try {
    const reponse = await fetch(adresse)
    return reponse.ok ? await createImageBitmap(await reponse.blob()) : null
  } catch {
    return null // sans la photo, l'image garde son titre
  }
}

export async function imageDeStatut(p: Partage, photo?: string | null): Promise<File> {
  const toile = document.createElement('canvas')
  toile.width = LARGEUR
  toile.height = HAUTEUR
  const d = toile.getContext('2d')!
  const style = getComputedStyle(document.documentElement)
  const titres = style.getPropertyValue('--police-titres').trim() || getComputedStyle(document.body).fontFamily
  const textes = getComputedStyle(document.body).fontFamily
  const [vue, logo] = await Promise.all([photo ? charger(photo) : null, charger('/marque/yasal-sante-blanc.png')])
  await document.fonts.load(`600 92px ${titres}`).catch(() => {})

  d.fillStyle = style.getPropertyValue('--primaire').trim() || '#177a4a'
  d.fillRect(0, 0, LARGEUR, HAUTEUR)
  d.fillStyle = '#fff'
  d.textBaseline = 'top'
  let y = 620
  if (vue) {
    // La photo entière, sur un fond blanc : un vêtement ou une affiche ne se coupe pas.
    const cote = LARGEUR - 2 * MARGE
    d.beginPath()
    d.roundRect(MARGE, 250, cote, cote, 40)
    d.fill()
    d.save()
    d.clip()
    const echelle = Math.min(cote / vue.width, cote / vue.height)
    const [l, h] = [vue.width * echelle, vue.height * echelle]
    d.drawImage(vue, MARGE + (cote - l) / 2, 250 + (cote - h) / 2, l, h)
    d.restore()
    y = 250 + cote + 56
  }

  const ecrire = (texte: string, police: string, interligne: number, maximum: number) => {
    d.font = police
    for (const ligne of enLignes(texte, l => d.measureText(l).width <= LARGEUR - 2 * MARGE, maximum)) {
      d.fillText(ligne, MARGE, y, LARGEUR - 2 * MARGE)
      y += interligne
    }
  }
  ecrire(p.titre, `600 ${vue ? 68 : 92}px ${titres}`, vue ? 78 : 106, vue ? 2 : 5)
  y += 14
  if (p.detail) ecrire(p.detail, `400 ${vue ? 42 : 48}px ${textes}`, vue ? 56 : 64, vue ? 1 : 3)
  if (logo) d.drawImage(logo, MARGE, 1500, logo.width * 0.8, logo.height * 0.8)
  d.font = `600 38px ${textes}`
  d.textAlign = 'right'
  d.textBaseline = 'middle'
  d.fillText(new URL(p.lien).host, LARGEUR - MARGE, 1538, 600)

  const contenu = await new Promise<Blob | null>(fini => toile.toBlob(fini, 'image/jpeg', 0.88))
  if (!contenu) throw new Error('image illisible')
  // En JPEG : WhatsApp prend une image WebP pour un autocollant.
  return new File([contenu], 'yasal-sante-statut.jpg', { type: 'image/jpeg' })
}
