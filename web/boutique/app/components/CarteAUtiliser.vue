<script setup lang="ts">
import type { Chiffrage } from '~/types/commandes'

// Payer avec une carte cadeau : le code est vérifié par le serveur à chaque chiffrage. Ce qui
// n'est pas dépensé reste sur la carte.
const props = defineProps<{ chiffrage: Chiffrage | null }>()
const { carteCadeau, choisirCarte } = usePanier()
const saisie = ref('')
const ouvert = ref(false)
const refus = computed(() => (carteCadeau.value ? props.chiffrage?.carte_refusee ?? null : null))
const montant = computed(() => (carteCadeau.value && !refus.value ? props.chiffrage?.carte_cadeau ?? 0 : 0))
function appliquer() {
  if (saisie.value.trim()) choisirCarte(saisie.value)
}
function retirer() {
  choisirCarte('')
  saisie.value = ''
}
</script>

<template>
  <div class="carte-a-utiliser">
    <p v-if="montant" class="acceptee" role="status">
      <span>
        Carte cadeau : <strong>{{ formaterFcfa(montant) }}</strong> utilisés<template v-if="chiffrage?.carte_solde_apres">,
          il restera {{ formaterFcfa(chiffrage.carte_solde_apres) }} dessus</template>.
      </span>
      <button type="button" class="bouton bouton-discret" @click="retirer">Retirer la carte</button>
    </p>
    <template v-else>
      <button v-if="!ouvert && !carteCadeau" type="button" class="lien" @click="ouvert = true">Vous avez une carte cadeau ?</button>
      <!-- Un groupe, pas un formulaire : au moment de commander, il est déjà dans un formulaire. -->
      <div v-else class="saisie" role="group" aria-label="Carte cadeau">
        <label for="code-carte" class="visuellement-cache">Code de la carte cadeau</label>
        <input
          id="code-carte" v-model="saisie" maxlength="30" autocomplete="off" autocapitalize="characters"
          spellcheck="false" placeholder="BIBOU-XXXX-XXXX" @keydown.enter.prevent="appliquer"
        >
        <button type="button" class="bouton bouton-secondaire" @click="appliquer">Utiliser</button>
      </div>
      <p v-if="refus" class="alerte alerte-erreur refus" role="alert">
        {{ refus }}
        <button type="button" class="bouton bouton-discret" @click="retirer">Retirer la carte</button>
      </p>
    </template>
  </div>
</template>

<style scoped>
.carte-a-utiliser { display: grid; gap: 8px; }
.lien { justify-self: start; padding: 0; border: 0; background: none; color: var(--primaire); font: inherit; font-weight: 650; text-decoration: underline; cursor: pointer; }
.saisie { display: flex; gap: 8px; }
.saisie input { flex: 1; min-width: 0; min-height: 44px; padding: 0 10px; border: 1.5px solid var(--bordure); border-radius: 10px; font: inherit; text-transform: uppercase; }
.acceptee { margin: 0; display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 8px 10px; border-radius: 10px; background: var(--succes-clair); color: var(--succes); font-size: 0.92rem; }
.refus { margin: 0; display: flex; justify-content: space-between; align-items: center; gap: 8px; font-size: 0.92rem; }
</style>
