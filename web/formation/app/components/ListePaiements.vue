<script setup lang="ts">
import type { Paiement } from '~/types/formation'

// Les versements notés. Une erreur s'annule et reste lisible : rien ne s'efface.
defineProps<{ paiements: Paiement[], envoi: boolean, noms?: Record<string, string> }>()
const emit = defineEmits<{ annuler: [paiement: Paiement] }>()
const aConfirmer = ref('')
</script>

<template>
  <ul class="paiements">
    <li v-for="p in paiements" :key="p.id">
      <span :class="{ annule: p.annule_le }">
        <strong>{{ p.moyen === 'offert' ? 'Offert' : formaterFcfa(p.montant_fcfa) }}</strong>
        <template v-if="noms"> · {{ (p.inscription_id && noms[p.inscription_id]) || 'Données effacées' }}</template><br>
        <span class="aide">{{ [p.moyen === 'offert' ? '' : MOYENS[p.moyen], p.reference, formaterDateHeure(p.enregistre_le)].filter(Boolean).join(' · ') }}</span>
      </span>
      <span v-if="p.annule_le" class="pastille pastille-attente">Annulé</span>
      <span v-else-if="aConfirmer === p.id" class="boutons" role="alert">
        <button type="button" class="bouton" :disabled="envoi" @click="emit('annuler', p); aConfirmer = ''">Oui, annuler ce paiement</button>
        <button type="button" class="bouton bouton-discret" @click="aConfirmer = ''">Non</button>
      </span>
      <button v-else type="button" class="bouton bouton-discret danger" :aria-label="`Annuler le paiement du ${formaterDateHeure(p.enregistre_le)}`" @click="aConfirmer = p.id">Annuler</button>
    </li>
  </ul>
</template>

<style scoped>
.paiements { list-style: none; margin: 0; padding: 0; }
li { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; padding: 10px 0; border-top: 1px solid var(--bordure); }
.annule strong { text-decoration: line-through; }
</style>
