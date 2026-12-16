// Une campagne clôturée ou archivée quitte les listes de travail : elle se range d'elle-même
// dans « Archives », où son bilan et son rapport restent consultables.
export const CYCLES_ARCHIVES: readonly string[] = ['cloturee', 'archivee']

export function estArchivee(campagne: { cycle: string }): boolean {
  return CYCLES_ARCHIVES.includes(campagne.cycle)
}
