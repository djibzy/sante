<script setup lang="ts">
import type { ApercuBenevole, EspaceBenevole, EspaceDigital, MissionDigitale, Offre, Plan, Role, SupportMission, SupportsBenevole } from '~/types/campagnes'

// « Mes missions » : tout ce qu'un bénévole a à faire, sur un écran (décision D74). Dans l'ordre :
// ce qu'il publie (un bouton par réseau), le soir ses vues, ses rendez-vous de terrain (ceux du
// jour passent en tête), puis les missions de terrain qui cherchent encore du monde.
// L'historique, l'attestation, la bibliothèque et le signalement sont dans « Moi ».
useSeoMeta({ title: 'Mes missions', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { moi, quandPret } = useMoi()
const { mesInscriptions } = useEvenements()
const espace = ref<EspaceDigital | null>(null)
const erreur = ref('')
const envoi = ref<string | null>(null) // l'offre ou la mission en cours d'envoi
const recue = ref<string | null>(null) // la mission que l'on vient de déclarer publiée
// « ?apercu=CA-101 » : la coordination voit l'écran d'un bénévole qui n'a encore rien pris.
// Lecture seule : les gestes du bénévole ne partent pas.
const route = useRoute()
const apercu = computed(() => typeof route.query.apercu === 'string' ? route.query.apercu : '')
const roles = computed<Role[]>(() => apercu.value ? ['proprietaire', 'direction'] : ['benevole'])
const apercuDe = ref<ApercuBenevole | null>(null)
const supports = ref<SupportsBenevole | null>(null)
const note = ref('')
const terrain = ref<EspaceBenevole | null>(null)
const { mesReseaux, lus, garder } = useMesReseaux()
const SANS_EFFET = 'Aperçu : ce bouton ne fait rien ici. Chez un bénévole, il enregistre son geste.'

async function charger() {
  try {
    if (apercu.value) {
      const a = await appeler<ApercuBenevole>(`/api/v1/campagnes/${encodeURIComponent(apercu.value)}/apercu/benevole`)
      apercuDe.value = a
      espace.value = a.digital
      supports.value = a.supports
      return
    }
    const [e, s, t] = await Promise.all([
      appeler<EspaceDigital>('/api/v1/espace-benevole/digital'),
      appeler<SupportsBenevole>('/api/v1/espace-benevole/fichiers'),
      appeler<EspaceBenevole>('/api/v1/espace-benevole'),
    ])
    espace.value = e
    supports.value = s
    terrain.value = t
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

type Campagne = EspaceDigital['campagnes'][number]
const jour = aujourdHui()
const ouvertes = computed(() => (espace.value?.campagnes ?? []).filter(c => c.ouverte))
const prochainJour = (c: Campagne) => c.plans.filter(p => p.jour > jour && p.ouvert).map(p => p.jour).sort()[0]

/** Les missions de l'écran : les réseaux d'un même texte forment une seule mission. Celles prises
 * aujourd'hui d'abord, puis celles qu'on peut encore prendre. */
interface Groupe { cle: string; plan: Plan; titre: string; offres: Offre[]; missions: MissionDigitale[] }
function groupes(c: Campagne): Groupe[] {
  const liste: Groupe[] = []
  for (const p of c.plans) {
    const enCours = !!p.ouvert && p.jour <= jour && (p.fin ?? p.jour) >= jour
    const parTexte = new Map<string, Offre[]>()
    for (const o of p.offres) {
      const cle = o.groupe !== undefined ? `g${o.groupe}` : o.id
      parTexte.set(cle, [...(parTexte.get(cle) ?? []), o])
    }
    for (const [cle, offres] of parTexte) {
      const ids = new Set(offres.map(o => o.id))
      const missions = c.missions.filter(m => ids.has(m.offre_id) && m.jour === jour && m.statut !== 'annulee')
      const libres = offres.some(o => !o.choisie && !o.mission_id)
      if (!missions.length && !(enCours && p.restants && libres)) continue
      liste.push({ cle: `${p.id}-${cle}`, plan: p, titre: offres[0]!.titre, offres: offres.map(o => kit(c, o)), missions })
    }
  }
  return liste.sort((a, b) => Number(!a.missions.length) - Number(!b.missions.length))
}
/** Les rendez-vous de terrain à venir : ceux sans réponse d'abord. */
const rendezVous = computed(() => (terrain.value?.missions ?? [])
  .filter(m => m.statut !== 'annulee' && m.statut !== 'realisee' && (!m.jour || m.jour >= jour))
  .sort((a, b) => Number(!!a.reponse) - Number(!!b.reponse) || (a.jour ?? '9999').localeCompare(b.jour ?? '9999')))
const couleurDe = (reference: string) => terrain.value?.campagnes.find(c => c.reference === reference)?.identite?.couleur
/** Les publications des prochains jours, pour savoir ce qui arrive : elles se publient le jour venu. */
const aVenir = computed(() => ouvertes.value.flatMap(c => c.plans)
  .filter(p => p.ouvert && p.jour > jour && p.offres.length)
  .sort((a, b) => a.jour.localeCompare(b.jour))
  .slice(0, 5)
  .map(p => ({ cle: p.id, jour: p.jour, titre: p.offres[0]!.titre, reseaux: [...new Set(p.offres.map(o => o.nom_reseau))].join(', ') })))
/** « Demain, Stand au marché, 8 h » : le rendez-vous accepté des deux prochains jours. */
const rappel = computed(() => {
  const m = rendezVous.value.find(x => x.reponse === 'acceptee' && x.jour && x.jour > jour)
  const dans = m?.jour ? Math.round((Date.parse(m.jour) - Date.parse(jour)) / 86_400_000) : 0
  if (!m || dans > 2) return ''
  return `Rappel : ${dans === 1 ? 'demain' : 'après-demain'}, ${m.titre}${m.heure_debut ? `, ${heureCourte(m.heure_debut)}` : ''}.`
})
const rien = computed(() => !!espace.value && !rendezVous.value.length && !terrain.value?.a_prendre.length && ouvertes.value.every(c => !groupes(c).length))
/** Le premier jour : trois écrans courts, tant que la question des réseaux n'a pas de réponse. */
const accueil = computed(() => !apercu.value && lus.value && mesReseaux.value === null && !!espace.value?.campagnes.length)

/** Le kit d'une publication : les fichiers joints à son texte ; sans eux, les vidéos et affiches
 * remises pour la campagne, celles faites pour ce réseau d'abord. */
function kit(c: Campagne, o: Offre): Offre {
  if (o.supports?.length) return o
  const remis = (supports.value?.campagnes.find(k => k.reference === c.reference)?.fichiers ?? [])
    .filter(f => f.type.startsWith('video/') || f.type.startsWith('image/'))
  const cible = `${o.reseau}:${o.format}`
  const propres = remis.filter(f => !f.cibles.length || f.cibles.includes(cible))
  const choisis: SupportMission[] = (propres.length ? propres : remis).map(f => ({
    id: f.id, nom: f.nom, type_mime: f.type, taille: f.taille,
    cibles: f.cibles, libelles_cibles: f.libelles_cibles, miniature: f.miniature,
  }))
  return { ...o, supports: choisis }
}

async function prendre(plan: Plan, offres: Offre[]): Promise<boolean> {
  erreur.value = ''
  if (apercu.value) {
    note.value = SANS_EFFET
    return false
  }
  try {
    await appeler('/api/v1/espace-benevole/digital/choix', { method: 'POST', body: { plan_id: plan.id, offres: offres.map(o => o.id) } })
  } catch (e) {
    erreur.value = messageApi(e)
    await charger()
    return false
  }
  // Relue sans attendre : le partage du téléphone doit s'ouvrir dans la foulée du geste.
  void charger()
  return true
}

/** « J'ai publié » : un seul geste, sans compteur. Les vues se disent le soir. */
async function publie(m: MissionDigitale) {
  erreur.value = ''
  if (apercu.value) {
    note.value = SANS_EFFET
    return
  }
  envoi.value = m.id
  const maintenant = new Date().toISOString()
  try {
    await appeler('/api/v1/espace-benevole/digital/releves', {
      method: 'POST',
      body: { affectation_id: m.id, publie_le: maintenant, observe_le: maintenant, lien_publication: '', mesures: {}, revision_attendue: 0 },
    })
    recue.value = m.id
  } catch (e) {
    // Pas de réseau : la marque reste sur le téléphone, avec l'heure du geste, et partira seule.
    // Inutile de relire l'écran : ce serait une erreur de plus, alors que le geste est gardé.
    if (estSansReseau(e)) {
      mettreDeCote({ affectation_id: m.id, publie_le: maintenant })
      envoi.value = null
      return
    }
    erreur.value = messageApi(e)
  }
  envoi.value = null
  await charger()
}

const prenom = computed(() => apercu.value ? '' : (moi.value?.nom ?? '').split(/[ ,]/)[0])

// Les « J'ai publié » faits sans réseau partent dès qu'il revient.
const { enAttente, relire, mettreDeCote, envoyer, attend } = useEnvoisEnAttente()
const reseauRevenu = ref(0)
// Une marque arrivée trop tard (les rapports ferment à 10 h le lendemain) : le bénévole le lit,
// au lieu de croire sa publication comptée.
const refusEnvoi = ref<string[]>([])
async function rattraper() {
  if (apercu.value) return
  relire()
  if (!enAttente.value.length) return
  const { parties, refus } = await envoyer()
  refusEnvoi.value = refus
  if (parties) {
    reseauRevenu.value = parties
    erreur.value = ''
    await charger()
  }
}
onMounted(() => window.addEventListener('online', rattraper))
onBeforeUnmount(() => window.removeEventListener('online', rattraper))

quandPret(async () => {
  await rattraper()
  await charger()
}, roles.value)
</script>

<template>
  <section class="conteneur etroit">
    <AccesRole :roles="roles">
      <BandeauApercu
        v-if="apercu" vue="benevole" :reference="apercuDe?.reference ?? apercu" :nom="apercuDe?.nom ?? apercu"
        :avertissement="apercuDe?.brouillon ? 'La campagne est en brouillon : les bénévoles ne la voient pas encore.' : ''"
      />
      <h1>Bonjour{{ prenom ? ` ${prenom}` : '' }}</h1>
      <p class="rappel">{{ jourLong(jour) }}</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="note" class="alerte alerte-info" role="status">{{ note }}</p>
      <p v-if="!espace && !erreur" class="aide" role="status">Chargement…</p>
      <p v-if="reseauRevenu" class="alerte alerte-succes" role="status">
        Le réseau est revenu : {{ reseauRevenu }} publication{{ reseauRevenu > 1 ? 's' : '' }} notée{{ reseauRevenu > 1 ? 's' : '' }} sans réseau {{ reseauRevenu > 1 ? 'sont parties' : 'est partie' }}.
      </p>
      <p v-if="refusEnvoi.length" class="alerte alerte-erreur" role="alert">
        {{ refusEnvoi.length > 1 ? `${refusEnvoi.length} publications notées sans réseau n'ont pas été enregistrées` : 'Une publication notée sans réseau n\'a pas été enregistrée' }} : {{ refusEnvoi[0] }}
      </p>

      <AccueilBenevole v-if="accueil" @fini="garder" />
      <template v-else>
        <!-- Le rappel : ce qui approche, avant même d'ouvrir la suite. -->
        <p v-if="rappel" class="alerte alerte-info rappel-mission" role="note">{{ rappel }}</p>
        <MissionTerrain v-for="m in rendezVous.filter(x => x.jour === jour)" :key="m.id" :mission="m" :couleur="couleurDe(m.campagne)" @repondu="charger" />
        <template v-for="c in ouvertes" :key="c.reference">
          <MarqueCampagne class="marque-du-jour" :reference="c.reference" :nom="c.nom" :identite="c.identite" niveau="p" :taille="40" />
          <p v-if="c.en_pause" class="alerte alerte-info" role="note">Cette campagne est en pause : pas de nouvelle publication pour le moment.</p>
          <MissionBenevole
            v-for="g in groupes(c)" :key="g.cle"
            :titre="g.titre" :offres="g.offres" :missions="g.missions" :mes-reseaux="apercu ? null : mesReseaux"
            :restants="g.plan.restants ?? 0" :fermeture="g.plan.fermeture" :apercu="!!apercu"
            :envoi="envoi" :attend="attend" :recue="recue" :prendre="offres => prendre(g.plan, offres)"
            @publie="publie"
          />
          <DeclarationDuSoir v-if="!apercu" :missions="c.missions" :campagne="c.reference" @envoye="charger" />
        </template>
        <MissionTerrain v-for="m in rendezVous.filter(x => x.jour !== jour)" :key="m.id" :mission="m" :couleur="couleurDe(m.campagne)" @repondu="charger" />

        <MesEvenements v-if="!apercu" :evenements="mesInscriptions" class="mes-evenements" />

        <section v-if="terrain?.a_prendre.length" class="missions-a-prendre" aria-labelledby="titre-a-prendre">
          <h2 id="titre-a-prendre">Missions à prendre</h2>
          <ul>
            <MissionAPrendre v-for="a in terrain.a_prendre.slice(0, 3)" :key="a.id" :activite="a" :couleur="couleurDe(a.campagne)" :plusieurs="terrain.campagnes.length > 1" @prise="charger" />
          </ul>
        </section>

        <section v-if="aVenir.length" class="a-venir" aria-labelledby="titre-a-venir">
          <h2 id="titre-a-venir">Bientôt à publier</h2>
          <ul>
            <li v-for="a in aVenir" :key="a.cle"><strong>{{ a.titre }}</strong> <span class="aide">{{ jourLong(a.jour) }} · {{ a.reseaux }}</span></li>
          </ul>
        </section>

        <div v-if="rien" class="carte vide">
          <ImageScene scene="fini" class="image" />
          <h2>Rien à faire aujourd'hui</h2>
          <p>
            <template v-for="c in ouvertes.filter(x => prochainJour(x))" :key="c.reference">
              Prochaine publication {{ jourLong(prochainJour(c)) }}.
            </template>
            Vous recevrez un message le matin quand votre publication sera prête.
          </p>
        </div>
        <p v-if="!apercu"><NuxtLink to="/missions" class="bouton bouton-secondaire bouton-large">Trouver une mission</NuxtLink></p>
        <p v-if="!apercu && moi?.casquette_benevole" class="plus"><NuxtLink to="/benevole">Mes publications, mon attestation, mes réseaux</NuxtLink></p>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
.conteneur .marque-du-jour { margin: 14px 0 8px; }
.etroit { max-width: 560px; }
h1 { margin-bottom: 0; }
h2 { font-size: 1.2rem; margin: 0.2rem 0 0.6rem; }
h3 { font-size: 1.05rem; margin: 0.2rem 0 0.4rem; }
.vide { padding: 16px; margin: 14px 0; overflow: hidden; }
.vide .image { width: calc(100% + 32px); margin: -16px -16px 14px; }
.a-venir { margin-top: 22px; }
.a-venir ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.a-venir .aide { display: block; }
.conteneur .mes-evenements { margin: 18px 0; }
.plus { margin-top: 24px; }
.missions-a-prendre { margin: 22px 0; }
.missions-a-prendre h2 { margin: 0 0 8px; font-size: 1.25rem; }
.missions-a-prendre ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 16px; }
</style>
