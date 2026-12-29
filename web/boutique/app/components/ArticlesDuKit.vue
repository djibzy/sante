<script setup lang="ts">
// Articles des outils de création (papeterie, objets, blouses) : fiches préparées et cachées, que
// le propriétaire met en ligne une par une.
interface Etat { a_preparer: number, a_publier: number, a_verifier: number }
const { appeler } = useApiBoutique()
const etat = ref<Etat | null>(null)
const erreur = ref('')
const envoi = ref(false)

async function lire(method: 'GET' | 'POST' = 'GET') {
  envoi.value = true
  try {
    etat.value = await appeler<Etat>('/api/v1/admin/articles-du-kit', { method })
    erreur.value = ''
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
onMounted(() => lire())
</script>

<template>
  <section id="articles-du-kit" class="carte bloc">
    <h2>Papeterie, objets et blouses à personnaliser</h2>
    <p class="aide">
      Les articles que vos clients dessinent dans les outils. Leurs fiches arrivent cachées : vous
      seul les voyez, en mode aperçu, puis vous mettez en ligne celles que vous voulez. Sans prix,
      une fiche affiche « Prix donné avant de commencer » et se demande en devis.
    </p>
    <p v-if="etat?.a_publier">
      <strong>{{ etat.a_publier }}</strong> fiche{{ etat.a_publier > 1 ? 's' : '' }} à publier<template v-if="etat.a_verifier">, dont {{ etat.a_verifier }} à faire vérifier d'abord (contenu médical, facture, calendrier)</template>.
    </p>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <div class="actions">
      <button v-if="etat?.a_preparer" type="button" class="bouton" :disabled="envoi" @click="lire('POST')">
        Préparer {{ etat.a_preparer }} fiche{{ etat.a_preparer > 1 ? 's' : '' }}
      </button>
      <NuxtLink v-if="etat?.a_publier" to="/gestion/catalogue?etat=a_publier" class="bouton bouton-secondaire">Voir les fiches à publier</NuxtLink>
    </div>
  </section>
</template>

<style scoped>
.bloc { padding: 18px; display: grid; gap: 10px; max-width: 640px; margin-top: 16px; }
.bloc h2 { margin: 0; font-size: 1.1rem; }
.bloc p { margin: 0; }
.actions { display: flex; flex-wrap: wrap; gap: 10px; }
</style>
