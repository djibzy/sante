<script setup lang="ts">
// Enveloppe des écrans de l'équipe : attend la session, puis affiche le contenu ou l'invitation.
// « gestion » : écran réservé à la gestion (prix, contrats, relevés), pas à l'équipe de terrain.
const props = defineProps<{ gestion?: boolean }>()
const route = useRoute()
const secondCodeExige = useSecondCodeExige()
const { verifie, autorise, estGestionnaire, utilisateur, quitter } = useEquipe()
const { saisies } = useHorsReseau()
const permis = computed(() => (props.gestion ? estGestionnaire.value : autorise.value))

// La tournée s'ouvre sans réseau : seulement chez l'équipe, jamais chez un visiteur.
watch([verifie, autorise], () => {
  if (verifie.value && autorise.value && !import.meta.dev && 'serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js').catch(() => {
      // mode privé ou navigateur ancien : l'outil marche en ligne
    })
  }
})
</script>

<template>
  <p v-if="!verifie" class="aide">Chargement…</p>
  <template v-else-if="permis">
    <!-- L'API a refusé faute de second code : il s'active ici, puis l'écran se rouvre. -->
    <CharteSecondCodeExige v-if="secondCodeExige" />
    <template v-else>
      <nav class="navigation-equipe" aria-label="Espace de l'équipe">
        <NuxtLink to="/equipe">Aujourd'hui</NuxtLink>
        <NuxtLink to="/equipe/tournee">Tournée</NuxtLink>
        <template v-if="estGestionnaire">
          <NuxtLink to="/equipe/demandes">Demandes</NuxtLink>
          <NuxtLink to="/equipe/contrats">Contrats</NuxtLink>
          <NuxtLink to="/equipe/partenaires">Partenaires</NuxtLink>
          <NuxtLink to="/equipe/releves">Relevés</NuxtLink>
          <NuxtLink to="/equipe/reglages">Réglages</NuxtLink>
        </template>
      </nav>
      <SaisiesEnAttente />
      <slot />
      <footer class="sortie">
        <p v-if="saisies.length" class="aide">
          {{ saisies.length }} saisie{{ saisies.length > 1 ? 's' : '' }} de ce téléphone n'{{ saisies.length > 1 ? 'ont' : 'a' }} pas encore pu partir :
          attendez le réseau avant de vous déconnecter.
        </p>
        <CharteBoutonDeconnexion @confirmer="quitter" />
      </footer>
    </template>
  </template>
  <div v-else class="carte refus">
    <h1>Espace de l'équipe</h1>
    <p v-if="utilisateur">Ce compte n'a pas accès à cet écran.</p>
    <p v-else>Connectez-vous avec un compte de l'équipe.</p>
    <NuxtLink v-if="!utilisateur" :to="{ path: '/connexion', query: { retour: route.fullPath } }" class="bouton">Se connecter</NuxtLink>
  </div>
</template>

<style scoped>
.sortie { margin-top: 28px; padding-top: 10px; border-top: 1px solid var(--bordure); display: grid; justify-items: end; }
@media print { .sortie, .navigation-equipe { display: none; } }
.refus { padding: 24px; max-width: 520px; display: grid; justify-items: start; gap: 4px; }
.navigation-equipe { display: flex; gap: 4px; margin-bottom: 16px; border-bottom: 1px solid var(--bordure); overflow-x: auto; }
.navigation-equipe a {
  padding: 10px 14px; font-weight: 650; color: var(--texte-doux); text-decoration: none; white-space: nowrap;
  border-bottom: 3px solid transparent; margin-bottom: -1px;
}
.navigation-equipe a.router-link-exact-active { color: var(--primaire); border-bottom-color: var(--primaire); }
</style>
