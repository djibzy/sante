<script setup lang="ts">
// Les saisies faites sans réseau, gardées sur ce téléphone jusqu'à leur envoi.
const { saisies, reprendre, reessayer, abandonner } = useHorsReseau()
const aAbandonner = ref<string | null>(null)
const envoi = ref(false)

async function agir(action: () => Promise<void>) {
  envoi.value = true
  try {
    await action()
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section v-if="saisies.length" class="carte attente pile" aria-labelledby="titre-attente">
    <h2 id="titre-attente">{{ saisies.length }} saisie{{ saisies.length > 1 ? 's' : '' }} à envoyer</h2>
    <p class="aide">Gardée{{ saisies.length > 1 ? 's' : '' }} sur ce téléphone, l'envoi se fait seul dès que le réseau revient.</p>
    <ul class="liste-simple">
      <li v-for="s in saisies" :key="s.cle">
        <strong>{{ s.libelle }}</strong> <span class="aide">{{ formaterDateHeure(s.fait_le) }}</span>
        <template v-if="s.refus">
          <p class="alerte alerte-erreur" role="alert">Refusée : {{ s.refus }}</p>
          <div v-if="aAbandonner !== s.cle" class="boutons">
            <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="agir(() => reessayer(s.cle))">Réessayer</button>
            <button type="button" class="bouton bouton-discret" @click="aAbandonner = s.cle">Abandonner</button>
          </div>
          <div v-else class="boutons">
            <span>Ce compte sera perdu.</span>
            <button type="button" class="bouton" @click="abandonner(s.cle)">Oui, l'abandonner</button>
            <button type="button" class="bouton bouton-discret" @click="aAbandonner = null">Non</button>
          </div>
        </template>
      </li>
    </ul>
    <button v-if="saisies.some(s => !s.refus)" type="button" class="bouton bouton-secondaire maintenant" :disabled="envoi" @click="agir(reprendre)">
      {{ envoi ? 'Envoi…' : 'Envoyer maintenant' }}
    </button>
  </section>
</template>

<style scoped>
.attente { padding: 14px 16px; margin-bottom: 16px; border-color: var(--or-du-mali); }
.attente h2 { margin: 0; font-size: 1.1rem; }
.attente .alerte { margin: 6px 0; }
.maintenant { justify-self: start; }
</style>
