<script setup lang="ts">
// Pied de page de Bibou : le logo à gauche, quatre colonnes de liens sous leur titre, un trait,
// puis la ligne du bas (informations légales, plan du site) avec « par Yasal Santé » à droite.
// Le site n'existe qu'en français : pas de choix de langue.
const config = useRuntimeConfig()
const { numero: numeroWhatsapp } = await useWhatsapp()
const { coordonnees } = await useReglagesBoutique()
// Mini-app Telegram : la vente seulement, sans les liens de l'équipe ni des autres services.
const { actif: miniApp } = useMiniApp()
const whatsapp = computed(() => numeroWhatsapp.value ? `https://wa.me/${numeroWhatsapp.value}` : null)
const annee = new Date().getFullYear()
</script>

<template>
  <footer class="pied-bibou">
    <div class="conteneur">
      <div class="haut-pied">
        <div class="marque-pied">
          <NuxtLink to="/" aria-label="Bibou, accueil de la boutique">
            <img src="/marque/bibou-blanc.png" alt="Bibou" width="115" height="44" class="logo-pied">
          </NuxtLink>
          <p class="aide-pied">Tenues médicales brodées à Bamako, kits et papeterie pour les soignants et les structures de santé.</p>
          <a v-if="whatsapp" :href="whatsapp" target="_blank" rel="noopener" class="bouton bouton-sourire whatsapp-pied">Écrire sur WhatsApp</a>
          <LiensReseaux />
        </div>
        <div class="colonnes-pied">
          <nav aria-label="La boutique">
            <p class="titre-pied">La boutique</p>
            <NuxtLink to="/tenues-medicales">Tenues médicales</NuxtLink>
            <NuxtLink to="/univers/equipement">Kits et matériel</NuxtLink>
            <NuxtLink to="/univers/papeterie">Papeterie</NuxtLink>
            <NuxtLink to="/offrir">Offrir un cadeau</NuxtLink>
            <NuxtLink to="/collection">Collection</NuxtLink>
            <NuxtLink to="/nouveautes">Nouveautés</NuxtLink>
            <NuxtLink to="/promotions">Promotions</NuxtLink>
          </nav>
          <nav aria-label="Pour les structures">
            <p class="titre-pied">Pour les structures</p>
            <NuxtLink to="/commande-equipe">Habiller toute l'équipe</NuxtLink>
            <NuxtLink to="/services#structures">Demander un devis</NuxtLink>
            <NuxtLink to="/broderie">Broderie et logo</NuxtLink>
            <NuxtLink v-if="!miniApp" to="/services">Tous nos services</NuxtLink>
          </nav>
          <nav aria-label="Aide">
            <p class="titre-pied">Aide</p>
            <NuxtLink to="/mes-commandes">Suivre ma commande</NuxtLink>
            <NuxtLink to="/questions-frequentes">Questions fréquentes</NuxtLink>
            <NuxtLink to="/guide-des-tailles">Guide des tailles</NuxtLink>
            <NuxtLink to="/conseils">Conseils</NuxtLink>
            <NuxtLink to="/contact">Nous contacter</NuxtLink>
            <a :href="`${config.public.apiBoutique}/api/v1/catalogue.pdf`" target="_blank" rel="noopener">Catalogue (PDF)</a>
            <NuxtLink to="/hors-ligne">Catalogue hors ligne</NuxtLink>
          </nav>
          <nav aria-label="Bibou">
            <p class="titre-pied">Bibou</p>
            <NuxtLink to="/notre-histoire">Notre histoire</NuxtLink>
            <span>{{ coordonnees.adresse }}</span>
            <span v-if="coordonnees.horaires">{{ coordonnees.horaires }}</span>
            <a v-if="coordonnees.itineraire" :href="coordonnees.itineraire" target="_blank" rel="noopener">Itinéraire vers la boutique</a>
            <InstallerApplication v-if="!miniApp" />
          </nav>
        </div>
      </div>
      <p class="mention-pied">
        Les articles du domaine pharmaceutique ne sont ni vendus ni affichés avec un prix en ligne :
        notre pharmacien partenaire les délivre.
      </p>
      <CharteOutils v-if="!miniApp" ici="boutique" />
      <div class="bas-pied">
        <nav class="liens-legaux" aria-label="Informations légales">
          <NuxtLink to="/conditions">Conditions de vente</NuxtLink>
          <NuxtLink to="/confidentialite">Confidentialité</NuxtLink>
          <NuxtLink to="/mentions-legales">Mentions légales</NuxtLink>
          <NuxtLink to="/plan-du-site">Plan du site</NuxtLink>
          <NuxtLink v-if="!miniApp" to="/gestion">Espace de l'équipe</NuxtLink>
        </nav>
        <p class="signature-pied">© {{ annee }} Bibou, par <strong>Yasal Santé</strong></p>
      </div>
    </div>
  </footer>
</template>

<style scoped>
/* Pied de page couleur banco, ouvert par la bordure du bogolan (thème Signature Bamako). */
.pied-bibou {
  --texte: var(--coton); --texte-doux: #cfc5b6; --bordure: #4a433c;
  --primaire: var(--or-clair); --primaire-fonce: var(--or-clair); --primaire-clair: #2e2924;
  margin-top: 3rem; padding: 22px 0 2.5rem; background: var(--banco); color: var(--coton);
}
.pied-bibou::before {
  content: ''; display: block; height: 14px; max-width: 1088px; margin: 0 auto 2rem;
  background: var(--motif-bogolan) repeat-x left center;
}
.haut-pied { display: grid; gap: 28px; }
@media (min-width: 900px) { .haut-pied { grid-template-columns: 240px 1fr; gap: 48px; } }
.marque-pied { display: grid; gap: 10px; align-content: start; justify-items: start; }
.logo-pied { height: 44px; width: auto; }
.aide-pied { margin: 0; color: var(--texte-doux); font-size: 0.92rem; }
.pied-bibou .whatsapp-pied { min-height: 42px; color: var(--banco); text-decoration: none; }
.pied-bibou .whatsapp-pied:hover { color: var(--banco); text-decoration: none; }
.colonnes-pied { display: grid; gap: 24px; grid-template-columns: repeat(2, minmax(0, 1fr)); }
@media (min-width: 720px) { .colonnes-pied { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
.colonnes-pied nav { display: grid; gap: 8px; align-content: start; }
.colonnes-pied a, .colonnes-pied span { color: var(--texte); text-decoration: none; overflow-wrap: anywhere; }
.colonnes-pied a:hover { color: var(--primaire); text-decoration: underline; }
.titre-pied { margin: 0 0 4px; font-weight: 800; color: var(--texte); }
.mention-pied { margin: 28px 0 0; color: var(--texte-doux); font-size: 0.88rem; max-width: 80ch; }
.bas-pied {
  margin-top: 16px; padding-top: 16px; border-top: 1px solid var(--bordure);
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px 24px;
}
.liens-legaux { display: flex; flex-wrap: wrap; gap: 8px 20px; }
.liens-legaux a { color: var(--texte); text-decoration: none; }
.liens-legaux a:hover { color: var(--primaire); text-decoration: underline; }
.signature-pied { margin: 0; color: var(--texte-doux); font-size: 0.88rem; }
.signature-pied strong { color: var(--texte); }
</style>
