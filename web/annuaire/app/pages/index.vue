<script setup lang="ts">
import type { Centre, PageCentres } from '~/types/annuaire'

// La recherche. Tout est dans l'adresse de la page : un résultat se partage et le bouton retour
// du téléphone fonctionne.
useSeoMeta({
  title: 'Trouver un centre de santé à Bamako',
  description: 'CSCom, CSRéf, hôpitaux, cliniques, cabinets et pharmacies de Bamako : téléphone, horaires et services, vérifiés par l\'équipe de Yasal Santé.',
})
const route = useRoute()
const config = useRuntimeConfig()
const guide = useGuideSymptomes()
const carteOuverte = useCarteOuverte()
const { appeler } = useApiAnnuaire()
const { referentiel, panne, nomType, nomCommune, nomService } = await useReferentiel()

const seul = (valeur: unknown) => (typeof valeur === 'string' ? valeur : '')
const filtres = computed(() => ({
  q: seul(route.query.q).slice(0, 100),
  service: seul(route.query.service),
  commune: seul(route.query.commune),
  type: seul(route.query.type),
  toujours_ouvert: route.query.toujours_ouvert === 'true' ? 'true' : '',
  nuit: route.query.nuit === 'true' ? 'true' : '',
  page: String(Math.max(1, Number(route.query.page) || 1)),
}))
const utiles = (f: Record<string, string>) => Object.fromEntries(Object.entries(f).filter(([cle, v]) => v && !(cle === 'page' && v === '1')))

const { data: resultat, error, status } = await useAsyncData(
  'centres',
  () => appeler<PageCentres>('/api/v1/centres', { query: utiles(filtres.value) }),
  { watch: [filtres] },
)

const texte = ref(filtres.value.q)
const commune = ref(filtres.value.commune)
watch(filtres, (f) => { texte.value = f.q; commune.value = f.commune })

// La carte est une autre façon de voir le même résultat : elle ne part pas à l'API.
const carte = computed(() => carteOuverte && route.query.vue === 'carte')

/** Un autre filtre ramène à la première page. */
const aller = (change: Record<string, string>) =>
  navigateTo({ path: '/', query: utiles({ vue: carte.value ? 'carte' : '', ...filtres.value, page: '1', ...change }), hash: '#resultats' })
const basculer = (cle: 'service' | 'type' | 'toujours_ouvert' | 'nuit', valeur: string) =>
  aller({ [cle]: filtres.value[cle] === valeur ? '' : valeur })

// « Près de moi » et la carte : le téléphone reçoit toute la liste et la trie lui-même. La position reste ici.
const { position, erreur: erreurPosition, recherche: positionCherchee, demander, oublier, distance, parDistance } = usePosition()
const PAR_PAGE = 20
const montres = ref(PAR_PAGE)
const { data: tous, error: erreurTous } = await useAsyncData(
  'centres-proches',
  async () => position.value || carte.value
    ? (await appeler<PageCentres>('/api/v1/centres', { query: { ...utiles({ ...filtres.value, page: '1' }), par_page: 500 } })).elements
    : [],
  { watch: [filtres, position, carte], server: false, default: () => [] as Centre[] },
)
watch(filtres, () => { montres.value = PAR_PAGE })
const proches = computed(() => (position.value ? parDistance(tous.value) : tous.value))
const sansPlace = computed(() => tous.value.filter(c => !lieuDe(c)).length)
const affiches = computed(() => (position.value ? proches.value.slice(0, montres.value) : resultat.value?.elements ?? []))

// Le besoin cherché est compté par son code, jamais par les mots tapés (voir compterPassage).
const { compterPassage } = usePassages()
const besoins = computed(() => [...new Set([
  filtres.value.service, ...(resultat.value?.besoins ?? []), filtres.value.nuit || resultat.value?.nuit ? 'nuit' : '',
].filter(Boolean))])
const nuit = computed(() => !!filtres.value.nuit || !!resultat.value?.nuit)
function compterBesoins() {
  if (!resultat.value || filtres.value.page !== '1') return
  const lieu = filtres.value.commune || resultat.value.commune || undefined
  for (const cle of besoins.value) compterPassage('besoin', cle, { commune: lieu, trouve: resultat.value.total > 0 })
}
onMounted(() => {
  compterPassage('page', 'annuaire')
  compterBesoins()
})
watch(resultat, compterBesoins)

const total = computed(() => resultat.value?.total ?? 0)
const pages = computed(() => Math.ceil(total.value / (resultat.value?.par_page ?? 20)))
const filtre = computed(() => Object.keys(utiles({ ...filtres.value, page: '1' })).length > 0)
const titre = computed(() => [
  total.value ? `${total.value} centre${total.value > 1 ? 's' : ''}` : 'Aucun centre trouvé',
  filtres.value.service && nomService(filtres.value.service),
  filtres.value.nuit && 'ouverts la nuit',
  filtres.value.commune && nomCommune(filtres.value.commune),
].filter(Boolean).join(', '))
const inscrire = computed(() => {
  const numero = String(config.public.whatsapp || '').replace(/\D/g, '')
  return numero ? `https://wa.me/${numero}?text=${encodeURIComponent('Bonjour Yasal Santé, je voudrais inscrire mon centre de santé dans l\'annuaire.')}` : ''
})
</script>

<template>
  <div>
    <section class="haut">
      <div class="conteneur">
        <h1>Trouver un centre de santé à Bamako</h1>
        <p>Téléphone, horaires et services, vérifiés par notre équipe.</p>
        <form class="cherche" role="search" @submit.prevent="aller({ q: texte.trim(), commune })">
          <label for="recherche" class="visuellement-cache">Que cherchez-vous ?</label>
          <input id="recherche" v-model="texte" type="search" enterkeyhint="search" maxlength="100" placeholder="Maternité, dentiste, quartier…">
          <label for="commune" class="visuellement-cache">Commune</label>
          <select id="commune" v-model="commune">
            <option value="">Toutes les communes</option>
            <option v-for="c in referentiel?.communes" :key="c.code" :value="c.code">{{ c.nom }}</option>
          </select>
          <button type="submit" class="bouton">Chercher</button>
        </form>
      </div>
      <RueEnseignes />
    </section>

    <div v-if="panne || error" class="conteneur bande">
      <p class="alerte alerte-erreur" role="alert">L'annuaire ne répond pas. Vérifiez votre connexion, puis rechargez la page.</p>
    </div>

    <section v-else-if="!referentiel?.total" class="conteneur bande">
      <h2>L'annuaire se remplit</h2>
      <p class="intro">Notre équipe appelle et visite les centres un par un. Les premiers paraîtront ici dès qu'ils seront vérifiés.</p>
      <a v-if="inscrire" :href="inscrire" class="bouton">Inscrire mon centre par WhatsApp</a>
    </section>

    <template v-else>
      <section class="bande sable">
        <div class="conteneur">
          <h2>De quoi avez-vous besoin ?</h2>
          <p v-if="guide.ouvert" class="vers-guide">Vous ne savez pas ? <NuxtLink to="/symptomes">Montrez où cela fait mal</NuxtLink>, le guide vous dit quel soin chercher.</p>
          <div class="besoins">
            <div v-for="s in referentiel.services" :key="s.code" class="besoin">
              <button type="button" class="choix" :aria-pressed="filtres.service === s.code" @click="basculer('service', s.code)">
                <PictoService :code="s.code" />{{ s.nom }}
              </button>
              <EcouterBesoin v-if="s.voix" :code="s.code" :nom="s.nom" />
            </div>
            <div class="besoin">
              <button type="button" class="choix" :aria-pressed="!!filtres.nuit" @click="basculer('nuit', 'true')">
                <PictoService code="nuit" />Ouvert la nuit
              </button>
            </div>
          </div>
        </div>
      </section>

      <section id="resultats" class="conteneur bande" :aria-busy="status === 'pending'">
        <h2 aria-live="polite">{{ titre }}</h2>
        <p v-if="referentiel.ferie" class="alerte alerte-info">Aujourd'hui, {{ referentiel.ferie }} : beaucoup de centres ferment. Appelez avant de vous déplacer.</p>
        <p v-if="nuit" class="alerte alerte-info">Voici les centres ouverts la nuit d'après leurs horaires. Le tour de garde des pharmacies change chaque semaine : appelez avant de vous déplacer.</p>
        <div class="filtres" role="group" aria-label="Filtrer">
          <button type="button" :aria-pressed="!!position" :disabled="positionCherchee" @click="position ? oublier() : demander()">{{ positionCherchee ? 'Recherche…' : 'Près de moi' }}</button>
          <button v-if="carteOuverte" type="button" :aria-pressed="carte" @click="aller({ vue: carte ? '' : 'carte' })">Carte</button>
          <button type="button" :aria-pressed="!!filtres.toujours_ouvert" @click="basculer('toujours_ouvert', 'true')">Ouvert 24 h/24</button>
          <button v-for="t in referentiel.types.filter(x => x.nombre || x.code === filtres.type)" :key="t.code" type="button" :aria-pressed="filtres.type === t.code" @click="basculer('type', t.code)">{{ t.nom }}</button>
          <NuxtLink v-if="filtre" to="/#resultats" class="effacer">Tout voir</NuxtLink>
        </div>
        <p v-if="erreurPosition || erreurTous" class="alerte alerte-erreur" role="alert">{{ erreurPosition || messageErreur(erreurTous) }}</p>
        <p v-if="position" class="aide" role="status">Du plus proche au plus loin, à vol d'oiseau. Votre position reste dans votre téléphone.</p>
        <div v-if="carte" class="sur-carte">
          <LazyCarteBamako :centres="proches" :ici="position" :nom-type="nomType" />
          <p v-if="sansPlace" class="aide">{{ sansPlace > 1 ? `${sansPlace} centres n'ont pas encore leur place sur la carte. Ils sont` : 'Un centre n\'a pas encore sa place sur la carte. Il est' }} dans la liste.</p>
        </div>
        <ul v-if="affiches.length" class="liste">
          <CarteCentre
            v-for="c in affiches" :key="c.id" :centre="c" :type="nomType(c.type)" :commune="nomCommune(c.commune)"
            :services="c.services.map(nomService).join(', ')" :distance="distance(c)"
          />
        </ul>
        <p v-else-if="total">Chargement…</p>
        <p v-else>Essayez une autre commune, ou retirez un filtre.</p>
        <p v-if="position && tous.length > montres" class="pages"><button type="button" class="bouton bouton-secondaire" @click="montres += PAR_PAGE">Voir plus loin</button></p>
        <nav v-if="!position && pages > 1" class="pages" aria-label="Pages de résultats">
          <button v-if="Number(filtres.page) > 1" type="button" class="bouton bouton-secondaire" @click="aller({ page: String(Number(filtres.page) - 1) })">Page précédente</button>
          <span>Page {{ filtres.page }} sur {{ pages }}</span>
          <button v-if="Number(filtres.page) < pages" type="button" class="bouton bouton-secondaire" @click="aller({ page: String(Number(filtres.page) + 1) })">Page suivante</button>
        </nav>
        <p v-if="inscrire" class="aide pied-liste">Votre centre n'y est pas ? <a :href="inscrire">Inscrivez-le par WhatsApp</a>, c'est gratuit.</p>
      </section>
    </template>
  </div>
</template>

<style scoped>
.haut { background: var(--primaire); color: #fff; overflow: hidden; }
.haut .conteneur { padding-top: clamp(28px, 4vw, 52px); }
h1 { max-width: 15em; margin: 0; font-size: clamp(2.1rem, 4.6vw, 3.2rem); font-weight: 600; line-height: 1.05; text-wrap: balance; }
.haut p { margin: 12px 0 22px; font-size: 1.08rem; }
.haut :focus-visible { outline-color: var(--orange); }
.cherche { display: grid; grid-template-columns: minmax(0, 1fr) 230px auto; gap: 8px; max-width: 860px; padding: 8px; background: #fff; border-radius: 16px; }
.cherche input, .cherche select { width: 100%; min-width: 0; min-height: 52px; padding: 0 14px; border: 0; background: #fff; color: var(--texte); font: inherit; font-size: 1.05rem; }
.cherche input::placeholder { color: var(--texte-doux); opacity: 1; }
.cherche select { border-left: 1px solid var(--bordure); }
.cherche .bouton { min-height: 52px; border-radius: 10px; background: var(--orange); color: var(--banco); font-weight: 700; }
.bande { padding-block: clamp(32px, 4.5vw, 56px); }
.sable { background: var(--sable); }
h2 { margin: 0; font-size: clamp(1.5rem, 3vw, 2.05rem); }
.intro { max-width: 40em; margin: 10px 0 20px; }
.vers-guide { margin: 10px 0 0; }
.vers-guide a { font-weight: 700; }
.besoin { position: relative; display: grid; }
.besoins { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 10px; margin-top: 20px; }
.besoins .choix { display: grid; gap: 10px; align-content: space-between; min-height: 96px; padding: 14px; border: 1.5px solid #d8ccb8; border-radius: 14px; background: #fff; color: var(--texte); font: inherit; font-weight: 650; text-align: left; cursor: pointer; }
.besoins svg { color: var(--primaire); }
.besoins .choix:hover { border-color: var(--primaire); }
.besoins [aria-pressed='true'] { background: var(--primaire); border-color: var(--primaire); color: #fff; }
.besoins [aria-pressed='true'] svg { color: #fff; }
.filtres { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 16px 0 22px; }
.filtres button { min-height: 44px; padding: 0 16px; border: 1.5px solid #d8ccb8; border-radius: 999px; background: #fff; color: var(--texte); font: inherit; font-weight: 600; cursor: pointer; }
.filtres [aria-pressed='true'] { background: var(--banco); border-color: var(--banco); color: #fff; }
.effacer { padding: 10px; font-weight: 650; }
.sur-carte { margin: 0 0 22px; }
.liste { display: grid; gap: 12px; margin: 0; padding: 0; list-style: none; }
.pages { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 12px; margin-top: 24px; }
.pied-liste { margin: 24px 0 0; }
@media (max-width: 760px) {
  .cherche { grid-template-columns: minmax(0, 1fr); }
  .cherche select { border-left: 0; border-top: 1px solid var(--bordure); }
  .besoins { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
