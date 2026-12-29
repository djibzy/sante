<script setup lang="ts">
const { utilisateur } = useSession()
const { autorise } = useEquipe()
</script>

<template>
  <div class="page">
    <CharteBandeauEssai />
    <CharteAccordDemande />
    <header class="entete">
      <div class="conteneur entete-contenu">
        <NuxtLink :to="utilisateur ? '/espace' : '/'" class="marque">
          <CharteLogo nom="Yasal Santé" sous-titre="Formation" />
        </NuxtLink>
        <nav class="liens" aria-label="Navigation principale">
          <template v-if="utilisateur">
            <NuxtLink to="/espace">Mon espace</NuxtLink>
            <NuxtLink v-if="autorise" to="/equipe">Équipe</NuxtLink>
            <NuxtLink to="/compte">Compte</NuxtLink>
          </template>
          <NuxtLink v-else to="/connexion">Se connecter</NuxtLink>
        </nav>
      </div>
      <div class="conteneur"><div class="fil-couture" aria-hidden="true" /></div>
    </header>
    <main>
      <slot />
    </main>
    <ChartePied nom="Formation" ici="formation">
      <p>
        Pour s'entraîner et réviser. Ces exercices ne remplacent ni les cours de votre école, ni un avis médical.
        <NuxtLink to="/confidentialite">Vos données</NuxtLink> · <NuxtLink to="/conditions-de-vente">Conditions de vente</NuxtLink>
      </p>
    </ChartePied>
  </div>
</template>

<style scoped>
.page { min-height: 100vh; display: flex; flex-direction: column; }
main { flex: 1; padding: 24px 0 8px; }
.entete { background: var(--coton); position: sticky; top: 0; z-index: 10; }
.entete .fil-couture { opacity: 0.8; }
.entete-contenu { display: flex; align-items: center; justify-content: space-between; gap: 4px 12px; min-height: 64px; flex-wrap: wrap; padding-block: 8px; }
.marque { text-decoration: none; }
.liens { display: flex; gap: 2px; flex-wrap: wrap; }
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
</style>
