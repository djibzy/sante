<script setup lang="ts">
import type { Pack } from '~/types/formation'

useSeoMeta({ title: 'Préparer son examen' })
const { appeler } = useApiFormation()
const packs = ref<Pack[] | null>(null)
const erreur = ref('')

async function charger() {
  erreur.value = ''
  try {
    packs.value = await appeler<Pack[]>('/api/v1/packs')
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
onMounted(charger)
</script>

<template>
  <section class="conteneur etroit">
    <h1>Préparer son examen</h1>
    <p class="accroche">Des examens blancs dans les conditions du jour J, et une révision qui vous ramène les questions que vous ratez.</p>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">
      {{ erreur }} <button type="button" class="bouton bouton-discret" @click="charger">Réessayer</button>
    </div>
    <p v-else-if="!packs" class="aide" role="status">Chargement…</p>
    <p v-else-if="!packs.length">Aucun pack en vente pour le moment.</p>
    <div class="liste-cartes">
      <PackCarte v-for="p in packs ?? []" :key="p.id" :pack="p">
        <NuxtLink :to="`/packs/${p.id}`" class="bouton">{{ p.extraits ? 'Essayer gratuitement' : 'Demander ce pack' }}</NuxtLink>
      </PackCarte>
    </div>
  </section>
</template>

<style scoped>
.accroche { font-size: 1.15rem; max-width: 34em; }
</style>
