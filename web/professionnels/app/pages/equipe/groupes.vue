<script setup lang="ts">
import type { Exclusion, Groupe, SignaleGroupe } from '~/types/professionnels'

// Les groupes anonymes, côté modérateurs : ce qui est signalé d'abord, puis les groupes proposés,
// les groupes ouverts et les exclusions. Aucun nom nulle part.
useSeoMeta({ title: 'Groupes anonymes', robots: 'noindex' })
const { estModerateur } = useEquipe()
const { relire } = useAttente()
const { appeler } = useApiProfessionnels()
const base = '/api/v1/equipe/groupes'
const groupes = ref<Groupe[]>([])
const signales = ref<SignaleGroupe[]>([])
const exclusions = ref<Exclusion[]>([])
const lu = ref<Groupe | null>(null)
const aExclure = ref('')
const nouveau = reactive({ nom: '', description: '' })
const proposes = computed(() => groupes.value.filter(g => g.statut === 'propose'))
const actifs = computed(() => groupes.value.filter(g => g.statut !== 'propose'))
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  [groupes.value, signales.value, exclusions.value] = await Promise.all([
    appeler<Groupe[]>(base), appeler<SignaleGroupe[]>(`${base}/signales`), appeler<Exclusion[]>(`${base}/exclusions`),
  ])
  void relire()
})
async function creer() {
  const reussi = await agir(async () => {
    await appeler(base, { method: 'POST', body: { ...nouveau } })
    return `« ${nouveau.nom} » est ouvert.`
  })
  if (reussi) Object.assign(nouveau, { nom: '', description: '' })
}
const mettre = (g: Groupe, statut: Groupe['statut'], phrase: string) => agir(async () => {
  await appeler(`${base}/${g.id}`, { method: 'PUT', body: { nom: g.nom, description: g.description, statut } })
  if (lu.value?.id === g.id) lu.value = null
  return `« ${g.nom} » ${phrase}.`
})
const retirer = (m: SignaleGroupe) => agir(async () => {
  await appeler(`${base}/messages/${m.id}`, { method: 'DELETE' })
  return 'Message retiré.'
})
const garder = (m: SignaleGroupe) => agir(async () => {
  await appeler(`${base}/messages/${m.id}/garde`, { method: 'POST' })
  return 'Message gardé.'
})
async function exclure(corps: { jours: number | null, motif: string }) {
  const reussi = await agir(async () => {
    await appeler(`${base}/messages/${aExclure.value}/exclusion`, { method: 'POST', body: corps })
    return 'Message retiré et auteur exclu.'
  })
  if (reussi) aExclure.value = ''
}
const lever = (e: Exclusion) => agir(async () => {
  await appeler(`${base}/exclusions/${e.id}`, { method: 'DELETE' })
  return 'Exclusion levée.'
})
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte equipe @pret="estModerateur && ouvrir()">
      <OngletsEquipe />
      <h1>Groupes anonymes</h1>
      <p v-if="!estModerateur">Cet écran est réservé aux modérateurs.</p>
      <template v-else>
        <p class="aide">Vous voyez les messages, jamais qui les écrit.</p>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
        <template v-if="charge">
          <section v-if="signales.length" class="carte bloc" aria-labelledby="titre-signales">
            <h2 id="titre-signales">Messages signalés</h2>
            <ul class="liste-simple">
              <li v-for="m in signales" :key="m.id">
                <p class="aide">{{ m.groupe }} · {{ m.motifs.map(x => MOTIFS_SIGNALEMENT[x]).join(' ; ') }}{{ m.masque ? ' · caché aux membres' : '' }}</p>
                <p class="texte-libre">{{ m.texte }}</p>
                <ExclureAuteur v-if="aExclure === m.id" :message-id="m.id" :envoi="envoi" @exclure="exclure" @annuler="aExclure = ''" />
                <div v-else class="boutons">
                  <button type="button" class="bouton" :disabled="envoi" @click="retirer(m)">Retirer ce message</button>
                  <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="garder(m)">Le garder</button>
                  <button v-if="!m.equipe" type="button" class="bouton bouton-discret" @click="aExclure = m.id">Exclure l'auteur</button>
                </div>
              </li>
            </ul>
          </section>
          <section v-if="proposes.length" class="carte bloc" aria-labelledby="titre-proposes">
            <h2 id="titre-proposes">Groupes proposés</h2>
            <ul class="liste-simple">
              <li v-for="g in proposes" :key="g.id">
                <p><strong>{{ g.nom }}</strong><br>{{ g.description }}</p>
                <div class="boutons">
                  <button type="button" class="bouton" :disabled="envoi" @click="mettre(g, 'ouvert', 'est ouvert')">Ouvrir ce groupe</button>
                  <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="mettre(g, 'refuse', 'est refusé')">Refuser</button>
                </div>
              </li>
            </ul>
          </section>
          <form class="carte bloc" @submit.prevent="creer">
            <h2>Ouvrir un groupe</h2>
            <div class="champ"><label for="nom">Nom</label><input id="nom" v-model="nouveau.nom" required minlength="3" maxlength="80"></div>
            <div class="champ"><label for="description">De quoi y parler (facultatif)</label><input id="description" v-model="nouveau.description" maxlength="300"></div>
            <button type="submit" class="bouton" :disabled="envoi">Ouvrir</button>
          </form>
          <h2>Les groupes</h2>
          <p v-if="!actifs.length">Aucun groupe. Ouvrez le premier.</p>
          <ul class="liste-simple">
            <li v-for="g in actifs" :key="g.id" class="carte ligne">
              <p><strong>{{ g.nom }}</strong> <span class="aide">{{ g.discussions }} discussion{{ g.discussions > 1 ? 's' : '' }}{{ g.statut === 'ferme' ? ' · fermé' : '' }}</span></p>
              <div class="boutons">
                <button type="button" class="bouton bouton-secondaire" :aria-expanded="lu?.id === g.id" @click="lu = lu?.id === g.id ? null : g">{{ lu?.id === g.id ? 'Fermer la lecture' : 'Lire' }}</button>
                <button v-if="g.statut === 'ouvert'" type="button" class="bouton bouton-discret" :disabled="envoi" @click="mettre(g, 'ferme', 'est fermé')">Fermer le groupe</button>
                <button v-else type="button" class="bouton bouton-discret" :disabled="envoi" @click="mettre(g, 'ouvert', 'est ouvert')">Rouvrir</button>
              </div>
            </li>
          </ul>
          <section v-if="lu" class="lecture" :aria-label="`Groupe ${lu.nom}`">
            <h2>{{ lu.nom }}</h2>
            <FilGroupe :key="lu.id" :groupe="lu" equipe />
          </section>
          <template v-if="exclusions.length">
            <h2>Exclusions en cours</h2>
            <ul class="liste-simple">
              <li v-for="e in exclusions" :key="e.id" class="carte ligne">
                <p>{{ e.motif }}<br><span class="aide">Depuis le {{ formaterDateHeure(e.cree_le) }}, {{ e.jusqu_au ? `jusqu'au ${formaterDateHeure(e.jusqu_au)}` : 'sans fin' }}</span></p>
                <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="lever(e)">Lever l'exclusion</button>
              </li>
            </ul>
          </template>
        </template>
        <p v-else-if="!erreur" class="aide" role="status">Chargement…</p>
      </template>
    </AccesCompte>
  </section>
</template>

<style scoped>
.ligne { padding: 14px 18px; }
.ligne p { margin: 0 0 8px; overflow-wrap: anywhere; }
.lecture { margin-top: 20px; }
</style>
