<script setup lang="ts">
import type { EspaceDigital, Offre, Plan, SupportsBenevole } from '~/types/campagnes'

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
// Sur un téléphone, aujourd'hui et demain d'abord ; les jours suivants sur demande.
const suivants = ref(false)
const demain = () => new Date(Date.now() + 86_400_000).toISOString().slice(0, 10)
const proposables = (plans: Plan[]) => plans.filter(x => x.ouvert && aProposer(x).length)
const prochains = (plans: Plan[]) => proposables(plans).filter(x => suivants.value || x.jour <= demain())
const plusTard = (plans: Plan[]) => suivants.value ? 0 : proposables(plans).filter(x => x.jour > demain()).length

async function prendre(plan: Plan, offre: Offre) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler('/api/v1/espace-benevole/digital/choix', {
      method: 'POST', body: { plan_id: plan.id, offres: [offre.id] },
    })
    message.value = `C'est noté : « ${offre.titre} » est dans vos publications. Publiez, puis déclarez vos compteurs.`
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
        <template v-for="kit in (supports?.campagnes ?? []).filter(k => k.reference === c.reference && k.fichiers.length)" :key="kit.reference">
          <h3>Supports à télécharger</h3>
          <p class="aide">Visuels, audios et fiches validés par la direction. Publiez-les tels quels, sans les modifier.</p>
          <ListeFichiers :fichiers="kit.fichiers" />
        </template>

        <template v-for="p in prochains(c.plans)" :key="p.id">
          <h3>Proposé pour {{ p.jour === aujourdHui() ? 'aujourd\'hui' : jourLong(p.jour) }}</h3>
          <p class="aide">
            <template v-if="!p.restants">Vous avez pris tout ce que ce plan permet.</template>
            <template v-else-if="p.max_choix === 1">Choisissez une publication.</template>
            <template v-else>Vous pouvez encore en prendre {{ p.restants }}.</template>
          </p>
          <div class="liste-cartes">
            <article v-for="o in aProposer(p)" :key="o.id" class="carte ligne">
              <header><h4>{{ o.nom_reseau }} · {{ o.nom_format }}</h4></header>
              <p>{{ o.titre }}</p>
              <p v-if="o.consignes" class="aide">{{ o.consignes }}</p>
              <blockquote v-if="o.texte_publication">{{ o.texte_publication }}</blockquote>
              <div class="boutons">
                <button type="button" class="bouton bouton-petit" :disabled="envoi || !p.restants" @click="prendre(p, o)">Je prends cette publication</button>
              </div>
            </article>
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
.anciennes { justify-content: center; margin-top: 16px; }
</style>
