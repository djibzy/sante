<script setup lang="ts">
import type { ProduitDetail, ProduitResume } from '~/types/catalogue'

// Un article proposé à côté d'un autre (« souvent pris ensemble », tiroir du panier) : on le
// prend d'un geste, en choisissant seulement sa taille ou sa couleur. La taille habituelle du
// rayon, gardée sur l'appareil par la fiche produit, est choisie d'office.
const props = defineProps<{ produit: ProduitResume, whatsapp?: string | null }>()
const emit = defineEmits<{ ajoute: [variante: string | null] }>()
const adresse = useAdresseImage()
const { appeler } = useApiBoutique()
const { requete } = useApercu()
const { ajouter } = usePanier()

const detail = ref<ProduitDetail | null>(null)
const choix = ref<string>('')
const ajoute = ref(false)
const photoAbsente = ref(false)
const variantes = computed(() => detail.value?.variantes ?? [])
const variante = computed(() => variantes.value.find(v => v.id === choix.value) ?? null)
const prix = computed(() => variante.value?.prix ?? props.produit.prix_public)
const teinte = computed(() => props.produit.couleurs.find(c => c.hex)?.hex ?? null)
const etat = computed(() => variante.value ?? (variantes.value.length ? null : detail.value))
const stock = computed(() => etat.value?.disponibilite === 'epuise'
  ? `Épuisé : sous ${props.produit.delai_jours} jours`
  : etat.value?.disponibilite === 'peu' ? `Plus que ${etat.value.restant}` : null)
const prevenir = computed(() => etat.value?.disponibilite === 'epuise' && props.whatsapp
  ? lienPrevenir(props.whatsapp, props.produit.nom, variante.value?.libelle ?? null, variante.value?.sku ?? props.produit.slug)
  : null)

onMounted(async () => {
  try {
    detail.value = await appeler<ProduitDetail>(`/api/v1/produits/${props.produit.slug}`, { query: requete.value })
  } catch {
    return // hors ligne : le lien vers la fiche reste
  }
  if (variantes.value.length === 1) {
    choix.value = variantes.value[0]!.id
    return
  }
  try {
    const habituelle = (JSON.parse(localStorage.getItem('bibou-tailles') ?? '{}') as Record<string, string>)[props.produit.rayon_slug]
    const trouvee = variantes.value.find(v => v.taille === habituelle)
    if (trouvee) choix.value = trouvee.id
  } catch { /* rien de gardé */ }
})
watch(choix, () => { ajoute.value = false })

// Papeterie à en-tête : l'en-tête se saisit sur la fiche, pas d'ajout rapide.
const surLaFiche = computed(() => !!detail.value?.en_tete)
function prendre() {
  const p = detail.value
  if (!p || surLaFiche.value || (variantes.value.length && !variante.value)) return
  ajouter({
    produit_id: p.id, variante_id: variante.value?.id ?? null, quantite: 1, personnalisation: null,
    couleur: variante.value?.couleur ?? null, couleur_hex: variante.value?.couleur_hex ?? null,
    slug: p.slug, nom: p.nom, variante: variante.value?.libelle ?? null, rayon_slug: p.rayon_slug, prix_indicatif: prix.value,
  })
  ajoute.value = true
  emit('ajoute', variante.value?.libelle ?? null)
}
</script>

<template>
  <div class="ajout-rapide">
    <NuxtLink :to="`/produits/${produit.slug}`" class="vignette" tabindex="-1" aria-hidden="true">
      <img v-if="produit.image && !photoAbsente" :src="adresse(produit.image.url)" alt="" loading="lazy" @error="photoAbsente = true">
      <ChartePictogramme v-else :type="produit.rayon_slug" :taille="44" :teinte="teinte" />
    </NuxtLink>
    <div class="infos">
      <NuxtLink :to="`/produits/${produit.slug}`" class="nom">{{ produit.nom }}</NuxtLink>
      <span class="prix">{{ prix !== null ? formaterFcfa(prix) : '' }}</span>
      <select v-if="variantes.length > 1" v-model="choix" :aria-label="`Taille ou couleur : ${produit.nom}`">
        <option value="" disabled>{{ produit.tailles.length ? 'Votre taille' : 'Votre choix' }}</option>
        <option v-for="v in variantes" :key="v.id" :value="v.id">
          {{ v.libelle }}{{ v.disponibilite === 'epuise' ? ' (épuisé)' : '' }}
        </option>
      </select>
      <span v-if="stock" class="stock" :class="{ epuise: etat?.disponibilite === 'epuise' }">
        {{ stock }}<template v-if="prevenir"> · <a :href="prevenir" target="_blank" rel="noopener">Prévenez-moi</a></template>
      </span>
    </div>
    <NuxtLink v-if="surLaFiche" :to="`/produits/${produit.slug}`" class="bouton bouton-secondaire">Choisir</NuxtLink>
    <span v-else-if="ajoute" class="fait" role="status">Ajouté</span>
    <button
      v-else type="button" class="bouton bouton-secondaire" :disabled="!detail || (variantes.length > 0 && !variante)"
      :aria-label="`Ajouter ${produit.nom} au panier`" @click="prendre"
    >
      Ajouter
    </button>
  </div>
</template>

<style scoped>
.ajout-rapide { display: grid; grid-template-columns: 56px minmax(0, 1fr) auto; gap: 12px; align-items: center; padding: 10px 0; border-top: 1px solid var(--bordure); }
.vignette { width: 56px; height: 56px; border-radius: 10px; overflow: hidden; background: var(--fond-doux); display: grid; place-items: center; }
.vignette img { width: 100%; height: 100%; object-fit: cover; }
.infos { display: grid; gap: 3px; min-width: 0; }
.nom { color: var(--texte); font-weight: 650; text-decoration: none; line-height: 1.25; }
.nom:hover { text-decoration: underline; }
.prix { font-weight: 700; font-size: 0.92rem; }
.infos select { width: 100%; max-width: 100%; min-height: 36px; padding: 0 0.5em; border: 1.5px solid var(--bordure); border-radius: 8px; font: inherit; font-size: 0.9rem; background: var(--surface); }
.stock { font-size: 0.82rem; color: var(--texte-doux); }
.stock.epuise { color: var(--danger); }
.ajout-rapide .bouton { min-height: 40px; padding: 0 1em; }
.fait { color: var(--succes, #1d7a46); font-weight: 700; font-size: 0.9rem; }
</style>
