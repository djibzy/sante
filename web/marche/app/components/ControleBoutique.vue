<script setup lang="ts">
import type { BoutiqueEquipe } from '~/types/marche'

// Ce que l'équipe a vérifié : la trace qui justifie « Boutique vérifiée ». Le vendeur et les
// clients ne la voient pas.
const props = defineProps<{ boutique: BoutiqueEquipe }>()
const emit = defineEmits<{ enregistre: [] }>()
const { appeler } = useApiMarche()
const b = props.boutique
const id = (champ: string) => `${champ}-${b.id}`
const fiche = reactive({
  rccm: b.rccm, visitee_le: b.visitee_le ?? '', controlee_par: b.controlee_par, note_controle: b.note_controle, relecture: b.relecture,
})
const { erreur, message, envoi, agir } = useActions(async () => {})
const enregistrer = async () => {
  const fait = await agir(async () => {
    const recue = await appeler<BoutiqueEquipe>(`/api/v1/equipe/boutiques/${b.id}/controle`, {
      method: 'PUT', body: { ...fiche, visitee_le: fiche.visitee_le || null },
    })
    fiche.controlee_par = recue.controlee_par
    return 'Vérification enregistrée.'
  })
  if (fait) emit('enregistre')
}
</script>

<template>
  <details class="controle">
    <summary>Ce que nous avons vérifié<template v-if="boutique.visitee_le">, visite du {{ formaterDate(boutique.visitee_le) }}</template></summary>
    <form @submit.prevent="enregistrer">
      <div class="champ">
        <label :for="id('rccm')">Numéro RCCM</label>
        <input :id="id('rccm')" v-model="fiche.rccm" maxlength="60" autocomplete="off">
      </div>
      <div class="champ">
        <label :for="id('visite')">Visite le</label>
        <input :id="id('visite')" v-model="fiche.visitee_le" type="date">
      </div>
      <div class="champ">
        <label :for="id('par')">Vérifiée par</label>
        <input :id="id('par')" v-model="fiche.controlee_par" maxlength="120" placeholder="Vide : votre nom" autocomplete="off">
      </div>
      <div class="champ">
        <label :for="id('note')">Remarque</label>
        <textarea :id="id('note')" v-model="fiche.note_controle" maxlength="500" />
      </div>
      <label class="case"><input v-model="fiche.relecture" type="checkbox"><span>Relire ses nouveaux produits avant la vente</span></label>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Enregistrer la vérification</button>
    </form>
  </details>
</template>

<style scoped>
.controle { margin-bottom: 14px; }
summary { min-height: 44px; display: flex; align-items: center; font-weight: 600; cursor: pointer; }
</style>
