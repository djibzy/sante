<script setup lang="ts">
// Exclure l'auteur d'un message anonyme : son message part, et l'écran ne dit pas qui c'est.
const props = defineProps<{ messageId: string, envoi: boolean }>()
const emit = defineEmits<{ exclure: [corps: { jours: number | null, motif: string }], annuler: [] }>()
const jours = ref('7')
const motif = ref('')
onMounted(() => document.getElementById(`exclure-${props.messageId}`)?.focus())
</script>

<template>
  <form class="exclure" @submit.prevent="emit('exclure', { jours: jours ? Number(jours) : null, motif })">
    <p>Son message sera retiré et il ne pourra plus écrire dans aucun groupe. Vous ne saurez pas qui c'est ; il lira votre motif.</p>
    <div class="grille-champs">
      <div class="champ"><label :for="`exclure-${messageId}`">Pour combien de temps</label><select :id="`exclure-${messageId}`" v-model="jours"><option value="7">7 jours</option><option value="30">30 jours</option><option value="">Sans fin</option></select></div>
      <div class="champ"><label :for="`pourquoi-${messageId}`">Motif</label><input :id="`pourquoi-${messageId}`" v-model="motif" required minlength="3" maxlength="300"></div>
    </div>
    <div class="boutons">
      <button type="submit" class="bouton" :disabled="envoi">Exclure et retirer le message</button>
      <button type="button" class="bouton bouton-discret" @click="emit('annuler')">Annuler</button>
    </div>
  </form>
</template>

<style scoped>
.exclure { margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--bordure); }
</style>
