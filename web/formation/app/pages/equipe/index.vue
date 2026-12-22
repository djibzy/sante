<script setup lang="ts">
import type { PromotionEquipe } from '~/types/formation'

useSeoMeta({ title: 'Promotions', robots: 'noindex' })
const { appeler } = useApiFormation()
const { estGestionnaire } = useEquipe()
const promotions = ref<PromotionEquipe[] | null>(null)
const erreur = ref('')
const envoi = ref(false)
const ouvert = ref(false)
const VIDE = { ecole: '', filiere: '', annee: 1, classe: '', lien_telegram: '' }
const fiche = reactive({ ...VIDE })

async function charger() {
  try {
    promotions.value = await appeler<PromotionEquipe[]>('/api/v1/equipe/promotions')
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

async function creer() {
  erreur.value = ''
  envoi.value = true
  try {
    const creee = await appeler<PromotionEquipe>('/api/v1/equipe/promotions', { method: 'POST', body: { ...fiche } })
    await navigateTo(`/equipe/promotions/${creee.id}`)
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="conteneur">
    <AccesCompte equipe @pret="charger">
      <div class="entete-page">
        <h1>Promotions</h1>
        <div v-if="estGestionnaire && !ouvert" class="boutons">
          <NuxtLink to="/equipe/membres" class="bouton bouton-secondaire">Équipe et rôles</NuxtLink>
          <button type="button" class="bouton" @click="ouvert = true">Nouvelle promotion</button>
        </div>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>

      <form v-if="ouvert" class="carte bloc" @submit.prevent="creer">
        <h2>Nouvelle promotion</h2>
        <div class="grille-champs">
          <div class="champ"><label for="ecole">École</label><input id="ecole" v-model="fiche.ecole" required minlength="2" maxlength="160"></div>
          <div class="champ"><label for="filiere">Filière</label><input id="filiere" v-model="fiche.filiere" required minlength="2" maxlength="120" placeholder="Soins infirmiers"></div>
          <div class="champ">
            <label for="annee">Année</label>
            <select id="annee" v-model.number="fiche.annee"><option :value="1">1re année</option><option :value="2">2e année</option><option :value="3">3e année</option></select>
          </div>
          <div class="champ"><label for="classe">Classe ou groupe (facultatif)</label><input id="classe" v-model="fiche.classe" maxlength="60"></div>
        </div>
        <div class="champ">
          <label for="lien">Lien du groupe Telegram (facultatif)</label>
          <input id="lien" v-model="fiche.lien_telegram" type="url" placeholder="https://t.me/+…" pattern="https://t\.me/.+">
          <span class="aide">Seuls les étudiants acceptés le voient. Vous pourrez l'ajouter plus tard.</span>
        </div>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Créer la promotion</button>
          <button type="button" class="bouton bouton-discret" @click="ouvert = false">Annuler</button>
        </div>
      </form>

      <p v-if="!promotions && !erreur" class="aide" role="status">Chargement…</p>
      <p v-else-if="promotions && !promotions.length && !ouvert">Aucune promotion pour le moment.</p>
      <div class="liste-cartes">
        <article v-for="p in promotions ?? []" :key="p.id" class="carte bloc promotion">
          <div>
            <h2><NuxtLink :to="`/equipe/promotions/${p.id}`">{{ nomPromotion(p) }}</NuxtLink></h2>
            <p class="aide">{{ p.ecole }} · code {{ p.code }} · {{ p.acceptes }} étudiant{{ p.acceptes > 1 ? 's' : '' }}</p>
          </div>
          <span v-if="p.en_attente" class="pastille pastille-accent">{{ p.en_attente }} à vérifier</span>
          <span v-else-if="!p.est_ouverte" class="pastille pastille-attente">Inscriptions fermées</span>
        </article>
      </div>
    </AccesCompte>
  </section>
</template>

<style scoped>
.promotion { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; margin: 0; }
.promotion h2, .promotion p { margin: 0; }
</style>
