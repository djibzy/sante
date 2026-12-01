<script setup lang="ts">
import type { PageSignalements, Signalement } from '~/types/campagnes'

// Les problèmes signalés par les bénévoles : le pilotage les lit, répond et clôt. Le référent
// des bénévoles ne les lit pas : un signalement peut le concerner.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Signalements', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const signalements = ref<Signalement[]>([])
const suivant = ref<string | null>(null)
const aTraiter = ref(0)
const charge = ref(false)
const filtre = ref('')
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const ouvert = ref<string | null>(null)
const suivi = reactive({ statut: 'en_cours' as Signalement['statut'], reponse: '' })

async function lister(suite = false) {
  try {
    const page = await appeler<PageSignalements>(`/api/v1/campagnes/${reference.value}/signalements`, {
      query: { ...(filtre.value ? { statut: filtre.value } : {}), ...(suite && suivant.value ? { apres: suivant.value } : {}) },
    })
    signalements.value = suite ? [...signalements.value, ...page.signalements] : page.signalements
    suivant.value = page.suivant
    aTraiter.value = page.a_traiter
    charge.value = true
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

function ouvrir(s: Signalement) {
  erreur.value = message.value = ''
  ouvert.value = s.id
  Object.assign(suivi, { statut: s.statut === 'ouvert' ? 'en_cours' : s.statut, reponse: s.reponse })
}

async function enregistrer(s: Signalement) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/signalements/${s.id}`, { method: 'PATCH', body: { ...suivi, revision_attendue: s.revision } })
    message.value = suivi.statut === 'clos' ? 'Signalement clos : la personne lit votre réponse dans son espace.' : 'Suivi enregistré.'
    ouvert.value = null
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) ouvert.value = null
  } finally {
    envoi.value = false
    await lister()
  }
}

quandPret(() => Promise.all([chargerCampagne(), lister()]), PILOTAGE)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="PILOTAGE">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <div class="entete-page">
        <h2>Signalements<template v-if="charge"> · {{ aTraiter }} à traiter</template></h2>
        <div class="champ filtre">
          <label for="filtre">Afficher</label>
          <select id="filtre" v-model="filtre" @change="lister()">
            <option value="">Tous</option><option value="ouvert">Reçus, sans suite</option>
            <option value="en_cours">Pris en charge</option><option value="clos">Clos</option>
          </select>
        </div>
      </div>
      <p class="rappel">
        Un bénévole signale ici un danger, un comportement déplacé, un souci de matériel ou d'organisation. Ces messages ne sont lus
        que par le propriétaire et la direction. Ils s'effacent avec les données nominatives de la campagne. N'y écrivez aucune information de santé.
      </p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <p v-if="charge && !signalements.length" class="aide">Aucun signalement ici.</p>
      <div class="liste-cartes">
        <article v-for="s in signalements" :key="s.id" class="carte ligne">
          <header>
            <h3>{{ s.libelle_nature }}</h3>
            <span class="pastille" :class="{ 'pastille-accent': s.statut === 'ouvert', 'pastille-attente': s.statut === 'en_cours', 'pastille-succes': s.statut === 'clos' }">{{ s.libelle_statut }}</span>
          </header>
          <p class="texte">{{ s.message }}</p>
          <p class="aide">
            {{ s.auteur }} · {{ formaterDate(s.envoye_le) }}<template v-if="s.activite"> · pendant « {{ s.activite }} »</template>
          </p>
          <p v-if="s.reponse && ouvert !== s.id"><strong>Réponse :</strong> {{ s.reponse }}</p>
          <form v-if="ouvert === s.id" class="suivi" @submit.prevent="enregistrer(s)">
            <div class="champ">
              <label :for="`statut-${s.id}`">Suite donnée</label>
              <select :id="`statut-${s.id}`" v-model="suivi.statut">
                <option value="ouvert">Reçu, sans suite</option><option value="en_cours">Pris en charge</option><option value="clos">Clos</option>
              </select>
            </div>
            <div class="champ">
              <label :for="`reponse-${s.id}`">Réponse au bénévole</label>
              <textarea :id="`reponse-${s.id}`" v-model="suivi.reponse" rows="3" maxlength="200" :required="suivi.statut === 'clos'" />
              <span class="aide">La personne la lit dans son espace. Obligatoire pour clore. Aucune information de santé.</span>
            </div>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
              <button type="button" class="bouton bouton-discret" @click="ouvert = null">Fermer</button>
            </div>
          </form>
          <div v-else class="boutons">
            <button type="button" class="bouton bouton-discret" @click="ouvrir(s)">{{ s.statut === 'clos' ? 'Rouvrir ou corriger la réponse' : 'Répondre' }}</button>
          </div>
        </article>
      </div>
      <div v-if="suivant" class="boutons suite"><button type="button" class="bouton bouton-secondaire" @click="lister(true)">Afficher la suite</button></div>
    </AccesRole>
  </section>
</template>

<style scoped>
h2 { margin: 0; }
.filtre { margin: 0; min-width: 190px; }
.texte { font-size: 1.05rem; overflow-wrap: anywhere; }
.suivi { display: grid; gap: 4px; margin-top: 6px; }
.suite { justify-content: center; margin-top: 14px; }
</style>
