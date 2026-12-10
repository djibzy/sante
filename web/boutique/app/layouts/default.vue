<script setup lang="ts">
const config = useRuntimeConfig()
const { numero: numeroWhatsapp } = await useWhatsapp()
const { coordonnees } = await useReglagesBoutique()
const { paiement, suivi } = await useRegles()
// Mini-app Telegram : la vente seulement, sans les liens de l'équipe ni des autres services.
const { actif: miniApp } = useMiniApp()
// L'accueil dit déjà ses promesses sous le bandeau : pas de seconde bande en bas de page.
const route = useRoute()
const accueil = computed(() => route.path === '/')
// Les promesses faites aux clients n'ont rien à faire dans l'espace de l'équipe ou d'un partenaire.
const espaceDeTravail = computed(() => /^\/(gestion|atelier|partenaire)(\/|$)/.test(route.path))
const whatsapp = computed(() => numeroWhatsapp.value ? `https://wa.me/${numeroWhatsapp.value}` : null)
</script>

<template>
  <div class="page">
    <CharteBandeauEssai />
    <BandeauApercu />
    <EnTete />
    <BandeauHorsLigne />
    <main>
      <slot />
    </main>
    <section v-if="!accueil && !espaceDeTravail" class="reassurance" aria-label="Nos engagements">
      <div class="conteneur reassurance-contenu">
        <div><strong>Brodé à Bamako</strong><span>Dans notre atelier, à votre nom.</span></div>
        <div><strong>Espèces ou mobile money</strong><span>{{ paiement }}</span></div>
        <div><strong>Suivi étape par étape</strong><span>{{ suivi }}</span></div>
        <div><strong>Prix professionnel</strong><span>Pour les soignants et les structures.</span></div>
      </div>
    </section>
    <ChartePied :nom="config.public.nomMarque" sombre>
      <div class="colonnes-pied">
        <nav aria-label="La boutique">
          <p class="titre-pied">La boutique</p>
          <NuxtLink to="/tenues-medicales">Tenues médicales</NuxtLink>
          <NuxtLink to="/univers/equipement">Kits et matériel</NuxtLink>
          <NuxtLink to="/univers/papeterie">Papeterie</NuxtLink>
          <NuxtLink to="/promotions">Promotions</NuxtLink>
          <NuxtLink to="/notre-histoire">Notre histoire</NuxtLink>
        </nav>
        <nav aria-label="Aide">
          <p class="titre-pied">Aide</p>
          <NuxtLink to="/mes-commandes">Suivre ma commande</NuxtLink>
          <NuxtLink to="/guide-des-tailles">Guide des tailles</NuxtLink>
          <NuxtLink to="/questions-frequentes">Questions fréquentes</NuxtLink>
          <NuxtLink to="/contact">Nous contacter</NuxtLink>
          <a :href="`${config.public.apiBoutique}/api/v1/catalogue.pdf`" target="_blank" rel="noopener">Télécharger le catalogue (PDF)</a>
          <NuxtLink to="/hors-ligne">Catalogue hors ligne</NuxtLink>
        </nav>
        <nav aria-label="Pour les structures">
          <p class="titre-pied">Pour les structures</p>
          <NuxtLink to="/commande-equipe">Habiller toute l'équipe</NuxtLink>
          <NuxtLink to="/services#structures">Demander un devis</NuxtLink>
          <NuxtLink to="/broderie">Broderie et logo</NuxtLink>
          <NuxtLink v-if="!miniApp" to="/services">Tous nos services</NuxtLink>
        </nav>
        <div>
          <p class="titre-pied">Nous joindre</p>
          <p>{{ coordonnees.adresse }}</p>
          <p v-if="coordonnees.horaires">{{ coordonnees.horaires }}</p>
          <a v-if="coordonnees.itineraire" :href="coordonnees.itineraire" target="_blank" rel="noopener">Itinéraire vers la boutique</a>
          <a v-if="whatsapp" :href="whatsapp" target="_blank" rel="noopener" class="bouton bouton-sourire whatsapp-pied">Écrire sur WhatsApp</a>
          <NuxtLink to="/contact">Laisser un message</NuxtLink>
          <LiensReseaux />
          <InstallerApplication v-if="!miniApp" />
        </div>
      </div>
      <p>
        Les articles du domaine pharmaceutique ne sont ni vendus ni affichés avec un prix en ligne :
        notre pharmacien partenaire les délivre.
      </p>
      <nav class="liens-legaux" aria-label="Informations légales">
        <NuxtLink to="/conditions">Conditions de vente</NuxtLink>
        <NuxtLink to="/confidentialite">Confidentialité</NuxtLink>
        <NuxtLink to="/mentions-legales">Mentions légales</NuxtLink>
        <NuxtLink v-if="!miniApp" to="/gestion">Espace de l'équipe</NuxtLink>
      </nav>
      <p class="signature-pied">par <strong>Yasal Santé</strong></p>
    </ChartePied>
    <BarreOnglets />
    <TiroirPanier />
    <FenetreAjoutRapide />
  </div>
</template>

<style scoped>
/* Pied de page couleur banco, ouvert par la bordure du bogolan (thème Signature Bamako).
   Plus précis que la règle du composant ChartePied : ne dépend pas de l'ordre des styles. */
.page .pied {
  --texte: var(--coton); --texte-doux: #cfc5b6; --bordure: #3a342e;
  --primaire: var(--or-clair); --primaire-fonce: var(--or-clair); --primaire-clair: #2e2924;
  padding-top: 22px; border-top: 0; background: var(--banco); color: var(--coton);
}
.page .pied::before {
  content: ''; display: block; height: 14px; max-width: 1088px; margin: 0 auto 2rem;
  background: var(--motif-bogolan) repeat-x left center;
}
.colonnes-pied .whatsapp-pied { justify-self: start; min-height: 42px; margin-top: 6px; color: var(--banco); text-decoration: none; }
.colonnes-pied .whatsapp-pied:hover { color: var(--banco); text-decoration: none; }
.reassurance { margin-top: 3rem; background: var(--primaire); color: #fff; }
.reassurance-contenu { display: grid; gap: 16px; padding-top: 22px; padding-bottom: 22px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); }
.reassurance-contenu div { display: grid; gap: 2px; }
.reassurance-contenu span { color: #d9d6ff; font-size: 0.92rem; }
.colonnes-pied { display: grid; gap: 20px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 180px), 1fr)); margin-bottom: 16px; }
.colonnes-pied nav, .colonnes-pied div { display: grid; gap: 4px; align-content: start; }
.colonnes-pied a { color: var(--texte); text-decoration: none; }
.colonnes-pied a:hover { color: var(--primaire); text-decoration: underline; }
.colonnes-pied p { margin: 0; }
.signature-pied { text-align: center; margin: 20px 0 0 !important; font-size: 0.85rem; letter-spacing: 0.04em; color: var(--texte-doux) !important; }
.signature-pied strong { color: var(--texte); }
.titre-pied { font-weight: 800; color: var(--texte) !important; margin-bottom: 4px !important; }
.liens-legaux { display: flex; flex-wrap: wrap; gap: 6px 16px; margin: 8px 0; }
.liens-legaux a { color: var(--texte-doux); }
</style>
