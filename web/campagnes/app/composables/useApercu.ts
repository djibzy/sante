/** Le titre d'une page publique dans l'aperçu de son lien (server/routes/_yasal/apercu). Lu au premier rendu seulement. */
export async function useApercu(genre: 'campagne' | 'mission' | 'evenement' | 'rapport', cle: string) {
  const lecture = useAsyncData(
    `apercu-${genre}-${cle}`,
    () => $fetch<{ titre: string, description: string } | null>(`/_yasal/apercu/${genre}/${encodeURIComponent(cle)}`),
    { immediate: import.meta.server },
  )
  useSeoMeta({
    ogTitle: () => lecture.data.value?.titre,
    ogDescription: () => lecture.data.value?.description,
  })
  await lecture
}
