<script setup lang="ts">
import type { ApercuBenevole, EspaceDigital, MissionDigitale, Offre, Plan, Role, SupportMission, SupportsBenevole } from '~/types/campagnes'

// « Aujourd'hui » : le seul écran dont un bénévole a besoin pendant une campagne digitale. Ses
// missions du jour, chacune dans le même ordre (MissionBenevole) : il la prend, dit où il publie,
// prend son kit, copie le texte, publie. Le reste (compteurs, missions de terrain, jours passés)
// reste à un lien, en bas.
useSeoMeta({ title: 'Aujourd\'hui', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { moi, quandPret } = useMoi()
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
    const [e, s] = await Promise.all([
      appeler<EspaceDigital>('/api/v1/espace-benevole/digital'),
      appeler<SupportsBenevole>('/api/v1/espace-benevole/fichiers'),
    ])
    espace.value = e
    supports.value = s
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
      liste.push({ cle: `${p.id}-${cle}`, plan: p, titre: offres[0]!.titre.split(' · ')[0] ?? offres[0]!.titre, offres: offres.map(o => kit(c, o)), missions })
    }
  }
  return liste.sort((a, b) => Number(!a.missions.length) - Number(!b.missions.length))
}
const rien = computed(() => !!espace.value && ouvertes.value.every(c => !groupes(c).length))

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

async function prendre(plan: Plan, offres: Offre[]) {
  erreur.value = ''
  if (apercu.value) {
    note.value = SANS_EFFET
    return
  }
  envoi.value = 'prendre'
  try {
    await appeler('/api/v1/espace-benevole/digital/choix', { method: 'POST', body: { plan_id: plan.id, offres: offres.map(o => o.id) } })
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = null
    await charger()
  }
}

/** « J'ai publié » : un seul geste, sans compteur. Les chiffres s'ajoutent plus tard, si l'on veut. */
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
    if (estSansReseau(e)) mettreDeCote({ affectation_id: m.id, publie_le: maintenant })
    else erreur.value = messageApi(e)
  } finally {
    envoi.value = null
    await charger()
  }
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
      <MesRappels v-if="!apercu" />
      <p v-if="reseauRevenu" class="alerte alerte-succes" role="status">
        Le réseau est revenu : {{ reseauRevenu }} publication{{ reseauRevenu > 1 ? 's' : '' }} notée{{ reseauRevenu > 1 ? 's' : '' }} sans réseau {{ reseauRevenu > 1 ? 'sont parties' : 'est partie' }}.
      </p>
      <p v-if="refusEnvoi.length" class="alerte alerte-erreur" role="alert">
        {{ refusEnvoi.length > 1 ? `${refusEnvoi.length} publications notées sans réseau n'ont pas été enregistrées` : 'Une publication notée sans réseau n\'a pas été enregistrée' }} : {{ refusEnvoi[0] }}
      </p>

      <template v-for="c in ouvertes" :key="c.reference">
        <MarqueCampagne class="marque-du-jour" :reference="c.reference" :nom="c.nom" :identite="c.identite" niveau="p" :taille="40" />
        <MissionBenevole
          v-for="g in groupes(c)" :key="g.cle"
          :campagne="c.nom" :titre="g.titre" :offres="g.offres" :missions="g.missions"
          :restants="g.plan.restants ?? 0" :fermeture="g.plan.fermeture" :apercu="!!apercu"
          :envoi="envoi" :attend="attend" :recue="recue"
          @prendre="offres => prendre(g.plan, offres)" @publie="publie"
        />
      </template>

      <div v-if="rien" class="carte vide">
        <h2>Rien à publier aujourd'hui</h2>
        <p>
          <template v-for="c in ouvertes.filter(x => prochainJour(x))" :key="c.reference">
            Prochaine publication {{ jourLong(prochainJour(c)) }}.
          </template>
          Vous recevrez un message le matin quand votre publication sera prête.
        </p>
      </div>

      <nav v-if="!apercu" class="plus" aria-label="Autres pages">
        <NuxtLink to="/benevole/digital">Le soir : mes compteurs, sur un seul écran</NuxtLink>
        <NuxtLink to="/benevole">Mes missions de terrain</NuxtLink>
        <NuxtLink to="/bibliotheque">Bibliothèque : textes et visuels à partager</NuxtLink>
        <NuxtLink to="/benevole/signalement">Signaler un problème</NuxtLink>
      </nav>
    </AccesRole>
  </section>
</template>

<style scoped>
.conteneur .marque-du-jour { margin: 14px 0 8px; }
.etroit { max-width: 560px; }
h1 { font-size: 1.6rem; margin-bottom: 0; }
h2 { font-size: 1.2rem; margin: 0.2rem 0 0.6rem; }
h3 { font-size: 1.05rem; margin: 0.2rem 0 0.4rem; }
.vide { padding: 16px; margin: 14px 0; }
.plus { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-top: 24px; font-size: 0.95rem; }
</style>
