<script setup lang="ts">
import type { ReglagesBoutique } from '~/composables/useWhatsapp'

// Réglage du propriétaire : livraison offerte à partir d'un montant d'articles, et délai pour
// échanger un article non personnalisé. Rien de réglé : pas de livraison offerte, et les
// conditions de vente renvoient vers WhatsApp pour un échange.
const { appeler } = useApiBoutique()
const { livraisonOfferteDes, echangeJours } = await useReglagesBoutique()

const offerte = ref(livraisonOfferteDes.value !== null)
const seuil = ref<number | null>(livraisonOfferteDes.value)
type Echange = 'a-fixer' | 'non' | 'jours'
const echange = ref<Echange>(echangeJours.value === null ? 'a-fixer' : echangeJours.value === 0 ? 'non' : 'jours')
const jours = ref<number>(echangeJours.value || 7)
const erreur = ref('')
const enregistre = ref(false)
const envoi = ref(false)

async function enregistrer() {
  erreur.value = ''
  enregistre.value = false
  const montant = Math.round(Number(seuil.value))
  if (offerte.value && !(montant >= 1)) {
    erreur.value = 'Indiquez le montant d\'articles à partir duquel la livraison est offerte.'
    return
  }
  const delai = Math.round(Number(jours.value))
  if (echange.value === 'jours' && !(delai >= 1 && delai <= 90)) {
    erreur.value = 'Le délai d\'échange va de 1 à 90 jours.'
    return
  }
  envoi.value = true
  try {
    await appeler<ReglagesBoutique>('/api/v1/admin/reglages/vente', {
      method: 'PUT',
      body: {
        livraison_offerte_des: offerte.value ? montant : null,
        echange_jours: echange.value === 'a-fixer' ? null : echange.value === 'non' ? 0 : delai,
      },
    })
    await refreshNuxtData(CLE_REGLAGES)
    enregistre.value = true
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <form class="carte bloc regles-vente" @submit.prevent="enregistrer">
    <h2>Livraison offerte et échanges</h2>
    <p class="aide">
      Repris dans le panier, le bandeau du haut, les conditions de vente et les questions
      fréquentes, dès l'enregistrement.
    </p>

    <fieldset>
      <legend>Livraison offerte</legend>
      <label class="case"><input v-model="offerte" type="checkbox"> Offrir la livraison à partir d'un montant d'articles</label>
      <div v-if="offerte" class="champ">
        <label for="seuil-livraison">À partir de (FCFA, articles après le code promo)</label>
        <input id="seuil-livraison" v-model.number="seuil" type="number" inputmode="numeric" min="1" placeholder="25000">
      </div>
      <p class="aide">Le retrait à la boutique reste gratuit dans tous les cas.</p>
    </fieldset>

    <fieldset>
      <legend>Échange d'un article non personnalisé</legend>
      <label class="case"><input v-model="echange" type="radio" value="a-fixer"> Pas encore décidé : le client nous écrit sur WhatsApp</label>
      <label class="case"><input v-model="echange" type="radio" value="non"> Pas d'échange, sauf défaut ou erreur de notre part</label>
      <label class="case">
        <input v-model="echange" type="radio" value="jours"> Échange ou avoir sous
        <input v-model.number="jours" type="number" inputmode="numeric" min="1" max="90" class="jours" aria-label="Nombre de jours" @focus="echange = 'jours'"> jours après la remise
      </label>
      <p class="aide">Un article brodé ou imprimé au nom du client n'est jamais échangé, sauf défaut.</p>
    </fieldset>

    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <p v-if="enregistre" class="alerte alerte-succes" role="status">Règles enregistrées : elles s'appliquent dès maintenant.</p>
    <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Enregistrer ces règles</button>
  </form>
</template>

<style scoped>
.regles-vente fieldset { border: 0; padding: 0; margin: 0; display: grid; gap: 6px; }
.regles-vente legend { font-weight: 700; margin-bottom: 4px; }
.case { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.jours { width: 5em; min-height: 36px; padding: 0 0.5em; border: 1.5px solid var(--bordure); border-radius: 8px; font: inherit; }
</style>
