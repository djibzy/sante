<script setup lang="ts">
// Écran d'équipe refusé faute de second code (l'installation l'exige des rôles d'équipe) : on
// propose de l'activer sur place. La session repart alors avec le second code, et l'écran se
// rouvre.
const secondCodeExige = useSecondCodeExige()
const { utilisateur } = useSession()

function rouvrir() {
  if (utilisateur.value?.second_facteur_actif) secondCodeExige.value = false
}
</script>

<template>
  <section class="carte second-code-exige" aria-labelledby="titre-second-code-exige">
    <h1 id="titre-second-code-exige">Second code de connexion</h1>
    <p class="alerte alerte-info" role="status">
      Votre rôle demande un second code de connexion. Activez-le ici : vos écrans se rouvriront aussitôt.
    </p>
    <CharteSecondFacteur @change="rouvrir" />
  </section>
</template>

<style scoped>
.second-code-exige { padding: 24px; max-width: 640px; display: grid; gap: 8px; }
.second-code-exige h1 { margin: 0; }
</style>
