<script setup lang="ts">
// La miniature d'une vidéo : lue par l'API avec la session (aucun fichier n'a d'adresse publique),
// puis montrée depuis la mémoire du navigateur.
const props = defineProps<{ fichierId: string; nom: string }>()
const { appeler } = useApiCampagnes()
const source = ref('')

async function charger() {
  if (source.value) URL.revokeObjectURL(source.value)
  source.value = ''
  try {
    source.value = URL.createObjectURL(await appeler<Blob>(`/api/v1/fichiers/${props.fichierId}`, { responseType: 'blob' }))
  } catch {
    // Sans miniature, la vidéo reste téléchargeable : rien à signaler.
  }
}

onMounted(charger)
watch(() => props.fichierId, charger)
onBeforeUnmount(() => { if (source.value) URL.revokeObjectURL(source.value) })
</script>

<template>
  <img v-if="source" :src="source" :alt="nom" class="miniature-video" loading="lazy">
  <span v-else class="miniature-video miniature-vide" aria-hidden="true">▶</span>
</template>

<style scoped>
.miniature-video { width: 112px; aspect-ratio: 16 / 9; object-fit: cover; border-radius: 8px; border: 1px solid var(--bordure); flex: none; }
.miniature-vide { display: grid; place-items: center; background: var(--fond-doux, #f2f2f2); color: var(--texte-doux, #666); font-size: 1.4rem; }
</style>
