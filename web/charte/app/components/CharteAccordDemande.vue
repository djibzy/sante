<script setup lang="ts">
// « Envoyé, la direction doit donner son accord » : posé une fois dans le cadre de chaque outil
// d'équipe, il s'affiche quel que soit l'écran d'où part la demande (useApi).
const message = useAccordDemande()
const outils = useOutils()
const suivi = computed(() => outils.racine && `${outils.racine}/gestion`)
</script>

<template>
  <div class="accord-demande" role="status">
    <div v-if="message" class="contenu">
      <p><strong>{{ message }}</strong></p>
      <p class="suites">
        <a v-if="suivi" :href="suivi">Voir mes demandes</a>
        <button type="button" @click="message = ''">J'ai compris</button>
      </p>
    </div>
  </div>
</template>

<style scoped>
.contenu {
  position: fixed; z-index: 60; inset: auto 12px 12px; max-width: 560px; margin-inline: auto; padding: 16px 18px;
  border-radius: 14px; background: #0f5c37; color: #fff; box-shadow: 0 10px 34px rgb(0 0 0 / 0.28);
}
.contenu p { margin: 0; }
.contenu strong { font-weight: 600; }
.contenu .suites { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 6px 18px; margin-top: 8px; }
.contenu a { display: inline-flex; align-items: center; min-height: 44px; color: #fff; }
.contenu button { min-height: 44px; padding: 0 1.2em; border: 0; border-radius: 999px; background: #fff; color: #0f5c37; font: inherit; font-weight: 700; cursor: pointer; }
.contenu :focus-visible { outline-color: #fff; }
@media print { .accord-demande { display: none; } }
</style>
