<script setup lang="ts">
import type { ReglagesBoutique, Reseaux } from '~/composables/useWhatsapp'

// Réglage du propriétaire : l'adresse de chaque page de la boutique sur les réseaux sociaux.
// Le serveur n'accepte qu'une adresse sur le site du réseau ; une case vide masque le réseau.
const { appeler } = useApiBoutique()
const { reglages } = await useReglagesBoutique()
const EXEMPLES: Record<string, string> = {
  facebook: 'facebook.com/bibou', instagram: 'instagram.com/bibou', tiktok: 'tiktok.com/@bibou',
  youtube: 'youtube.com/@bibou', linkedin: 'linkedin.com/company/bibou',
}
const saisies = reactive<Record<string, string>>(
  Object.fromEntries(RESEAUX.map(r => [r, reglages.value?.reseaux?.[r] ?? ''])),
)
const erreur = ref('')
const enregistre = ref(false)
const envoi = ref(false)

async function enregistrer() {
  erreur.value = ''
  enregistre.value = false
  envoi.value = true
  try {
    const corps: Reseaux = Object.fromEntries(RESEAUX.map(r => [r, saisies[r]?.trim() || null]))
    const nouveaux = await appeler<ReglagesBoutique>('/api/v1/admin/reglages/reseaux', { method: 'PUT', body: corps })
    for (const r of RESEAUX) saisies[r] = nouveaux.reseaux?.[r] ?? ''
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
  <form class="carte bloc reseaux-sociaux" @submit.prevent="enregistrer">
    <h2>Réseaux sociaux</h2>
    <p class="aide">
      Les pages de Bibou, montrées en bas de chaque page et sur la page « Nous contacter ». Laissez
      une case vide pour ne pas montrer ce réseau.
    </p>
    <div v-for="r in RESEAUX" :key="r" class="champ">
      <label :for="`reseau-${r}`">{{ NOMS_RESEAUX[r] }}</label>
      <input :id="`reseau-${r}`" v-model="saisies[r]" type="text" inputmode="url" autocomplete="off" maxlength="200" :placeholder="EXEMPLES[r]">
    </div>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <p v-if="enregistre" class="alerte alerte-succes" role="status">Liens enregistrés : ils sont sur le site.</p>
    <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Enregistrer les liens</button>
  </form>
</template>
