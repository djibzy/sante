<script setup lang="ts">
import type { PageProduits } from '~/types/catalogue'

// Haut de l'accueil : le visiteur écrit son nom et le voit brodé, puis part vers une vraie tenue du
// catalogue, dans la couleur choisie. Sans blouse ni tunique brodable, le bouton mène au rayon.
type Forme = 'blouse' | 'tunique'
interface Choix { nom: string, hex: string, slug: string }

const COULEURS_MAX = 6
/** Une pastille par couleur (hors wax), avec la tenue qui convient au plus de métiers dans cette couleur. */
function choixDe(page: PageProduits): Choix[] {
  const vus = new Map<string, Choix>()
  for (const p of [...page.elements].sort((a, b) => b.metiers.length - a.metiers.length)) {
    if (!p.personnalisable || !p.vendable_en_ligne) continue
    for (const c of p.couleurs) {
      if (c.hex && HEXA.test(c.hex) && !c.nom.toLowerCase().startsWith('wax') && !vus.has(c.nom)) {
        vus.set(c.nom, { nom: c.nom, hex: c.hex, slug: p.slug })
      }
    }
  }
  return [...vus.values()].slice(0, COULEURS_MAX)
}
const [{ data: blouses }, { data: tuniques }] = await Promise.all([
  useBoutiqueFetch<PageProduits>('/api/v1/produits', { query: { rayon: 'blouses-medicales', par_page: 24 } }),
  useBoutiqueFetch<PageProduits>('/api/v1/produits', { query: { rayon: 'tuniques', par_page: 24 } }),
])
const parForme = computed(() => ({
  blouse: blouses.value ? choixDe(blouses.value) : [],
  tunique: tuniques.value ? choixDe(tuniques.value) : [],
}))
const FORMES_PROPOSEES = [{ code: 'blouse', nom: 'Blouse' }, { code: 'tunique', nom: 'Tunique' }] as const
const formes = computed(() => FORMES_PROPOSEES.filter(f => parForme.value[f.code].length))

const forme = ref<Forme>(formes.value[0]?.code ?? 'blouse')
const nomCouleur = ref('')
const couleurs = computed(() => parForme.value[forme.value])
// La couleur choisie reste d'une tenue à l'autre si elle existe dans les deux.
const choisie = computed(() => couleurs.value.find(c => c.nom === nomCouleur.value) ?? couleurs.value[0] ?? null)
const lien = computed(() => choisie.value
  ? { path: `/produits/${choisie.value.slug}`, query: { couleur: choisie.value.nom } }
  : '/tenues-medicales')

// La blouse se porte ouverte, sur un haut assorti aux couleurs de Bibou.
const habits = computed(() => {
  const piece = { forme: forme.value, hex: choisie.value?.hex ?? '#ffffff' }
  return forme.value === 'blouse' ? { dessus: piece, haut: { forme: 'tunique', hex: '#1f3fa8' } } : { haut: piece }
})

const { ecrit, restaurer, retenir } = useNomBrode()
// Tant que rien n'est écrit, un exemple montre la broderie ; il n'est jamais repris dans la commande.
const vide = computed(() => !ecrit.value.nom.trim() && !ecrit.value.fonction.trim())
const nom = computed(() => (vide.value ? 'Aminata Traoré' : ecrit.value.nom.trim()))
const fonction = computed(() => (vide.value ? 'Sage-femme' : ecrit.value.fonction.trim()))
onMounted(() => {
  if (vide.value) restaurer()
  watch(ecrit, retenir, { deep: true })
})
</script>

<template>
  <section class="atelier" aria-labelledby="titre-atelier">
    <div class="reglages">
      <h1 id="titre-atelier">Écrivez votre nom, nous le brodons</h1>
      <p class="intro">Voyez votre tenue avant de la commander. Elle est cousue et brodée à Bamako.</p>
      <div class="champs">
        <div>
          <label for="atelier-nom">Votre nom</label>
          <input id="atelier-nom" v-model="ecrit.nom" type="text" :maxlength="SIGNES_PAR_LIGNE" autocomplete="name" placeholder="Aminata Traoré">
        </div>
        <div>
          <label for="atelier-fonction">Votre fonction</label>
          <input id="atelier-fonction" v-model="ecrit.fonction" type="text" :maxlength="SIGNES_PAR_LIGNE" autocomplete="organization-title" placeholder="Sage-femme">
        </div>
      </div>
      <div v-if="choisie" class="options">
        <div v-if="formes.length > 1" role="group" aria-label="Tenue">
          <p class="etiquette" aria-hidden="true">Tenue</p>
          <div class="rang">
            <button
              v-for="f in formes" :key="f.code" type="button" class="forme" :class="{ actif: forme === f.code }"
              :aria-pressed="forme === f.code" @click="forme = f.code"
            >{{ f.nom }}</button>
          </div>
        </div>
        <div role="group" aria-label="Couleur">
          <p class="etiquette">Couleur : {{ choisie.nom }}</p>
          <div class="rang">
            <button
              v-for="c in couleurs" :key="c.nom" type="button" class="pastille" :class="{ actif: c.nom === choisie.nom }"
              :style="{ background: c.hex }" :aria-label="c.nom" :aria-pressed="c.nom === choisie.nom" @click="nomCouleur = c.nom"
            />
          </div>
        </div>
      </div>
      <div class="appels">
        <NuxtLink :to="lien" class="bouton bouton-sourire">Choisir ma taille</NuxtLink>
        <NuxtLink to="/tenues-medicales" class="bouton bouton-ligne">Voir toutes les tenues</NuxtLink>
      </div>
    </div>
    <div class="vue">
      <Mannequin
        v-bind="habits" :nom="[nom, fonction].filter(Boolean).join(', ')" cadrage="broderie"
        :libelle="`${forme === 'tunique' ? 'Tunique' : 'Blouse'} brodée : ${[nom, fonction].filter(Boolean).join(', ')}`"
      />
      <ChoixGenre class="genre" />
    </div>
  </section>
</template>

<style scoped>
.atelier { display: grid; background: var(--primaire); color: #fff; }
.vue { position: relative; order: -1; height: clamp(320px, 92vw, 440px); overflow: hidden; background: var(--accent); }
.vue .genre { position: absolute; z-index: 2; left: 12px; bottom: 12px; color: var(--texte); }
.reglages { padding: 26px 16px 34px; }
h1 { margin: 0; font-size: clamp(2rem, 4.2vw, 3.3rem); line-height: 1.06; text-wrap: balance; }
.intro { margin: 14px 0 22px; font-size: 1.08rem; }
.champs { display: grid; gap: 14px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 190px), 1fr)); }
.champs label, .etiquette { display: block; margin: 0 0 6px; font-weight: 700; }
.champs input {
  width: 100%; min-height: 52px; padding: 10px 16px; border: 0; border-radius: 14px;
  background: #fff; color: var(--texte); font: inherit; font-size: 1.1rem;
}
.champs input::placeholder { color: var(--argile); opacity: 1; }
.options { display: flex; flex-wrap: wrap; gap: 18px 32px; margin-top: 20px; }
.rang { display: flex; flex-wrap: wrap; gap: 8px; }
.forme { min-height: 46px; padding: 8px 20px; border: 2px solid #fff; border-radius: 999px; background: transparent; color: #fff; font: inherit; font-weight: 700; cursor: pointer; }
.forme.actif { background: #fff; color: var(--primaire); }
.pastille { width: 46px; height: 46px; padding: 0; border: 2px solid #fff; border-radius: 50%; cursor: pointer; }
.pastille.actif { border-color: var(--accent); box-shadow: 0 0 0 2px var(--accent); }
.appels { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 28px; }
.appels .bouton { min-height: 50px; }
.bouton-ligne { background: transparent; color: #fff; border: 1.5px solid #fff; }
.bouton-ligne:hover { background: rgba(255, 255, 255, 0.14); }
.atelier :focus-visible { outline: 3px solid var(--accent); outline-offset: 3px; }
@media (max-width: 520px) { .appels .bouton { flex: 1 0 100%; } }
@media (min-width: 820px) {
  .atelier { grid-template-columns: minmax(0, 1fr) minmax(0, 1.08fr); min-height: min(640px, 48vw); }
  .vue { order: 0; height: auto; }
  .vue > .mannequin { position: absolute; inset: 0; }
  .reglages { align-self: center; padding: 44px 44px 48px max(16px, calc((100vw - 1088px) / 2)); }
}
</style>
