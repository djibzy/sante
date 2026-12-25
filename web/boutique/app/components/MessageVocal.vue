<script setup lang="ts">
import type { PlaceVocale } from '~/composables/useWhatsapp'

// Aide à écouter en bambara, enregistrée par l'équipe (Gestion > Textes du site). Sans
// enregistrement pour cette place, rien ne s'affiche. Le son est lu depuis la mémoire du
// navigateur : la page n'autorise aucun média d'une autre adresse.
const props = defineProps<{ place: PlaceVocale }>()
const SUJETS: Record<PlaceVocale, string> = {
  accueil: 'la boutique', taille: 'choisir sa taille', commande: 'passer sa commande',
}
const { reglages } = await useReglagesBoutique()
const adresse = useAdresseImage()
const source = computed(() => reglages.value?.messages_vocaux?.[props.place] ?? null)
const lecteur = ref<HTMLAudioElement | null>(null)
const son = ref<string | null>(null)
const etat = ref<'arret' | 'charge' | 'lecture' | 'erreur'>('arret')

async function basculer() {
  if (etat.value === 'lecture') {
    lecteur.value?.pause()
    return
  }
  if (!source.value) return
  etat.value = 'charge'
  try {
    son.value ??= URL.createObjectURL(await (await fetch(adresse(source.value))).blob())
    await nextTick()
    await lecteur.value!.play()
  } catch {
    etat.value = 'erreur'
  }
}
onBeforeUnmount(() => { if (son.value) URL.revokeObjectURL(son.value) })
</script>

<template>
  <div v-if="source" class="message-vocal">
    <button type="button" class="bouton bouton-secondaire" :disabled="etat === 'charge'" @click="basculer">
      <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true">
        <path v-if="etat === 'lecture'" d="M7 5h4v14H7zM13 5h4v14h-4z" /><path v-else d="M7 4.5v15L19.5 12z" />
      </svg>
      {{ etat === 'charge' ? 'Chargement…' : etat === 'lecture' ? 'Arrêter' : 'Écouter en bambara' }}<span class="visuellement-cache"> : {{ SUJETS[place] }}</span>
    </button>
    <span v-if="etat === 'erreur'" class="aide" role="status">Le message n'a pas pu être lu. Réessayez avec du réseau.</span>
    <audio ref="lecteur" :src="son ?? undefined" @playing="etat = 'lecture'" @pause="etat = 'arret'" @ended="etat = 'arret'" />
  </div>
</template>

<style scoped>
.message-vocal { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.message-vocal .bouton { display: inline-flex; align-items: center; gap: 8px; }
.message-vocal svg { fill: currentColor; }
</style>
