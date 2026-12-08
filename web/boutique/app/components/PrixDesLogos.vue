<script setup lang="ts">
import type { Emplacement } from '~/utils/logos'

// Réglage de la gestion : prix d'un logo du client brodé ou imprimé, par pièce et par
// emplacement. Vide : rien n'est ajouté en ligne, le prix est confirmé au téléphone.
const { appeler } = useApiBoutique()
const prix = reactive<Record<Emplacement, number | null>>({ poitrine: null, dos: null, manche: null })
const erreur = ref('')
const enregistre = ref(false)
const envoi = ref(false)

onMounted(async () => {
  try {
    Object.assign(prix, await appeler<Record<Emplacement, number | null>>('/api/v1/logos/prix'))
  } catch (e) {
    erreur.value = messageErreur(e)
  }
})

function lire(valeur: string): number | null {
  const nombre = Math.round(Number(valeur))
  return valeur.trim() === '' || !Number.isFinite(nombre) ? null : Math.max(0, nombre)
}

async function enregistrer() {
  envoi.value = true
  enregistre.value = false
  try {
    Object.assign(prix, await appeler<Record<Emplacement, number | null>>('/api/v1/admin/logos/prix', { method: 'PUT', body: { ...prix } }))
    erreur.value = ''
    enregistre.value = true
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <form class="carte prix-logos" @submit.prevent="enregistrer">
    <h2>Prix du logo du client</h2>
    <p class="aide">
      Par pièce, ajouté au prix de l'article quand le client envoie son logo. Laissez vide pour
      confirmer le prix au téléphone.
    </p>
    <div class="grille">
      <div v-for="(libelle, code) in LIBELLES_EMPLACEMENT" :key="code" class="champ">
        <label :for="`prix-logo-${code}`">{{ libelle }} (FCFA)</label>
        <input
          :id="`prix-logo-${code}`" :value="prix[code] ?? ''" type="number" min="0" step="100" inputmode="numeric"
          placeholder="À confirmer" @input="prix[code] = lire(($event.target as HTMLInputElement).value)"
        >
      </div>
    </div>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <p v-if="enregistre" class="alerte alerte-succes" role="status">Prix enregistrés : ils s'appliquent aux prochaines commandes.</p>
    <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Enregistrer les prix</button>
  </form>
</template>

<style scoped>
.prix-logos { padding: 18px; margin-top: 24px; max-width: 640px; display: grid; gap: 10px; }
.prix-logos h2 { margin: 0; font-size: 1.1rem; }
.prix-logos .aide { margin: 0; }
.grille { display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); }
.grille .champ { margin: 0; }
.prix-logos .bouton { justify-self: start; }
</style>
