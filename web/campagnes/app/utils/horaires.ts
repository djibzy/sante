/**
 * Les horaires d'une mission digitale quand rien d'autre n'est choisi, à l'heure de Bamako. Les
 * missions se suivent de jour en jour : l'une ouvre à 10 h (l'heure proposée quand on la
 * programme), ne prend plus de choix à 22 h son dernier jour, et ses preuves sont acceptées
 * jusqu'à 10 h le lendemain, juste avant l'ouverture de la suivante.
 *
 * C'est le serveur qui applique la règle (`campagnes.vues`) : ces valeurs ne servent qu'aux champs
 * et aux textes d'aide, et se changent en même temps que les siennes.
 */
export const HEURE_OUVERTURE = '10:00'
export const HEURE_FERMETURE = '22:00'
export const HEURE_FIN_RAPPORTS = '10:00'

/** « 2026-12-01 » : « 2026-12-02 » ; rien tant que la date n'est pas complète. */
export function lendemain(jour: string | null | undefined): string {
  const t = Date.parse(`${(jour ?? '').slice(0, 10)}T12:00:00Z`)
  return Number.isNaN(t) ? '' : new Date(t + 86_400_000).toISOString().slice(0, 10)
}

/** Instant ISO de l'API : « 22:00 », à l'heure de Bamako, qui est l'heure UTC. */
export function heureDe(iso: string | null | undefined): string {
  const t = Date.parse(iso ?? '')
  return Number.isNaN(t) ? '' : new Date(t).toISOString().slice(11, 16)
}

/** Vrai si cet instant tombe aujourd'hui, à l'heure de Bamako. */
export function estAujourdHui(iso: string | null | undefined): boolean {
  const t = Date.parse(iso ?? '')
  return !Number.isNaN(t) && new Date(t).toISOString().slice(0, 10) === aujourdHui()
}
