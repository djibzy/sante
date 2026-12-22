<script setup lang="ts">
useSeoMeta({ title: 'S\'entraîner et réviser' })
const { utilisateur } = useSession()
</script>

<template>
  <section class="conteneur etroit">
    <h1>Révisez avec votre promotion</h1>
    <p class="accroche">Des exercices corrigés et des quiz pour les étudiants des écoles de santé, à faire depuis votre téléphone.</p>
    <div class="boutons">
      <template v-if="utilisateur">
        <NuxtLink to="/espace" class="bouton">Ouvrir mon espace</NuxtLink>
      </template>
      <template v-else>
        <NuxtLink to="/inscription" class="bouton">Créer mon compte</NuxtLink>
        <NuxtLink to="/connexion" class="bouton bouton-secondaire">J'ai déjà un compte</NuxtLink>
      </template>
    </div>
    <NuxtLink to="/staffs" class="carte bloc staffs">
      <strong>Les staffs, ouverts à toutes les écoles</strong>
      <span>Chaque semaine, un étudiant présente un sujet, puis on fait l'exercice et on corrige ensemble, dans Telegram.</span>
    </NuxtLink>
    <p><NuxtLink to="/packs">Seul, sans votre école ? Voir les packs pour préparer l'examen</NuxtLink></p>
    <h2>Comment ça marche</h2>
    <ol class="etapes">
      <li><strong>Entrez le code de votre promotion.</strong> L'équipe vous le donne, puis vérifie votre inscription.</li>
      <li><strong>Entraînez-vous.</strong> Les exercices se corrigent question par question, sans limite de temps.</li>
      <li><strong>Passez les quiz.</strong> Le temps est compté et chacun n'a qu'un essai. La correction et le classement s'ouvrent quand le quiz ferme.</li>
    </ol>
    <p class="aide">Chaque question est relue par un professionnel de santé avant d'être publiée.</p>
  </section>
</template>

<style scoped>
.accroche { font-size: 1.15rem; max-width: 34em; }
.staffs { display: grid; gap: 4px; margin-top: 20px; border-left: 5px solid var(--or-du-mali); color: inherit; text-decoration: none; }
.staffs strong { font-family: var(--police-titres); font-size: 1.15rem; }
.etapes { padding-left: 1.3em; display: grid; gap: 10px; }
</style>
