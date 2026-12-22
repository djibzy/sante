<script setup lang="ts">
import type { Moyen, SaisiePaiement } from '~/types/formation'

// Noter un versement déjà reçu. Aucun argent ne passe par le site.
const props = defineProps<{ montant: number, envoi: boolean, bouton: string, nom: string }>()
const emit = defineEmits<{ enregistrer: [paiement: SaisiePaiement], annuler: [] }>()
const uid = useId()
const fiche = reactive({ montant_fcfa: props.montant, moyen: (props.montant ? 'orange_money' : 'offert') as Moyen, reference: '' })
const mobile = computed(() => ['orange_money', 'moov_money', 'wave'].includes(fiche.moyen))
function valider() {
  emit('enregistrer', { ...fiche, montant_fcfa: fiche.moyen === 'offert' ? 0 : fiche.montant_fcfa, reference: fiche.reference.trim() })
}
</script>

<template>
  <form :aria-label="`Paiement de ${nom}`" @submit.prevent="valider">
    <div class="grille-champs">
      <div class="champ"><label :for="`${uid}-moyen`">Moyen</label><select :id="`${uid}-moyen`" v-model="fiche.moyen"><option v-for="(texte, m) in MOYENS" :key="m" :value="m">{{ texte }}</option></select></div>
      <div v-if="fiche.moyen !== 'offert'" class="champ"><label :for="`${uid}-montant`">Montant reçu (FCFA)</label><input :id="`${uid}-montant`" v-model.number="fiche.montant_fcfa" type="number" min="1" max="100000000" required></div>
      <div class="champ"><label :for="`${uid}-reference`">Référence{{ mobile ? '' : ' (facultatif)' }}</label><input :id="`${uid}-reference`" v-model="fiche.reference" maxlength="80" :required="mobile"></div>
    </div>
    <p v-if="mobile" class="aide">Le numéro de transaction du SMS reçu. Le même ne peut pas servir deux fois.</p>
    <div class="boutons">
      <button type="submit" class="bouton" :disabled="envoi">{{ bouton }}</button>
      <button type="button" class="bouton bouton-discret" @click="emit('annuler')">Annuler</button>
    </div>
  </form>
</template>
