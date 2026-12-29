<script setup lang="ts">
import type { NaturePartenariat } from '~/types/campagnes'

// Ce qu'une structure apporte, à une mission ou à sa propre campagne.
const nature = defineModel<NaturePartenariat>('nature', { required: true })
const apport = defineModel<string>('apport', { required: true })
const NATURES: { cle: NaturePartenariat; nom: string }[] = [
  { cle: 'materiel', nom: 'Du matériel' }, { cle: 'lieu', nom: 'Un lieu' }, { cle: 'technique', nom: 'Une équipe, un savoir-faire' },
  { cle: 'communication', nom: 'Un relais de communication' }, { cle: 'financier', nom: 'Un financement' }, { cle: 'autre', nom: 'Autre chose' },
]
</script>

<template>
  <div>
    <div class="champ">
      <label for="nature-apport">Nous apportons</label>
      <select id="nature-apport" v-model="nature"><option v-for="n in NATURES" :key="n.cle" :value="n.cle">{{ n.nom }}</option></select>
    </div>
    <div class="champ">
      <label for="apport">Précisez (facultatif)</label>
      <input id="apport" v-model="apport" maxlength="200" placeholder="Deux tentes et une sono">
    </div>
  </div>
</template>
