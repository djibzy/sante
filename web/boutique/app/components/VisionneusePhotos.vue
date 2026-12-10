<script setup lang="ts">
// Photos d'un article en plein écran : flèches ou glisser du doigt pour passer d'une photo à
// l'autre, toucher la photo pour zoomer sur l'endroit touché (broderie, tissu), Échap ou
// « Fermer » pour revenir. Fenêtre native (<dialog>) : le focus y reste tant qu'elle est ouverte.
interface Photo { url: string, texte_alternatif: string }
const props = defineProps<{ photos: Photo[] }>()
const indice = defineModel<number>('indice', { default: 0 })
const ouverte = defineModel<boolean>('ouverte', { default: false })
const adresse = useAdresseImage()

const fenetre = ref<HTMLDialogElement | null>(null)
const zoom = ref(false)
const origine = ref('50% 50%')
let departX: number | null = null

watch(ouverte, (o) => {
  zoom.value = false
  if (o) fenetre.value?.showModal()
  else if (fenetre.value?.open) fenetre.value.close()
}, { flush: 'post' })
watch(indice, () => { zoom.value = false })

const nombre = computed(() => props.photos.length)
const courante = computed(() => props.photos[indice.value] ?? props.photos[0])
function aller(pas: number) {
  if (nombre.value > 1) indice.value = (indice.value + pas + nombre.value) % nombre.value
}
function basculerZoom(e: MouseEvent) {
  const cadre = (e.currentTarget as HTMLElement).getBoundingClientRect()
  origine.value = `${((e.clientX - cadre.left) / cadre.width) * 100}% ${((e.clientY - cadre.top) / cadre.height) * 100}%`
  zoom.value = !zoom.value
}
function debut(e: TouchEvent) {
  departX = zoom.value ? null : (e.touches[0]?.clientX ?? null)
}
function fin(e: TouchEvent) {
  const arrivee = e.changedTouches[0]?.clientX
  if (departX !== null && arrivee !== undefined && Math.abs(arrivee - departX) > 50) aller(arrivee < departX ? 1 : -1)
  departX = null
}
function touche(e: KeyboardEvent) {
  if (e.key === 'ArrowRight') aller(1)
  else if (e.key === 'ArrowLeft') aller(-1)
}
</script>

<template>
  <dialog ref="fenetre" class="visionneuse" aria-label="Photos de l'article" @close="ouverte = false" @keydown="touche">
    <div class="haut">
      <span v-if="nombre > 1" class="compteur" aria-live="polite">Photo {{ indice + 1 }} sur {{ nombre }}</span>
      <button type="button" class="bouton bouton-discret fermer" @click="ouverte = false">Fermer</button>
    </div>
    <div class="cadre" @touchstart.passive="debut" @touchend="fin">
      <button
        v-if="courante" type="button" class="photo" :class="{ zoom }"
        :aria-label="zoom ? 'Revenir à la photo entière' : 'Zoomer sur la photo'" @click="basculerZoom"
      >
        <img :src="adresse(courante.url)" :alt="courante.texte_alternatif" :style="{ transformOrigin: origine }">
      </button>
    </div>
    <div v-if="nombre > 1" class="bas">
      <button type="button" class="bouton bouton-secondaire" @click="aller(-1)">Photo précédente</button>
      <button type="button" class="bouton bouton-secondaire" @click="aller(1)">Photo suivante</button>
    </div>
  </dialog>
</template>

<style scoped>
.visionneuse {
  width: 100vw; height: 100dvh; max-width: none; max-height: none; margin: 0; padding: 12px;
  border: 0; background: #fff; color: var(--texte); display: none; grid-template-rows: auto 1fr auto; gap: 10px;
}
.visionneuse[open] { display: grid; }
.visionneuse::backdrop { background: rgb(0 0 0 / 0.6); }
.haut, .bas { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.bas { justify-content: center; flex-wrap: wrap; }
.haut .fermer { margin-left: auto; }
.compteur { font-weight: 700; }
.cadre { min-height: 0; display: grid; place-items: center; overflow: hidden; touch-action: pan-y; }
.photo { width: 100%; height: 100%; padding: 0; border: 0; background: none; overflow: hidden; cursor: zoom-in; display: grid; place-items: center; }
.photo img { max-width: 100%; max-height: 100%; object-fit: contain; transition: transform 0.2s ease; }
.photo.zoom { cursor: zoom-out; }
.photo.zoom img { transform: scale(2.2); }
@media (prefers-reduced-motion: reduce) { .photo img { transition: none; } }
</style>
