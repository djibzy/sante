<script setup lang="ts">
import type { SupportMission } from '~/types/campagnes'

// La vidéo d'une mission, regardée avant de choisir où la publier. Sa miniature s'affiche d'abord ;
// la vidéo n'est lue (par l'API, avec la session : aucun fichier n'a d'adresse publique) que si le
// bénévole la demande, pour ne pas consommer ses données mobiles sans raison.
const props = defineProps<{ video: SupportMission }>()
const { appeler } = useApiCampagnes()
const source = ref('')
const charge = ref(false)
const erreur = ref('')

async function regarder() {
  erreur.value = ''
  charge.value = true
  try {
    source.value = URL.createObjectURL(await appeler<Blob>(`/api/v1/fichiers/${props.video.id}`, { responseType: 'blob' }))
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    charge.value = false
  }
}

onBeforeUnmount(() => { if (source.value) URL.revokeObjectURL(source.value) })
</script>

<template>
  <figure class="lecteur">
    <video v-if="source" :src="source" controls playsinline autoplay class="video" />
    <button v-else type="button" class="apercu" :disabled="charge" :aria-label="`Regarder ${video.nom} (${poids(video.taille)})`" @click="regarder">
      <MiniatureVideo v-if="video.miniature" :fichier-id="video.miniature.id" :nom="`Miniature de ${video.nom}`" class="image" />
      <span v-else class="image vide" aria-hidden="true" />
      <span class="lecture" aria-hidden="true">{{ charge ? '…' : '▶' }}</span>
    </button>
    <figcaption class="aide">{{ poids(video.taille) }}</figcaption>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
  </figure>
</template>

<style scoped>
/* Le visuel d'abord : une vidéo verticale (9:16) occupe toute la largeur de sa carte. */
.lecteur { margin: 0; display: grid; gap: 4px; width: 100%; }
.video { width: 100%; aspect-ratio: 9 / 16; max-height: 80vh; object-fit: contain; border-radius: 12px; background: #000; }
.apercu { position: relative; padding: 0; border: 0; background: #000; cursor: pointer; border-radius: 12px; overflow: hidden; }
.lecteur .apercu .image { display: block; width: 100%; height: auto; aspect-ratio: 9 / 16; object-fit: cover; border: 0; border-radius: 0; }
.vide { background: var(--fond-doux, #eee); }
.lecture { position: absolute; inset: 0; margin: auto; width: 64px; height: 64px; display: grid; place-items: center; border-radius: 50%; background: rgb(0 0 0 / 55%); color: #fff; font-size: 1.6rem; }
.lecteur figcaption { font-size: 0.8rem; overflow-wrap: anywhere; }
</style>
