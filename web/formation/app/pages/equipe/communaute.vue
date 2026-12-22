<script setup lang="ts">
import type { CommunauteEquipe } from '~/types/formation'

// Les staffs ouverts à toutes les écoles : un groupe par année, et l'entrée de la communauté.
useSeoMeta({ title: 'Communauté et staffs', robots: 'noindex' })
const { appeler } = useApiFormation()
const vue = ref<CommunauteEquipe | null>(null)
const { erreur, message, envoi, agir, ouvrir } = useActions(async () => {
  vue.value = await appeler<CommunauteEquipe>('/api/v1/equipe/communaute')
})
const ajout = ref(false)
const recharger = () => agir(async () => { ajout.value = false })
const annees = computed(() => [1, 2, 3].map(annee => ({ annee, promotion: vue.value?.promotions.find(p => p.annee === annee) ?? null })))
const entrees = computed(() => vue.value?.groupes.filter(g => !g.promotion_id) ?? [])
const groupeDe = (id: string) => vue.value?.groupes.find(g => g.promotion_id === id) ?? null
const creer = (annee: number) => agir(async () => {
  await appeler('/api/v1/equipe/communaute', { method: 'POST', body: { annee } })
  return `Les staffs de ${ANNEES[annee]} sont ouverts. Reliez maintenant leur groupe Telegram.`
})
</script>

<template>
  <section class="conteneur">
    <AccesCompte equipe @pret="ouvrir">
      <p><NuxtLink to="/equipe">Promotions et packs</NuxtLink></p>
      <h1>Communauté et staffs</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <p v-if="!vue && !erreur" class="aide" role="status">Chargement…</p>
      <template v-if="vue">
        <p v-if="!vue.telegram_regle" class="alerte alerte-info">Le bot Telegram n'est pas réglé sur ce serveur : les groupes ne peuvent pas encore être reliés.</p>
        <h2>Un groupe par année</h2>
        <p>Commencez par une seule année, puis ouvrez les autres quand les premières séances se passent bien.</p>
        <div class="liste-cartes">
          <article v-for="a in annees" :key="a.annee" class="carte bloc">
            <header>
              <h3><NuxtLink v-if="a.promotion" :to="`/equipe/promotions/${a.promotion.id}/staffs`">{{ a.promotion.titre }}</NuxtLink><template v-else>Staffs, {{ ANNEES[a.annee] }}</template></h3>
              <span v-if="!a.promotion" class="pastille pastille-attente">Pas encore ouvert</span>
              <NuxtLink v-else-if="a.promotion.en_attente" :to="`/equipe/promotions/${a.promotion.id}`" class="pastille pastille-accent">{{ compter(a.promotion.en_attente, 'demande') }} à vérifier</NuxtLink>
            </header>
            <template v-if="a.promotion">
              <p class="aide">{{ compter(a.promotion.acceptes, 'étudiant') }}</p>
              <LiaisonTelegram :groupe="groupeDe(a.promotion.id)" :promotion="a.promotion.id" :lien="a.promotion.lien_telegram" @change="recharger" />
            </template>
            <button v-else type="button" class="bouton" :disabled="envoi" @click="creer(a.annee)">Ouvrir ce groupe</button>
          </article>
        </div>

        <h2 class="entree">L'entrée de la communauté</h2>
        <p>Votre communauté Telegram actuelle reste ouverte à tous. Le bot y annonce les staffs, avec un bouton pour s'inscrire. Il n'y répond à personne et ne garde rien de ce qui s'y écrit.</p>
        <div class="liste-cartes">
          <article v-for="g in entrees" :key="g.id" class="carte bloc"><LiaisonTelegram :groupe="g" :promotion="null" @change="recharger" /></article>
          <article v-if="!entrees.length || ajout" class="carte bloc"><LiaisonTelegram :groupe="null" :promotion="null" @change="recharger" /></article>
        </div>
        <p v-if="vue.lien_invitation">Pour votre canal, ou pour une école, publiez ce lien. Il ouvre le bot, qui explique les staffs et inscrit : <code>{{ vue.lien_invitation }}</code></p>
        <button v-if="entrees.length && !ajout" type="button" class="bouton bouton-discret" @click="ajout = true">Ajouter un autre groupe d'entrée</button>
      </template>
    </AccesCompte>
  </section>
</template>

<style scoped>
article { margin: 0; }
article header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }
article h3 { margin: 0; }
article > .bouton { margin-top: 10px; }
.liste-cartes + p { margin-top: 16px; }
.entree { margin-top: 32px; }
code { user-select: all; overflow-wrap: anywhere; }
</style>
