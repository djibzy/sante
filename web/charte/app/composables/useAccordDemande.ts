/**
 * Le geste d'un membre de l'équipe attend l'accord de la direction : l'API l'a gardé, rien n'est
 * encore en ligne. Ce n'est pas une erreur : CharteAccordDemande le dit, au bas de l'écran.
 */
export function useAccordDemande() {
  return useState('accord-demande', () => '')
}

/** Le message de l'API si le geste attend un accord ; sinon rien. */
export function accordDemande(erreur: unknown): string {
  const detail = (erreur as { data?: { detail?: { code?: unknown, message?: unknown } } })?.data?.detail
  return detail?.code === 'accord_demande' ? String(detail.message) : ''
}
