<script setup lang="ts">
import type { ApercuBenevole, EspaceDigital, FichierRemis, MissionDigitale, Offre, Plan, Role, SupportsBenevole } from '~/types/campagnes'

// « Aujourd'hui » : le seul écran dont un bénévole a besoin pendant une campagne digitale. Sa
// publication du jour, le texte à copier, la vidéo, et « J'ai publié ». Le reste (compteurs,
// missions de terrain, jours passés) reste à un lien, en bas.
useSeoMeta({ title: 'Aujourd\'hui', robots: 'noindex' })
const { appeler, telecharger } = useApiCampagnes()
const { moi, quandPret } = useMoi()
const espace = ref<EspaceDigital | null>(null)
const supports = ref<SupportsBenevole | null>(null)
const erreur = ref('')
const envoi = ref<string | null>(null) // l'offre ou la mission en cours d'envoi
const copiee = ref<string | null>(null)
const recue = ref<string | null>(null) // la mission que l'on vient de déclarer publiée
// « ?apercu=CA-101 » : la coordination voit l'écran d'un bénévole qui n'a encore rien pris.
// Lecture seule : les gestes du bénévole ne partent pas.
const route = useRoute()
const apercu = computed(() => typeof route.query.apercu === 'string' ? route.query.apercu : '')
const roles = computed<Role[]>(() => apercu.value ? ['proprietaire', 'direction'] : ['benevole'])
const apercuDe = ref<ApercuBenevole | null>(null)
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
const duJour = (c: Campagne) => c.missions.filter(m => m.jour === jour && m.statut !== 'annulee')
const planDuJour = (c: Campagne) => c.plans.find(p => p.jour === jour && p.ouvert)
const aChoisir = (c: Campagne) => {
  const p = planDuJour(c)
  return p && p.restants ? p.offres.filter(o => !o.choisie && !o.mission_id) : []
}
const prochainJour = (c: Campagne) => c.plans.filter(p => p.jour > jour && p.ouvert).map(p => p.jour).sort()[0]
const rien = computed(() => !!espace.value && ouvertes.value.every(c => !duJour(c).length && !aChoisir(c).length))

function offreDe(c: Campagne, m: MissionDigitale): Offre | null {
  for (const p of c.plans) {
    const o = p.offres.find(x => x.id === m.offre_id)
    if (o) return o
  }
  return null
}

/** Les vidéos et visuels remis pour la campagne : ceux joints à ce texte d'abord. */
function medias(c: Campagne, titre: string): FichierRemis[] {
  const kit = supports.value?.campagnes.find(k => k.reference === c.reference)?.fichiers ?? []
  const visibles = kit.filter(f => f.type.startsWith('video/') || f.type.startsWith('image/'))
  const joints = visibles.filter(f => f.contenu && f.contenu === titre)
  return joints.length ? joints : visibles
}

const estVideo = (f: FichierRemis) => f.type.startsWith('video/')
const lienVideo = (o: Offre) => /vid/i.test(`${o.format} ${o.nom_format}`) ? 'Ouvrir la vidéo' : 'Ouvrir le visuel'
const taille = (octets: number) => octets >= 1_000_000 ? `${(octets / 1_000_000).toFixed(1).replace('.', ',')} Mo` : `${Math.max(1, Math.round(octets / 1000))} Ko`

async function copier(cle: string, texte: string) {
  erreur.value = ''
  try {
    await navigator.clipboard.writeText(texte)
    copiee.value = cle
    setTimeout(() => { if (copiee.value === cle) copiee.value = null }, 4000)
  } catch {
    erreur.value = 'La copie automatique est bloquée sur ce téléphone : appuyez longuement sur le texte pour le copier.'
  }
}

async function obtenir(f: FichierRemis) {
  erreur.value = ''
  envoi.value = f.id
  try {
    await telecharger(`/api/v1/fichiers/${f.id}`, f.nom)
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = null
  }
}

async function prendre(plan: Plan, offre: Offre) {
  erreur.value = ''
  if (apercu.value) {
    note.value = SANS_EFFET
    return
  }
  envoi.value = offre.id
  try {
    await appeler('/api/v1/espace-benevole/digital/choix', { method: 'POST', body: { plan_id: plan.id, offres: [offre.id] } })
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
        <!-- Ma publication du jour, déjà choisie. -->
        <article v-for="m in duJour(c)" :key="m.id" class="carte publication">
          <p class="sur-titre">{{ c.nom }} · {{ m.nom_reseau }}</p>
          <h2>{{ m.titre }}</h2>
          <template v-if="offreDe(c, m)?.texte_publication">
            <p class="etape">1. Copiez le texte</p>
            <blockquote>{{ offreDe(c, m)?.texte_publication }}<template v-if="offreDe(c, m)?.mots_cles"><br>{{ offreDe(c, m)?.mots_cles }}</template></blockquote>
            <button type="button" class="bouton bouton-secondaire bouton-large" @click="copier(m.id, [offreDe(c, m)?.texte_publication, offreDe(c, m)?.mots_cles].filter(Boolean).join('\n\n'))">
              {{ copiee === m.id ? '✓ Texte copié' : 'Copier le texte' }}
            </button>
            <template v-if="medias(c, m.titre).length || offreDe(c, m)?.lien_ressource">
              <p class="etape">2. Prenez la vidéo ou l'image</p>
              <button
                v-for="f in medias(c, m.titre)" :key="f.id" type="button" class="bouton bouton-secondaire bouton-large"
                :disabled="envoi === f.id" @click="obtenir(f)"
              >
                {{ estVideo(f) ? 'Télécharger la vidéo' : 'Télécharger l\'image' }} ({{ taille(f.taille) }})
              </button>
              <a v-if="offreDe(c, m)?.lien_ressource" :href="offreDe(c, m)?.lien_ressource" target="_blank" rel="noopener noreferrer" class="bouton bouton-secondaire bouton-large">{{ lienVideo(offreDe(c, m)!) }}</a>
            </template>
            <p class="etape">{{ medias(c, m.titre).length || offreDe(c, m)?.lien_ressource ? '3' : '2' }}. Publiez sur votre {{ m.nom_reseau }}, puis revenez ici</p>
            <p v-if="offreDe(c, m)?.consignes" class="aide">{{ offreDe(c, m)?.consignes }}</p>
          </template>
          <p v-else class="alerte alerte-info" role="note">Le texte est en cours de nouvelle validation : attendez avant de publier.</p>

          <div v-if="!m.releve && attend(m.id)" class="fait attente" role="status">
            <strong>✓ Noté sur votre téléphone.</strong>
            <span>Pas de réseau pour l'instant : ce sera envoyé tout seul dès qu'il revient. Gardez cette page ouverte ou revenez plus tard, avant le {{ formaterDateHeure(m.rapports_jusquau) }}.</span>
          </div>
          <div v-else-if="m.releve" class="fait" role="status">
            <strong>✓ {{ recue === m.id ? 'Merci ! C\'est noté.' : 'Publié. Merci !' }}</strong>
            <NuxtLink to="/benevole/digital">Ajouter mes vues et partages (si vous les voyez)</NuxtLink>
          </div>
          <button
            v-else-if="offreDe(c, m)?.texte_publication" type="button" class="bouton bouton-large grand"
            :disabled="envoi === m.id" @click="publie(m)"
          >
            J'ai publié
          </button>
        </article>

        <!-- Rien de choisi encore : les publications proposées pour aujourd'hui. -->
        <template v-if="aChoisir(c).length">
          <h2 class="choix">{{ duJour(c).length ? 'Vous pouvez en publier une autre' : 'Choisissez votre publication du jour' }}</h2>
          <p v-if="estAujourdHui(planDuJour(c)?.fermeture)" class="aide">À choisir avant {{ heureDe(planDuJour(c)?.fermeture) }}.</p>
          <article v-for="o in aChoisir(c)" :key="o.id" class="carte publication">
            <p class="sur-titre">{{ c.nom }} · {{ o.nom_reseau }}</p>
            <h3>{{ o.titre }}</h3>
            <blockquote v-if="o.texte_publication" class="apercu">{{ o.texte_publication }}</blockquote>
            <button type="button" class="bouton bouton-large" :disabled="envoi === o.id" @click="prendre(planDuJour(c)!, o)">
              Je publie celle-ci
            </button>
          </article>
        </template>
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
.choix { margin-top: 1.4rem; }
.publication { padding: 16px; margin: 14px 0; display: grid; gap: 10px; }
.publication .sur-titre { margin: 0; }
.etape { margin: 6px 0 0; font-weight: 700; }
blockquote { margin: 0; padding: 10px 12px; border-left: 3px solid var(--primaire); background: var(--fond-doux); border-radius: 0 8px 8px 0; white-space: pre-wrap; user-select: all; }
.apercu { max-height: 6.5em; overflow: hidden; }
.bouton-large { text-align: center; }
.grand { font-size: 1.15rem; padding-block: 14px; margin-top: 6px; }
.fait { display: grid; gap: 6px; padding: 12px; border-radius: 8px; background: var(--succes-clair, #e8f5ee); color: var(--succes, #1d7a46); }
.fait a { color: inherit; }
.vide { padding: 16px; margin: 14px 0; }
.plus { display: flex; flex-wrap: wrap; gap: 6px 16px; margin-top: 24px; font-size: 0.95rem; }
</style>
