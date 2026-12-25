/**
 * Compter les visites sans suivre personne : le navigateur annonce un code connu (une porte, une
 * page, un besoin), et le service de l'annuaire ajoute un au total du jour. Ni cookie, ni appareil,
 * ni mot tapé. Un échec passe sans bruit : la visite compte plus que le compteur.
 */
export function usePassages() {
  const adresse = String((useRuntimeConfig().public as { apiAnnuaire?: string }).apiAnnuaire || '')

  function compterPassage(quoi: 'porte' | 'page' | 'besoin', cle: string, plus: { commune?: string, trouve?: boolean } = {}) {
    if (import.meta.server || !adresse) return
    void fetch(`${adresse}/api/v1/passages`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ quoi, cle, ...plus }),
      credentials: 'omit',
      keepalive: true, // la personne quitte souvent la page en ouvrant une porte
    }).catch(() => {})
  }
  return { compterPassage }
}
