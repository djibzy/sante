<script setup lang="ts">
import type { ProduitResume } from '~/types/catalogue'

// Panier sur le côté, ouvert après « Ajouter au panier » : ce qui vient d'être pris, le panier
// en bref, et de quoi compléter la tenue sans quitter la page. Le total est indicatif : le
// panier le recalcule (livraison, code promo, prix dégressifs).
const { ajout, fermer } = useTiroirPanier()
const { lignes, nombre } = usePanier()
const { appeler } = useApiBoutique()
const { requete } = useApercu()
const { numero: numeroWhatsapp } = await useWhatsapp()
const { livraisonOfferteDes } = await useReglagesBoutique()
const route = useRoute()

const complements = ref<ProduitResume[]>([])
const total = computed(() => lignes.value.reduce((somme, l) => somme + (l.prix_indicatif ?? 0) * l.quantite, 0))
// Indicatif (sans code promo) : le panier fait le compte exact.
const manque = computed(() => livraisonOfferteDes.value ? Math.max(0, livraisonOfferteDes.value - total.value) : null)
const dansLePanier = computed(() => new Set(lignes.value.map(l => l.slug)))
// Ce qui est déjà au panier n'est pas reproposé ; la liste reste stable pendant les ajouts.
const proposes = ref<ProduitResume[]>([])
const panneau = ref<HTMLElement | null>(null)

watch(() => ajout.value?.slug, async (slug) => {
  complements.value = []
  proposes.value = []
  if (!slug) return
  await nextTick()
  panneau.value?.focus()
  try {
    complements.value = await appeler<ProduitResume[]>(`/api/v1/produits/${slug}/complements`, { query: requete.value })
  } catch {
    return // hors ligne : le tiroir reste utile sans suggestions
  }
  proposes.value = complements.value.filter(p => !dansLePanier.value.has(p.slug)).slice(0, 3)
})
watch(() => route.fullPath, fermer)
function touche(e: KeyboardEvent) {
  if (e.key === 'Escape' && ajout.value) fermer()
}
onMounted(() => window.addEventListener('keydown', touche))
onBeforeUnmount(() => window.removeEventListener('keydown', touche))
</script>

<template>
  <Transition name="tiroir">
    <div v-if="ajout" class="fond-tiroir" @click.self="fermer">
      <aside ref="panneau" class="tiroir-panier" role="dialog" aria-modal="true" aria-labelledby="titre-tiroir" tabindex="-1">
        <header class="haut">
          <p id="titre-tiroir" class="titre">
            <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10" /><path d="M7 12.5l3.2 3L17 9" /></svg>
            Ajouté au panier
          </p>
          <button type="button" class="bouton bouton-discret fermer" aria-label="Fermer" @click="fermer">✕</button>
        </header>
        <p class="ajoute">
          <strong>{{ ajout.nom }}</strong>
          <span v-if="ajout.variante || ajout.quantite > 1" class="aide">
            {{ [ajout.variante, ajout.quantite > 1 ? `× ${ajout.quantite}` : null].filter(Boolean).join(' · ') }}
          </span>
        </p>
        <p class="resume-panier">
          <span>Votre panier : {{ nombre }} article{{ nombre > 1 ? 's' : '' }}</span>
          <strong v-if="total">{{ formaterFcfa(total) }}</strong>
        </p>
        <p v-if="manque" class="vers-offerte">Plus que <strong>{{ formaterFcfa(manque) }}</strong> pour la livraison offerte.</p>
        <p v-else-if="manque === 0" class="vers-offerte atteinte">Livraison offerte pour ce panier.</p>
        <NuxtLink to="/panier" class="bouton bouton-large">Voir le panier et commander</NuxtLink>
        <button type="button" class="bouton bouton-secondaire bouton-large" @click="fermer">Continuer mes achats</button>

        <section v-if="proposes.length" class="completer" aria-labelledby="titre-completer">
          <h2 id="titre-completer">Complétez la tenue</h2>
          <AjoutRapide v-for="p in proposes" :key="p.id" :produit="p" :whatsapp="numeroWhatsapp" />
        </section>
        <p class="aide note">Total indicatif : le panier calcule la livraison, les remises et la date promise.</p>
      </aside>
    </div>
  </Transition>
</template>

<style scoped>
.fond-tiroir { position: fixed; inset: 0; z-index: 60; background: rgb(20 16 12 / 45%); display: flex; justify-content: flex-end; }
.tiroir-panier {
  width: min(420px, 100%); height: 100%; overflow-y: auto; background: var(--surface); padding: 18px 18px calc(18px + env(safe-area-inset-bottom));
  display: flex; flex-direction: column; gap: 12px; box-shadow: -8px 0 30px rgb(0 0 0 / 18%); outline: none;
}
.haut { display: flex; align-items: center; justify-content: space-between; }
.titre { display: flex; align-items: center; gap: 8px; margin: 0; font-weight: 800; font-size: 1.15rem; color: var(--succes); }
.titre svg { fill: none; stroke: currentColor; stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; }
.fermer { min-height: 40px; width: 40px; padding: 0; font-size: 1.1rem; }
.ajoute { margin: 0; display: grid; gap: 2px; }
.resume-panier { margin: 0; display: flex; justify-content: space-between; gap: 12px; padding: 10px 12px; border-radius: 10px; background: var(--fond-doux); }
.vers-offerte { margin: 0; font-size: 0.92rem; }
.vers-offerte.atteinte { color: var(--succes); font-weight: 700; }
.completer h2 { font-size: 1.05rem; margin: 10px 0 4px; }
.note { margin-top: auto; font-size: 0.82rem; }
/* Téléphone : le tiroir monte du bas, sous le pouce. */
@media (max-width: 600px) {
  .fond-tiroir { align-items: flex-end; }
  .tiroir-panier { height: auto; max-height: 88vh; width: 100%; border-radius: 18px 18px 0 0; }
}
.tiroir-enter-active, .tiroir-leave-active { transition: opacity 0.2s ease; }
.tiroir-enter-active .tiroir-panier, .tiroir-leave-active .tiroir-panier { transition: transform 0.25s ease; }
.tiroir-enter-from, .tiroir-leave-to { opacity: 0; }
.tiroir-enter-from .tiroir-panier, .tiroir-leave-to .tiroir-panier { transform: translateX(100%); }
@media (max-width: 600px) {
  .tiroir-enter-from .tiroir-panier, .tiroir-leave-to .tiroir-panier { transform: translateY(100%); }
}
@media (prefers-reduced-motion: reduce) {
  .tiroir-enter-active, .tiroir-leave-active, .tiroir-enter-active .tiroir-panier, .tiroir-leave-active .tiroir-panier { transition: none; }
}
@media print { .fond-tiroir { display: none; } }
</style>
