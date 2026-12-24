<script setup lang="ts">
import type { Collecte } from '~/types/prestations'

// Un retour mal compté : la gestion le corrige et dit pourquoi ; l'ancien compte reste au journal.
const props = defineProps<{ collecte: Collecte }>()
const emit = defineEmits<{ fait: [collecte: Collecte]; fermer: [] }>()
const { appeler } = useApiPrestations()
const quantites = ref<number[]>(props.collecte.lignes.map(l => l.quantite_rendue ?? 0))
const motif = ref('')
const envoi = ref(false)
const erreur = ref('')

async function valider() {
  erreur.value = ''
  envoi.value = true
  try {
    emit('fait', await appeler<Collecte>(`/api/v1/admin/collectes/${props.collecte.reference}/correction`, {
      method: 'POST',
      body: {
        lignes: props.collecte.lignes.map((l, i) => ({ article: l.article, precision: l.precision, quantite: quantites.value[i] ?? 0 })),
        motif: motif.value,
      },
    }))
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <form class="formulaire-terrain" @submit.prevent="valider">
    <h3>Corriger le retour</h3>
    <div class="grille-champs">
      <div v-for="(l, i) in collecte.lignes" :key="l.id" class="champ">
        <label :for="`correction-${i}`">{{ l.libelle }}, rendues <span class="aide">({{ l.quantite_enlevee }} enlevées)</span></label>
        <input :id="`correction-${i}`" v-model.number="quantites[i]" type="number" inputmode="numeric" min="0" max="10000" required>
      </div>
    </div>
    <div class="champ">
      <label for="correction-motif">Raison de la correction</label>
      <input id="correction-motif" v-model="motif" required minlength="3" maxlength="200" placeholder="Un sac recompté le lendemain…">
    </div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div class="boutons">
      <button type="submit" class="bouton" :disabled="envoi">Enregistrer la correction</button>
      <button type="button" class="bouton bouton-discret" @click="emit('fermer')">Fermer</button>
    </div>
  </form>
</template>
