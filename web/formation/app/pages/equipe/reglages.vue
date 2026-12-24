<script setup lang="ts">
import type { ReglagesEquipe } from '~/types/formation'

// Les textes que l'équipe doit fournir, et l'état du bot. Rien n'est inventé à leur place : la
// page « Vos données » dit ce qui manque.
useSeoMeta({ title: 'Réglages', robots: 'noindex' })
const { appeler } = useApiFormation()
const { estGestionnaire } = useEquipe()
const VIDE = { responsable: '', contact: '', conservation: '', conditions_vente: '', emetteur: '' }
const fiche = reactive({ ...VIDE })
const bot = ref<ReglagesEquipe['bot'] | null>(null)
function lire(r: ReglagesEquipe) {
  for (const cle of Object.keys(VIDE) as (keyof typeof VIDE)[]) fiche[cle] = r[cle]
  bot.value = r.bot
}
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  if (estGestionnaire.value) lire(await appeler<ReglagesEquipe>('/api/v1/equipe/reglages'))
})
const enregistrer = () => agir(async () => {
  await appeler('/api/v1/equipe/reglages', { method: 'PUT', body: { ...fiche } })
  return 'Réglages enregistrés.'
})
const essai = ref<{ recu: boolean, message: string } | null>(null)
async function essayer() {
  essai.value = null
  try {
    essai.value = await appeler<{ recu: boolean, message: string }>('/api/v1/equipe/reglages/essai-telegram', { method: 'POST' })
  } catch (e) {
    essai.value = { recu: false, message: messageErreur(e) }
  }
}
const etats = computed(() => bot.value
  ? [
      { bon: bot.value.regle, oui: 'Le bot est réglé sur le serveur.', non: 'Le bot n\'est pas réglé sur le serveur : son jeton manque (docs/telegram.md).' },
      { bon: bot.value.joignable, oui: `Telegram répond${bot.value.nom ? ` : @${bot.value.nom}` : ''}.`, non: 'Le bot ne répond pas : aucun message ne part.' },
      {
        bon: bot.value.rappels_en_marche,
        oui: `Les rappels tournent (dernier passage : ${bot.value.rappels_passes_le ? formaterDateHeure(bot.value.rappels_passes_le) : 'à l\'instant'}).`,
        non: bot.value.rappels_passes_le ? `Les rappels sont arrêtés depuis le ${formaterDateHeure(bot.value.rappels_passes_le)}.` : 'Les rappels n\'ont jamais tourné.',
      },
    ]
  : [])
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte equipe @pret="ouvrir">
      <p><NuxtLink to="/equipe">Promotions et packs</NuxtLink></p>
      <h1>Réglages</h1>
      <p v-if="!estGestionnaire">Seule la gestion change ces réglages.</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <template v-if="charge && bot">
        <section class="carte bloc" aria-labelledby="titre-bot">
          <h2 id="titre-bot">Bot Telegram</h2>
          <ul class="etats">
            <li v-for="e in etats" :key="e.oui"><span class="pastille" :class="e.bon ? 'pastille-succes' : 'pastille-danger'">{{ e.bon ? 'Bon' : 'À régler' }}</span> {{ e.bon ? e.oui : e.non }}</li>
          </ul>
          <button type="button" class="bouton bouton-secondaire" @click="essayer">M'envoyer un message d'essai</button>
          <p v-if="essai" class="alerte essai" :class="essai.recu ? 'alerte-succes' : 'alerte-erreur'" role="status">{{ essai.message }}</p>
        </section>

        <form class="carte bloc" @submit.prevent="enregistrer">
          <h2>Vos données</h2>
          <p class="aide">Ces trois textes paraissent sur la page <NuxtLink to="/confidentialite">Vos données</NuxtLink>. Faites-les relire par un juriste.</p>
          <div class="champ"><label for="responsable">Qui est responsable des données</label><textarea id="responsable" v-model="fiche.responsable" rows="2" maxlength="500" /><span class="aide">Le nom de la structure, son adresse. Ce nom signe aussi les attestations.</span></div>
          <div class="champ"><label for="contact">À qui écrire</label><textarea id="contact" v-model="fiche.contact" rows="2" maxlength="500" /><span class="aide">Un téléphone ou un e-mail lu par quelqu'un.</span></div>
          <div class="champ"><label for="conservation">Combien de temps les données sont gardées</label><textarea id="conservation" v-model="fiche.conservation" rows="3" maxlength="1500" /></div>

          <h2>Vendre</h2>
          <div class="champ"><label for="conditions">Conditions de vente des packs</label><textarea id="conditions" v-model="fiche.conditions_vente" rows="8" maxlength="4000" /><span class="aide">Remboursement, durée de l'accès, que faire si le paiement n'arrive pas. L'étudiant les accepte avant de demander un pack payant. Sans elles, un pack payant ne se met pas en vente.</span></div>
          <div class="champ"><label for="emetteur">En-tête des devis et des factures</label><textarea id="emetteur" v-model="fiche.emetteur" rows="4" maxlength="800" /><span class="aide">Nom, adresse, téléphone, NIF et RCCM si vous les avez. Sans lui, aucun devis ni facture ne sort.</span></div>
          <button type="submit" class="bouton" :disabled="envoi">Enregistrer les réglages</button>
        </form>
      </template>
    </AccesCompte>
  </section>
</template>

<style scoped>
.etats { list-style: none; margin: 0 0 14px; padding: 0; display: grid; gap: 10px; }
.essai { margin: 12px 0 0; }
</style>
