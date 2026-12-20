<script setup lang="ts">
import type { EspaceDigital, Offre, Plan, SupportMission, SupportsBenevole } from '~/types/campagnes'

// Missions digitales du bénévole : les publications proposées par la direction (texte validé),
// celles qu'il a prises, et ses compteurs. Il publie sur son propre compte, s'il le veut bien.
useSeoMeta({ title: 'Missions digitales', robots: 'noindex' })
const { appeler, telecharger } = useApiCampagnes()
const { quandPret } = useMoi()
const espace = ref<EspaceDigital | null>(null)
const supports = ref<SupportsBenevole | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const tout = ref(false) // aussi les publications de plus d'une semaine

async function charger() {
  try {
    espace.value = await appeler<EspaceDigital>('/api/v1/espace-benevole/digital', {
      query: tout.value ? { tout: true } : {},
    })
    supports.value = await appeler<SupportsBenevole>('/api/v1/espace-benevole/fichiers')
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

/** L'offre d'une mission, pour remettre le texte et les consignes. */
function offreDe(plans: Plan[], offreId: string): Offre | null {
  for (const plan of plans) {
    const offre = plan.offres.find(o => o.id === offreId)
    if (offre) return offre
  }
  return null
}

const aProposer = (plan: Plan) => plan.offres.filter(o => !o.choisie && !o.mission_id)

/** Les réseaux d'un même texte forment une seule mission : ses vidéos d'abord, puis le réseau. */
function missionsDu(plan: Plan): { cle: string; titre: string; consignes: string; offres: Offre[]; videos: SupportMission[] }[] {
  const groupes = new Map<string, Offre[]>()
  for (const o of aProposer(plan)) {
    const cle = o.groupe !== undefined ? `g${o.groupe}` : o.id
    groupes.set(cle, [...(groupes.get(cle) ?? []), o])
  }
  return [...groupes.entries()].map(([cle, offres]) => {
    const videos = new Map<string, SupportMission>()
    for (const o of offres) for (const s of o.supports ?? []) if (s.type_mime.startsWith('video/')) videos.set(s.id, s)
    return {
      cle,
      titre: offres[0]!.titre.split(' · ')[0] ?? offres[0]!.titre,
      consignes: offres[0]!.consignes,
      offres,
      videos: [...videos.values()],
    }
  })
}
// Le réseau choisi pour chaque mission, avant de la prendre.
const reseauChoisi = reactive<Record<string, string>>({})
const offreChoisie = (offres: Offre[], cle: string) => offres.find(o => o.id === reseauChoisi[cle]) ?? null

// Les fichiers de la campagne qui ne sont joints à aucune mission (logos, fiches) : rangés en bas.
const supportsGeneraux = (reference: string) =>
  (supports.value?.campagnes ?? []).filter(k => k.reference === reference).flatMap(k => k.fichiers).filter(f => !f.contenu)
// Sur un téléphone, aujourd'hui et demain d'abord ; les jours suivants sur demande.
const suivants = ref(false)
const demain = () => new Date(Date.now() + 86_400_000).toISOString().slice(0, 10)
const proposables = (plans: Plan[]) => plans.filter(x => x.ouvert && aProposer(x).length)
const prochains = (plans: Plan[]) => proposables(plans).filter(x => suivants.value || x.jour <= demain())
/** Les plans proposés, regroupés par jour : toutes les missions d'un jour dans une seule grille. */
function parJour(plans: Plan[]): { jour: string; plans: Plan[] }[] {
  const jours = new Map<string, Plan[]>()
  for (const plan of prochains(plans)) jours.set(plan.jour, [...(jours.get(plan.jour) ?? []), plan])
  return [...jours.entries()].map(([jour, liste]) => ({ jour, plans: liste }))
}
const plusTard = (plans: Plan[]) => suivants.value ? 0 : proposables(plans).filter(x => x.jour > demain()).length

/** Prendre la publication pour tous ses réseaux à la fois (dans la limite du plan). */
async function prendre(plan: Plan, offres: Offre[]) {
  erreur.value = message.value = ''
  envoi.value = true
  const prises = offres.slice(0, Math.max(plan.restants ?? 1, 1))
  try {
    await appeler('/api/v1/espace-benevole/digital/choix', {
      method: 'POST', body: { plan_id: plan.id, offres: prises.map(o => o.id) },
    })
    message.value = `C'est noté : « ${prises[0]!.titre.split(' · ')[0]} » est dans vos publications. Téléchargez, publiez, puis déclarez vos compteurs le soir.`
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
    await charger()
  }
}

// --- Mes réseaux : cochés une fois, gardés sur ce téléphone seulement ------------------------
// Ils servent à montrer à chacun les publications faites pour ses réseaux, rien d'autre : ils ne
// partent pas sur le serveur.
const RESEAUX_PERSO = [
  { cle: 'whatsapp', nom: 'WhatsApp' }, { cle: 'facebook', nom: 'Facebook' }, { cle: 'tiktok', nom: 'TikTok' },
  { cle: 'instagram', nom: 'Instagram' }, { cle: 'youtube', nom: 'YouTube' }, { cle: 'snapchat', nom: 'Snapchat' },
  { cle: 'linkedin', nom: 'LinkedIn' }, { cle: 'x', nom: 'X' },
]
const CLE_RESEAUX = 'campagnes:mes-reseaux'
const mesReseaux = ref<string[] | null>(null)
const coches = ref<string[]>([])
const modifierReseaux = ref(false)
onMounted(() => {
  try {
    const lus = JSON.parse(localStorage.getItem(CLE_RESEAUX) ?? 'null')
    if (Array.isArray(lus)) { mesReseaux.value = lus.filter(x => typeof x === 'string'); coches.value = [...mesReseaux.value] }
  } catch { /* rien de lisible : la question est posée */ }
})
function enregistrerReseaux() {
  mesReseaux.value = [...coches.value]
  try { localStorage.setItem(CLE_RESEAUX, JSON.stringify(mesReseaux.value)) } catch { /* navigation privée */ }
  modifierReseaux.value = false
}
const nomsMesReseaux = computed(() => RESEAUX_PERSO.filter(r => mesReseaux.value?.includes(r.cle)).map(r => r.nom).join(', '))
const pourMoi = (offres: Offre[]) => offres.filter(o => mesReseaux.value?.includes(o.reseau))
const libelleOffre = (o: Offre) => `${o.nom_format} ${o.nom_reseau}`

/** Le conseil de format, d'après les dimensions du premier visuel de la mission. */
function conseilFormat(videos: SupportMission[], offres: Offre[]): string {
  const s = [...videos, ...offres.flatMap(o => o.supports ?? [])].find(x => x.largeur && x.hauteur)
  if (!s) return ''
  const r = s.hauteur! / s.largeur!
  if (r >= 1.6) return 'Format vertical 9:16 : le mieux pour les Reels, les stories, TikTok et le statut WhatsApp.'
  if (r >= 1.15) return 'Format 4:5 : le mieux pour les publications et carrousels Instagram et Facebook.'
  if (r >= 0.9) return 'Format carré 1:1 : le mieux pour les publications Facebook et Instagram.'
  return 'Format horizontal 16:9 : le mieux pour YouTube et les vidéos Facebook.'
}

const ouvert = reactive<Record<string, boolean>>({})

// --- Relayer sur WhatsApp ce qui n'est pas fait pour ses réseaux ------------------------------
function texteRelais(offres: Offre[]): string {
  const o = offres.find(x => x.texte_publication) ?? offres[0]
  const tiktok = offres.find(x => x.lien_tiktok)?.lien_tiktok ?? ''
  return [o?.texte_publication ?? '', tiktok ? `Regardez la vidéo et abonnez-vous à notre TikTok : ${tiktok}` : ''].filter(Boolean).join('\n\n')
}
const lienWhatsApp = (offres: Offre[]) => `https://wa.me/?text=${encodeURIComponent(texteRelais(offres))}`
async function telechargerVideo(v: SupportMission) {
  erreur.value = ''
  try { await telecharger(`/api/v1/fichiers/${v.id}`, v.nom) } catch (e) { erreur.value = messageApi(e) }
}

/** Un relevé vient d'être envoyé : la carte de la mission le dit, la page se relit. */
async function apresReleve() {
  message.value = ''
  await charger()
}

quandPret(charger, ['benevole'])
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="['benevole']">
      <h1>Missions digitales</h1>
      <p class="rappel">
        Vous publiez sur votre propre compte, avec le texte validé. Personne ne vous demande votre mot de passe.
        Vous pouvez joindre une capture d'écran de votre publication en preuve : c'est facultatif.
        <NuxtLink to="/benevole">Missions de terrain</NuxtLink>
      </p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <p v-if="espace && !espace.campagnes.length" class="aide">Aucune campagne ne vous est confiée pour le moment.</p>

      <section v-if="espace && (mesReseaux === null || modifierReseaux)" class="carte mes-reseaux" aria-labelledby="titre-reseaux">
        <h2 id="titre-reseaux">Où publiez-vous ?</h2>
        <p>Cochez vos réseaux. Vous verrez seulement les publications faites pour eux.</p>
        <div class="cases-reseaux">
          <label v-for="r in RESEAUX_PERSO" :key="r.cle" class="case-reseau" :class="{ coche: coches.includes(r.cle) }">
            <input v-model="coches" type="checkbox" :value="r.cle"> {{ r.nom }}
          </label>
        </div>
        <button type="button" class="bouton" :disabled="!coches.length" @click="enregistrerReseaux">Voir mes missions</button>
        <p class="aide">Gardé sur ce téléphone seulement. Vous pourrez le changer.</p>
      </section>
      <p v-else-if="espace && mesReseaux" class="mes-reseaux-resume">
        <strong>Mes réseaux :</strong> {{ nomsMesReseaux }}
        <button type="button" class="bouton-texte" @click="coches = [...mesReseaux]; modifierReseaux = true">Changer</button>
      </p>

      <template v-if="mesReseaux !== null && !modifierReseaux">
      <section v-for="c in espace?.campagnes ?? []" :key="c.reference" class="campagne">
        <h2>{{ c.nom }}</h2>
        <p v-if="!c.ouverte" class="aide">Cette campagne est clôturée.</p>
        <p v-else-if="c.en_pause" class="alerte alerte-info" role="note">Cette campagne est en pause : pas de nouvelle publication pour le moment. Vous pouvez toujours déclarer celles que vous avez faites.</p>
        <template v-for="j in parJour(c.plans)" :key="j.jour">
          <h3>Proposé pour {{ j.jour === aujourdHui() ? 'aujourd\'hui' : jourLong(j.jour) }}</h3>
          <div class="grille-missions">
            <template v-for="p in j.plans" :key="p.id">
              <template v-for="m in missionsDu(p)" :key="m.cle">
                <article v-if="pourMoi(m.offres).length" class="carte ligne mission">
                  <div v-if="m.videos.length" class="videos">
                    <LecteurVideo v-for="v in m.videos" :key="v.id" :video="v" />
                  </div>
                  <header><h4>{{ m.titre }}</h4></header>
                  <p class="pret-pour"><span class="aide">Prête pour :</span> <span v-for="o in pourMoi(m.offres)" :key="o.id" class="etiquette">{{ libelleOffre(o) }}</span></p>
                  <p class="aide">
                    <template v-if="!p.restants">Vous avez pris tout ce que ce plan permet.</template>
                    <template v-else-if="p.max_choix === 1">Choisissez une publication.</template>
                    <template v-else>Vous pouvez encore en prendre {{ p.restants }}.</template>
                  </p>
                  <button v-if="!ouvert[m.cle]" type="button" class="bouton" @click="ouvert[m.cle] = true; reseauChoisi[m.cle] = pourMoi(m.offres)[0]!.id">Télécharger et publier</button>
                  <template v-else>
                    <p v-if="conseilFormat(m.videos, m.offres)" class="conseil">{{ conseilFormat(m.videos, m.offres) }} Ce que vous téléchargez convient à : {{ pourMoi(m.offres).map(libelleOffre).join(', ') }}.</p>
                    <p v-if="m.consignes" class="aide">{{ m.consignes }}</p>
                    <div v-if="pourMoi(m.offres).length > 1" class="legendes" role="group" aria-label="Légende pour">
                      <span class="aide">Légende pour :</span>
                      <button
                        v-for="o in pourMoi(m.offres)" :key="o.id" type="button" class="onglet"
                        :aria-pressed="reseauChoisi[m.cle] === o.id" @click="reseauChoisi[m.cle] = o.id"
                      >{{ libelleOffre(o) }}</button>
                    </div>
                    <PartageReseau
                      v-if="offreChoisie(m.offres, m.cle)" :offre="offreChoisie(m.offres, m.cle)!"
                      :autres="pourMoi(m.offres).filter(o => o.id !== reseauChoisi[m.cle])"
                    >
                      <button type="button" class="bouton bouton-secondaire bouton-petit" :disabled="envoi || !p.restants" @click="prendre(p, pourMoi(m.offres))">Je prends cette publication</button>
                    </PartageReseau>
                  </template>
                </article>
                <article v-else-if="mesReseaux?.includes('whatsapp') && m.videos.length" class="carte ligne mission relais">
                  <div class="videos">
                    <LecteurVideo v-for="v in m.videos" :key="v.id" :video="v" />
                  </div>
                  <header><h4>{{ m.titre }}</h4></header>
                  <p class="aide">Faite pour {{ [...new Set(m.offres.map(o => o.nom_reseau))].join(', ') }}. Vous pouvez quand même la relayer sur WhatsApp<template v-if="m.offres.some(o => o.lien_tiktok)">, avec le lien de notre TikTok</template>.</p>
                  <blockquote class="texte-relais">{{ texteRelais(m.offres) }}</blockquote>
                  <div class="boutons">
                    <button v-for="v in m.videos" :key="v.id" type="button" class="bouton bouton-secondaire bouton-petit" @click="telechargerVideo(v)">Télécharger la vidéo</button>
                    <a class="bouton bouton-petit" :href="lienWhatsApp(m.offres)" target="_blank" rel="noopener noreferrer">Relayer sur WhatsApp</a>
                  </div>
                </article>
              </template>
            </template>
          </div>
        </template>

        <div v-if="plusTard(c.plans)" class="boutons">
          <button type="button" class="bouton bouton-secondaire bouton-petit" @click="suivants = true">
            Voir les jours suivants ({{ plusTard(c.plans) }})
          </button>
        </div>

        <DeclarationDuSoir :missions="c.missions" :campagne="c.reference" @envoye="apresReleve" />

        <h3>Mes publications</h3>
        <p v-if="!c.missions.length" class="aide">
          Vous n'avez encore pris aucune publication.
          <template v-if="!c.plans.some(x => x.ouvert)">La direction n'en propose pas pour le moment : revenez le jour de la campagne.</template>
        </p>
        <div class="liste-cartes">
          <ReleveMission
            v-for="m in c.missions" :key="m.id" :mission="m" :offre="offreDe(c.plans, m.offre_id)"
            :ouverte="c.ouverte" @enregistre="apresReleve"
          />
        </div>
        <template v-if="supportsGeneraux(c.reference).length">
          <h3>Autres supports de la campagne</h3>
          <p class="aide">Logos, fiches et visuels validés par la direction, joints à aucune mission. Publiez-les tels quels, sans les modifier.</p>
          <ListeFichiers :fichiers="supportsGeneraux(c.reference)" />
        </template>
      </section>
      </template>
      <div v-if="espace?.plus_anciennes" class="boutons anciennes">
        <button type="button" class="bouton bouton-secondaire" @click="tout = true; charger()">Voir aussi mes publications plus anciennes</button>
      </div>
      <p v-if="espace" class="aide bas">Un compteur de 0 à 4 se déclare « {{ espace.petit_nombre }} ». {{ espace.avertissement }}</p>
    </AccesRole>
  </section>
</template>

<style scoped>
h1 { font-size: 1.6rem; }
h2 { font-size: 1.3rem; margin: 1.4rem 0 0.4rem; }
h3 { font-size: 1.08rem; margin: 1.2rem 0 0.4rem; }
h4 { margin: 0; font-size: 1.02rem; }
blockquote { margin: 4px 0; padding: 8px 12px; border-left: 3px solid var(--primaire); background: var(--fond-doux); border-radius: 0 8px 8px 0; }
.bas { margin-top: 20px; }
/* Les visuels d'abord : une colonne sur téléphone, trois sur ordinateur, le texte sous le visuel. */
.grille-missions { display: grid; gap: 16px; grid-template-columns: 1fr; align-items: start; }
@media (min-width: 900px) { .grille-missions { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
.mission { display: grid; gap: 10px; align-content: start; }
.videos { display: grid; gap: 12px; }
.anciennes { justify-content: center; margin-top: 16px; }
.mes-reseaux { display: grid; gap: 12px; margin: 12px 0; }
.mes-reseaux h2 { margin: 0; }
.mes-reseaux p { margin: 0; }
.cases-reseaux { display: grid; gap: 8px; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); }
.case-reseau { display: flex; align-items: center; gap: 10px; min-height: 52px; padding: 0 14px; border: 2px solid var(--bordure); border-radius: 12px; font-weight: 700; font-size: 1.05rem; cursor: pointer; background: #fff; }
.case-reseau.coche { border-color: var(--primaire); background: var(--fond-doux); }
.case-reseau input { width: 20px; height: 20px; }
.mes-reseaux-resume { margin: 8px 0; }
.bouton-texte { border: 0; background: none; padding: 4px 6px; color: var(--primaire); font: inherit; font-weight: 600; text-decoration: underline; cursor: pointer; min-height: 44px; }
.pret-pour { margin: 0; display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.etiquette { padding: 3px 10px; border-radius: 999px; background: var(--fond-doux); font-size: 0.85rem; font-weight: 600; }
.conseil { margin: 0; padding: 8px 12px; border-radius: 10px; background: var(--fond-doux); font-size: 0.92rem; }
.legendes { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.onglet { min-height: 40px; padding: 0 12px; border-radius: 999px; border: 1px solid var(--bordure); background: #fff; font-weight: 600; cursor: pointer; }
.onglet[aria-pressed="true"] { border-color: var(--primaire); background: var(--fond-doux); }
.texte-relais { white-space: pre-line; }
</style>
