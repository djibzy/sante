<script setup lang="ts">
import type { EngagementCampagne, Engagements, EspaceBenevole, Mission } from '~/types/campagnes'

// L'espace du bénévole : ses missions (lieu, heure, référent), sa réponse, son attestation, son
// avis en fin de campagne, et sa fiche telle que la coordination la voit. Rien des autres bénévoles.
useSeoMeta({ title: 'Mes missions', robots: 'noindex' })
const { appeler, telecharger } = useApiCampagnes()
const { quandPret } = useMoi()
const espace = ref<EspaceBenevole | null>(null)
const identiteDe = (reference: string) => espace.value?.campagnes.find(c => c.reference === reference)?.identite ?? null
const engagements = ref<Engagements | null>(null)
const avis = reactive<Record<string, Record<string, number>>>({})
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const decline = ref<string | null>(null)

// Campagnes finies dont l'attestation attend d'être téléchargée : rappelées en tête de page.
const aTelecharger = computed(() => (engagements.value?.campagnes ?? []).filter(c => c.terminee && c.attestable))
// La barre couvre la durée de la campagne (sinon le seuil) ; le trait marque le seuil.
const largeur = (jours: number, c: EngagementCampagne) =>
  Math.min(100, Math.round((100 * jours) / Math.max(1, c.progression.jours_campagne ?? c.progression.jours_requis)))
const jusquAu = (c: EngagementCampagne) => (c.conservation_jusqu_au ? jourLong(c.conservation_jusqu_au) : null)

const aVenir = computed(() => (espace.value?.missions ?? []).filter(m => m.statut !== 'annulee' && m.statut !== 'realisee'))
const passees = computed(() => (espace.value?.missions ?? []).filter(m => m.statut === 'annulee' || m.statut === 'realisee'))

async function charger() {
  try {
    espace.value = await appeler<EspaceBenevole>('/api/v1/espace-benevole')
    engagements.value = await appeler<Engagements>('/api/v1/espace-benevole/engagements')
    for (const c of engagements.value.campagnes) avis[c.reference] ??= {}
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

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

async function repondre(m: Mission, reponse: 'accepter' | 'decliner') {
  if (reponse === 'decliner' && decline.value !== m.id) {
    decline.value = m.id
    return
  }
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/espace-benevole/missions/${m.id}/reponse`, {
      method: 'POST', body: { reponse, revision_attendue: m.revision },
    })
    message.value = reponse === 'accepter'
      ? 'Merci : votre présence est confirmée.'
      : 'C\'est noté : votre référent voit que vous ne pouvez pas.'
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
    decline.value = null
    await charger()
  }
}

quandPret(charger, ['benevole'])
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="['benevole']">
      <h1>Mes missions</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <template v-if="espace">
        <p class="rappel">
          Bonjour {{ espace.profil.prenom }}.
          {{ espace.campagnes.length > 1 ? 'Vos campagnes' : 'Votre campagne' }} : {{ espace.campagnes.map(c => c.nom).join(', ') || 'aucune pour le moment' }}.
          <NuxtLink to="/benevole/digital">Voir les missions digitales</NuxtLink>
        </p>

        <div v-for="c in aTelecharger" :key="`fin-${c.reference}`" class="alerte alerte-succes attestation-prete" role="status">
          <p>
            <strong>Merci pour « {{ c.nom }} » : votre attestation est prête.</strong>
            <template v-if="jusquAu(c)"> Téléchargez-la avant le {{ jusquAu(c) }}, gardez-la dans votre téléphone ou envoyez-la-vous sur WhatsApp.</template>
          </p>
          <button type="button" class="bouton" @click="attestation(c)">Télécharger mon attestation (PDF)</button>
        </div>

        <h2>Mes missions à venir</h2>
        <p v-if="!aVenir.length" class="aide">Aucune mission à venir. Votre référent vous en confiera ici : formation, séance de terrain, direct.</p>
        <div class="liste-cartes">
          <article v-for="m in aVenir" :key="m.id" class="carte ligne">
            <header>
              <h3>{{ m.titre }}</h3>
              <span class="pastille" :class="{ 'pastille-accent': m.statut === 'proposee', 'pastille-succes': m.statut !== 'proposee' }">{{ m.statut === 'proposee' ? 'À confirmer' : m.libelle_statut }}</span>
            </header>
            <p><strong>{{ jourLong(m.jour) }}</strong> {{ creneau(m.heure_debut, m.heure_fin) }}</p>
            <p>{{ m.lieu || 'Lieu à préciser' }} · référent : {{ m.referent }}</p>
            <p class="aide"><template v-if="m.nature !== 'terrain'">{{ m.libelle_nature }} · </template>{{ m.nom_campagne }}</p>
            <BoutonAlarme v-if="m.statut !== 'annulee'" :mission-id="m.id" :jour="m.jour" />
            <template v-if="m.peut_repondre">
              <p v-if="!m.jour" class="aide">Votre référent doit encore fixer la date : vous confirmerez ensuite.</p>
              <div class="boutons">
                <button v-if="m.reponse !== 'acceptee' && m.jour" type="button" class="bouton" :disabled="envoi" @click="repondre(m, 'accepter')">Je confirme ma présence</button>
                <span v-else-if="m.reponse === 'acceptee'">Vous avez confirmé.</span>
                <button type="button" class="bouton" :class="decline === m.id ? 'bouton-danger bouton-petit' : 'bouton-discret'" :disabled="envoi" @click="repondre(m, 'decliner')">{{ decline === m.id ? 'Oui, je ne peux pas venir' : 'Je ne peux pas' }}</button>
                <button v-if="decline === m.id" type="button" class="bouton bouton-discret" @click="decline = null">Annuler</button>
              </div>
            </template>
          </article>
        </div>

        <template v-if="passees.length">
          <h2>Missions passées ou annulées</h2>
          <div class="liste-cartes">
            <article v-for="m in passees" :key="m.id" class="carte ligne passee">
              <header><h3>{{ m.titre }}</h3><span class="pastille" :class="m.statut === 'realisee' ? 'pastille-succes' : 'pastille-attente'">{{ m.libelle_statut }}</span></header>
              <p class="aide">{{ jourLong(m.jour) }} · {{ m.lieu }} · {{ m.nom_campagne }}</p>
            </article>
          </div>
        </template>

        <template v-if="engagements">
          <h2>Mon engagement</h2>
          <div class="liste-cartes">
            <article v-for="c in engagements.campagnes" :key="c.reference" class="carte ligne">
              <header><MarqueCampagne :reference="c.reference" :nom="c.nom" :identite="identiteDe(c.reference)" niveau="h3" :taille="40" /></header>
              <p class="kit"><NuxtLink :to="`/kit/${c.reference}`">Kit de la campagne : cadres et bandeaux pour vos photos et vidéos</NuxtLink></p>
              <div class="progression" :class="{ atteint: c.progression.seuil_atteint }">
                <p class="progression-titre">
                  <strong>Mon attestation : {{ c.progression.jours_faits }} jour{{ c.progression.jours_faits > 1 ? 's' : '' }} sur {{ c.progression.jours_requis }} requis</strong>
                  <span v-if="c.progression.jours_campagne" class="aide"> · campagne de {{ c.progression.jours_campagne }} jours</span>
                </p>
                <div
                  class="barre" role="progressbar" :aria-valuenow="c.progression.jours_faits" aria-valuemin="0"
                  :aria-valuemax="c.progression.jours_campagne ?? c.progression.jours_requis"
                  :aria-label="`Jours de participation : ${c.progression.jours_faits}`"
                >
                  <span class="rempli" :style="{ width: `${largeur(c.progression.jours_faits, c)}%` }" />
                  <span v-if="c.progression.jours_campagne" class="seuil" :style="{ left: `${largeur(c.progression.jours_requis, c)}%` }" title="Seuil de l'attestation" />
                </div>
                <p class="progression-message">{{ c.progression.message }}</p>
                <p class="aide">
                  <strong>{{ c.progression.points }} point{{ c.progression.points > 1 ? 's' : '' }}</strong> dans cette campagne<template v-if="c.progression.points_cumules !== c.progression.points">, {{ c.progression.points_cumules }} en tout</template>.
                  {{ c.progression.priorite }}
                </p>
              </div>
              <template v-if="c.attestable">
                <ul class="participation"><li v-for="ligne in c.participation" :key="ligne">{{ ligne }}</li></ul>
                <div class="boutons">
                  <button type="button" class="bouton bouton-secondaire" @click="attestation(c)">Télécharger mon attestation (PDF)</button>
                </div>
                <p class="aide">
                  <template v-if="jusquAu(c)">Téléchargez-la au plus tard le <strong>{{ jusquAu(c) }}</strong> : ensuite, vos missions sont effacées et elle ne peut plus être refaite.</template>
                  <template v-else>Téléchargez-la avant la fin de la conservation : vos missions sont effacées quelques semaines après la campagne.</template>
                </p>
              </template>


              <form v-if="c.avis_ouvert && !c.avis_donne" class="avis" @submit.prevent="donnerAvis(c)">
                <h4>Votre avis sur cette campagne</h4>
                <p class="aide">Quatre questions, une minute. Vos réponses sont comptées sans votre nom ; personne ne peut lire les vôtres.</p>
                <fieldset v-for="q in engagements.questions" :key="q.cle">
                  <legend>{{ q.libelle }}</legend>
                  <div class="choix">
                    <label v-for="n in engagements.notes" :key="n.note">
                      <input v-model.number="avis[c.reference]![q.cle]" type="radio" :name="`${c.reference}-${q.cle}`" :value="n.note" required> {{ n.libelle }}
                    </label>
                  </div>
                </fieldset>
                <div class="boutons"><button type="submit" class="bouton" :disabled="envoi || !complet(c)">Envoyer mon avis</button></div>
              </form>
              <p v-else-if="c.avis_donne" class="aide">Votre avis sur cette campagne est enregistré. Merci.</p>
            </article>
          </div>
          <p class="signaler">
            Un danger, un comportement déplacé, un souci de matériel ?
            <NuxtLink to="/benevole/signalement">Signaler un problème</NuxtLink>
          </p>
        </template>

        <h2>Ma fiche</h2>
        <div class="carte fiche">
          <dl class="definitions">
            <div><dt>Nom</dt><dd>{{ espace.profil.prenom }} {{ espace.profil.nom }}</dd></div>
            <div><dt>Téléphone de coordination</dt><dd>{{ espace.profil.telephone ? formaterTelephone(espace.profil.telephone) : 'Non renseigné' }}</dd></div>
            <div><dt>Zone</dt><dd>{{ espace.profil.zone || 'Non renseignée' }}</dd></div>
            <div><dt>Équipe</dt><dd>{{ espace.profil.equipe || 'Non renseignée' }}</dd></div>
            <div><dt>Rôle</dt><dd>{{ espace.profil.role || 'Non renseigné' }}</dd></div>
            <div><dt>Disponibilités</dt><dd>{{ espace.profil.disponibilites.map(d => d.libelle).join(', ') || 'Non renseignées' }}</dd></div>
          </dl>
          <p class="aide">C'est tout ce que la coordination garde sur vous. Pour corriger ou faire supprimer votre fiche, voyez votre responsable. {{ espace.avertissement }}</p>
        </div>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
.attestation-prete { display: grid; gap: 10px; justify-items: start; margin-bottom: 18px; }
.attestation-prete p { margin: 0; }
h1 { font-size: 1.6rem; }
h2 { font-size: 1.2rem; margin: 1.6rem 0 0.6rem; }
.passee { background: var(--fond-doux); box-shadow: none; }
.participation { margin: 0; padding-left: 1.2em; }
.progression { display: grid; gap: 6px; margin: 8px 0 12px; padding: 10px 12px; border-radius: 10px; background: var(--fond-doux); }
.progression p { margin: 0; }
.barre { position: relative; height: 12px; border-radius: 6px; background: var(--bordure); overflow: visible; }
.rempli { display: block; height: 100%; border-radius: 6px; background: var(--accent, var(--primaire)); transition: width .3s; }
.atteint .rempli { background: var(--primaire); }
.seuil { position: absolute; top: -3px; width: 3px; height: 18px; margin-left: -1px; border-radius: 2px; background: var(--texte); }
.progression-message { font-weight: 600; }
.kit { margin: 4px 0 8px; font-weight: 600; }
.avis { display: grid; gap: 4px; margin-top: 10px; padding-top: 12px; border-top: 1px solid var(--bordure); }
.avis h4 { margin: 0; font-size: 1.02rem; }
.signaler { margin: 14px 0 0; }
</style>
