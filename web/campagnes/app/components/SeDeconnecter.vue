<script setup lang="ts">
// Se déconnecter se demande en deux temps : un appui par erreur ne ferme pas la session.
const { deconnexion } = useSession()
const { charger } = useMoi()
const route = useRoute()
const confirme = ref(false)
watch(() => route.fullPath, () => {
  confirme.value = false
})

async function sortir() {
  confirme.value = false
  // Se déconnecter soi-même, c'est quitter ce poste : les copies de reprise n'y restent pas.
  oublierLesBrouillons()
  await deconnexion()
  await charger(true)
  await navigateTo('/')
}
</script>

<template>
  <span class="deconnexion">
    <button v-if="!confirme" type="button" class="sortie" @click="confirme = true">Se déconnecter</button>
    <span v-else class="confirmer" role="alert">
      <span class="question">Vous déconnecter ?</span>
      <button type="button" class="bouton bouton-danger bouton-petit" @click="sortir">Oui, me déconnecter</button>
      <button type="button" class="sortie" @click="confirme = false">Non</button>
    </span>
  </span>
</template>

<style scoped>
.deconnexion { display: inline-flex; }
.sortie { min-height: 40px; padding: 8px 10px; border: 0; border-radius: 8px; background: none; color: var(--texte-doux); font: inherit; font-weight: 500; cursor: pointer; }
.sortie:hover { background: var(--primaire-clair); color: var(--primaire-fonce); }
.confirmer { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 4px 6px; padding-left: 6px; }
.question { font-weight: 650; }
</style>
