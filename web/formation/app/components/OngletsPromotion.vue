<script setup lang="ts">
// Les quatre écrans d'une promotion, pour la gestion. La relectrice n'a que les séries.
const props = defineProps<{ id: string }>()
const { estGestionnaire } = useEquipe()
const packs = usePacksConnus() // un pack n'a ni exposés, ni questions reçues
const base = `/equipe/promotions/${props.id}`
const onglets = computed(() => [
  { vers: base, nom: 'Séries et inscriptions' },
  ...(packs.value.includes(props.id) ? [] : [{ vers: `${base}/exposes`, nom: 'Exposés' }, { vers: `${base}/propositions`, nom: 'Questions reçues' }]),
  { vers: `${base}/progression`, nom: 'Progression' },
])
</script>

<template>
  <div>
    <p><NuxtLink to="/equipe">Promotions et packs</NuxtLink></p>
    <nav v-if="estGestionnaire" class="onglets" aria-label="Écrans de la promotion">
      <NuxtLink v-for="o in onglets" :key="o.vers" :to="o.vers">{{ o.nom }}</NuxtLink>
    </nav>
  </div>
</template>

<style scoped>
.onglets { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 18px; }
.onglets a { padding: 8px 14px; border: 1.5px solid var(--bordure); border-radius: 999px; background: var(--surface); color: var(--texte); font-weight: 650; text-decoration: none; }
.onglets a.router-link-exact-active { border-color: var(--primaire); background: var(--primaire-clair); color: var(--primaire-fonce); }
</style>
