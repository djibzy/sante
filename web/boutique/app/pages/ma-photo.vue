<script setup lang="ts">
import type { PageProduits } from '~/types/catalogue'
import type { PieceHabillee } from '~/utils/formes'
import type { Repere } from '~/utils/photos'
import type { ClePiece } from '~/utils/rubriques'

// « Trouver une tenue en photo » : la photo d'une personne habillée, un repère sur chaque pièce ;
// la boutique répond par ses articles de même forme et de même couleur, avec leur prix. Une pièce
// absente se commande. Tout est calculé sur l'appareil : la photo ne part qu'avec une demande.
useSeoMeta({
  title: 'Trouver une tenue en photo',
  description: "Une tenue médicale vous plaît sur quelqu'un ? Montrez-nous la photo : nous trouvons les pièces de la boutique, avec leur prix, ou vous la commandez.",
})
const { data: page } = await useBoutiqueFetch<PageProduits>('/api/v1/produits', { query: { univers: 'tenues', par_page: 60 } })

interface Piece { active: boolean, forme: string, repere: Repere, hex: string | null }
const pieces = reactive(Object.fromEntries(RUBRIQUES.map(r => [r.cle, {
  active: ['haut', 'bas', 'chaussures'].includes(r.cle), forme: r.formes[0]!, repere: { x: 0.5, y: 0.5 }, hex: null,
}])) as unknown as Record<ClePiece, Piece>)
const COURTS: Record<ClePiece, string> = { haut: 'Haut', bas: 'Pantalon', dessus: 'Blouse, gilet', chaussures: 'Chaussures', calot: 'Calot' }

const fichier = shallowRef<Blob | null>(null)
const photo = shallowRef<HTMLCanvasElement | null>(null)
const adresse = ref('')
const erreur = ref('')
const lecture = ref(false)
async function choisir(evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  const nouveau = champ.files?.[0]
  champ.value = '' // la même photo peut être reprise
  if (!nouveau) return
  erreur.value = ''
  lecture.value = true
  try {
    const toile = await ouvrirPhoto(nouveau)
    const reperes = reperesParDefaut(toile)
    for (const r of RUBRIQUES) pieces[r.cle].repere = reperes[r.cle]
    adresse.value = toile.toDataURL('image/jpeg', 0.85)
    photo.value = toile
    fichier.value = nouveau
    await Promise.all(RUBRIQUES.map(r => lire(r.cle)))
  } catch (e) {
    erreur.value = e instanceof Error ? e.message : 'Cette photo ne peut pas être lue.'
  } finally {
    lecture.value = false
  }
}
async function lire(cle: ClePiece) {
  if (photo.value) pieces[cle].hex = await couleurAuRepere(photo.value, pieces[cle].repere)
}

// Déplacer un repère : au doigt, à la souris ou avec les flèches du clavier.
const cadre = ref<HTMLElement | null>(null)
const tenu = ref<ClePiece | null>(null)
const borner = (v: number) => Math.max(0.01, Math.min(0.99, v))
function saisir(cle: ClePiece, e: PointerEvent) {
  tenu.value = cle
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
}
function deplacer(cle: ClePiece, e: PointerEvent) {
  if (tenu.value !== cle || !cadre.value) return
  const boite = cadre.value.getBoundingClientRect()
  pieces[cle].repere = { x: borner((e.clientX - boite.left) / boite.width), y: borner((e.clientY - boite.top) / boite.height) }
}
function lacher(cle: ClePiece) {
  if (tenu.value !== cle) return
  tenu.value = null
  void lire(cle)
}
const FLECHES: Record<string, [number, number]> = { ArrowLeft: [-0.02, 0], ArrowRight: [0.02, 0], ArrowUp: [0, -0.02], ArrowDown: [0, 0.02] }
function auClavier(cle: ClePiece, e: KeyboardEvent) {
  const pas = FLECHES[e.key]
  if (!pas) return
  e.preventDefault()
  const { x, y } = pieces[cle].repere
  pieces[cle].repere = { x: borner(x + pas[0]), y: borner(y + pas[1]) }
  void lire(cle)
}

const actives = computed(() => RUBRIQUES.filter(r => pieces[r.cle].active && pieces[r.cle].hex))
const trouvees = computed(() => actives.value.map((r) => {
  const p = pieces[r.cle]
  const articles = articlesProches(page.value?.elements ?? [], [p.forme], p.hex!)
  return { ...r, piece: p, articles, premier: articles[0] ?? null }
}))
const absentes = computed(() => trouvees.value.filter(t => !t.premier))
const presentes = computed(() => trouvees.value.filter(t => t.premier))
const total = computed(() => presentes.value.reduce((s, t) => s + (t.premier!.produit.prix_public ?? 0), 0))
const habits = computed(() => Object.fromEntries(trouvees.value.map(t => [t.cle, {
  forme: t.piece.forme, hex: t.premier?.couleur.hex ?? t.piece.hex!, couleur: t.premier?.couleur.nom ?? null,
} satisfies PieceHabillee])))
const description = computed(() => `Mannequin vêtu comme sur votre photo : ${trouvees.value.map(t => (NOMS_FORMES[t.piece.forme] ?? '').toLowerCase()).join(', ')}`)
const essayer = computed(() => ({
  path: '/composer',
  query: Object.fromEntries(presentes.value.flatMap(t => [[t.cle, t.premier!.produit.slug], [`${t.cle}_couleur`, t.premier!.couleur.nom]])),
}))
const conclusion = computed(() => {
  if (!trouvees.value.length) return ''
  if (!absentes.value.length) return 'Toute la tenue est en boutique'
  return presentes.value.length ? `${presentes.value.length} pièce${presentes.value.length > 1 ? 's' : ''} sur ${trouvees.value.length} en boutique` : "Cette tenue n'est pas en boutique"
})
const proposition = computed(() => {
  const voulues = absentes.value.length ? absentes.value : trouvees.value
  return `Je voudrais : ${voulues.map(t => (NOMS_FORMES[t.piece.forme] ?? '').toLowerCase()).join(', ')}, comme sur ma photo.`
})
const photosJointes = computed(() => (fichier.value ? [fichier.value] : []))
</script>

<template>
  <section class="conteneur ma-photo">
    <header class="intro">
      <h1>Trouver une tenue en photo</h1>
      <p>Une tenue vous plaît sur quelqu'un ? Montrez-nous la photo. Si nous l'avons, vous voyez le prix tout de suite. Sinon, vous la commandez.</p>
    </header>

    <div v-if="!photo" class="depart carte">
      <label class="bouton">
        <input type="file" accept="image/*" class="visuellement-cache" @change="choisir">
        <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M4 8h3l2-3h6l2 3h3v11H4z" /><circle cx="12" cy="13" r="3.5" />
        </svg>
        {{ lecture ? 'Lecture de la photo…' : 'Choisir ou prendre une photo' }}
      </label>
      <p class="aide">Une personne debout, de face, bien éclairée : c'est le mieux. La photo reste sur votre appareil.</p>
      <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
      <p class="aide">Vous avez plutôt la photo d'un vêtement seul ? <NuxtLink to="/composer">Habillez le mannequin avec vos photos</NuxtLink>.</p>
    </div>

    <div v-else class="colonnes">
      <div class="gauche">
        <div ref="cadre" class="cadre" :style="{ aspectRatio: `${photo.width} / ${photo.height}`, maxWidth: `calc(68vh * ${photo.width / photo.height})` }">
          <img :src="adresse" alt="Votre photo">
          <button
            v-for="r in RUBRIQUES.filter(r => pieces[r.cle].active)" :key="r.cle" type="button" class="repere" :class="{ tenu: tenu === r.cle }"
            :style="{ left: `${pieces[r.cle].repere.x * 100}%`, top: `${pieces[r.cle].repere.y * 100}%` }"
            :aria-label="`Repère ${COURTS[r.cle]} : le déplacer avec les flèches`"
            @pointerdown="saisir(r.cle, $event)" @pointermove="deplacer(r.cle, $event)" @pointerup="lacher(r.cle)" @pointercancel="lacher(r.cle)" @keydown="auClavier(r.cle, $event)"
          >
            <span class="rond" :style="{ background: pieces[r.cle].hex ?? 'transparent' }" />
            <span class="mot">{{ COURTS[r.cle] }}</span>
          </button>
        </div>
        <p class="aide">Faites glisser chaque rond sur la bonne pièce : il prend la couleur du tissu.</p>
        <label class="bouton bouton-secondaire">
          <input type="file" accept="image/*" class="visuellement-cache" @change="choisir">
          {{ lecture ? 'Lecture de la photo…' : 'Une autre photo' }}
        </label>
        <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
      </div>

      <div class="droite">
        <fieldset class="carte choix">
          <legend>Que porte la personne ?</legend>
          <div v-for="r in RUBRIQUES" :key="r.cle" class="ligne-choix">
            <label class="case"><input v-model="pieces[r.cle].active" type="checkbox"> {{ COURTS[r.cle] }}</label>
            <select v-if="pieces[r.cle].active && r.formes.length > 1" v-model="pieces[r.cle].forme" :aria-label="`Modèle : ${COURTS[r.cle]}`">
              <option v-for="f in r.formes" :key="f" :value="f">{{ NOMS_FORMES[f] }}</option>
            </select>
          </div>
        </fieldset>

        <section v-if="trouvees.length" class="carte resultat" aria-labelledby="titre-resultat">
          <h2 id="titre-resultat" aria-live="polite">{{ conclusion }}</h2>
          <div class="corps">
            <div class="modele">
              <div class="vue"><Mannequin v-bind="habits" :libelle="description" /></div>
              <ChoixGenre />
            </div>
            <ul>
              <li v-for="t in trouvees" :key="t.cle">
                <template v-if="t.premier">
                  <NuxtLink :to="{ path: `/produits/${t.premier.produit.slug}`, query: { couleur: t.premier.couleur.nom } }">{{ t.premier.produit.nom }}</NuxtLink>
                  <strong v-if="t.premier.produit.prix_public">{{ formaterFcfa(t.premier.produit.prix_public) }}</strong>
                  <span class="aide"><span class="point" :style="{ background: t.premier.couleur.hex }" aria-hidden="true" /> {{ t.premier.couleur.nom }}, {{ t.premier.distance <= MEME_COULEUR ? 'même couleur' : 'couleur proche' }}</span>
                  <span v-if="t.articles.length > 1" class="aide">
                    Aussi :
                    <template v-for="(a, i) in t.articles.slice(1)" :key="a.produit.slug">{{ i ? ', ' : '' }}<NuxtLink :to="{ path: `/produits/${a.produit.slug}`, query: { couleur: a.couleur.nom } }">{{ a.produit.nom }}</NuxtLink></template>
                  </span>
                </template>
                <template v-else>
                  <span>{{ NOMS_FORMES[t.piece.forme] }}</span>
                  <span class="aide"><span class="point" :style="{ background: t.piece.hex! }" aria-hidden="true" /> Pas en boutique dans cette couleur : à commander ci-dessous</span>
                </template>
              </li>
            </ul>
          </div>
          <template v-if="presentes.length">
            <p class="total">Total en boutique : <strong>{{ formaterFcfa(total) }}</strong></p>
            <NuxtLink :to="essayer" class="bouton bouton-large">Choisir les tailles et commander</NuxtLink>
          </template>
          <p class="aide">Nous comparons la forme que vous indiquez et la couleur de la photo. La lumière peut changer une couleur : vérifiez sur la fiche.</p>
        </section>

        <DemandeTenue :photos="photosJointes" :proposition="proposition" />
      </div>
    </div>
  </section>
</template>

<style scoped>
.ma-photo { padding-top: 20px; }
.intro h1 { margin: 0 0 4px; }
.intro p { margin: 0 0 16px; color: var(--texte-doux); max-width: 640px; }
.depart { padding: 28px 20px; display: grid; gap: 14px; justify-items: center; text-align: center; background: var(--fond-doux); }
.depart p { margin: 0; max-width: 460px; }
.bouton { position: relative; gap: 10px; cursor: pointer; }
.bouton:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
.colonnes { display: grid; gap: 18px; }
.gauche { display: grid; gap: 10px; align-content: start; justify-items: center; }
.gauche p { margin: 0; text-align: center; }
.cadre { position: relative; width: 100%; border-radius: var(--rayon); }
.cadre img { width: 100%; height: 100%; display: block; border-radius: inherit; user-select: none; }
.repere {
  position: absolute; display: grid; place-items: center; width: 48px; height: 48px; margin: -24px 0 0 -24px; padding: 0; border: 0;
  background: none; cursor: grab; touch-action: none; font: inherit;
}
.repere.tenu { cursor: grabbing; z-index: 2; }
.repere .rond { width: 30px; height: 30px; border: 3px solid #fff; border-radius: 50%; box-shadow: 0 0 0 1.5px #17153a, 0 2px 8px rgba(23, 21, 58, 0.45); }
.repere .mot { position: absolute; left: 44px; padding: 2px 9px; border-radius: 999px; background: #17153a; color: #fff; font-size: 0.78rem; font-weight: 650; white-space: nowrap; pointer-events: none; }
.repere:focus-visible { outline: 3px solid var(--accent); border-radius: 50%; }
.droite { display: grid; gap: 14px; align-content: start; min-width: 0; }
.choix { margin: 0; padding: 14px 16px; border: 1px solid var(--bordure); display: grid; gap: 4px; min-width: 0; }
.choix legend { float: left; width: 100%; padding: 0; margin-bottom: 4px; font-weight: 750; font-size: 1.05rem; }
.ligne-choix { display: flex; align-items: center; justify-content: space-between; gap: 10px; min-height: 46px; }
.case { display: inline-flex; align-items: center; gap: 10px; min-height: 44px; cursor: pointer; }
.case input { width: 22px; height: 22px; margin: 0; accent-color: var(--primaire); }
.ligne-choix select { min-height: 42px; padding: 0 10px; border: 1.5px solid var(--bordure); border-radius: 10px; background: var(--surface); color: inherit; font: inherit; }
.resultat { padding: 16px; display: grid; gap: 12px; }
.resultat h2, .resultat > p { margin: 0; }
.resultat .corps { display: grid; grid-template-columns: minmax(150px, 200px) minmax(0, 1fr); gap: 14px; }
.modele { display: grid; gap: 8px; justify-items: center; align-content: start; }
.vue { width: 100%; aspect-ratio: 1 / 2; border-radius: 12px; overflow: hidden; }
.resultat ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; align-content: start; }
.resultat li { display: grid; gap: 2px; }
.point { display: inline-block; width: 13px; height: 13px; border-radius: 50%; vertical-align: -2px; box-shadow: inset 0 0 0 1px rgba(23, 21, 58, 0.25); }
.total { font-size: 1.05rem; }
@media (min-width: 900px) {
  .colonnes { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); align-items: start; }
  .gauche { position: sticky; top: 150px; }
}
</style>
