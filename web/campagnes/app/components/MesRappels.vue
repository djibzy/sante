<script setup lang="ts">
import type { RappelsBenevole } from '~/types/campagnes'

// Mes rappels, dans l'application : les mêmes que ceux du bot Telegram, calculés à l'ouverture.
const { appeler } = useApiCampagnes()
const rappels = ref<RappelsBenevole | null>(null)

async function charger() {
  try {
    rappels.value = await appeler<RappelsBenevole>('/api/v1/espace-benevole/rappels')
  } catch {
    rappels.value = null // les rappels aident, ils ne bloquent jamais la page
  }
}
const ICONES: Record<string, string> = { preuve: '📸', mission: '📍', publication: '📣' }
onMounted(charger)
defineExpose({ charger })
</script>

<template>
  <section v-if="rappels?.nombre" class="carte rappels" aria-labelledby="titre-rappels">
    <h2 id="titre-rappels">🔔 Mes rappels <span class="pastille pastille-accent">{{ rappels.nombre }}</span></h2>
    <ul>
      <li v-for="(r, i) in rappels.rappels" :key="i" :class="{ urgent: r.urgent }">
        <NuxtLink :to="r.lien">
          <span aria-hidden="true">{{ ICONES[r.nature] }}</span>
          <strong>{{ r.titre }}</strong>
          <span class="aide">{{ r.detail }}</span>
        </NuxtLink>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.rappels h2 { margin-top: 0; font-size: 1.1rem; display: flex; align-items: center; gap: 8px; }
.rappels ul { list-style: none; padding: 0; margin: 0; display: grid; gap: 6px; }
.rappels li a { display: grid; grid-template-columns: auto 1fr; column-gap: 8px; text-decoration: none; color: inherit; padding: 6px 0; }
.rappels li a .aide { grid-column: 2; }
.rappels li.urgent strong { color: var(--danger, #b42318); }
</style>
