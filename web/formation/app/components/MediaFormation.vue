<script setup lang="ts">
// Une image ou un son d'une question. Le fichier passe par l'API, avec la session : il n'a pas
// d'adresse publique. Un son n'est chargé qu'à la demande : le réseau coûte cher.
const props = defineProps<{ id: string, genre: 'image' | 'son', texte: string }>()
const { appeler } = useApiFormation()
const source = ref('')
const erreur = ref(false)
const charge = ref(false)

async function charger() {
  erreur.value = false
  charge.value = true
  try {
    const id = props.id
    const blob = await appeler<Blob>(`/api/v1/medias/${id}`, { responseType: 'blob' })
    if (id !== props.id) return
    liberer()
    source.value = URL.createObjectURL(blob)
  } catch {
    erreur.value = true
  } finally {
    charge.value = false
  }
}
function liberer() {
  if (source.value) URL.revokeObjectURL(source.value)
  source.value = ''
}
onMounted(() => { if (props.genre === 'image') charger() })
watch(() => props.id, () => { liberer(); if (props.genre === 'image') charger() })
onBeforeUnmount(liberer)
</script>

<template>
  <div class="media">
    <template v-if="genre === 'image'">
      <img v-if="source" :src="source" :alt="texte">
      <p v-else class="aide">{{ erreur ? `Image non chargée : ${texte}` : 'Chargement de l\'image…' }}</p>
    </template>
    <template v-else>
      <audio v-if="source" :src="source" controls autoplay :aria-label="texte" />
      <button v-else type="button" class="bouton bouton-secondaire" :disabled="charge" @click="charger">{{ texte }}</button>
    </template>
    <button v-if="erreur" type="button" class="bouton bouton-discret" @click="charger">Réessayer</button>
  </div>
</template>

<style scoped>
.media { margin: 0 0 12px; }
.media p { margin: 0; }
img { display: block; max-width: 100%; max-height: 420px; border-radius: 10px; border: 1px solid var(--bordure); }
audio { width: 100%; }
</style>
