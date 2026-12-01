<script setup lang="ts">
import type { EspaceBenevole, MesSignalements } from '~/types/campagnes'

// « Signaler un problème » : le bénévole prévient la direction de la campagne d'un danger, d'un
// comportement déplacé, d'un souci de matériel ou d'organisation, et lit ici la réponse.
useSeoMeta({ title: 'Signaler un problème', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const mes = ref<MesSignalements | null>(null)
const espace = ref<EspaceBenevole | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const fiche = reactive({ campagne: '', nature: '', message: '', mission_id: '' })

const ouvertes = computed(() => espace.value?.campagnes ?? [])
const missions = computed(() => (espace.value?.missions ?? []).filter(m => m.campagne === fiche.campagne && m.statut !== 'annulee'))

async function charger() {
  try {
    const [signalements, monEspace] = await Promise.all([
      appeler<MesSignalements>('/api/v1/espace-benevole/signalements'),
      appeler<EspaceBenevole>('/api/v1/espace-benevole'),
    ])
    mes.value = signalements
    espace.value = monEspace
    if (!fiche.campagne && monEspace.campagnes.length === 1) fiche.campagne = monEspace.campagnes[0]!.reference
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function envoyer() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler('/api/v1/espace-benevole/signalements', {
      method: 'POST',
      body: { campagne: fiche.campagne, nature: fiche.nature, message: fiche.message, mission_id: fiche.mission_id || null },
    })
    message.value = 'Votre signalement est envoyé à la direction de la campagne. Sa réponse s\'affichera ici.'
    Object.assign(fiche, { nature: '', message: '', mission_id: '' })
    await charger()
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

quandPret(charger, ['benevole'])
</script>

<template>
  <section class="conteneur etroit">
    <AccesRole :roles="['benevole']">
      <p class="sur-titre"><NuxtLink to="/benevole">Mes missions</NuxtLink></p>
      <h1>Signaler un problème</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <template v-if="mes">
        <p class="alerte alerte-info" role="note">{{ mes.urgence }}</p>
        <form class="carte fiche" @submit.prevent="envoyer">
          <p class="aide">{{ mes.lecteurs }}</p>
          <div v-if="ouvertes.length > 1" class="champ">
            <label for="campagne">Campagne</label>
            <select id="campagne" v-model="fiche.campagne" required @change="fiche.mission_id = ''">
              <option value="" disabled>Choisir…</option>
              <option v-for="c in ouvertes" :key="c.reference" :value="c.reference">{{ c.nom }}</option>
            </select>
          </div>
          <div class="champ">
            <label for="nature">De quoi s'agit-il ?</label>
            <select id="nature" v-model="fiche.nature" required>
              <option value="" disabled>Choisir…</option>
              <option v-for="n in mes.natures" :key="n.cle" :value="n.cle">{{ n.libelle }}</option>
            </select>
          </div>
          <div v-if="missions.length" class="champ">
            <label for="mission">Pendant quelle mission ? (facultatif)</label>
            <select id="mission" v-model="fiche.mission_id">
              <option value="">Aucune en particulier</option>
              <option v-for="m in missions" :key="m.id" :value="m.id">{{ m.titre }} – {{ jourLong(m.jour) }}</option>
            </select>
          </div>
          <div class="champ">
            <label for="message">Ce qui s'est passé</label>
            <textarea id="message" v-model="fiche.message" rows="4" required minlength="5" maxlength="200" />
            <span class="aide">200 caractères au plus. {{ mes.avertissement }}</span>
          </div>
          <div class="boutons"><button type="submit" class="bouton" :disabled="envoi || !fiche.campagne">Envoyer le signalement</button></div>
        </form>

        <template v-if="mes.signalements.length">
          <h2>Mes signalements</h2>
          <div class="liste-cartes">
            <article v-for="s in mes.signalements" :key="s.id" class="carte ligne">
              <header>
                <h3>{{ s.libelle_nature }}</h3>
                <span class="pastille" :class="{ 'pastille-attente': s.statut !== 'clos', 'pastille-succes': s.statut === 'clos' }">{{ s.libelle_statut }}</span>
              </header>
              <p>{{ s.message }}</p>
              <p class="aide">{{ formaterDate(s.envoye_le) }} · {{ s.nom_campagne }}<template v-if="s.activite"> · {{ s.activite }}</template></p>
              <p v-if="s.reponse"><strong>Réponse de la direction :</strong> {{ s.reponse }}</p>
            </article>
          </div>
        </template>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
.etroit { max-width: 640px; }
h1 { font-size: 1.6rem; margin: 0 0 10px; }
h2 { font-size: 1.2rem; margin: 1.6rem 0 0.6rem; }
</style>
