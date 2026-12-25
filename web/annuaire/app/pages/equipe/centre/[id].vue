<script setup lang="ts">
import type { CentreEquipe, Etape, Fiche, Mode } from '~/types/annuaire'

// Vérifier : on appelle ou on visite, on corrige, on coche les six points, et la fiche paraît.
useSeoMeta({ title: 'Vérifier une fiche', robots: 'noindex' })
const route = useRoute()
const { appeler } = useApiAnnuaire()
const { relire, nomType, nomCommune, nomService } = await useReferentiel()
const { estGestionnaire } = useEquipe()
const chemin = `/api/v1/equipe/centres/${route.params.id}`
const POINTS = 6

const centre = ref<CentreEquipe>()
const fiche = ref<Fiche>(ficheVide())
const confirmes = ref<string[]>([])
const mode = ref<Mode>('telephone')
const motif = ref('')
// L'historique ne se charge que si on l'ouvre.
const etapes = ref<Etape[]>()
const erreurHistorique = ref('')
const lireHistorique = () => appeler<Etape[]>(`${chemin}/historique`)
async function ouvrirHistorique(evenement: Event) {
  if (!(evenement.target as HTMLDetailsElement).open || etapes.value) return
  erreurHistorique.value = ''
  try {
    etapes.value = await lireHistorique()
  } catch (e) {
    erreurHistorique.value = messageErreur(e)
  }
}
const nomCode = (code: string) => [nomService, nomCommune, nomType].map(f => f(code)).find(n => n !== code) ?? code
const { erreur, message, envoi, agir, ouvrir } = useActions(async () => {
  centre.value = await appeler<CentreEquipe>(chemin)
  fiche.value = ficheDe(centre.value)
  if (etapes.value) etapes.value = await lireHistorique()
})

async function verifier() {
  erreur.value = erreurDeSaisie(fiche.value)
  if (erreur.value) return
  const reussi = await agir(async () => {
    await appeler(`${chemin}/verification`, { method: 'POST', body: { fiche: fiche.value, mode: mode.value, confirmes: confirmes.value } })
    return 'Fiche en ligne, vérifiée aujourd\'hui.'
  })
  if (reussi) {
    confirmes.value = []
    await relire()
  }
}
const enregistrer = () => agir(async () => {
  await appeler(chemin, { method: 'PUT', body: { ...fiche.value } })
  return 'Corrections gardées. La fiche n\'est pas encore en ligne.'
})
const sansReponse = () => agir(async () => {
  await appeler(`${chemin}/sans-reponse`, { method: 'POST' })
  return 'C\'est noté. La fiche passe après les autres dans la file.'
})
async function retirer() {
  const reussi = await agir(async () => {
    await appeler(`${chemin}/retrait`, { method: 'POST', body: { motif: motif.value } })
    return 'Fiche retirée. Le public ne la voit plus.'
  })
  if (reussi) motif.value = ''
}
</script>

<template>
  <section class="conteneur etroit ecran">
    <AccesEquipe @pret="ouvrir">
      <OngletsEquipe />
      <template v-if="centre">
        <h1>{{ centre.nom }}</h1>
        <p :class="{ danger: centre.signalements.length }">{{ etatFiche(centre) }}</p>
        <div v-if="message" class="alerte alerte-succes" role="status">
          {{ message }} <NuxtLink v-if="centre.statut === 'en_ligne'" :to="`/centre/${centre.id}`">Voir la fiche</NuxtLink> <NuxtLink to="/equipe">Fiche suivante</NuxtLink>
        </div>
        <form class="carte bloc" @submit.prevent="verifier">
          <p>Contactez le centre, corrigez si besoin, puis cochez ce qui est confirmé.</p>
          <div class="onglets" role="group" aria-label="Comment vérifiez-vous ?">
            <button type="button" :aria-pressed="mode === 'telephone'" @click="mode = 'telephone'">Par téléphone</button>
            <button type="button" :aria-pressed="mode === 'sur_place'" @click="mode = 'sur_place'">Sur place</button>
            <a v-if="mode === 'telephone'" :href="`tel:${centre.telephone}`">Appeler {{ numeroCourt(centre.telephone) }}</a>
          </div>
          <ChampsFiche v-model:fiche="fiche" v-model:confirmes="confirmes" />
          <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
          <div class="boutons">
            <button type="submit" class="bouton" :disabled="envoi || confirmes.length < POINTS">
              {{ confirmes.length < POINTS ? `${confirmes.length} point${confirmes.length > 1 ? 's' : ''} sur ${POINTS} confirmé${confirmes.length > 1 ? 's' : ''}` : 'Mettre en ligne, vérifié aujourd\'hui' }}
            </button>
            <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="sansReponse">Pas de réponse</button>
            <button v-if="centre.statut !== 'en_ligne'" type="button" class="bouton bouton-discret" :disabled="envoi" @click="enregistrer">Garder sans mettre en ligne</button>
          </div>
        </form>
        <details class="historique" @toggle="ouvrirHistorique">
          <summary>Historique de la fiche</summary>
          <p v-if="erreurHistorique" class="alerte alerte-erreur" role="alert">{{ erreurHistorique }}</p>
          <p v-else-if="!etapes" class="aide">Chargement…</p>
          <ol v-else>
            <li v-for="(e, i) in etapes" :key="i">
              <span class="aide">{{ formaterDate(e.le) }}</span>
              <span><strong>{{ e.par }}</strong> {{ nomEtape(e) }}</span>
              <span v-if="e.signalements.length" class="aide">Erreur signalée réglée : {{ e.signalements.map(m => MOTIFS[m] ?? m).join(', ') }}</span>
              <span v-for="c in e.changements" :key="c.champ" class="aide">{{ nomChangement(c, nomCode) }}</span>
            </li>
          </ol>
        </details>
        <details v-if="estGestionnaire && centre.statut !== 'retire'">
          <summary>Retirer cette fiche de l'annuaire</summary>
          <form class="carte bloc" @submit.prevent="retirer">
            <div class="champ"><label for="motif">Pourquoi ?</label><input id="motif" v-model="motif" minlength="3" maxlength="300" placeholder="Centre fermé, fiche en double…" required></div>
            <button type="submit" class="bouton" :disabled="envoi">Retirer la fiche</button>
          </form>
        </details>
      </template>
      <div v-else-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.bouton:disabled { cursor: not-allowed; }
.historique ol { display: grid; gap: 14px; margin: 0 0 16px; padding: 0; list-style: none; }
.historique li { display: grid; padding-left: 14px; border-left: 3px solid var(--bordure); overflow-wrap: anywhere; }
summary { padding: 10px 0; color: var(--danger); font-weight: 650; cursor: pointer; }
.historique summary { color: var(--texte); }
</style>
