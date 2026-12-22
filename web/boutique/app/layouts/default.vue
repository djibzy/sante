<script setup lang="ts">
const { paiement, suivi } = await useRegles()
// L'accueil dit déjà ses promesses sous le bandeau : pas de seconde bande en bas de page.
const route = useRoute()
const accueil = computed(() => route.path === '/')
// Le prix professionnel suit un diplôme vérifié par Yasal Santé Pro (jamais proposé dans Telegram).
const { adresse } = useOutils()
const { actif: miniApp } = useMiniApp()
const sitePro = computed(() => (miniApp.value ? '' : adresse('professionnels')))
// Les promesses faites aux clients n'ont rien à faire dans l'espace de l'équipe ou d'un partenaire.
const espaceDeTravail = computed(() => /^\/(gestion|atelier|partenaire)(\/|$)/.test(route.path))
</script>

<template>
  <div class="page">
    <CharteBandeauEssai />
    <BandeauApercu />
    <EnTete />
    <BandeauHorsLigne />
    <BannieresHaut v-if="!espaceDeTravail" />
    <main>
      <slot />
    </main>
    <section v-if="!accueil && !espaceDeTravail" class="reassurance" aria-label="Nos engagements">
      <div class="conteneur reassurance-contenu">
        <div><strong>Brodé à Bamako</strong><span>Dans notre atelier, à votre nom.</span></div>
        <div><strong>Espèces ou mobile money</strong><span>{{ paiement }}</span></div>
        <div><strong>Suivi étape par étape</strong><span>{{ suivi }}</span></div>
        <div v-if="sitePro">
          <strong>Prix professionnel</strong>
          <span>Soignants : <a :href="`${sitePro}/espace`">faites vérifier votre diplôme</a>. Structures : <NuxtLink to="/devis">demandez un devis</NuxtLink>.</span>
        </div>
        <div v-else><strong>Devis pour les structures</strong><span>CSCom, cliniques, écoles, ONG.</span></div>
      </div>
    </section>
    <BannieresCote v-if="!espaceDeTravail" />
    <PiedDePage />
    <BarreOnglets />
    <TiroirPanier />
    <FenetreAjoutRapide />
  </div>
</template>

<style scoped>
.reassurance { margin-top: 3rem; background: var(--primaire); color: #fff; }
.reassurance-contenu { display: grid; gap: 16px; padding-top: 22px; padding-bottom: 22px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); }
.reassurance-contenu div { display: grid; gap: 2px; }
.reassurance-contenu a { color: #fff; }
.reassurance-contenu span { color: #d9d6ff; font-size: 0.92rem; }
</style>
