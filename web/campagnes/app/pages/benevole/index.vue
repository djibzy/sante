<script setup lang="ts">
import type { EngagementCampagne, Engagements, EspaceBenevole, EspaceDigital, Offre, SupportsBenevole } from '~/types/campagnes'

// « Moi » : tout ce qui n'est pas une chose à faire aujourd'hui (décision D74). En vue : mon
// attestation et mes réseaux. Le reste s'ouvre d'un geste, sur la même page (`?voir=…`) : mes
// publications et mes points, les textes et images à partager, signaler un problème.
useSeoMeta({ title: 'Moi', robots: 'noindex' })
const { appeler, telecharger } = useApiCampagnes()
const { quandPret } = useMoi()
const route = useRoute()
const espace = ref<EspaceBenevole | null>(null)
const engagements = ref<Engagements | null>(null)
const digital = ref<EspaceDigital | null>(null)
const supports = ref<SupportsBenevole | null>(null)
const tout = ref(false) // aussi les publications de plus d'une semaine
const avis = reactive<Record<string, Record<string, number>>>({})
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const { mesReseaux, garder } = useMesReseaux()
const reseaux = computed({ get: () => mesReseaux.value ?? [], set: garder })

const VOLETS = [
  { cle: 'publications', nom: 'Mes publications et mes points', aide: 'Corriger un chiffre, ajouter une capture' },
  { cle: 'textes', nom: 'Textes et images à partager', aide: 'La bibliothèque et le kit photo' },
  { cle: 'signalement', nom: 'Signaler un problème', aide: 'Lu par la direction seulement' },
]
const volet = computed(() => VOLETS.find(v => v.cle === route.query.voir) ?? null)

// La barre couvre la durée de la campagne (sinon le seuil) ; le trait marque le seuil.
const largeur = (jours: number, c: EngagementCampagne) =>
  Math.min(100, Math.round((100 * jours) / Math.max(1, c.progression.jours_campagne ?? c.progression.jours_requis)))
const jusquAu = (c: EngagementCampagne) => (c.conservation_jusqu_au ? jourLong(c.conservation_jusqu_au) : null)
const identiteDe = (reference: string) => espace.value?.campagnes.find(c => c.reference === reference)?.identite ?? null
const passees = computed(() => (espace.value?.missions ?? []).filter(m => m.statut === 'annulee' || m.statut === 'realisee'))

async function charger() {
  try {
    const [e, g] = await Promise.all([
      appeler<EspaceBenevole>('/api/v1/espace-benevole'),
      appeler<Engagements>('/api/v1/espace-benevole/engagements'),
    ])
    for (const c of g.campagnes) avis[c.reference] ??= {}
    espace.value = e
    engagements.value = g
    await chargerLeVolet()
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
/** Un volet ne se charge qu'à son ouverture : la page reste légère sur un petit réseau. */
async function chargerLeVolet() {
  try {
    if (volet.value?.cle === 'publications')
      digital.value = await appeler<EspaceDigital>('/api/v1/espace-benevole/digital', { query: tout.value ? { tout: true } : {} })
    else if (volet.value?.cle === 'textes')
      supports.value ??= await appeler<SupportsBenevole>('/api/v1/espace-benevole/fichiers')
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
watch(() => route.query.voir, chargerLeVolet)

const offreDe = (c: EspaceDigital['campagnes'][number], id: string): Offre | null =>
  c.plans.flatMap(p => p.offres).find(o => o.id === id) ?? null
// Les fichiers de la campagne joints à aucune publication (logos, fiches) : avec les textes.
const generaux = computed(() => (supports.value?.campagnes ?? [])
  .map(k => ({ ...k, fichiers: k.fichiers.filter(f => !f.contenu) })).filter(k => k.fichiers.length))

async function attestation(c: EngagementCampagne) {
  erreur.value = message.value = ''
  try {
    await telecharger(`/api/v1/espace-benevole/attestation/${c.reference}`, `attestation-${c.reference}.pdf`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

const complet = (c: EngagementCampagne) => (engagements.value?.questions ?? []).every(q => avis[c.reference]?.[q.cle])
async function donnerAvis(c: EngagementCampagne) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler('/api/v1/espace-benevole/avis', { method: 'POST', body: { campagne: c.reference, ...avis[c.reference] } })
    message.value = 'Merci pour votre avis. Il est compté sans votre nom.'
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
    await charger()
  }
}

quandPret(charger, ['benevole'])
</script>

<template>
  <section class="conteneur etroit">
    <AccesRole :roles="['benevole']">
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <template v-if="volet">
        <p class="retour"><NuxtLink to="/benevole">← Moi</NuxtLink></p>
        <h1>{{ volet.nom }}</h1>
        <template v-if="volet.cle === 'publications'">
          <template v-for="c in digital?.campagnes ?? []" :key="c.reference">
            <h2 v-if="(digital?.campagnes.length ?? 0) > 1">{{ c.nom }}</h2>
            <p v-if="!c.missions.length" class="aide">Pas encore de publication. Elles vous attendent dans <NuxtLink to="/benevole/aujourdhui">Aujourd'hui</NuxtLink>.</p>
            <div class="liste-cartes">
              <ReleveMission v-for="m in c.missions" :key="m.id" :mission="m" :offre="offreDe(c, m.offre_id)" :ouverte="c.ouverte" @enregistre="chargerLeVolet" />
            </div>
          </template>
          <div v-if="digital?.plus_anciennes && !tout" class="boutons">
            <button type="button" class="bouton bouton-secondaire" @click="tout = true; chargerLeVolet()">Voir aussi mes publications plus anciennes</button>
          </div>
          <template v-if="passees.length">
            <h2>Sur le terrain</h2>
            <div class="liste-cartes">
              <article v-for="m in passees" :key="m.id" class="carte ligne">
                <header><h3>{{ m.titre }}</h3><span class="pastille" :class="m.statut === 'realisee' ? 'pastille-succes' : 'pastille-attente'">{{ m.libelle_statut }}</span></header>
                <p class="aide">{{ jourLong(m.jour) }} · {{ m.lieu }} · {{ m.nom_campagne }}</p>
              </article>
            </div>
          </template>
          <h2>Mes points</h2>
          <MonParcours />
        </template>
        <template v-else-if="volet.cle === 'textes'">
          <p v-for="c in espace?.campagnes ?? []" :key="c.reference">
            <NuxtLink :to="`/kit/${c.reference}`" class="bouton bouton-secondaire">Kit photo : {{ c.nom }}</NuxtLink>
          </p>
          <ListeBibliotheque afficher-campagne />
          <template v-for="k in generaux" :key="k.reference">
            <h2>Autres fichiers · {{ k.nom }}</h2>
            <p class="aide">Publiez-les tels quels, sans les modifier.</p>
            <ListeFichiers :fichiers="k.fichiers" />
          </template>
        </template>
        <SignalementBenevole v-else />
      </template>

      <template v-else-if="espace">
        <h1>{{ espace.profil.prenom }}</h1>
        <article v-for="c in engagements?.campagnes ?? []" :key="c.reference" class="carte bloc" :class="{ atteint: c.progression.seuil_atteint }">
          <MarqueCampagne v-if="(engagements?.campagnes.length ?? 0) > 1" :reference="c.reference" :nom="c.nom" :identite="identiteDe(c.reference)" niveau="p" :taille="36" />
          <div class="rang">
            <h2>Mon attestation</h2>
            <strong>{{ c.progression.jours_faits }} jour{{ c.progression.jours_faits > 1 ? 's' : '' }} sur {{ c.progression.jours_requis }}</strong>
          </div>
          <div
            class="barre" role="progressbar" :aria-valuenow="c.progression.jours_faits" aria-valuemin="0"
            :aria-valuemax="c.progression.jours_campagne ?? c.progression.jours_requis"
            :aria-label="`Jours de participation : ${c.progression.jours_faits}`"
          >
            <span class="rempli" :style="{ width: `${largeur(c.progression.jours_faits, c)}%` }" />
            <span v-if="c.progression.jours_campagne" class="seuil" :style="{ left: `${largeur(c.progression.jours_requis, c)}%` }" title="Seuil de l'attestation" />
          </div>
          <p>{{ c.progression.message }}</p>
          <p class="aide">{{ c.progression.points }} point{{ c.progression.points > 1 ? 's' : '' }} dans cette campagne<template v-if="c.progression.points_cumules !== c.progression.points">, {{ c.progression.points_cumules }} en tout</template>. {{ c.progression.priorite }}</p>
          <template v-if="c.attestable">
            <ul v-if="c.participation.length" class="participation"><li v-for="ligne in c.participation" :key="ligne">{{ ligne }}</li></ul>
            <button type="button" class="bouton" @click="attestation(c)">Télécharger mon attestation (PDF)</button>
            <p class="aide">
              <template v-if="jusquAu(c)">Téléchargez-la au plus tard le <strong>{{ jusquAu(c) }}</strong> : ensuite, vos missions sont effacées et elle ne peut plus être refaite.</template>
              <template v-else>Téléchargez-la avant la fin de la conservation : vos missions sont effacées quelques semaines après la campagne.</template>
            </p>
          </template>
          <form v-if="c.avis_ouvert && !c.avis_donne" class="avis" @submit.prevent="donnerAvis(c)">
            <h3>Votre avis sur cette campagne</h3>
            <p class="aide">Quatre questions, une minute. Vos réponses sont comptées sans votre nom ; personne ne peut lire les vôtres.</p>
            <fieldset v-for="q in engagements?.questions ?? []" :key="q.cle">
              <legend>{{ q.libelle }}</legend>
              <div class="choix">
                <label v-for="n in engagements?.notes ?? []" :key="n.note">
                  <input v-model.number="avis[c.reference]![q.cle]" type="radio" :name="`${c.reference}-${q.cle}`" :value="n.note" required> {{ n.libelle }}
                </label>
              </div>
            </fieldset>
            <button type="submit" class="bouton" :disabled="envoi || !complet(c)">Envoyer mon avis</button>
          </form>
          <p v-else-if="c.avis_donne" class="aide">Votre avis sur cette campagne est enregistré. Merci.</p>
        </article>

        <section class="carte bloc" aria-labelledby="titre-reseaux">
          <h2 id="titre-reseaux">Où je publie</h2>
          <p class="aide">Choisi une fois, gardé sur ce téléphone seulement.</p>
          <ChoixReseaux v-model="reseaux" legende="Mes réseaux" />
        </section>

        <nav class="carte volets" aria-label="Le reste">
          <NuxtLink v-for="v in VOLETS" :key="v.cle" :to="{ path: '/benevole', query: { voir: v.cle } }"><strong>{{ v.nom }}</strong><span class="aide">{{ v.aide }}</span></NuxtLink>
          <NuxtLink to="/compte"><strong>Mon compte</strong><span class="aide">Mot de passe, Telegram, mes données</span></NuxtLink>
        </nav>

        <details class="carte bloc fiche">
          <summary>Ce que la coordination sait de moi</summary>
          <dl class="definitions">
            <div><dt>Nom</dt><dd>{{ espace.profil.prenom }} {{ espace.profil.nom }}</dd></div>
            <div><dt>Téléphone de coordination</dt><dd>{{ espace.profil.telephone ? formaterTelephone(espace.profil.telephone) : 'Non renseigné' }}</dd></div>
            <div><dt>Zone</dt><dd>{{ espace.profil.zone || 'Non renseignée' }}</dd></div>
            <div><dt>Équipe</dt><dd>{{ espace.profil.equipe || 'Non renseignée' }}</dd></div>
            <div><dt>Rôle</dt><dd>{{ espace.profil.role || 'Non renseigné' }}</dd></div>
            <div><dt>Disponibilités</dt><dd>{{ espace.profil.disponibilites.map(d => d.libelle).join(', ') || 'Non renseignées' }}</dd></div>
          </dl>
          <p class="aide">C'est tout ce que la coordination garde sur vous. Pour corriger ou faire supprimer votre fiche, voyez votre responsable. {{ espace.avertissement }}</p>
        </details>
      </template>
      <p v-else-if="!erreur" class="aide" role="status">Chargement…</p>
    </AccesRole>
  </section>
</template>

<style scoped>
.etroit { max-width: 640px; }
h1 { font-size: 1.7rem; margin: 0 0 12px; }
h2 { font-size: 1.2rem; margin: 1.6rem 0 0.6rem; }
.retour { margin: 0 0 8px; font-weight: 650; }
.bloc { display: grid; gap: 10px; padding: 16px; margin: 0 0 14px; justify-items: start; }
.bloc h2, .bloc p { margin: 0; }
.rang { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 6px 12px; width: 100%; }
.barre { position: relative; width: 100%; height: 12px; border-radius: 6px; background: var(--bordure); }
.rempli { display: block; height: 100%; border-radius: 6px; background: var(--primaire); }
.seuil { position: absolute; top: -3px; width: 3px; height: 18px; margin-left: -1px; border-radius: 2px; background: var(--texte); }
.participation { margin: 0; padding-left: 1.2rem; }
.volets { display: grid; padding: 4px 16px; margin: 0 0 14px; }
.volets a { display: grid; gap: 2px; min-height: 60px; align-content: center; padding: 8px 0; border-top: 1px solid var(--bordure); color: inherit; text-decoration: none; }
.volets a:first-child { border-top: 0; }
.fiche summary { min-height: 32px; font-weight: 650; cursor: pointer; }
.avis { display: grid; gap: 8px; width: 100%; padding-top: 12px; border-top: 1px solid var(--bordure); justify-items: start; }
.avis h3 { margin: 0; font-size: 1.05rem; }
</style>
