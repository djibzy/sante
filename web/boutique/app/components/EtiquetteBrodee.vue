<script setup lang="ts">
import type { CouleurFil, Ecriture } from '~/utils/broderie'

// Le texte tel qu'il sera brodé : sur la couleur du tissu, avec le fil et l'écriture choisis.
// Sert au panier, à la fiche et au suivi ; gravé, il se lit sur une plaque.
const props = defineProps<{
  texte: string
  tissu?: string | null
  fil?: CouleurFil | null
  ecriture?: Ecriture | null
  grave?: boolean
}>()
const lignes = computed(() => lignesBrodees(props.texte))
const fond = computed(() => (!props.grave && props.tissu && HEXA.test(props.tissu) ? props.tissu : '#f4f2ec'))
const encre = computed(() => teinteDuFil(props.grave ? null : props.fil, fond.value))
</script>

<template>
  <span class="etiquette-brodee" :class="`ecriture-${grave ? 'baton' : ecriture ?? 'classique'}`" :style="{ background: fond, color: encre }">
    <span class="visuellement-cache">{{ grave ? 'Texte à graver : ' : 'Texte à broder : ' }}</span>
    <span class="nom-brode">{{ lignes[0] }}</span><span v-if="lignes[1]" class="visuellement-cache">, </span>
    <span v-if="lignes[1]" class="fonction-brodee">{{ lignes[1] }}</span>
  </span>
</template>

<style scoped>
.etiquette-brodee {
  display: inline-grid; justify-items: center; max-width: 100%; padding: 7px 14px; border-radius: 8px; line-height: 1.2;
  box-shadow: inset 0 0 0 1px rgb(29 26 23 / 16%); text-align: center;
}
.nom-brode { font-size: 1.05rem; overflow-wrap: anywhere; }
.fonction-brodee { font-size: 0.86rem; overflow-wrap: anywhere; }
</style>
