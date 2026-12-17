/** Ce que le navigateur sait d'un fichier choisi, sans rien envoyer : son type, son chemin dans
 * le dossier, et ses dimensions. Le serveur en déduit les réseaux qui l'acceptent
 * (`/fichiers/analyse`) : une vidéo verticale sert TikTok, les Reels, les stories et le statut. */

const TYPES: Record<string, string> = {
  png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp', pdf: 'application/pdf',
  mp3: 'audio/mpeg', m4a: 'audio/mp4', ogg: 'audio/ogg', mp4: 'video/mp4', m4v: 'video/mp4',
}
/** Les fichiers qu'une campagne accepte, d'après leur nom. */
export const FICHIER_DEPOSABLE = /\.(png|jpe?g|webp|pdf|mp3|m4a|ogg|mp4|m4v)$/i

export const typeDuFichier = (f: File) => f.type || TYPES[f.name.split('.').pop()?.toLowerCase() ?? ''] || ''
export const cheminDuFichier = (f: File) => f.webkitRelativePath || f.name
export const fichierVideo = (f: File | null) => !!f && (f.type === 'video/mp4' || /\.(mp4|m4v)$/i.test(f.name))
export const fichierImage = (f: File) => /^image\/(png|jpeg|webp)$/.test(f.type) || /\.(png|jpe?g|webp)$/i.test(f.name)
/** Les fichiers cachés d'un dossier (.DS_Store, Thumbs.db) ne sont pas des supports. */
export const fichierCache = (f: File) => f.name.startsWith('.') || f.name === 'Thumbs.db'

/** Largeur et hauteur, mesurées dans le navigateur (rien pour un PDF ou un son). */
export async function mesurerFichier(f: File): Promise<[number, number] | null> {
  try {
    if (fichierImage(f)) {
      const image = await createImageBitmap(f)
      const taille: [number, number] = [image.width, image.height]
      image.close()
      return taille
    }
    if (fichierVideo(f)) {
      return await new Promise((resoudre) => {
        const video = document.createElement('video')
        const adresse = URL.createObjectURL(f)
        let fini = false
        const finir = (taille: [number, number] | null) => {
          if (fini) return
          fini = true
          URL.revokeObjectURL(adresse)
          video.removeAttribute('src')
          resoudre(taille)
        }
        video.preload = 'metadata'
        video.muted = true
        video.onloadedmetadata = () => finir(video.videoWidth && video.videoHeight ? [video.videoWidth, video.videoHeight] : null)
        video.onerror = () => finir(null)
        setTimeout(() => finir(null), 8000)
        video.src = adresse
      })
    }
  } catch {
    return null
  }
  return null
}

/** Mesurer tout un lot, quatre fichiers à la fois. */
export async function mesurerLesFichiers(fichiers: File[]): Promise<([number, number] | null)[]> {
  const tailles: ([number, number] | null)[] = new Array(fichiers.length).fill(null)
  let suivant = 0
  const ouvrier = async () => {
    while (suivant < fichiers.length) {
      const i = suivant++
      tailles[i] = await mesurerFichier(fichiers[i]!)
    }
  }
  await Promise.all([ouvrier(), ouvrier(), ouvrier(), ouvrier()])
  return tailles
}
