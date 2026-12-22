<script setup lang="ts">
useSeoMeta({ title: 'Emplois, formations et échanges' })
const { utilisateur } = useSession()
</script>

<template>
  <section class="conteneur etroit">
    <h1>L'espace des professionnels de santé</h1>
    <p class="accroche">Des offres d'emploi, des formations continues et un canal privé, entre professionnels dont le diplôme est vérifié.</p>
    <div class="boutons">
      <NuxtLink v-if="utilisateur" to="/espace" class="bouton">Ouvrir mon espace</NuxtLink>
      <template v-else>
        <NuxtLink to="/inscription" class="bouton">Créer mon compte</NuxtLink>
        <NuxtLink to="/connexion" class="bouton bouton-secondaire">J'ai déjà un compte</NuxtLink>
      </template>
    </div>
    <p><NuxtLink to="/formations">Voir le catalogue des formations, sans compte</NuxtLink></p>
    <h2>Comment ça marche</h2>
    <ol class="etapes">
      <li><strong>Photographiez votre diplôme.</strong> Indiquez aussi votre métier et votre lieu de travail.</li>
      <li><strong>Un modérateur le vérifie.</strong> Lui seul voit la photo, et chaque ouverture est notée.</li>
      <li><strong>Votre espace s'ouvre.</strong> Vous lisez les annonces, vous en proposez, et vous échangez avec vos confrères et consœurs.</li>
    </ol>
    <p class="aide"><NuxtLink to="/confidentialite">Ce que devient la photo de votre diplôme</NuxtLink></p>
  </section>
</template>

<style scoped>
.accroche { font-size: 1.15rem; max-width: 34em; }
.etapes { padding-left: 1.3em; display: grid; gap: 10px; }
</style>
