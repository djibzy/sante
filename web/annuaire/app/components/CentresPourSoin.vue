<script setup lang="ts">
import type { PageCentres } from '~/types/annuaire'

// La liste sous la réponse. L'annuaire ne reçoit que le service cherché, comme pour une recherche
// ordinaire : ni symptôme, ni âge, ni endroit du corps.
const props = defineProps<{ services: string[], urgence: boolean }>()
const MONTRES = 5
const { appeler } = useApiAnnuaire()
const { referentiel, nomType, nomCommune, nomService } = await useReferentiel()
const commune = ref('')

const { data, error, status } = await useAsyncData('guide-centres', async () => {
  // Aucun centre pour ce soin : on montre ceux qui font des consultations, plutôt que rien.
  for (const service of props.services) {
    const page = await appeler<PageCentres>('/api/v1/centres', {
      query: { service, ...(commune.value ? { commune: commune.value } : {}) },
    })
    if (page.total) return { service, page }
  }
  return null
}, { watch: [commune, () => props.services], server: false })

const lien = computed(() => ({ path: '/', query: { service: data.value?.service, ...(commune.value ? { commune: commune.value } : {}) }, hash: '#resultats' }))
</script>

<template>
  <section class="ou">
    <div class="titre">
      <h2>{{ urgence ? 'Urgences dans l\'annuaire' : 'Où aller' }}</h2>
      <label>
        <span class="visuellement-cache">Commune</span>
        <select v-model="commune">
          <option value="">Toutes les communes</option>
          <option v-for="c in referentiel?.communes" :key="c.code" :value="c.code">{{ c.nom }}</option>
        </select>
      </label>
    </div>
    <p v-if="error" class="alerte alerte-erreur" role="alert">L'annuaire ne répond pas. N'attendez pas : allez au centre de santé le plus proche.</p>
    <p v-else-if="status === 'pending' || status === 'idle'">Recherche des centres…</p>
    <template v-else-if="data">
      <p v-if="data.service !== services[0]">Aucun centre de l'annuaire n'indique « {{ nomService(services[0]!) }} » ici. Voici ceux qui font des consultations.</p>
      <ul class="liste">
        <CarteCentre
          v-for="c in data.page.elements.slice(0, MONTRES)" :key="c.id" :centre="c" :type="nomType(c.type)"
          :commune="nomCommune(c.commune)" :services="c.services.map(nomService).join(', ')"
        />
      </ul>
      <p v-if="data.page.total > MONTRES"><NuxtLink :to="lien" class="bouton bouton-secondaire">Voir les {{ data.page.total }} centres</NuxtLink></p>
    </template>
    <p v-else class="alerte alerte-info">Pas encore de centre vérifié ici dans l'annuaire. Allez au centre de santé le plus proche (CSCom, CSRéf ou hôpital).</p>
  </section>
</template>

<style scoped>
.ou { margin-top: 32px; }
.titre { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 14px; }
h2 { margin: 0; font-size: 1.5rem; }
select { min-height: 44px; padding: 0 12px; border: 1.5px solid #d8ccb8; border-radius: 10px; background: #fff; color: var(--texte); font: inherit; }
.liste { display: grid; gap: 12px; margin: 0 0 16px; padding: 0; list-style: none; }
</style>
