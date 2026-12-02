<script setup lang="ts">
// Le champ du second code de connexion : six chiffres donnés par l'application
// d'authentification du téléphone. Il ne s'affiche que si le compte en demande un.
const code = defineModel<string>({ required: true })
defineProps<{ identifiant?: string; aide?: string }>()
</script>

<template>
  <div class="champ">
    <label :for="identifiant ?? 'second-facteur'">Code de votre application d'authentification</label>
    <input
      :id="identifiant ?? 'second-facteur'" v-model="code" inputmode="numeric" autocomplete="one-time-code"
      pattern="[0-9 ]{6,7}" maxlength="7" placeholder="6 chiffres" required
    >
    <span class="aide">{{ aide ?? 'Ouvrez l\'application sur votre téléphone : le code change toutes les 30 secondes.' }}</span>
  </div>
</template>
