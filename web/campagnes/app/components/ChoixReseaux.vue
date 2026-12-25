<script setup lang="ts">
// « Où publiez-vous ? » : un bouton par réseau, à allumer ou à éteindre.
const modele = defineModel<string[]>({ required: true })
defineProps<{ legende: string }>()
const basculer = (cle: string) => {
  modele.value = modele.value.includes(cle) ? modele.value.filter(r => r !== cle) : [...modele.value, cle]
}
</script>

<template>
  <div class="reseaux" role="group" :aria-label="legende">
    <button
      v-for="r in RESEAUX_PERSO" :key="r.cle" type="button" class="reseau" :aria-pressed="modele.includes(r.cle)"
      @click="basculer(r.cle)"
    >{{ r.nom }}</button>
  </div>
</template>

<style scoped>
.reseaux { display: flex; flex-wrap: wrap; gap: 8px; }
.reseau { min-height: 46px; padding: 0 16px; border: 1.5px solid var(--bordure); border-radius: 999px; background: var(--surface); color: var(--texte); font: inherit; font-weight: 650; cursor: pointer; }
.reseau[aria-pressed="true"] { border-color: var(--primaire); background: var(--primaire); color: #fff; }
</style>
