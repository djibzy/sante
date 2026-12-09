<script setup lang="ts">
import type { PageProduits, ProduitResume } from '~/types/catalogue'

// « Vus récemment » : chargé dans le navigateur seulement (la liste vit sur l'appareil). Rien ne
// s'affiche tant qu'aucun autre article n'a été regardé.
const props = withDefaults(defineProps<{ exclure?: string | null, nombre?: number }>(), { exclure: null, nombre: 4 })
const { slugs, restaurer, oublier } = useVusRecemment()
const { appeler } = useApiBoutique()
const { requete } = useApercu()
const produits = ref<ProduitResume[]>([])

async function charger() {
  const voulus = slugs.value.filter(s => s !== props.exclure).slice(0, props.nombre)
  if (!voulus.length) {
    produits.value = []
    return
  }
  try {
    const page = await appeler<PageProduits>('/api/v1/produits', { query: { slug: voulus, par_page: voulus.length, ...requete.value } })
    const par = new Map(page.elements.map(p => [p.slug, p]))
    produits.value = voulus.map(s => par.get(s)).filter(p => p !== undefined)
  } catch {
    produits.value = [] // hors ligne : la section se fait discrète
  }
}
onMounted(() => {
  restaurer()
  void charger()
})
watch(() => props.exclure, () => void charger())
function effacer() {
  oublier()
  produits.value = []
}
</script>

<template>
  <section v-if="produits.length" class="vus-recemment" aria-labelledby="titre-vus">
    <div class="titre-vus">
      <h2 id="titre-vus">Vus récemment</h2>
      <button type="button" class="bouton bouton-discret effacer" @click="effacer">Effacer la liste</button>
    </div>
    <GrilleProduits :produits="produits" />
  </section>
</template>

<style scoped>
.vus-recemment { margin-top: 44px; }
.titre-vus { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin-bottom: 14px; }
.titre-vus h2 { margin: 0; font-size: 1.45rem; }
.effacer { min-height: 36px; font-size: 0.9rem; }
</style>
