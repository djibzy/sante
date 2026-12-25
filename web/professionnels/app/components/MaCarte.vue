<script setup lang="ts">
import type { CartePro } from '~/types/professionnels'

// La carte à montrer sur le téléphone. Son code ouvre la page de vérification : une carte
// recopiée après une suspension ne passe plus.
const { appeler } = useApiProfessionnels()
const carte = ref<CartePro | null>(null)
const erreur = ref('')
const copie = ref(false)
async function montrer() {
  erreur.value = ''
  try {
    carte.value = await appeler<CartePro>('/api/v1/moi/carte')
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
async function partager() {
  copie.value = false
  const lien = carte.value!.lien
  try {
    if (navigator.share) await navigator.share({ title: 'Ma carte professionnelle Yasal Santé', url: lien })
    else {
      await navigator.clipboard.writeText(lien)
      copie.value = true
    }
  } catch {
    // Partage refermé sans envoyer : rien à dire.
  }
}
</script>

<template>
  <section class="carte bloc" aria-labelledby="titre-carte">
    <h2 id="titre-carte">Ma carte professionnelle</h2>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <template v-if="!carte">
      <p>À montrer à un employeur. Il scanne le code et voit que votre diplôme est vérifié.</p>
      <button type="button" class="bouton" @click="montrer">Montrer ma carte</button>
    </template>
    <template v-else>
      <div class="pro">
        <div>
          <p class="nom">{{ carte.nom }}</p>
          <p>{{ nomMetier(carte.metier) }}<template v-if="carte.specialite">, {{ carte.specialite }}</template></p>
          <p class="numero">{{ carte.identifiant }}</p>
          <p class="marque">Yasal Santé Pro, diplôme vérifié</p>
        </div>
        <img :src="carte.qr" width="150" height="150" alt="Code à scanner pour vérifier cette carte">
      </div>
      <div class="boutons">
        <button type="button" class="bouton bouton-secondaire" @click="partager">Partager ma carte</button>
        <span v-if="copie" role="status">Lien copié.</span>
      </div>
      <p class="aide">Le lien contient votre nom et votre identifiant : envoyez-le à qui vous voulez, pas en public.</p>
    </template>
  </section>
</template>

<style scoped>
.pro { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 14px; padding: 20px; border-radius: 14px; background: #0e5633; color: #fff; }
.boutons { margin-bottom: 10px; }
.pro > div { flex: 1 1 180px; min-width: 0; }
.pro p { margin: 0 0 4px; overflow-wrap: anywhere; }
.nom { font-family: var(--police-titres); font-size: 1.5rem; line-height: 1.15; }
.numero { font-size: 1.25rem; font-weight: 700; font-variant-numeric: tabular-nums; color: var(--or-clair); }
.marque { font-size: 0.9rem; }
.pro img { border-radius: 8px; background: #fff; }
</style>
