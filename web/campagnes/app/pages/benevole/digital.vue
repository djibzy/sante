<script setup lang="ts">
import type { EspaceDigital, Offre, Plan, SupportMission, SupportsBenevole } from '~/types/campagnes'

// Missions digitales du bénévole : les publications proposées par la direction (texte validé),
// celles qu'il a prises, et ses compteurs. Il publie sur son propre compte, s'il le veut bien.
useSeoMeta({ title: 'Missions digitales', robots: 'noindex' })
const { appeler } = useApiCampagnes()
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

async function prendre(plan: Plan, offre: Offre) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler('/api/v1/espace-benevole/digital/choix', {
      method: 'POST', body: { plan_id: plan.id, offres: [offre.id] },
    })
    message.value = `C'est noté : « ${offre.titre} » est dans vos publications. Téléchargez tout, publiez, puis déclarez vos compteurs.`
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
    await charger()
  }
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

      <section v-for="c in espace?.campagnes ?? []" :key="c.reference" class="campagne">
        <h2>{{ c.nom }}</h2>
        <p v-if="!c.ouverte" class="aide">Cette campagne est clôturée.</p>
        <p v-else-if="c.en_pause" class="alerte alerte-info" role="note">Cette campagne est en pause : pas de nouvelle publication pour le moment. Vous pouvez toujours déclarer celles que vous avez faites.</p>
        <template v-for="j in parJour(c.plans)" :key="j.jour">
          <h3>Proposé pour {{ j.jour === aujourdHui() ? 'aujourd\'hui' : jourLong(j.jour) }}</h3>
          <div class="grille-missions">
            <template v-for="p in j.plans" :key="p.id">
              <article v-for="m in missionsDu(p)" :key="m.cle" class="carte ligne mission">
                <div v-if="m.videos.length" class="videos">
                  <LecteurVideo v-for="v in m.videos" :key="v.id" :video="v" />
                </div>
                <header><h4>{{ m.titre }}</h4></header>
                <p class="aide">
                  <template v-if="!p.restants">Vous avez pris tout ce que ce plan permet.</template>
                  <template v-else-if="p.max_choix === 1">Choisissez une publication.</template>
                  <template v-else>Vous pouvez encore en prendre {{ p.restants }}.</template>
                </p>
                <p v-if="m.consignes" class="aide">{{ m.consignes }}</p>
                <fieldset class="reseaux">
                  <legend>Où allez-vous publier ?</legend>
                  <div class="choix-reseaux">
                    <label v-for="o in m.offres" :key="o.id" class="choix-reseau" :class="{ coche: reseauChoisi[m.cle] === o.id }">
                      <input v-model="reseauChoisi[m.cle]" type="radio" :name="`reseau-${p.id}-${m.cle}`" :value="o.id">
                      {{ o.nom_reseau }} · {{ o.nom_format }}
                    </label>
                  </div>
                </fieldset>
                <PartageReseau
                  v-if="offreChoisie(m.offres, m.cle)" :offre="offreChoisie(m.offres, m.cle)!"
                  :autres="m.offres.filter(o => o.id !== reseauChoisi[m.cle])"
                >
                  <button type="button" class="bouton bouton-secondaire bouton-petit" :disabled="envoi || !p.restants" @click="prendre(p, offreChoisie(m.offres, m.cle)!)">Je prends cette publication</button>
                </PartageReseau>
                <p v-else class="aide">Choisissez un réseau : ses miniatures, sa légende et le bouton « Tout télécharger » s'affichent ici.</p>
              </article>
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
.reseaux { border: 0; padding: 0; margin: 0; }
.reseaux legend { font-weight: 700; margin-bottom: 6px; }
.choix-reseaux { display: flex; flex-wrap: wrap; gap: 8px; }
.choix-reseau { display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px; border: 1px solid var(--bordure); border-radius: 999px; cursor: pointer; }
.choix-reseau.coche { border-color: var(--primaire); background: var(--fond-doux); font-weight: 600; }
.anciennes { justify-content: center; margin-top: 16px; }
</style>
