<script setup lang="ts">
import type { NaturePartenariat } from '~/types/campagnes'

// Un partenaire propose sa campagne de sensibilisation. Rien ne s'annonce avant l'accord de la
// direction, qui l'ouvre alors en brouillon et la prépare avec lui.
useSeoMeta({ title: 'Proposer une campagne', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const erreur = ref('')
const envoi = ref(false)
const envoyee = ref(false)
const fiche = reactive({ nom: '', objectif: '', theme: '', public: '', commune: '', debut_le: '', fin_le: '', nature: 'technique' as NaturePartenariat, apport: '' })

async function envoyer() {
  erreur.value = ''
  envoi.value = true
  try {
    await appeler('/api/v1/espace-partenaire/campagnes', { method: 'POST', body: { ...fiche, debut_le: fiche.debut_le || null, fin_le: fiche.fin_le || null } })
    envoyee.value = true
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesRole :roles="['partenaire']">
      <p class="sur-titre"><NuxtLink to="/partenaire">Espace partenaire</NuxtLink></p>
      <h1>Proposer une campagne</h1>
      <div v-if="envoyee" class="carte">
        <p class="alerte alerte-succes" role="status">Votre proposition est envoyée. La réponse s'affichera dans votre espace.</p>
        <NuxtLink to="/partenaire" class="bouton">Retour à mon espace</NuxtLink>
      </div>
      <form v-else class="carte" @submit.prevent="envoyer">
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <div class="champ"><label for="nom">Nom de la campagne</label><input id="nom" v-model="fiche.nom" required minlength="2" maxlength="200" placeholder="Semaine de l'allaitement"></div>
        <div class="champ"><label for="objectif">Ce que vous voulez changer</label><textarea id="objectif" v-model="fiche.objectif" required minlength="2" maxlength="200" rows="2" placeholder="Que les jeunes mères sachent où trouver de l'aide" /></div>
        <div class="grille-champs">
          <div class="champ"><label for="theme">Thème (facultatif)</label><input id="theme" v-model="fiche.theme" maxlength="200" placeholder="Nutrition"></div>
          <div class="champ"><label for="public">Pour qui (facultatif)</label><input id="public" v-model="fiche.public" maxlength="200" placeholder="Jeunes mères"></div>
          <div class="champ"><label for="commune">Commune (facultatif)</label><input id="commune" v-model="fiche.commune" maxlength="100" placeholder="Ségou"></div>
          <div class="champ"><label for="debut">Début (facultatif)</label><ChampDate id="debut" v-model="fiche.debut_le" /></div>
          <div class="champ"><label for="fin">Fin (facultatif)</label><ChampDate id="fin" v-model="fiche.fin_le" /></div>
        </div>
        <ChampsApport v-model:nature="fiche.nature" v-model:apport="fiche.apport" />
        <button type="submit" class="bouton" :disabled="envoi">Envoyer ma proposition</button>
      </form>
    </AccesRole>
  </section>
</template>

<style scoped>
.etroit { max-width: 640px; }
</style>
