<script setup lang="ts">
import type { MesGroupes } from '~/types/professionnels'

useSeoMeta({ title: 'Groupes anonymes', robots: 'noindex' })
// En dessous, un membre se devine facilement : l'écran le dit.
const PEU_DE_MEMBRES = 20
const { appeler } = useApiProfessionnels()
const etat = ref<MesGroupes | null>(null)
const propose = ref(false)
const nouveau = reactive({ nom: '', description: '' })
const { erreur, message, envoi, agir, ouvrir } = useActions(async () => {
  etat.value = await appeler<MesGroupes>('/api/v1/groupes')
})
async function proposer() {
  const reussi = await agir(async () => {
    await appeler('/api/v1/groupes', { method: 'POST', body: { ...nouveau } })
    return 'Proposition envoyée. Le groupe s\'ouvrira si un modérateur l\'accepte.'
  })
  if (reussi) {
    propose.value = false
    Object.assign(nouveau, { nom: '', description: '' })
  }
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="ouvrir">
      <p><NuxtLink to="/espace">Mon espace</NuxtLink></p>
      <h1>Groupes anonymes</h1>
      <p>Posez une question ou aidez un confrère, une consœur, sans montrer votre nom. Tous les membres ont un diplôme vérifié.</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <template v-if="etat">
        <p v-if="etat.exclu" class="alerte alerte-erreur">
          Un modérateur vous a exclu des groupes{{ etat.exclu_jusqu_au ? ` jusqu'au ${formaterDateHeure(etat.exclu_jusqu_au)}` : '' }}, sans savoir qui vous êtes. Motif : {{ etat.exclu_motif }}. Vous pouvez encore lire.
        </p>
        <p v-if="etat.membres < PEU_DE_MEMBRES" class="alerte alerte-info">Nous sommes encore peu nombreux ({{ etat.membres }}) : on peut deviner qui écrit. Restez général.</p>
        <p v-if="!etat.groupes.length">Aucun groupe n'est encore ouvert.</p>
        <ul class="liste-simple groupes">
          <li v-for="g in etat.groupes" :key="g.id">
            <NuxtLink :to="`/groupes/${g.id}`" class="carte">
              <strong>{{ g.nom }}</strong>
              <span v-if="g.description">{{ g.description }}</span>
              <span class="aide">{{ g.discussions }} discussion{{ g.discussions > 1 ? 's' : '' }}{{ g.statut === 'ferme' ? ' · fermé, à lire seulement' : '' }}</span>
            </NuxtLink>
          </li>
        </ul>
        <template v-if="!etat.exclu">
          <button v-if="!propose" type="button" class="bouton bouton-secondaire" @click="propose = true">Proposer un groupe</button>
          <form v-else class="carte bloc" @submit.prevent="proposer">
            <div class="champ"><label for="nom">Nom du groupe</label><input id="nom" v-model="nouveau.nom" required minlength="3" maxlength="80" placeholder="Travail de nuit"></div>
            <div class="champ"><label for="description">De quoi y parler (facultatif)</label><input id="description" v-model="nouveau.description" maxlength="300"></div>
            <p class="aide">Les modérateurs ne sauront pas qui le propose.</p>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">Envoyer la proposition</button>
              <button type="button" class="bouton bouton-discret" @click="propose = false">Annuler</button>
            </div>
          </form>
        </template>
        <details class="carte bloc promesse">
          <summary>Ce que « anonyme » veut dire ici</summary>
          <ul>
            <li>Les membres et les modérateurs voient un numéro, jamais votre nom. Il change à chaque discussion.</li>
            <li>Un modérateur peut retirer un message et exclure son auteur, sans apprendre qui c'est.</li>
            <li>Ce n'est pas un secret absolu : la personne qui administre le serveur pourrait retrouver l'auteur, par exemple si la justice l'exige.</li>
            <li>Un membre peut photographier son écran, ou reconnaître votre façon d'écrire.</li>
            <li>Une discussion s'efface {{ etat.mois_gardes }} mois après sa dernière réponse.</li>
          </ul>
        </details>
      </template>
      <p v-else-if="!erreur" class="aide" role="status">Chargement…</p>
    </AccesCompte>
  </section>
</template>

<style scoped>
.groupes { margin-bottom: 16px; }
.groupes a { display: grid; gap: 2px; padding: 16px 20px; text-decoration: none; color: var(--texte); border-left: 5px solid var(--or-du-mali); overflow-wrap: anywhere; }
.groupes a:hover { background: var(--primaire-clair); }
.groupes strong { font-size: 1.08rem; color: var(--primaire-fonce); }
.promesse { margin-top: 20px; }
.promesse summary { font-weight: 650; cursor: pointer; }
</style>
