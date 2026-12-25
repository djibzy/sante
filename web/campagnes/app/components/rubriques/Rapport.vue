<script setup lang="ts">
import type { RapportEcrit } from '~/types/campagnes'

// Le rapport que tout le monde pourra lire : trois textes, des chiffres tirés du bilan et figés à
// la publication. Le rapport complet de l'équipe (PDF) reste à part.
const { reference, campagne, chargerCampagne } = useCampagne()
useSeoMeta({ title: 'Rapport à publier', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const rapport = ref<RapportEcrit | null>(null)
const textes = reactive({ titre: '', recit: '', appris: '', reutiliser: '' })
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const adresse = computed(() => `/api/v1/campagnes/${reference.value}/rapport-public`)
const commencee = computed(() => !!campagne.value && !['brouillon', 'pret'].includes(campagne.value.cycle))

function recevoir(r: RapportEcrit) {
  rapport.value = r
  Object.assign(textes, { titre: r.titre, recit: r.recit, appris: r.appris, reutiliser: r.reutiliser })
}
async function charger() {
  try {
    recevoir(await appeler<RapportEcrit>(adresse.value))
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
async function enregistrer(publier: boolean) {
  erreur.value = message.value = ''
  envoi.value = true
  const avant = rapport.value?.publie_le
  try {
    recevoir(await appeler<RapportEcrit>(adresse.value, { method: 'PUT', body: { ...textes, publier, revision_attendue: rapport.value?.revision ?? null } }))
    message.value = publier ? 'Le rapport est en ligne.' : avant ? 'Le rapport n\'est plus en ligne. Le texte est gardé.' : 'Brouillon enregistré.'
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}
quandPret(() => Promise.all([chargerCampagne(), charger()]), PILOTAGE)
</script>

<template>
  <div class="rubrique">
    <AccesRole :roles="PILOTAGE">
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <p v-if="!rapport && !erreur" class="aide" role="status">Chargement…</p>
      <form v-if="rapport" class="carte fiche" @submit.prevent="enregistrer(true)">
        <p v-if="rapport.publie_le" class="en-ligne">✓ En ligne depuis le {{ jourLong(rapport.publie_le) }} : <NuxtLink :to="`/rapports/${reference}`">voir la page</NuxtLink></p>
        <p class="rappel">Tout le monde le lira. Aucun nom de personne rencontrée, aucune information de santé sur quelqu'un.</p>
        <div class="champ"><label for="titre">Titre</label><input id="titre" v-model="textes.titre" required minlength="2" maxlength="200"></div>
        <div class="champ"><label for="recit">Ce qui s'est passé</label><textarea id="recit" v-model="textes.recit" required maxlength="3000" rows="6" /></div>
        <div class="champ"><label for="appris">Ce que l'on a appris (facultatif)</label><textarea id="appris" v-model="textes.appris" maxlength="3000" rows="4" placeholder="Les causeries du soir attirent plus de monde que celles du matin." /></div>
        <div class="champ"><label for="reutiliser">Ce que d'autres peuvent reprendre (facultatif)</label><textarea id="reutiliser" v-model="textes.reutiliser" maxlength="3000" rows="4" placeholder="Le déroulé d'une causerie, une liste de matériel, un lien." /></div>
        <section aria-labelledby="t-chiffres">
          <h3 id="t-chiffres">Les chiffres joints</h3>
          <ul v-if="rapport.chiffres.length"><li v-for="c in rapport.chiffres" :key="c.libelle">{{ c.libelle }} : <strong>{{ c.valeur }}</strong></li></ul>
          <p v-else class="aide">Aucun total dans le bilan pour le moment.</p>
          <p class="aide">Pris dans le bilan au moment où vous publiez.</p>
        </section>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi || !commencee">{{ rapport.publie_le ? 'Mettre à jour' : 'Publier le rapport' }}</button>
          <button type="button" class="bouton bouton-discret" :disabled="envoi || textes.titre.trim().length < 2" @click="enregistrer(false)">{{ rapport.publie_le ? 'Retirer du site' : 'Garder en brouillon' }}</button>
        </div>
        <p v-if="!commencee" class="aide">Vous pourrez le publier quand la campagne aura commencé.</p>
      </form>
    </AccesRole>
  </div>
</template>

<style scoped>
.en-ligne { margin: 0; color: var(--succes); font-weight: 650; }
section h3 { margin: 0 0 4px; font-size: 1.05rem; }
section ul { margin: 0 0 4px; padding-left: 1.2em; }
</style>
