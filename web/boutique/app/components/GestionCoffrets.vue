<script setup lang="ts">
import type { PageProduits, ProduitResume } from '~/types/catalogue'
import type { Coffret, CoffretEcrit } from '~/utils/cadeaux'

const { appeler } = useApiBoutique()
const BASE = '/api/v1/admin/coffrets'
const ecrits = ref<CoffretEcrit[]>([])
const articles = ref<ProduitResume[]>([]) // ce qui s'offre sans connaître la taille, comme sur la page Offrir
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
type Saisie = Omit<CoffretEcrit, 'id'>
const vierge = (): Saisie => ({ cle: null, nom: '', texte: '', teinte: 'peche', articles: ['', ''], position: 0, est_visible: true })
const saisie = reactive(vierge())
const corrige = ref<string | null>(null)
const ouvert = ref(false)
const TEINTES = [{ code: 'peche', nom: 'Pêche' }, { code: 'menthe', nom: 'Menthe' }, { code: 'rose', nom: 'Rose' }, { code: 'lilas', nom: 'Lilas' }]

interface Ligne { site: Coffret | null, ecrit: CoffretEcrit | null }
const lignes = computed<Ligne[]>(() => [
  ...COFFRETS.map(c => ({ site: c, ecrit: ecrits.value.find(e => e.cle === c.cle) ?? null })),
  ...ecrits.value.filter(e => !e.cle).map(e => ({ site: null, ecrit: e })),
])
const nomDe = (slug: string) => articles.value.find(a => a.slug === slug)?.nom ?? slug
const absents = (liste: string[]) => (articles.value.length ? liste.filter(s => !articles.value.some(a => a.slug === s)) : [])
const prix = (liste: string[]) => liste.reduce((t, s) => t + (articles.value.find(a => a.slug === s)?.prix_public ?? 0), 0)

async function charger() {
  try {
    ecrits.value = await appeler<CoffretEcrit[]>(BASE)
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
onMounted(async () => {
  await charger()
  try {
    const pages = await Promise.all(['accessoires', 'tenues-de-bloc', 'materiel-medical'].map(rayon =>
      appeler<PageProduits>('/api/v1/produits', { query: { rayon, par_page: 60 } })))
    articles.value = pages.flatMap(p => p.elements).filter(estOffrable)
  } catch (e) {
    erreur.value = messageErreur(e)
  }
})
async function executer(action: () => Promise<unknown>, fait: string) {
  envoi.value = true
  erreur.value = ''
  message.value = ''
  try {
    await action()
    await charger()
    message.value = fait
    ouvert.value = false
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
async function ouvrir(ligne: Ligne | null) {
  const depart = ligne?.ecrit ?? ligne?.site
  corrige.value = ligne?.ecrit?.id ?? null
  Object.assign(saisie, vierge(), depart
    ? { cle: depart.cle, nom: depart.nom, texte: depart.texte, teinte: depart.teinte, articles: [...depart.articles], position: ligne?.ecrit?.position ?? 0 }
    : {})
  ouvert.value = true
  await nextTick()
  document.getElementById('nom-coffret')?.focus()
}
const corpsDe = (s: Saisie) => ({ ...s, articles: s.articles.filter(Boolean) })
const enregistrer = () => executer(() => corrige.value
  ? appeler(`${BASE}/${corrige.value}`, { method: 'PUT', body: corpsDe(saisie) })
  : appeler(BASE, { method: 'POST', body: corpsDe(saisie) }), 'Coffret enregistré : il est sur la page Offrir.')
function cacher({ site, ecrit }: Ligne) {
  const { cle, nom, texte, teinte, articles: liste } = ecrit ?? site!
  const corps = { cle, nom, texte, teinte, articles: liste, position: ecrit?.position ?? 0, est_visible: false }
  return executer(() => ecrit ? appeler(`${BASE}/${ecrit.id}`, { method: 'PUT', body: corps }) : appeler(BASE, { method: 'POST', body: corps }), 'Coffret caché.')
}
const retirer = (e: CoffretEcrit) => executer(() => appeler(`${BASE}/${e.id}`, { method: 'DELETE' }), e.cle ? 'Le coffret du site est revenu.' : 'Coffret retiré.')
</script>

<template>
  <div>
    <p class="aide">Un coffret réunit de 2 à 6 articles sans taille à deviner. Son prix est la somme de leurs prix ; il disparaît tout seul du site si l'un d'eux n'est plus en vente.</p>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <p v-if="message" class="alerte alerte-succes" role="status">{{ message }}</p>
    <button v-if="!ouvert" type="button" class="bouton" @click="ouvrir(null)">Composer un coffret</button>
    <form v-else class="carte edition" @submit.prevent="enregistrer">
      <h2>{{ saisie.cle || corrige ? 'Corriger le coffret' : 'Nouveau coffret' }}</h2>
      <div class="champ"><label for="nom-coffret">Nom</label><input id="nom-coffret" v-model="saisie.nom" required minlength="2" maxlength="80" placeholder="La première garde"></div>
      <div class="champ"><label for="texte-coffret">Une phrase pour le présenter</label><input id="texte-coffret" v-model="saisie.texte" required minlength="2" maxlength="200"></div>
      <div class="articles" role="group" aria-label="Articles du coffret">
        <div v-for="(_, i) in saisie.articles" :key="i" class="article">
          <select v-model="saisie.articles[i]" :aria-label="`Article ${i + 1}`" :required="i < 2">
            <option value="">Choisir un article…</option>
            <option v-if="saisie.articles[i] && !articles.some(a => a.slug === saisie.articles[i])" :value="saisie.articles[i]">{{ saisie.articles[i] }} (absent du catalogue)</option>
            <option v-for="a in articles" :key="a.slug" :value="a.slug">{{ a.nom }}, {{ formaterFcfa(a.prix_public ?? 0) }}</option>
          </select>
          <button v-if="saisie.articles.length > 2" type="button" class="bouton bouton-discret" :aria-label="`Retirer l'article ${i + 1}`" @click="saisie.articles.splice(i, 1)">Retirer</button>
        </div>
      </div>
      <button v-if="saisie.articles.length < 6" type="button" class="bouton bouton-secondaire" @click="saisie.articles.push('')">Ajouter un article</button>
      <div class="champ"><label for="teinte-coffret">Couleur du fond</label><select id="teinte-coffret" v-model="saisie.teinte"><option v-for="t in TEINTES" :key="t.code" :value="t.code">{{ t.nom }}</option></select></div>
      <p class="aide">Prix du coffret : {{ formaterFcfa(prix(saisie.articles)) }}</p>
      <div class="gestes">
        <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
        <button type="button" class="bouton bouton-discret" @click="ouvert = false">Abandonner</button>
      </div>
    </form>
    <ul class="liste">
      <li v-for="l in lignes" :key="l.site?.cle ?? l.ecrit!.id" class="carte element" :class="{ cachee: l.ecrit && !l.ecrit.est_visible }">
        <div class="quoi">
          <strong>{{ (l.ecrit ?? l.site!).nom }}</strong>
          <span class="extrait">{{ (l.ecrit ?? l.site!).articles.map(nomDe).join(', ') }} : {{ formaterFcfa(prix((l.ecrit ?? l.site!).articles)) }}</span>
          <span v-if="absents((l.ecrit ?? l.site!).articles).length" class="pastille pastille-danger">Absent du site : un article n'est plus en vente</span>
          <span v-if="l.ecrit" class="pastille" :class="{ 'pastille-attente': !l.ecrit.est_visible }">{{ !l.ecrit.est_visible ? 'Caché' : l.site ? 'Corrigé par vous' : 'Ajouté par vous' }}</span>
        </div>
        <div class="gestes">
          <button type="button" class="bouton bouton-secondaire" :aria-label="`Corriger ${(l.ecrit ?? l.site!).nom}`" @click="ouvrir(l)">Corriger</button>
          <button v-if="l.ecrit" type="button" class="bouton bouton-discret" :disabled="envoi" :aria-label="`${l.site ? 'Remettre le coffret du site' : 'Retirer'} : ${l.ecrit.nom}`" @click="retirer(l.ecrit)">{{ l.site ? 'Coffret du site' : 'Retirer' }}</button>
          <button v-if="!l.ecrit || l.ecrit.est_visible" type="button" class="bouton bouton-discret" :disabled="envoi" :aria-label="`Cacher ${(l.ecrit ?? l.site!).nom}`" @click="cacher(l)">Cacher</button>
        </div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.liste { list-style: none; margin: 12px 0; padding: 0; display: grid; gap: 8px; }
.element { padding: 12px 16px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px 16px; }
.quoi { flex: 1 1 260px; min-width: 0; display: grid; gap: 2px; justify-items: start; }
.quoi .extrait { color: var(--texte-doux); font-size: 0.92rem; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.gestes { display: flex; flex-wrap: wrap; gap: 6px; }
.cachee .quoi strong { color: var(--texte-doux); }
.edition { padding: 16px; display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; margin: 16px 0; max-width: 760px; }
.edition h2 { margin: 0; font-size: 1.1rem; }
.edition .champ { margin: 0; }
.articles { display: grid; gap: 8px; }
.article { display: flex; gap: 8px; }
.article select { flex: 1; min-width: 0; min-height: 44px; padding: 0 8px; border: 1.5px solid var(--bordure); border-radius: 10px; font: inherit; background: var(--surface); }
</style>
