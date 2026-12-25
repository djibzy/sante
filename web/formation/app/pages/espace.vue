<script setup lang="ts">
import type { Ecole, Inscription, SerieEtudiant } from '~/types/formation'

// Le tableau de bord de l'étudiant : pour chaque promotion, son matricule, le groupe Telegram,
// puis ce qu'il y a à faire, ce qui vient et ce qui est passé.
useSeoMeta({ title: 'Mon espace', robots: 'noindex' })
const { appeler } = useApiFormation()
const inscriptions = ref<Inscription[] | null>(null)
const series = ref<Record<string, SerieEtudiant[]>>({})
const ecoles = ref<Ecole[]>([])
const erreur = ref('')
const { reserve, estGarde, garder } = useHorsLigne()
const { adresse } = useOutils()
const pro = adresse('professionnels')
const enGarde = ref('') // l'exercice en train de se garder
const refusGarde = reactive({ serie: '', texte: '' })
const seGarde = (s: SerieEtudiant) => s.type === 'exercice' && ['ouverte', 'commencee', 'terminee'].includes(s.etat)
async function garderHorsLigne(s: SerieEtudiant) {
  enGarde.value = s.id
  refusGarde.serie = ''
  try {
    await garder(s.id)
  } catch (e) {
    Object.assign(refusGarde, { serie: s.id, texte: messageErreur(e) })
  } finally {
    enGarde.value = ''
  }
}

// Un pack montre son sommaire avant le paiement ; une classe s'ouvre quand on y est accepté.
const montree = (i: Inscription) => i.acces === 'ouvert' || (i.promotion.genre === 'pack' && i.statut !== 'refusee')

// Les années finies passent derrière celles en cours. La dernière année mène vers l'outil des
// professionnels : un simple lien, aucune donnée ne passe d'un outil à l'autre.
const rangees = computed(() => [...inscriptions.value ?? []].sort((a, b) => Number(a.archivee) - Number(b.archivee)))
const presqueDiplome = computed(() => inscriptions.value?.some(i => i.statut === 'acceptee' && i.promotion.annee === 3 && i.promotion.genre !== 'pack'))
function remplacer(suite: Inscription) {
  inscriptions.value = inscriptions.value!.map(i => (i.id === suite.id ? suite : i))
}

async function charger() {
  try {
    const [liste, suivies] = await Promise.all([
      appeler<Inscription[]>('/api/v1/inscriptions'), appeler<Ecole[]>('/api/v1/ecole'),
    ])
    ecoles.value = suivies
    const actives = liste.filter(montree)
    const recues = await Promise.all(actives.map(i => appeler<SerieEtudiant[]>(`/api/v1/promotions/${i.promotion.id}/series`)))
    series.value = Object.fromEntries(actives.map((i, n) => [i.promotion.id, recues[n]!]))
    inscriptions.value = liste
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

const GROUPES = [
  { titre: 'À faire', etats: ['ouverte', 'commencee'] },
  { titre: 'Bientôt', etats: ['a_venir'] },
  { titre: 'Terminé', etats: ['terminee', 'fermee'] },
  { titre: 'Avec le pack', etats: ['verrouillee'] },
]
const groupes = (id: string) => GROUPES
  .map(g => ({ titre: g.titre, series: (series.value[id] ?? []).filter(s => g.etats.includes(s.etat)) }))
  .filter(g => g.series.length)

// Le grand bouton : reprendre l'exercice commencé, sinon la révision du jour.
function suite(id: string): { nom: string, lien: string, serie: boolean } {
  const s = (series.value[id] ?? []).find(x => x.etat === 'commencee')
  if (!s) return { nom: 'Continuer ma révision', lien: `/revision/${id}`, serie: false }
  return { nom: `Reprendre « ${s.titre} »`, lien: `/${s.type === 'examen' ? 'examens' : 'series'}/${s.id}`, serie: true }
}

function precision(s: SerieEtudiant): string {
  const questions = `${s.nombre_questions} question${s.nombre_questions > 1 ? 's' : ''}`
  if (s.etat === 'a_venir') return `${questions} · ouvre le ${formaterDateHeure(s.ouvre_le)}`
  if (s.etat === 'fermee') return 'Fermé, vous n\'y avez pas participé'
  if (s.etat === 'terminee' && s.score === null) return `Envoyé · correction le ${formaterDateHeure(s.ferme_le!)}`
  if (s.etat === 'terminee') {
    const meilleure = s.meilleur_score !== null && s.meilleur_score > s.score! ? ` · votre meilleure : ${s.meilleur_score}` : ''
    return `Votre note : ${s.score} sur ${s.nombre_questions}${meilleure}`
  }
  if (s.etat === 'verrouillee') return `${questions}${s.duree_minutes ? ` · ${s.duree_minutes} minutes` : ''}`
  const temps = s.secondes_par_question ? ` · ${s.secondes_par_question} s par question` : s.duree_minutes ? ` · ${s.duree_minutes} minutes` : ''
  return `${questions}${temps}${s.ferme_le ? ` · ferme le ${formaterDateHeure(s.ferme_le)}` : ''}`
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="charger">
      <h1>Mon espace</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">
        {{ erreur }} <button type="button" class="bouton bouton-discret" @click="erreur = ''; charger()">Réessayer</button>
        <NuxtLink v-if="reserve.gardes.length" to="/hors-ligne" class="bouton">Mes exercices hors ligne</NuxtLink>
      </div>
      <p v-else-if="!inscriptions" class="aide" role="status">Chargement…</p>
      <div v-for="e in ecoles" :key="e.id" class="carte bloc">
        <h2>{{ e.ecole }}</h2>
        <p>Vous suivez les classes de cette école.</p>
        <NuxtLink to="/ecole" class="bouton">Voir la progression</NuxtLink>
      </div>
      <div v-if="inscriptions && !inscriptions.length && !ecoles.length" class="carte bloc">
        <h2>Entrez dans votre promotion</h2>
        <p>Demandez le code à l'équipe ou à votre responsable de classe.</p>
        <div class="boutons">
          <NuxtLink to="/rejoindre" class="bouton">Entrer le code</NuxtLink>
          <NuxtLink to="/staffs" class="bouton bouton-secondaire">Rejoindre les staffs</NuxtLink>
          <NuxtLink to="/packs" class="bouton bouton-secondaire">Préparer mon examen seul</NuxtLink>
        </div>
      </div>

      <section v-for="i in rangees" :key="i.id" class="promotion">
        <header class="carte bloc">
          <h2>{{ nomPromotion(i.promotion) }}</h2>
          <p v-if="i.archivee"><span class="pastille pastille-attente">Année terminée</span> <span class="aide">Vous pouvez encore réviser.</span></p>
          <p class="aide">{{ i.promotion.genre === 'pack' ? i.promotion.filiere : i.promotion.ecole }}</p>
          <template v-if="i.promotion.genre === 'pack'">
            <CommentPayer :inscription="i" @declare="remplacer" />
            <div v-if="i.acces === 'ouvert'" class="boutons">
              <NuxtLink :to="suite(i.promotion.id).lien" class="bouton bouton-large">{{ suite(i.promotion.id).nom }}</NuxtLink>
              <NuxtLink v-if="suite(i.promotion.id).serie" :to="`/revision/${i.promotion.id}`" class="bouton bouton-secondaire">Réviser</NuxtLink>
              <NuxtLink :to="`/progression/${i.promotion.id}`" class="bouton bouton-secondaire">Ma progression</NuxtLink>
              <NuxtLink :to="`/fiches/promotion/${i.promotion.id}`" class="bouton bouton-secondaire">Fiches de cours</NuxtLink>
            </div>
          </template>
          <p v-else-if="i.statut === 'en_attente'" class="alerte alerte-info" role="status">
            Votre demande est envoyée. L'équipe la vérifie ; les exercices s'ouvriront ici ensuite.
          </p>
          <p v-else-if="i.statut === 'refusee'" class="alerte alerte-info" role="status">
            Votre demande n'a pas été acceptée. Si c'est une erreur, parlez-en à l'équipe ou à votre responsable de classe.
          </p>
          <p v-else-if="i.acces === 'en_pause'" class="alerte alerte-info" role="status">
            L'abonnement de votre école est terminé. Vos résultats sont gardés : vous les retrouverez quand elle le renouvellera.
          </p>
          <template v-else>
            <p><strong>{{ i.pseudonyme }}</strong> · matricule <strong class="matricule">{{ i.matricule }}</strong></p>
            <div class="boutons">
              <NuxtLink v-if="i.promotion.genre === 'communaute'" :to="`/staffs/${i.promotion.id}`" class="bouton bouton-large">Voir les staffs</NuxtLink>
              <NuxtLink :to="suite(i.promotion.id).lien" class="bouton bouton-large" :class="{ 'bouton-secondaire': i.promotion.genre === 'communaute' }">{{ suite(i.promotion.id).nom }}</NuxtLink>
            </div>
            <nav class="raccourcis" :aria-label="`Ma promotion ${nomPromotion(i.promotion)}`">
              <NuxtLink v-if="suite(i.promotion.id).serie" :to="`/revision/${i.promotion.id}`">Réviser</NuxtLink>
              <NuxtLink :to="`/classement/${i.promotion.id}`">Classement</NuxtLink>
              <NuxtLink :to="`/progression/${i.promotion.id}`">Ma progression</NuxtLink>
              <NuxtLink :to="`/fiches/promotion/${i.promotion.id}`">Fiches de cours</NuxtLink>
              <template v-if="i.promotion.genre === 'classe'">
                <NuxtLink :to="`/exposes/${i.promotion.id}`">Exposés</NuxtLink>
                <NuxtLink :to="`/staffs/${i.promotion.id}`">Staffs</NuxtLink>
              </template>
              <NuxtLink :to="`/proposer/${i.promotion.id}`">Proposer une question</NuxtLink>
              <a v-if="i.lien_telegram" :href="i.lien_telegram" target="_blank" rel="noopener">Groupe Telegram</a>
            </nav>
          </template>
        </header>
        <template v-if="montree(i)">
          <p v-if="!groupes(i.promotion.id).length" class="aide">Aucun exercice pour le moment. Revenez bientôt.</p>
          <template v-for="g in groupes(i.promotion.id)" :key="g.titre">
            <h3>{{ g.titre }}</h3>
            <ul class="series">
              <li v-for="s in g.series" :key="s.id" class="carte" :class="{ mensuelle: s.est_mensuelle }">
                <div>
                  <span class="aide">{{ nomSerie(s) }}<template v-if="s.est_libre && i.acces !== 'ouvert'"> · extrait gratuit</template></span>
                  <strong>{{ s.titre }}</strong>
                  <span class="aide">{{ precision(s) }}</span>
                  <template v-if="seGarde(s)">
                    <!-- « Gardé » ne se dit qu'une fois l'application elle-même sur le téléphone. -->
                    <NuxtLink v-if="estGarde(s.id) && enGarde !== s.id" to="/hors-ligne" class="garde">Gardé hors ligne</NuxtLink>
                    <button v-else type="button" class="garde" :disabled="!!enGarde" :aria-label="`Garder hors ligne : ${s.titre}`" @click="garderHorsLigne(s)">{{ enGarde === s.id ? 'Un instant…' : 'Garder hors ligne' }}</button>
                    <span v-if="refusGarde.serie === s.id" class="aide danger" role="alert">{{ refusGarde.texte }}</span>
                  </template>
                </div>
                <NuxtLink v-if="s.etat === 'ouverte' || s.etat === 'commencee'" :to="`/${s.type === 'examen' ? 'examens' : 'series'}/${s.id}`" class="bouton">
                  {{ s.etat === 'commencee' ? 'Reprendre' : 'Commencer' }}
                </NuxtLink>
                <span v-else-if="s.score !== null" class="boutons">
                  <NuxtLink v-if="s.type === 'examen' && !s.ferme_le" :to="`/examens/${s.id}`" class="bouton bouton-discret">Refaire</NuxtLink>
                  <NuxtLink :to="`/resultat/${s.id}`" class="bouton bouton-secondaire">Correction</NuxtLink>
                </span>
              </li>
            </ul>
          </template>
        </template>
      </section>
      <div v-if="pro && presqueDiplome" class="carte bloc">
        <h2>Diplôme en poche ?</h2>
        <p>Faites-le vérifier et ouvrez votre espace professionnel : emplois, formations et échanges entre soignants.</p>
        <a :href="`${pro}/bienvenue`" class="bouton bouton-secondaire">Ouvrir mon espace professionnel</a>
      </div>
      <p v-if="inscriptions?.length"><NuxtLink v-if="reserve.gardes.length || reserve.envois.length" to="/hors-ligne">Mes exercices hors ligne</NuxtLink><template v-if="reserve.gardes.length || reserve.envois.length"> · </template><NuxtLink to="/rejoindre">Rejoindre une autre promotion</NuxtLink> · <NuxtLink to="/staffs">Les staffs</NuxtLink> · <NuxtLink to="/packs">Préparer mon examen</NuxtLink><template v-if="pro"> · <a :href="`${pro}/formations`">Trouver une formation</a></template></p>
    </AccesCompte>
  </section>
</template>

<style scoped>
.garde { justify-self: start; min-height: 36px; display: inline-flex; align-items: center; padding: 0; border: 0; background: none; color: var(--primaire-fonce); font: inherit; font-size: 0.9rem; font-weight: 650; text-decoration: underline; cursor: pointer; }
.promotion { margin-bottom: 32px; }
.promotion header p { margin: 0 0 10px; }
.promotion header h2 { margin-bottom: 2px; }
.matricule { white-space: nowrap; font-variant-numeric: tabular-nums; }
.raccourcis { display: flex; flex-wrap: wrap; gap: 0 18px; margin-top: 8px; }
.raccourcis a { min-height: 44px; display: inline-flex; align-items: center; font-weight: 650; }
h3 { margin: 20px 0 8px; }
.series { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.series li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; padding: 14px 16px; }
.series li > div { display: grid; flex: 1 1 220px; }
.mensuelle { border-left: 5px solid var(--or-du-mali); }
</style>
