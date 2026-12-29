/**
 * La carte des centres, le plan de la fiche et l'itinéraire depuis la liste sont éteints par défaut :
 * CARTE_ANNUAIRE les allume. L'équipe place un centre sur la carte dans les deux cas.
 */
export function useCarteOuverte() {
  return String(useRuntimeConfig().public.carteAnnuaire ?? '') === 'true'
}
