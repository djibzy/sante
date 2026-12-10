/**
 * Fin d'une promotion, dite au client : « Dernier jour de la promotion », « … jusqu'à demain »,
 * puis la date. Bamako vit à l'heure UTC : on compare les dates UTC. Une date passée ne dit rien
 * (le serveur remet le prix normal dans les minutes qui suivent minuit).
 */
export function phraseFinPromo(jusquAu: string | null | undefined, maintenant = new Date()): string | null {
  if (!jusquAu) return null
  const [annee, mois, jour] = jusquAu.slice(0, 10).split('-').map(Number)
  const fin = Date.UTC(annee!, mois! - 1, jour!)
  const aujourdHui = Date.UTC(maintenant.getUTCFullYear(), maintenant.getUTCMonth(), maintenant.getUTCDate())
  const jours = Math.round((fin - aujourdHui) / 86_400_000)
  if (jours < 0) return null
  if (jours === 0) return 'Dernier jour de la promotion'
  if (jours === 1) return 'Promotion jusqu\'à demain soir'
  return `Promotion jusqu'au ${formaterDate(jusquAu).replace(/ \d{4}$/, '')}`
}

/** Date du jour, à Bamako, pour un champ de date : « 2026-12-10 ». */
export function dateDuJour(maintenant = new Date()): string {
  return maintenant.toISOString().slice(0, 10)
}
