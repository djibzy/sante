<script setup lang="ts">
// Barre d'onglets du téléphone, à portée de pouce : accueil, rayons, favoris, commandes, panier.
// Absente sur un grand écran (l'en-tête suffit), dans les écrans de l'équipe, sur la fiche
// d'un produit (le bouton d'achat fixe prend sa place) et pendant la commande, pour la finir
// sans distraction.
const route = useRoute()
const { nombre } = usePanier()
const { nombre: favoris } = useFavoris()
const visible = computed(() => !PAGES_EQUIPE.some(p => route.path === p || route.path.startsWith(`${p}/`))
  && !route.path.startsWith('/produits/') && !route.path.startsWith('/payer/') && route.path !== '/commande')

const ONGLETS = [
  { nom: 'Accueil', lien: '/', trace: 'M3 11l9-7 9 7v9h-6v-6H9v6H3z', exact: true },
  { nom: 'Rayons', lien: '/tenues-medicales', trace: 'M4 5h16M4 12h16M4 19h10', exact: false },
  { nom: 'Favoris', lien: '/favoris', trace: 'M12 20s-7-4.4-9.2-8.6C1.3 8.4 3 5 6.4 5c2 0 3.4 1.2 4 2.3.6-1.1 2-2.3 4-2.3C17.9 5 20 8 18.6 11.4 16.9 15.6 12 20 12 20z', exact: false },
  { nom: 'Commandes', lien: '/mes-commandes', trace: 'M6 3h12a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM8 8h8M8 12h8M8 16h5', exact: false },
  { nom: 'Panier', lien: '/panier', trace: 'M5 8h14l-1.2 12H6.2zM9 8V6a3 3 0 0 1 6 0v2', exact: false },
]

function actif(o: { lien: string, exact: boolean }) {
  return o.exact ? route.path === o.lien : route.path.startsWith(o.lien)
}
</script>

<template>
  <div v-if="visible" class="espace-onglets">
  <nav class="onglets-bas" aria-label="Navigation principale">
    <NuxtLink v-for="o in ONGLETS" :key="o.lien" :to="o.lien" class="onglet" :class="{ actif: actif(o) }" :aria-current="actif(o) ? 'page' : undefined">
      <span class="icone">
        <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path :d="o.trace" /></svg>
        <ClientOnly>
          <span v-if="o.lien === '/panier' && nombre" class="bulle">{{ nombre }}<span class="visuellement-cache"> articles</span></span>
          <span v-else-if="o.lien === '/favoris' && favoris" class="bulle">{{ favoris }}</span>
        </ClientOnly>
      </span>
      {{ o.nom }}
    </NuxtLink>
  </nav>
  </div>
</template>

<style scoped>
/* La place de la barre en bas de page, pour que le pied de page reste lisible au-dessus. */
.espace-onglets { height: calc(62px + env(safe-area-inset-bottom)); }
.onglets-bas {
  position: fixed; left: 0; right: 0; bottom: 0; z-index: 25; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr));
  background: var(--surface); border-top: 1px solid var(--bordure); box-shadow: 0 -4px 16px rgba(23, 21, 58, 0.06);
  padding: 2px 4px calc(4px + env(safe-area-inset-bottom));
}
.onglet {
  display: flex; flex-direction: column; align-items: center; gap: 2px; min-height: 54px; justify-content: center;
  font-size: 0.72rem; font-weight: 650; color: var(--texte-doux); text-decoration: none;
}
.onglet.actif { color: var(--primaire); }
.icone { position: relative; }
.icone svg { fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.onglet.actif .icone svg { stroke-width: 2.4; }
.bulle {
  position: absolute; top: -5px; left: 15px; min-width: 18px; height: 18px; padding: 0 4px; border-radius: 999px;
  background: var(--accent); color: var(--texte); font-size: 0.7rem; font-weight: 800; display: grid; place-items: center;
}
@media (min-width: 901px) { .espace-onglets { display: none; } }
@media print { .espace-onglets { display: none; } }
</style>
