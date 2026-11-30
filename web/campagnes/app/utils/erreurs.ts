/**
 * Message lisible à partir d'une erreur de l'API Campagnes : texte simple, conflit de révision
 * (objet avec « message »), ou champ refusé par un schéma fermé.
 */
const CHAMPS: Record<string, string> = {
  telephone: 'téléphone', nom: 'nom', prenom: 'prénom', titre: 'titre', jour: 'jour',
  heure_debut: 'heure de début', heure_fin: 'heure de fin', referent: 'référent',
  texte_publication: 'texte de publication', lien: 'lien', lien_publication: 'lien de publication',
  lien_ressource: 'lien du support', mesures: 'compteurs', prevu: 'participation prévue',
  observe: 'comptage observé', heures: 'heures', cible: 'cible', localite: 'localité',
  debut_le: 'date de début', fin_le: 'date de fin', publie_le: 'heure de publication',
  observe_le: 'heure d\'observation', offres: 'offres', max_choix: 'nombre de choix',
}

interface DetailChamp { loc?: (string | number)[]; msg?: string; type?: string }

export function messageApi(erreur: unknown): string {
  const e = erreur as { status?: number; data?: { detail?: unknown } }
  const detail = e?.data?.detail
  if (typeof detail === 'string') return detail
  if (detail && typeof detail === 'object' && !Array.isArray(detail) && 'message' in detail) {
    return String((detail as { message: unknown }).message)
  }
  if (Array.isArray(detail) && detail.length) {
    const premier = detail[0] as DetailChamp
    const texte = premier.msg ?? ''
    if (texte.startsWith('Value error, ')) return texte.slice('Value error, '.length)
    const cle = [...(premier.loc ?? [])].reverse().find(c => typeof c === 'string' && c !== 'body')
    const champ = typeof cle === 'string' ? (CHAMPS[cle] ?? cle.replaceAll('_', ' ')) : ''
    if (premier.type === 'extra_forbidden') return `Le champ « ${champ} » n'est pas accepté.`
    if (premier.type === 'string_too_long') return `Le champ « ${champ} » est trop long (200 caractères au plus pour un texte).`
    return champ ? `Vérifiez le champ « ${champ} ».` : 'Vérifiez les champs du formulaire.'
  }
  if (e?.status === 429) return 'Trop d\'envois en peu de temps. Patientez quelques minutes.'
  return 'Le service ne répond pas. Vérifiez votre connexion et réessayez.'
}

/** L'erreur est-elle un conflit de révision (quelqu'un a modifié la fiche entre-temps) ? */
export function estConflit(erreur: unknown): boolean {
  const detail = (erreur as { data?: { detail?: unknown } })?.data?.detail
  return !!detail && typeof detail === 'object' && (detail as { code?: string }).code === 'conflit'
}
