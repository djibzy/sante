<script setup lang="ts">
import type { BilanStudio } from '~/types/prestations'

defineProps<{ bilans: BilanStudio[] }>()
const nombre = new Intl.NumberFormat('fr-FR')
</script>

<template>
  <ul v-if="bilans.length" class="liste-simple">
    <li v-for="b in bilans" :key="b.mois">
      <strong class="mois">{{ b.libelle_mois }}</strong> :
      {{ b.publications }} publication{{ b.publications > 1 ? 's' : '' }}<template v-if="b.messages_recus !== null">, {{ nombre.format(b.messages_recus) }} message{{ b.messages_recus > 1 ? 's' : '' }} reçu{{ b.messages_recus > 1 ? 's' : '' }}</template><template v-if="b.abonnes !== null">, {{ nombre.format(b.abonnes) }} abonné{{ b.abonnes > 1 ? 's' : '' }}</template>.
      <span class="commentaire">{{ b.commentaire }}</span>
    </li>
  </ul>
</template>

<style scoped>
.commentaire { white-space: pre-wrap; }
</style>
