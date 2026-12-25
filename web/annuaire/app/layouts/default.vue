<script setup lang="ts">
const config = useRuntimeConfig()
const { utilisateur } = useSession()
const { autorise } = useEquipe()
const annee = new Date().getFullYear()
</script>

<template>
  <div class="page">
    <CharteBandeauEssai />
    <header class="entete">
      <div class="conteneur barre">
        <a :href="config.public.siteAccueil" class="logo"><img src="/marque/yasal-sante.png" alt="Yasal Santé, accueil" width="132" height="39"></a>
        <nav aria-label="Navigation principale">
          <NuxtLink to="/">Trouver un centre</NuxtLink>
          <NuxtLink v-if="utilisateur && autorise" to="/equipe">Équipe</NuxtLink>
        </nav>
      </div>
    </header>
    <main><slot /></main>
    <!-- Pas ChartePied, qui présente une marque : l'annuaire est Yasal Santé elle-même. -->
    <footer class="pied">
      <div class="conteneur">
        <img src="/marque/yasal-sante-blanc.png" alt="Yasal Santé" width="108" height="32">
        <p><strong>L'annuaire des centres de santé</strong> de Bamako.</p>
        <p>Ordre alphabétique, sans note ni place payante. Les mots que vous tapez et votre position ne sont pas enregistrés ; nous comptons seulement les besoins cherchés, sans savoir par qui.</p>
        <CharteOutils ici="annuaire" />
        <p v-if="!utilisateur"><NuxtLink to="/equipe">Espace de l'équipe</NuxtLink></p>
        <p>© {{ annee }} Yasal Santé</p>
      </div>
    </footer>
  </div>
</template>

<style scoped>
.page { min-height: 100vh; display: flex; flex-direction: column; }
main { flex: 1; }
.barre { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 20px; min-height: 68px; padding-block: 8px; }
.logo { margin-right: auto; }
nav { display: flex; gap: 6px; }
nav a { padding: 10px 8px; color: var(--texte); font-weight: 650; text-decoration: none; }
nav a:hover, nav a.router-link-active { text-decoration: underline; text-underline-offset: 6px; }
.pied { padding: 2rem 0 2.5rem; background: var(--banco); color: #cfc5b6; font-size: 0.95rem; }
.pied p { margin: 0.5em 0 0; }
.pied strong { color: var(--coton); }
.pied a { color: var(--or-clair); }
.pied :focus-visible { outline-color: var(--orange); }
</style>
