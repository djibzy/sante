<script setup lang="ts">
import type { EtatFormation, Formation, Notice } from '~/types/professionnels'

// Le catalogue public : lu sans compte, rendu par le serveur. Les choix sont dans l'adresse.
useHead({ titleTemplate: null })
useSeoMeta({
  title: 'Formations en santé – Yasal Santé',
  description: 'Formations, webinaires et cours pour les métiers de la santé : filtrez par thème, métier, ville, mois et prix.',
})
const route = useRoute()
const [{ data, error }, { data: notice }] = await Promise.all([
  useCatalogueFetch<Formation[]>('/api/v1/formations'),
  useCatalogueFetch<Notice>('/api/v1/notice'),
])
const formations = computed(() => data.value ?? [])

// Une copie des choix de l'adresse, changée tout de suite : deux gestes rapides ne se perdent pas.
const lire = (query: typeof route.query): FiltresFormations => {
  const lu = { ...FILTRES_VIDES }
  for (const cle of Object.keys(lu) as (keyof FiltresFormations)[]) {
    const valeur = query[cle]
    if (typeof valeur === 'string') lu[cle] = valeur
  }
  return lu
}
const choix = ref(lire(route.query))
const filtre = computed(() => Object.values(choix.value).some(Boolean))
function choisir(change: Partial<FiltresFormations>) {
  choix.value = { ...choix.value, ...change }
  return navigateTo({ query: Object.fromEntries(Object.entries(choix.value).filter(([, v]) => v)) }, { replace: true })
}
// Le lien « Formations » de l'en-tête, ou le bouton « Précédent ».
onBeforeRouteUpdate((vers) => { choix.value = lire(vers.query) })
const toutVoir = () => choisir(FILTRES_VIDES)

const affichees = computed(() => formations.value.filter(f => correspond(f, choix.value)))
const sans = (cle: keyof FiltresFormations) => formations.value.filter(f => correspond(f, choix.value, cle))

const mois = computed(() => {
  const autres = sans('mois')
  return sixMois(aujourdhui()).map(m => ({ ...m, nombre: autres.filter(f => f.debut_le?.startsWith(m.cle)).length }))
})
const etats = computed(() => {
  const autres = sans('etat')
  const tous = (Object.keys(ETATS_FORMATION) as EtatFormation[])
    // « Inscriptions closes » ne se propose que s'il y en a.
    .filter(e => e !== 'clos' || choix.value.etat === e || formations.value.some(f => f.etat === e))
    .map(e => ({ cle: e as string, nom: ETATS_FORMATION[e], nombre: autres.filter(f => f.etat === e).length }))
  return [{ cle: '', nom: 'Toutes', nombre: autres.length }, ...tous]
})

// Une liste ne propose que ce qui existe dans le catalogue.
type Option = { v: string, n: string }
const trier = (options: Option[]) => options.sort((a, b) => a.n.localeCompare(b.n, 'fr'))
const presents = (noms: Record<string, string>, vus: string[]) => Object.entries(noms).filter(([v]) => vus.includes(v)).map(([v, n]) => ({ v, n }))
const listes = computed<{ cle: 'theme' | 'metier' | 'ville' | 'prix', nom: string, tout: string, options: Option[] }[]>(() => {
  const villes = new Map(formations.value.filter(f => f.ville).map(f => [cleVille(f.ville), f.ville.trim()]))
  return [
    { cle: 'theme', nom: 'Thème', tout: 'Tous', options: presents(THEMES, formations.value.map(f => f.theme)) },
    { cle: 'metier', nom: 'Métier', tout: 'Tous', options: Object.entries(METIERS).map(([v, n]) => ({ v, n })) },
    { cle: 'ville', nom: 'Ville', tout: 'Toutes', options: [
      ...(formations.value.some(f => f.en_ligne) ? [{ v: EN_LIGNE, n: 'En ligne' }] : []),
      ...trier([...villes].map(([v, n]) => ({ v, n }))),
    ] },
    { cle: 'prix', nom: 'Prix', tout: 'Tous', options: [{ v: 'gratuit', n: 'Gratuit' }, { v: 'payant', n: 'Payant' }] },
  ]
})
</script>

<template>
  <div class="catalogue">
    <section class="une">
      <div class="conteneur">
        <h1>Trouvez votre prochaine formation en santé</h1>
        <p>Cours en salle, webinaires et cours en ligne, relus par l'équipe avant de paraître.<template v-if="formations.length"> Touchez un mois pour voir ce qui commence.</template></p>
      </div>
      <div v-if="formations.length" class="fil">
        <div class="conteneur mois" role="group" aria-label="Mois de début">
          <button v-for="m in mois" :key="m.cle" type="button" :aria-pressed="choix.mois === m.cle" :disabled="!m.nombre && choix.mois !== m.cle" @click="choisir({ mois: choix.mois === m.cle ? '' : m.cle })">
            <span class="chiffre">{{ m.nom }}</span>
            <span>{{ m.annee }}</span>
            <strong>{{ m.nombre ? nombreFormations(m.nombre) : 'Rien encore' }}</strong>
          </button>
        </div>
      </div>
    </section>

    <section v-if="formations.length" class="filtres" aria-label="Filtres">
      <div class="conteneur">
        <div class="etats" role="group" aria-label="État">
          <button v-for="e in etats" :key="e.cle" type="button" :aria-pressed="choix.etat === e.cle" @click="choisir({ etat: e.cle })">{{ e.nom }} ({{ e.nombre }})</button>
        </div>
        <div class="listes">
          <div v-for="l in listes" :key="l.cle" class="champ">
            <label :for="`filtre-${l.cle}`">{{ l.nom }}</label>
            <!-- « selected » plutôt que « value » : le serveur rend ainsi le bon choix d'une adresse partagée. -->
            <select :id="`filtre-${l.cle}`" @change="choisir({ [l.cle]: ($event.target as HTMLSelectElement).value })">
              <option value="" :selected="!choix[l.cle]">{{ l.tout }}</option>
              <option v-for="o in l.options" :key="o.v" :value="o.v" :selected="choix[l.cle] === o.v">{{ o.n }}</option>
            </select>
          </div>
        </div>
      </div>
    </section>

    <section class="conteneur resultats" aria-labelledby="titre-resultats">
      <div v-if="error" class="alerte alerte-erreur" role="alert">Le catalogue ne répond pas. Vérifiez votre connexion, puis rechargez la page.</div>
      <template v-else-if="!formations.length">
        <h2 id="titre-resultats">Les premières formations arrivent bientôt</h2>
        <p>Le catalogue vient d'ouvrir. Chaque formation est relue avant de paraître ici.</p>
      </template>
      <template v-else>
        <div class="entete-page">
          <h2 id="titre-resultats" aria-live="polite">{{ affichees.length ? nombreFormations(affichees.length) : 'Aucune formation' }}</h2>
          <button v-if="filtre" type="button" class="bouton bouton-discret" @click="toutVoir">Tout voir</button>
        </div>
        <LigneFormation v-for="f in affichees" :key="f.id" :formation="f" />
        <p v-if="!affichees.length">Aucune formation avec ces choix. Enlevez un filtre ou choisissez un autre mois.</p>
        <p v-else class="aide fin">Yasal Santé relaie les formations d'autres organisateurs. Vérifiez auprès d'eux avant de payer.</p>
      </template>
    </section>

    <section class="organiser">
      <div class="conteneur">
        <div>
          <h2>Vous organisez une formation ?</h2>
          <!-- Proposer demande un diplôme vérifié : tant que les vérifications sont fermées, on ne le promet pas. -->
          <p v-if="notice?.depots_ouverts">Proposez-la avec un compte professionnel vérifié. L'équipe la relit, puis elle paraît ici.</p>
          <p v-else>Les professionnels de santé pourront bientôt proposer la leur ici.<template v-if="notice?.contact"> D'ici là, écrivez-nous : {{ notice.contact }}.</template></p>
        </div>
        <NuxtLink v-if="notice?.depots_ouverts" to="/proposer" class="bouton">Proposer une formation</NuxtLink>
      </div>
    </section>
  </div>
</template>

<style scoped>
/* Les bandes touchent l'en-tête et le pied de page : on annule les marges de la mise en page. */
.catalogue { margin: -24px 0 calc(-3rem - 8px); }
.une { padding: clamp(32px, 5vw, 56px) 0; background: var(--primaire); color: #fff; }
.une h1 { max-width: 15em; margin: 0; font-size: clamp(2.2rem, 5vw, 3.4rem); line-height: 1.05; text-wrap: balance; }
.une p { max-width: 36em; margin: 14px 0 0; font-size: 1.1rem; }

/* Les mois, suspendus au fil de la page d'accueil. */
.fil { margin-top: clamp(24px, 3.5vw, 40px); background: repeating-linear-gradient(90deg, var(--or-clair) 0 9px, transparent 9px 14px) 0 12px / 100% 3px no-repeat; }
.mois { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 22px 12px; }
.mois button { position: relative; display: grid; justify-items: center; gap: 2px; margin-top: 6px; padding: 26px 4px 14px; border: 0; border-radius: 4px 4px 12px 12px; background: #fff; color: var(--banco); font: inherit; font-size: 0.9rem; cursor: pointer; box-shadow: 8px 8px 0 #0e5633; }
.mois button::before { content: ''; position: absolute; top: -8px; left: calc(50% - 5px); width: 10px; height: 26px; border-radius: 3px; background: #e2b566; box-shadow: inset -3px 0 0 #b98a3c; }
.mois button:disabled { background: #cfe0d3; cursor: default; }
.mois button[aria-pressed='true'] { background: #f89800; }
.mois .chiffre { font-size: clamp(1.25rem, 2.6vw, 1.9rem); line-height: 1.1; }
.une :focus-visible { outline-color: #f89800; }
@media (min-width: 760px) { .mois { grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 18px; } .mois button { padding: 30px 8px 20px; } }

.filtres { padding: 26px 0; background: var(--sable); }
.etats { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 18px; }
.etats button { min-height: 44px; padding: 0 16px; border: 1.5px solid #cdbfa8; border-radius: 999px; background: #fff; color: var(--texte); font: inherit; font-weight: 650; cursor: pointer; }
.etats [aria-pressed='true'] { border-color: var(--primaire); background: var(--primaire); color: #fff; }
.listes { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.listes .champ { margin: 0; }
.listes .champ select { border-color: #cdbfa8; }
@media (min-width: 760px) { .listes { grid-template-columns: repeat(4, minmax(0, 1fr)); } }

.resultats { padding-block: clamp(26px, 4vw, 40px) 48px; }
.resultats h2 { margin: 0; font-size: clamp(1.6rem, 3vw, 2rem); }
.resultats h2 + p { margin-top: 10px; }
.fin { padding-top: 18px; border-top: 1.5px solid #d8ccb8; }

.organiser { padding: clamp(36px, 5vw, 52px) 0; background: #0e5633; color: #fff; }
.organiser .conteneur { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 22px 48px; }
.organiser .conteneur > div { flex: 1 1 300px; }
.organiser h2 { margin: 0 0 8px; font-size: clamp(1.7rem, 3.2vw, 2.1rem); }
.organiser p { max-width: 34em; margin: 0; }
.organiser .bouton { background: #f89800; color: var(--banco); }
.organiser .bouton:hover { background: #ffb02e; }
.organiser :focus-visible { outline-color: #fff; }
</style>
