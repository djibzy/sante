/**
 * Vitrine de la boutique, écrite dans la gestion : structures clientes (« Ils nous font
 * confiance »), photos « avant / après la broderie » et bannières du jour (nos propres offres).
 * Un seul appel pour toute la page ; la gestion rafraîchit la clé après un changement.
 */
export const CLE_VITRINE = 'vitrine-boutique'

export interface BannierePublique {
  id: string
  titre: string
  lien: string
  emplacement: 'haut' | 'cote'
  /** WebP, animé si l'image envoyée l'était. */
  image: string
  /** Sa première image, montrée à qui demande moins d'animations. */
  image_fixe: string
}
export interface StructureCliente { id: string, nom: string, ville: string | null, logo: string | null }
export interface Vitrine {
  structures: StructureCliente[]
  avant_apres: { avant: string | null, apres: string | null }
  bannieres: BannierePublique[]
}

export async function useVitrine() {
  const { data } = await useBoutiqueFetch<Vitrine>('/api/v1/vitrine', { key: CLE_VITRINE })
  return {
    vitrine: data,
    structures: computed(() => data.value?.structures ?? []),
    avantApres: computed(() => data.value?.avant_apres ?? { avant: null, apres: null }),
    bannieresHaut: computed(() => (data.value?.bannieres ?? []).filter(b => b.emplacement === 'haut').slice(0, 2)),
    bannieresCote: computed(() => (data.value?.bannieres ?? []).filter(b => b.emplacement === 'cote').slice(0, 2)),
  }
}

/** Lien d'une bannière : une page du site s'ouvre sur place, une autre adresse dans un onglet. */
export const estExterne = (lien: string) => lien.startsWith('https://')
