<script setup lang="ts">
// Réglage du propriétaire : le parrainage, éteint tant qu'il ne l'a pas allumé. La réduction vaut
// pour la personne parrainée, puis pour celle qui l'a envoyée, une fois la commande remise.
const { appeler } = useApiBoutique()
const { reglages } = await useReglagesBoutique()
const actif = ref(!!reglages.value?.parrainage_pourcent)
const pourcent = ref(reglages.value?.parrainage_pourcent ?? 10)
const erreur = ref('')
const enregistre = ref(false)
const envoi = ref(false)

async function enregistrer() {
  erreur.value = ''
  enregistre.value = false
  envoi.value = true
  try {
    await appeler('/api/v1/admin/reglages/parrainage', { method: 'PUT', body: { pourcent: actif.value ? Math.round(Number(pourcent.value)) : null } })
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
  <form class="carte bloc reglage-parrainage" @submit.prevent="enregistrer">
    <h2>Parrainage</h2>
    <p class="aide">
      Chaque client qui a reçu une commande trouve son code dans « Mes commandes ». Sa collègue a la réduction sur sa première
      commande ; lui reçoit la même, une fois cette commande remise.
    </p>
    <label class="case"><input v-model="actif" type="checkbox"> Proposer le parrainage</label>
    <div v-if="actif" class="champ">
      <label for="pourcent-parrainage">Réduction pour chacun (%)</label>
      <input id="pourcent-parrainage" v-model.number="pourcent" type="number" inputmode="numeric" min="1" max="50" required>
    </div>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <p v-if="enregistre" class="alerte alerte-succes" role="status">{{ actif ? 'Parrainage enregistré.' : 'Parrainage arrêté : les codes déjà donnés ne s\'appliquent plus.' }}</p>
    <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Enregistrer le parrainage</button>
  </form>
</template>

<style scoped>
.reglage-parrainage { padding: 18px; display: grid; gap: 10px; max-width: 640px; margin-top: 16px; }
.reglage-parrainage h2 { margin: 0; font-size: 1.1rem; }
.reglage-parrainage p, .reglage-parrainage .champ { margin: 0; }
.reglage-parrainage .bouton { justify-self: start; }
.case { display: flex; align-items: center; gap: 8px; }
.case input { width: 20px; height: 20px; accent-color: var(--primaire); }
</style>
