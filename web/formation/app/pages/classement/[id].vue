<script setup lang="ts">
import type { Classement } from '~/types/formation'

useSeoMeta({ title: 'Classement', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const classement = ref<Classement | null>(null)
const erreur = ref('')
const mois = ref('') // vide : toute l'année

async function charger() {
  try {
    classement.value = await appeler<Classement>(`/api/v1/promotions/${id}/classement`, { query: mois.value ? { mois: mois.value } : {} })
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="charger">
      <h1>Classement</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-else-if="!classement" class="aide" role="status">Chargement…</p>
      <p v-else-if="!classement.lignes.length">Le classement s'ouvrira à la fermeture du premier quiz.</p>
      <template v-else>
        <div v-if="classement.mois_disponibles.length > 1" class="champ mois">
          <label for="mois">Période</label>
          <select id="mois" v-model="mois" @change="charger"><option value="">Toute l'année</option><option v-for="m in classement.mois_disponibles" :key="m" :value="m">{{ nomMois(m) }}</option></select>
          <span class="aide">Chaque mois, tout le monde repart de zéro.</span>
        </div>
        <p class="aide">
          Total des points sur {{ classement.quiz_comptes }} quiz fermé{{ classement.quiz_comptes > 1 ? 's' : '' }}. À égalité, le plus rapide passe devant.
        </p>
        <div class="carte tableau-defilant" tabindex="0" role="region" aria-label="Classement de la promotion">
          <table class="tableau">
            <thead><tr><th scope="col">Rang</th><th scope="col">Pseudonyme</th><th scope="col" class="nombre">Points</th><th scope="col" class="nombre">Temps</th></tr></thead>
            <tbody>
              <tr v-for="l in classement.lignes" :key="l.rang" :class="{ vous: l.vous }">
                <td>{{ l.rang }}</td>
                <td>{{ l.pseudonyme }}<template v-if="l.vous"> (vous)</template></td>
                <td class="nombre">{{ l.points }}</td>
                <td class="nombre">{{ formaterDuree(l.duree_ms) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
      <p class="retour"><NuxtLink to="/espace">Retour à mon espace</NuxtLink></p>
    </AccesCompte>
  </section>
</template>

<style scoped>
.mois { max-width: 280px; }
.carte { padding: 4px 12px; }
.vous { background: var(--primaire-clair); font-weight: 650; }
.retour { margin-top: 16px; }
</style>
