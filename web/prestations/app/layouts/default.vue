<script setup lang="ts">
const config = useRuntimeConfig()
const { utilisateur, aLeRole } = useSession()
const equipe = computed(() => aLeRole(GESTION) || aLeRole(TERRAIN))
</script>

<template>
  <div class="page">
    <CharteBandeauEssai />
    <header class="entete">
      <div class="conteneur entete-contenu">
        <NuxtLink to="/" class="marque">
          <CharteLogo nom="Yasal Santé" sous-titre="Services aux structures de santé" />
        </NuxtLink>
        <nav class="liens" aria-label="Navigation principale">
          <NuxtLink to="/entretien-du-linge">Entretien du linge</NuxtLink>
          <NuxtLink to="/studio">Studio</NuxtLink>
          <a :href="`${config.public.siteBoutique}/commande-equipe`">Tenues</a>
          <NuxtLink v-if="equipe" to="/equipe">Équipe</NuxtLink>
          <NuxtLink v-else-if="!utilisateur" to="/connexion" class="discret">Espace équipe</NuxtLink>
        </nav>
      </div>
      <div class="conteneur"><div class="fil-couture" aria-hidden="true" /></div>
    </header>
    <main>
      <slot />
    </main>
    <ChartePied nom="Yasal Santé – services aux structures" sombre>
      <p>
        Entretien du linge avec des blanchisseries partenaires, studio de communication.
        Tenues brodées et identité de votre structure avec
        <a :href="config.public.siteBoutique">Bibou, notre boutique</a>.
      </p>
    </ChartePied>
  </div>
</template>

<style scoped>
.page { min-height: 100vh; display: flex; flex-direction: column; }
main { flex: 1; padding: 24px 0 8px; }
.entete { background: var(--coton); position: sticky; top: 0; z-index: 10; }
.entete .fil-couture { opacity: 0.8; }
.entete-contenu { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 64px; flex-wrap: wrap; padding-block: 8px; }
.marque { text-decoration: none; }
.liens { display: flex; gap: 4px; flex-wrap: wrap; }
.liens a { padding: 8px 10px; border-radius: 8px; font-weight: 650; text-decoration: none; color: var(--texte); }
.liens a:hover { background: var(--primaire-clair); color: var(--primaire-fonce); }
.liens a.router-link-active { color: var(--primaire-fonce); text-decoration: underline dashed var(--or-du-mali) 2px; text-underline-offset: 8px; }
/* Pied de page : banco, bordure bogolan, liens en or clair (8,6:1). */
.page .pied {
  --texte: var(--coton); --texte-doux: #cfc5b6; --bordure: #3a342e;
  --primaire: var(--or-clair); --primaire-fonce: var(--or-clair); --primaire-clair: #2e2924;
  padding-top: 22px; border-top: 0; background: var(--banco); color: var(--coton);
}
.page .pied::before { content: ''; display: block; height: 14px; max-width: 1088px; margin: 0 auto 2rem; background: var(--motif-bogolan) repeat-x left center; }
.liens .discret { color: var(--texte-doux); font-weight: 500; }
</style>
