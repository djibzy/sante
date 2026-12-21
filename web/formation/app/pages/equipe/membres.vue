<script setup lang="ts">
import type { Membre } from '~/types/formation'

// Donner un rôle à une personne qui a déjà un compte, ou le retirer. Le service Comptes tient les
// rôles ; personne ne change les siens.
useSeoMeta({ title: 'Équipe', robots: 'noindex' })
const { appeler } = useApiFormation()
const { estGestionnaire } = useEquipe()
const membres = ref<Membre[]>([])
const telephone = ref('')
const role = ref<Membre['role']>('formation:relecteur')
const aRetirer = ref('')
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  membres.value = await appeler<Membre[]>('/api/v1/equipe/membres')
})
const ROLES = { 'formation:admin': 'Gestion', 'formation:relecteur': 'Relecture (professionnel de santé)' }

async function ajouter() {
  const reussi = await agir(async () => {
    const m = await appeler<Membre>('/api/v1/equipe/membres', { method: 'POST', body: { telephone: telephone.value, role: role.value } })
    return `${m.nom} fait partie de l'équipe. Son accès s'ouvre à sa prochaine connexion.`
  })
  if (reussi) telephone.value = ''
}
async function retirer(m: Membre) {
  await agir(async () => {
    await appeler(`/api/v1/equipe/membres/${m.id}`, { method: 'DELETE' })
    return `${m.nom} n'a plus ce rôle.`
  })
  aRetirer.value = ''
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte equipe @pret="ouvrir">
      <p><NuxtLink to="/equipe">Toutes les promotions</NuxtLink></p>
      <h1>Équipe</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <template v-if="estGestionnaire">
        <form class="carte bloc" @submit.prevent="ajouter">
          <h2>Ajouter une personne</h2>
          <p class="aide">Elle doit d'abord créer son compte sur ce site.</p>
          <div class="champ"><label for="telephone">Son numéro de téléphone</label><input id="telephone" v-model="telephone" type="tel" inputmode="tel" placeholder="76 12 34 56" required></div>
          <div class="champ">
            <label for="role">Son rôle</label>
            <select id="role" v-model="role"><option v-for="(nom, cle) in ROLES" :key="cle" :value="cle">{{ nom }}</option></select>
            <span class="aide">{{ role === 'formation:relecteur' ? 'Vérifie les questions et leurs réponses avant publication. À réserver à un professionnel de santé.' : 'Écrit les séries, accepte les étudiants, note les exposés et choisit l\'équipe.' }}</span>
          </div>
          <button type="submit" class="bouton" :disabled="envoi">Donner ce rôle</button>
        </form>
        <p v-if="charge && !membres.length">Personne n'a encore été ajouté depuis cet écran.</p>
        <ul class="membres">
          <li v-for="m in membres" :key="m.id" class="carte">
            <span><strong>{{ m.nom }}</strong><br><span class="aide">{{ ROLES[m.role] }} · {{ formaterTelephone(m.telephone) }}</span></span>
            <span v-if="aRetirer === m.id" class="boutons" role="alert">
              Retirer ce rôle ?
              <button type="button" class="bouton" :disabled="envoi" @click="retirer(m)">Oui, retirer</button>
              <button type="button" class="bouton bouton-discret" @click="aRetirer = ''">Annuler</button>
            </span>
            <button v-else type="button" class="bouton bouton-discret danger" :aria-label="`Retirer ${m.nom}`" @click="aRetirer = m.id">Retirer</button>
          </li>
        </ul>
      </template>
    </AccesCompte>
  </section>
</template>

<style scoped>
.membres { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.membres li { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; padding: 14px 16px; }
</style>
