/** Le lien public d'un compte à identifier (« @MinSanteMali » sur Facebook), quand le réseau en a
 * un qui se déduit du nom ; rien sinon (WhatsApp, LinkedIn, un nom avec des espaces). */
const PROFILS: Record<string, (nom: string) => string> = {
  facebook: n => `https://www.facebook.com/${n}`,
  instagram: n => `https://www.instagram.com/${n}/`,
  tiktok: n => `https://www.tiktok.com/@${n}`,
  youtube: n => `https://www.youtube.com/@${n}`,
  x: n => `https://x.com/${n}`,
  snapchat: n => `https://www.snapchat.com/add/${n}`,
}

export function lienDuCompte(compte: string, reseau: string): string {
  const nom = compte.replace(/^@/, '')
  const profil = PROFILS[reseau]
  return profil && /^[\w.]{1,60}$/.test(nom) ? profil(nom) : ''
}
