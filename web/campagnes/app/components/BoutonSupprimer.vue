<script setup lang="ts">
// Supprimer ce qui a été créé par erreur : toujours en deux temps, la question d'abord.
defineProps<{ libelle?: string; question?: string; envoi?: boolean }>()
const emit = defineEmits<{ confirmer: [] }>()
const demande = ref(false)

function confirmer() {
  demande.value = false
  emit('confirmer')
}
</script>

<template>
  <button v-if="!demande" type="button" class="bouton bouton-discret" :disabled="envoi" @click="demande = true">{{ libelle ?? 'Supprimer…' }}</button>
  <template v-else>
    <span class="question" role="alert">{{ question ?? 'Supprimer définitivement ?' }}</span>
    <button type="button" class="bouton bouton-danger bouton-petit" :disabled="envoi" @click="confirmer">Oui, supprimer</button>
    <button type="button" class="bouton bouton-discret" @click="demande = false">Non</button>
  </template>
</template>

<style scoped>
.question { font-weight: 600; }
</style>
