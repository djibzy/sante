<script setup lang="ts">
import type { Inscription, Pack } from '~/types/formation'

// Demander un pack. Les extraits s'ouvrent aussitôt ; la suite de l'écran dit comment payer.
useSeoMeta({ title: 'Demander un pack', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const pack = ref<Pack | null>(null)
const inscriptionFaite = ref<Inscription | null>(null)
const pseudonyme = ref('')
const accepte = ref(false)
const conditions = ref(false)
const codeParrain = ref('')

const { erreur, envoi, charge, agir, ouvrir } = useActions(async () => {
  const [packs, inscriptions] = await Promise.all([
    appeler<Pack[]>('/api/v1/packs'), appeler<Inscription[]>('/api/v1/inscriptions'),
  ])
  pack.value = packs.find(p => p.id === id) ?? null
  inscriptionFaite.value = inscriptions.find(i => i.promotion.id === id) ?? null
})
const demander = () => agir(async () => {
  await appeler(`/api/v1/packs/${id}/demande`, { method: 'POST', body: { pseudonyme: pseudonyme.value, accepte_notice: accepte.value, accepte_conditions: conditions.value, code_parrain: codeParrain.value } })
})
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="ouvrir">
      <h1 v-if="!pack">Demander un pack</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="!charge && !erreur" class="aide" role="status">Chargement…</p>
      <p v-else-if="charge && !pack && !inscriptionFaite">Ce pack n'est plus en vente.</p>
      <PackCarte v-if="pack" :pack="pack" />

      <div v-if="inscriptionFaite" class="carte bloc suite">
        <CommentPayer :inscription="inscriptionFaite" @declare="inscriptionFaite = $event" />
        <NuxtLink to="/espace" class="bouton">Ouvrir mon espace</NuxtLink>
      </div>
      <form v-else-if="pack" class="carte bloc suite" @submit.prevent="demander">
        <h2>Demander ce pack</h2>
        <p>{{ pack.extraits ? 'Les extraits gratuits s\'ouvrent tout de suite. Le reste s\'ouvre quand l\'équipe a reçu votre paiement.' : 'Le pack s\'ouvre quand l\'équipe a reçu votre paiement.' }}</p>
        <div class="champ">
          <label for="pseudonyme">Pseudonyme</label>
          <input id="pseudonyme" v-model="pseudonyme" autocomplete="nickname" required minlength="2" maxlength="40">
        </div>
        <div v-if="pack.jours_parrainage" class="champ">
          <label for="parrain">Code d'un ami (facultatif)</label>
          <input id="parrain" v-model="codeParrain" maxlength="20" autocapitalize="characters" autocomplete="off">
          <span class="aide">Avec son code, vous gagnez chacun {{ compter(pack.jours_parrainage, 'jour') }} à votre premier paiement.</span>
        </div>
        <label v-if="pack.prix_fcfa" class="case">
          <input v-model="conditions" type="checkbox" required>
          <span>J'ai lu <NuxtLink to="/conditions-de-vente" target="_blank">les conditions de vente</NuxtLink> et je les accepte.</span>
        </label>
        <label class="case">
          <input v-model="accepte" type="checkbox" required>
          <span>J'ai lu <NuxtLink to="/confidentialite" target="_blank">ce que Formation garde sur moi</NuxtLink> et je l'accepte.</span>
        </label>
        <button type="submit" class="bouton bouton-large" :disabled="envoi">Envoyer ma demande</button>
      </form>
    </AccesCompte>
  </section>
</template>

<style scoped>
.suite { margin-top: 16px; }
</style>
