<script setup lang="ts">
// Le nom d'un besoin, dit en bambara par l'équipe. Le son ne se charge qu'au premier appui.
const props = defineProps<{ code: string, nom: string }>()
const { appeler } = useApiAnnuaire()
const etat = ref<'pret' | 'charge' | 'joue' | 'panne'>('pret')
let son: HTMLAudioElement | null = null
let adresse = ''

async function ecouter() {
  if (etat.value === 'joue') return son?.pause()
  try {
    if (!son) {
      etat.value = 'charge'
      adresse = URL.createObjectURL(await appeler<Blob>(`/api/v1/voix/${props.code}`, { responseType: 'blob' }))
      son = new Audio(adresse)
      son.onpause = son.onended = () => { etat.value = 'pret' }
    }
    son.currentTime = 0
    await son.play()
    etat.value = 'joue'
  } catch {
    etat.value = 'panne'
  }
}
onBeforeUnmount(() => {
  son?.pause()
  if (adresse) URL.revokeObjectURL(adresse)
})
</script>

<template>
  <button type="button" class="ecouter" :aria-label="etat === 'joue' ? `Arrêter : ${nom}` : `Écouter en bambara : ${nom}`" :disabled="etat === 'charge'" @click="ecouter">
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path :d="etat === 'joue' ? 'M8 5v14M16 5v14' : etat === 'panne' ? 'M4 9v6h4l5 4V5L8 9zM17 9l5 6M22 9l-5 6' : 'M4 9v6h4l5 4V5L8 9zM16.500 9a4 4 0 0 1 0 6M19 6.500a8 8 0 0 1 0 11'" />
    </svg>
  </button>
</template>

<style scoped>
.ecouter { position: absolute; top: 6px; right: 6px; display: grid; place-items: center; width: 44px; height: 44px; border: 0; border-radius: 999px; background: var(--primaire-clair); color: var(--primaire-fonce); cursor: pointer; }
</style>
