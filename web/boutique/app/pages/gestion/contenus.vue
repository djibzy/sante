<script setup lang="ts">
// Les textes que l'équipe règle elle-même : questions fréquentes, coffrets à offrir, messages à
// écouter en bambara. Le site est livré avec les siens : on les corrige, on les cache, on en ajoute.
useSeoMeta({ title: 'Textes du site', robots: 'noindex' })
const { verifie, autorise } = useEquipe()
const PARTIES = [
  { cle: 'questions', nom: 'Questions fréquentes' },
  { cle: 'coffrets', nom: 'Coffrets à offrir' },
  { cle: 'voix', nom: 'Messages en bambara' },
] as const
const route = useRoute()
const partie = computed(() => PARTIES.find(p => p.cle === route.query.partie)?.cle ?? 'questions')
</script>

<template>
  <section class="conteneur contenus">
    <AccesEquipe>
      <h1>Textes du site</h1>
      <nav class="onglets" aria-label="Textes à régler">
        <NuxtLink
          v-for="p in PARTIES" :key="p.cle" :to="{ query: { partie: p.cle } }" class="onglet"
          :class="{ actif: partie === p.cle }" :aria-current="partie === p.cle ? 'page' : undefined"
        >{{ p.nom }}</NuxtLink>
      </nav>
      <template v-if="verifie && autorise">
        <GestionQuestions v-if="partie === 'questions'" />
        <GestionCoffrets v-else-if="partie === 'coffrets'" />
        <GestionVoix v-else />
      </template>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.contenus { padding-top: 20px; }
.onglets { display: flex; gap: 6px; overflow-x: auto; margin: 12px 0 16px; padding: 2px 2px 4px; }
.onglet { padding: 8px 14px; border-radius: 999px; text-decoration: none; color: var(--texte); background: var(--fond-doux); white-space: nowrap; font-weight: 600; }
.onglet.actif { background: var(--primaire); color: #fff; }
</style>
