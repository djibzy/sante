<script setup lang="ts">
const { estGestionnaire, estModerateur } = useEquipe()
const { attente, relire } = useAttente()
onMounted(relire)
const onglets = computed<{ vers: string, nom: string, nombre?: number, quoi?: string }[]>(() => [
  ...(estModerateur.value
    ? [
        { vers: '/equipe', nom: 'Diplômes', nombre: attente.value.diplomes, quoi: 'à vérifier' },
        { vers: '/equipe/canal', nom: 'Canal', nombre: attente.value.signales, quoi: 'à lire' },
        { vers: '/equipe/groupes', nom: 'Groupes', nombre: attente.value.groupes, quoi: 'à traiter' },
      ]
    : []),
  ...(estGestionnaire.value
    ? [
        { vers: '/equipe/annonces', nom: 'Annonces', nombre: attente.value.annonces, quoi: 'à relire' },
        { vers: '/equipe/chiffres', nom: 'Membres' },
        { vers: '/equipe/membres', nom: 'Équipe' },
        { vers: '/equipe/journal', nom: 'Journal' },
        { vers: '/equipe/reglages', nom: 'Réglages' },
      ]
    : []),
])
</script>

<template>
  <nav class="onglets" aria-label="Écrans de l'équipe">
    <NuxtLink v-for="o in onglets" :key="o.vers" :to="o.vers">{{ o.nom }}<span v-if="o.nombre" class="nombre">{{ o.nombre }}<span class="visuellement-cache"> {{ o.quoi }}</span></span></NuxtLink>
  </nav>
</template>

<style scoped>
.nombre { display: inline-block; min-width: 1.6em; margin-left: 6px; padding: 0 0.4em; border-radius: 999px; background: var(--accent); color: #fff; font-size: 0.85rem; text-align: center; font-variant-numeric: tabular-nums; }
</style>
