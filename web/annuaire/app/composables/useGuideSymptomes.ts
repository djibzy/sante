import { RELECTURE } from '~/utils/symptomes-contenu'

/**
 * Le guide des symptômes est éteint par défaut. Il s'ouvre si le serveur l'allume (GUIDE_SYMPTOMES)
 * et si un soignant a relu son contenu ; sur un site d'essai, l'équipe peut l'essayer avant la
 * relecture, avec un avertissement sur chaque écran.
 */
export function useGuideSymptomes() {
  const { guideSymptomes, siteEssai } = useRuntimeConfig().public
  const oui = (valeur: unknown) => String(valeur ?? '') === 'true'
  return {
    ouvert: oui(guideSymptomes) && (RELECTURE !== null || oui(siteEssai)),
    relu: RELECTURE,
  }
}
