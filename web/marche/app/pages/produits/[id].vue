<script setup lang="ts">
import type { ProduitDetail } from '~/types/marche'

const id = String(useRoute().params.id)
const { data: produit, error } = await useMarcheFetch<ProduitDetail>(`/api/v1/produits/${encodeURIComponent(id)}`)
if (error.value) {
  throw createError({ statusCode: [404, 422].includes(error.value.statusCode ?? 0) ? 404 : 500, fatal: true })
}
useSeoMeta({
  title: () => produit.value?.nom ?? 'Produit',
  description: () => produit.value?.description.slice(0, 160) || undefined,
})
const photoAbsolue = useAdressePhoto()
// L'aperçu dans WhatsApp quand l'adresse est partagée.
useSeoMeta({
  ogTitle: () => `${produit.value?.nom}, ${prixF(produit.value?.prix ?? 0)}`,
  ogDescription: () => `Chez ${produit.value?.boutique.nom}, ${produit.value?.boutique.quartier}`,
  ogImage: () => (produit.value?.photo ? photoAbsolue(produit.value.photo) : undefined),
})
const signalement = ref('')
const signale = ref('')
const { erreur, envoi, agir } = useActions(async () => {})
const { appeler } = useApiMarche()
const signaler = () => agir(async () => {
  await appeler(`/api/v1/produits/${produit.value!.id}/signalement`, { method: 'POST', body: { motif: signalement.value } })
  signale.value = 'Merci. L\'équipe Yasal Santé va regarder ce produit.'
})
const { ajouter } = usePanier()
const { position, resume, parDistance } = usePosition()
const choisi = ref<string | null>(null)
const choix = computed(() => produit.value?.choix.find(c => c.cle === choisi.value))
const prix = computed(() => choix.value?.prix ?? produit.value?.prix ?? 0)
const quantite = ref(1)
const manque = ref(false)
const tri = ref<'proche' | 'prix'>('prix')
const ailleurs = computed(() => {
  const liste = produit.value?.ailleurs ?? []
  return tri.value === 'proche' ? parDistance(liste, p => p.boutique) : [...liste].sort((a, b) => a.prix - b.prix)
})

function mettre() {
  if (!produit.value) return
  manque.value = produit.value.choix.length > 0 && !choix.value
  if (!manque.value) ajouter(produit.value, choisi.value, quantite.value)
}
</script>

<template>
  <div v-if="produit">
    <NuxtLink :to="{ path: '/recherche', query: { rayon: produit.categorie } }" class="retour"><Picto nom="retour" /> {{ CATEGORIES[produit.categorie] }}</NuxtLink>
    <div class="detail">
      <div>
        <PhotoProduit :photo="produit.photo" :rayon="produit.categorie" :taille-picto="120" class="carte grande" />
        <p v-if="estIllustration(produit.photo)" class="aide illustration">Image d'illustration : le vêtement et sa couleur, portés par un mannequin.</p>
      </div>
      <div>
        <h1>{{ produit.nom }}</h1>
        <p class="vendeur">
          Vendu par <NuxtLink :to="`/boutiques/${produit.boutique.slug}`">{{ produit.boutique.nom }}</NuxtLink><br>
          <span class="aide">{{ resume(produit.boutique) }}</span>
          <InfosBoutique :boutique="produit.boutique" />
        </p>
        <p class="prix grand-prix"><small v-if="produit.choix.length && !choix">dès </small>{{ prixF(prix) }}</p>
        <p v-if="produit.restant" class="pastille pastille-accent">Plus que {{ produit.restant }}</p>
        <template v-if="!produit.epuise">
          <fieldset v-if="produit.choix.length" class="choix options">
            <legend>Choisissez</legend>
            <button v-for="c in produit.choix" :key="c.cle" type="button" :disabled="!c.disponible" :aria-pressed="choisi === c.cle" @click="choisi = c.cle; manque = false">
              {{ c.libelle }}<template v-if="!c.disponible"> (épuisé)</template>
            </button>
          </fieldset>
          <p v-if="manque" class="alerte alerte-erreur" role="alert">Choisissez d'abord une taille ou une couleur.</p>
          <div class="achat">
            <Quantite v-model="quantite" :min="1" :nom="produit.nom" />
            <button type="button" class="bouton bouton-jaune" @click="mettre">Ajouter au panier</button>
          </div>
        </template>
        <p v-else class="pastille pastille-attente">Épuisé pour le moment</p>
        <p v-if="produit.description" class="description">{{ produit.description }}</p>
        <p class="partage"><Partager :titre="produit.nom" :detail="`${prixF(produit.prix)}, chez ${produit.boutique.nom}`" :photo="produit.photo" /></p>
        <p v-if="signale" class="alerte alerte-succes" role="status">{{ signale }}</p>
        <details v-else class="signaler">
          <summary>Signaler ce produit</summary>
          <form @submit.prevent="signaler">
            <div class="champ">
              <label for="signalement">Qu'est-ce qui ne va pas ?</label>
              <select id="signalement" v-model="signalement" required>
                <option value="" disabled>Choisir…</option>
                <option v-for="(nom, cle) in SIGNALEMENTS" :key="cle" :value="cle">{{ nom }}</option>
              </select>
            </div>
            <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
            <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Envoyer à l'équipe</button>
          </form>
        </details>
      </div>
    </div>

    <section v-if="ailleurs.length" class="section" aria-labelledby="titre-ailleurs">
      <div class="titre-section"><h2 id="titre-ailleurs">Aussi vendu ailleurs</h2></div>
      <div class="choix" role="group" aria-label="Trier">
        <button type="button" :aria-pressed="tri === 'prix'" @click="tri = 'prix'">Le moins cher</button>
        <button type="button" :aria-pressed="tri === 'proche'" @click="tri = 'proche'">Le plus proche</button>
      </div>
      <AutourDeMoi v-if="tri === 'proche' && !position" />
      <ul class="liste-nue offres">
        <li v-for="p in ailleurs" :key="p.id" class="carte offre">
          <PhotoProduit :photo="p.photo" :rayon="p.categorie" :taille-picto="36" class="mini" />
          <div>
            <strong><NuxtLink :to="`/boutiques/${p.boutique.slug}`">{{ p.boutique.nom }}</NuxtLink></strong>
            <p class="aide">{{ p.nom }}<br>{{ resume(p.boutique) }}</p>
          </div>
          <span class="prix">{{ prixF(p.prix) }}</span>
          <NuxtLink v-if="p.choix.length || p.epuise" :to="`/produits/${p.id}`" class="bouton bouton-secondaire">Voir</NuxtLink>
          <button v-else type="button" class="bouton bouton-jaune" :aria-label="`Ajouter : ${p.nom}, ${p.boutique.nom}`" @click="ajouter(p)">Ajouter</button>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.detail { display: grid; gap: 20px; }
.grande { aspect-ratio: 1; max-height: 460px; width: 100%; }
.grande :deep(img) { object-fit: contain; }
h1 { overflow-wrap: anywhere; }
.grand-prix { font-size: 1.7rem; margin-bottom: 12px; }
.grand-prix small { font-size: 1rem; font-weight: 500; }
.options { margin-bottom: 16px; }
.options legend { font-weight: 650; margin-bottom: 8px; padding: 0; }
.options button:disabled { opacity: 0.5; cursor: not-allowed; }
.achat { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.achat .bouton { flex: 1; min-width: 190px; }
.illustration { margin: 6px 0 0; }
.partage { margin: 20px 0 6px; }
.signaler summary { min-height: 44px; display: inline-flex; align-items: center; color: var(--texte-doux); text-decoration: underline; text-underline-offset: 4px; cursor: pointer; }
.description { margin-top: 20px; white-space: pre-line; }
.offres { display: grid; gap: 12px; margin-top: 14px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 330px), 1fr)); }
.offre { display: grid; grid-template-columns: 72px 1fr; gap: 10px 14px; padding: 12px; align-items: center; }
.offre p { margin: 0; }
.offre > .prix { font-size: 1.15rem; }
.offre > .bouton { justify-self: end; }
.offre { grid-template-areas: 'p t' 'x b'; }
.mini { grid-area: p; width: 72px; height: 72px; border-radius: 8px; }
.offre > .prix { grid-area: x; white-space: nowrap; }
.offre > .bouton { grid-area: b; }
@media (min-width: 800px) { .detail { grid-template-columns: 1fr 1fr; gap: 36px; } }
</style>
