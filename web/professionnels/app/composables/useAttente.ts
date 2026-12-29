import type { Attente } from '~/types/professionnels'

/** Ce qui attend l'équipe, montré à côté des onglets ; relu après chaque action. */
export function useAttente() {
  const { appeler } = useApiProfessionnels()
  const attente = useState<Attente>('attente-equipe', () => ({ diplomes: 0, signales: 0, groupes: 0, annonces: 0 }))
  async function relire() {
    // Un nombre absent n'empêche pas de travailler.
    attente.value = await appeler<Attente>('/api/v1/equipe/attente').catch(() => attente.value)
  }
  return { attente, relire }
}
