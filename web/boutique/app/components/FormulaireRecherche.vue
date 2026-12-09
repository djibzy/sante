<script setup lang="ts">
import type { Suggestions } from '~/types/catalogue'

const props = defineProps<{ valeur?: string }>()
const texte = ref(props.valeur ?? '')
// Le formulaire paraît dans l'en-tête et dans le menu : chacun son identifiant.
const id = useId()
const idListe = `${id}-suggestions`
const adresse = useAdresseImage()
const { appeler } = useApiBoutique()
const { requete } = useApercu()
const route = useRoute()

// Suggestions dès la deuxième lettre : articles (photo et prix) et rayons. Une pause de 250 ms
// après la frappe évite un appel par lettre sur un réseau lent ; une réponse arrivée après une
// autre plus récente est ignorée. Hors ligne, le formulaire marche comme avant.
const suggestions = ref<Suggestions | null>(null)
const ouvert = ref(false)
const actif = ref(-1)
let minuterie: ReturnType<typeof setTimeout> | undefined
let dernier = 0
const liens = computed(() => [
  ...(suggestions.value?.rayons ?? []).map(r => ({ cle: `r-${r.slug}`, chemin: `/rayons/${r.slug}` })),
  ...(suggestions.value?.produits ?? []).map(p => ({ cle: `p-${p.slug}`, chemin: `/produits/${p.slug}` })),
])

watch(texte, (valeur) => {
  clearTimeout(minuterie)
  const q = valeur.trim()
  if (q.length < 2) {
    suggestions.value = null
    return
  }
  minuterie = setTimeout(async () => {
    const numero = ++dernier
    try {
      const reponse = await appeler<Suggestions>('/api/v1/suggestions', { query: { q, ...requete.value } })
      if (numero !== dernier) return
      suggestions.value = reponse
      actif.value = -1
      ouvert.value = true
    } catch {
      if (numero === dernier) suggestions.value = null
    }
  }, 250)
})
watch(() => route.fullPath, () => { ouvert.value = false })
onBeforeUnmount(() => clearTimeout(minuterie))

const visible = computed(() => ouvert.value && !!suggestions.value && texte.value.trim().length >= 2)

function chercher() {
  const q = texte.value.trim()
  ouvert.value = false
  if (actif.value >= 0 && liens.value[actif.value]) {
    navigateTo(liens.value[actif.value]!.chemin)
    return
  }
  if (q) navigateTo({ path: '/recherche', query: { q } })
}
function clavier(e: KeyboardEvent) {
  if (!visible.value) return
  const n = liens.value.length
  if (e.key === 'ArrowDown' && n) {
    e.preventDefault()
    actif.value = (actif.value + 1) % n
  } else if (e.key === 'ArrowUp' && n) {
    e.preventDefault()
    actif.value = actif.value <= 0 ? n - 1 : actif.value - 1
  } else if (e.key === 'Escape') {
    ouvert.value = false
  }
}
// Laisse le temps au clic sur une suggestion d'aboutir avant de fermer la liste.
function quitter() {
  setTimeout(() => { ouvert.value = false }, 150)
}
const indice = (cle: string) => liens.value.findIndex(l => l.cle === cle)
</script>

<template>
  <form class="recherche" role="search" @submit.prevent="chercher">
    <label :for="id" class="visuellement-cache">Rechercher un produit</label>
    <span class="champ-recherche">
      <svg class="loupe" width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></svg>
      <input
        :id="id" v-model="texte" type="search" placeholder="Blouse, tunique, sage-femme…" maxlength="100" autocomplete="off"
        role="combobox" aria-autocomplete="list" :aria-expanded="visible" :aria-controls="idListe"
        :aria-activedescendant="actif >= 0 && liens[actif] ? `${id}-${liens[actif]!.cle}` : undefined"
        @keydown="clavier" @focus="suggestions && (ouvert = true)" @blur="quitter"
      >
      <div v-if="visible && suggestions" :id="idListe" class="suggestions" role="listbox" aria-label="Suggestions">
        <NuxtLink
          v-for="r in suggestions.rayons" :id="`${id}-r-${r.slug}`" :key="r.slug" :to="`/rayons/${r.slug}`"
          role="option" :aria-selected="actif === indice(`r-${r.slug}`)" class="rayon" :class="{ actif: actif === indice(`r-${r.slug}`) }"
        >
          Rayon : <strong>{{ r.nom }}</strong>
        </NuxtLink>
        <NuxtLink
          v-for="p in suggestions.produits" :id="`${id}-p-${p.slug}`" :key="p.slug" :to="`/produits/${p.slug}`"
          role="option" :aria-selected="actif === indice(`p-${p.slug}`)" class="produit" :class="{ actif: actif === indice(`p-${p.slug}`) }"
        >
          <span class="vignette">
            <img v-if="p.image" :src="adresse(p.image.url)" alt="" loading="lazy">
            <ChartePictogramme v-else :type="p.rayon_slug" :taille="36" :teinte="p.couleurs[0]?.hex" />
          </span>
          <span class="nom">{{ p.nom }}<small>{{ p.rayon_nom }}</small></span>
          <span class="prix">{{ p.prix_public !== null ? formaterFcfa(p.prix_public) : 'Sur demande' }}</span>
        </NuxtLink>
        <p v-if="!suggestions.produits.length && !suggestions.rayons.length" class="rien">
          Rien ne correspond. Essayez un autre mot, ou écrivez-nous sur WhatsApp.
        </p>
        <NuxtLink v-else-if="suggestions.total > suggestions.produits.length" :to="{ path: '/recherche', query: { q: texte.trim() } }" class="tout">
          Voir les {{ suggestions.total }} résultats
        </NuxtLink>
      </div>
    </span>
    <button type="submit" class="bouton bouton-sourire">Rechercher</button>
  </form>
</template>

<style scoped>
.recherche { display: flex; gap: 8px; max-width: 560px; }
.recherche .bouton { flex-shrink: 0; padding: 0 1.1em; }
.champ-recherche { position: relative; flex: 1; min-width: 0; display: flex; }
.loupe { position: absolute; left: 14px; top: 50%; transform: translateY(-50%); fill: none; stroke: var(--texte-doux); stroke-width: 2.2; stroke-linecap: round; pointer-events: none; }
.recherche input {
  flex: 1; min-width: 0; min-height: 46px; padding: 0 1em 0 2.6em; border: 1.5px solid var(--bordure);
  border-radius: 999px; font: inherit; background: var(--fond-doux);
}
.recherche input:focus { outline: 3px solid var(--primaire-clair); border-color: var(--primaire); background: var(--surface); }
.suggestions {
  position: absolute; top: calc(100% + 6px); left: 0; right: 0; z-index: 35; display: grid; padding: 6px;
  background: var(--surface); border: 1px solid var(--bordure); border-radius: 14px; box-shadow: 0 12px 30px rgb(0 0 0 / 14%);
  max-height: 70vh; overflow-y: auto;
}
.suggestions a { display: grid; align-items: center; gap: 10px; padding: 8px 10px; border-radius: 10px; color: var(--texte); text-decoration: none; }
.suggestions a:hover, .suggestions a.actif { background: var(--fond-doux); }
.suggestions .rayon { display: block; font-size: 0.92rem; color: var(--texte-doux); }
.produit { grid-template-columns: 44px minmax(0, 1fr) auto; }
.vignette { width: 44px; height: 44px; border-radius: 8px; overflow: hidden; background: var(--fond-doux); display: grid; place-items: center; }
.vignette img { width: 100%; height: 100%; object-fit: cover; }
.nom { display: grid; font-weight: 650; line-height: 1.25; min-width: 0; }
.nom small { font-weight: 400; color: var(--texte-doux); }
.prix { font-weight: 700; font-size: 0.9rem; white-space: nowrap; }
.tout { justify-content: center; font-weight: 700; color: var(--primaire) !important; }
.rien { margin: 0; padding: 10px; color: var(--texte-doux); font-size: 0.92rem; }
/* Téléphone : la loupe du champ suffit, la touche « Entrée » du clavier lance la recherche. */
@media (max-width: 600px) {
  .recherche .bouton { display: none; }
}
</style>
