/**
 * Où je publie : mes réseaux, cochés une fois et gardés sur ce téléphone seulement. Ils servent à
 * montrer à chacun les publications faites pour lui ; ils ne partent pas sur le serveur.
 */
const CLE_RESEAUX = 'campagnes:mes-reseaux'

export const RESEAUX_PERSO = [
  { cle: 'whatsapp', nom: 'WhatsApp' }, { cle: 'facebook', nom: 'Facebook' }, { cle: 'tiktok', nom: 'TikTok' },
  { cle: 'instagram', nom: 'Instagram' }, { cle: 'youtube', nom: 'YouTube' }, { cle: 'snapchat', nom: 'Snapchat' },
  { cle: 'linkedin', nom: 'LinkedIn' }, { cle: 'x', nom: 'X' },
]

export function useMesReseaux() {
  /** Rien : la question n'a pas encore été posée sur ce téléphone. */
  const mesReseaux = useState<string[] | null>('mes-reseaux', () => null)
  const lus = useState('mes-reseaux-lus', () => false)

  onMounted(() => {
    if (lus.value) return
    try {
      const gardes: unknown = JSON.parse(localStorage.getItem(CLE_RESEAUX) ?? 'null')
      if (Array.isArray(gardes) && gardes.length) mesReseaux.value = gardes.filter((x): x is string => typeof x === 'string')
    } catch { /* rien de lisible : la question est posée */ }
    lus.value = true
  })

  function garder(reseaux: string[]) {
    mesReseaux.value = [...reseaux]
    try {
      localStorage.setItem(CLE_RESEAUX, JSON.stringify(reseaux))
    } catch { /* navigation privée : gardés le temps de la visite */ }
  }

  return { mesReseaux, lus, garder }
}
