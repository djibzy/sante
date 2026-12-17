<script setup lang="ts">
// Se déconnecter en deux temps : la question d'abord, pour qu'un appui par erreur ne ferme
// pas la session. Le parent fait la déconnexion sur « confirmer ».
const emit = defineEmits<{ confirmer: [] }>()
const demande = ref(false)

function confirmer() {
  demande.value = false
  emit('confirmer')
}
</script>

<template>
  <button v-if="!demande" type="button" class="bouton bouton-discret" @click="demande = true">Se déconnecter</button>
  <span v-else class="confirmer-deconnexion" role="alert">
    <span class="question">Vous déconnecter ?</span>
    <button type="button" class="bouton" @click="confirmer">Oui, me déconnecter</button>
    <button type="button" class="bouton bouton-discret" @click="demande = false">Non</button>
  </span>
</template>

<style scoped>
.confirmer-deconnexion { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; }
.question { font-weight: 650; }
</style>
