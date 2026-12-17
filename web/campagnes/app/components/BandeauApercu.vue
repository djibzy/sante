<script setup lang="ts">
// En tête d'un aperçu : dit à la coordination qu'elle voit l'écran d'un autre rôle, que rien n'y
// est enregistré, et passe d'un rôle à l'autre ou d'une structure partenaire à une autre.
const props = defineProps<{
  reference: string
  nom: string
  vue: 'benevole' | 'partenaire'
  structures?: { id: string; nom: string }[]
  structure?: string | null
  avertissement?: string
}>()
const autre = computed(() => props.vue === 'benevole'
  ? { to: `/partenaire?apercu=${props.reference}`, texte: 'Voir comme un partenaire' }
  : { to: `/benevole/aujourdhui?apercu=${props.reference}`, texte: 'Voir comme un bénévole' })

function choisir(evenement: Event) {
  const id = (evenement.target as HTMLSelectElement).value
  navigateTo({ path: '/partenaire', query: { apercu: props.reference, ...(id ? { structure: id } : {}) } })
}
</script>

<template>
  <aside class="bandeau-apercu" aria-label="Aperçu">
    <p>
      <strong>Aperçu · {{ vue === 'benevole' ? 'ce que voit un bénévole' : 'ce que voit un partenaire' }}</strong>
      de {{ nom }}. Rien n'est enregistré : les boutons ne font rien.
    </p>
    <p v-if="avertissement" class="avertissement">{{ avertissement }}</p>
    <div v-if="vue === 'partenaire' && structures?.length" class="champ structure">
      <label for="apercu-structure">Partenaire</label>
      <select id="apercu-structure" :value="structure ?? ''" @change="choisir">
        <option value="">Un partenaire sans soutien consigné</option>
        <option v-for="s in structures" :key="s.id" :value="s.id">{{ s.nom }}</option>
      </select>
    </div>
    <div class="liens">
      <NuxtLink :to="autre.to">{{ autre.texte }}</NuxtLink>
      <NuxtLink :to="`/campagnes/${reference}`">Revenir à la campagne</NuxtLink>
    </div>
  </aside>
</template>

<style scoped>
.bandeau-apercu { margin: 0 0 16px; padding: 12px 14px; border: 2px dashed var(--accent, #c98a14); border-radius: 10px; background: var(--fond-doux); display: grid; gap: 6px; }
.bandeau-apercu p { margin: 0; }
.avertissement { font-weight: 600; }
.bandeau-apercu .structure { max-width: 360px; margin: 0; }
.liens { display: flex; flex-wrap: wrap; gap: 6px 16px; }
</style>
