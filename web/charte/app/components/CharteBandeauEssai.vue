<script setup lang="ts">
// En haut de chaque page de chaque site : ce que la personne doit savoir avant le reste.
// Site d'essai (réglage SITE_ESSAI du serveur) : toute personne qui l'ouvre doit savoir, sur
// chaque page, que rien n'y est définitif. Absent du vrai site.
const essai = computed(() => String(useRuntimeConfig().public.siteEssai ?? '') === 'true')
</script>

<template>
  <CharteSimulation />
  <p v-if="essai" class="bandeau-essai" role="note">
    <strong>Site d'essai.</strong> Ce que vous saisissez ici sert aux essais et sera effacé avant l'ouverture.
  </p>
  <CharteNumeroDemande />
</template>

<style scoped>
.bandeau-essai {
  margin: 0; padding: 8px 16px; text-align: center; font-size: 0.92rem; line-height: 1.35;
  background: #fff1c2; color: #4a3200; border-bottom: 1px solid #e3c35a;
}
@media print { .bandeau-essai { display: none; } }
</style>
