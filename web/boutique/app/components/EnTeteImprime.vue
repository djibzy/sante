<script setup lang="ts">
import type { EnTete } from '~/types/catalogue'

// Papeterie : l'en-tête à imprimer et la plage de numéros, tels qu'ils partent à l'imprimeur.
const props = defineProps<{ enTete?: EnTete | null, debut?: number | null, fin?: number | null }>()
const lignes = computed(() => {
  const e = props.enTete
  if (!e) return []
  const prescripteur = [e.prescripteur, e.qualification].filter(Boolean).join(', ')
  return [
    e.structure,
    prescripteur,
    e.numero_ordre ? `N° d'inscription à l'Ordre : ${e.numero_ordre}` : '',
    [e.adresse, e.telephone, e.email].filter(Boolean).join(' · '),
  ].filter(Boolean)
})
const nombre = (n: number) => n.toLocaleString('fr-FR')
</script>

<template>
  <span v-if="lignes.length || debut" class="en-tete-imprime">
    <span v-if="lignes.length" class="bloc">
      <span class="titre">En-tête :</span>
      <span v-for="(l, i) in lignes" :key="i" class="ligne">{{ l }}</span>
    </span>
    <span v-if="debut" class="numeros">Numérotés du {{ nombre(debut) }} au {{ nombre(fin ?? debut) }}</span>
  </span>
</template>

<style scoped>
.en-tete-imprime { display: grid; gap: 4px; margin: 4px 0; font-size: 0.9rem; color: var(--texte-doux); }
.bloc { display: grid; padding: 6px 10px; border-left: 3px solid var(--bordure); }
.titre { font-weight: 650; color: var(--texte); }
.numeros { font-weight: 600; }
</style>
