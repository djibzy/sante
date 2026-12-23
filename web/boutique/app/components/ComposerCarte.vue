<script setup lang="ts">
// Choisir la carte et écrire son message, avec l'aperçu de ce qui sera imprimé. Le texte est
// gardé avec le panier (useCadeau) : commencé sur « Offrir », il se retrouve à la commande.
defineProps<{ sansNom?: boolean }>() // le nom de la personne est demandé ailleurs dans la page
const { cadeau } = useCadeau()
const modele = computed(() => CARTES.find(c => c.cle === cadeau.value.carte) ?? CARTES[0]!)
const tropDeLignes = computed(() => cadeau.value.message.split('\n').length > LIGNES_MAX)
</script>

<template>
  <div class="composer-carte">
    <div class="saisie">
      <fieldset class="modeles">
        <legend>La carte</legend>
        <label v-for="c in CARTES" :key="c.cle" :class="{ actif: cadeau.carte === c.cle }">
          <input v-model="cadeau.carte" type="radio" name="carte" :value="c.cle" class="visuellement-cache">
          <CarteCadeau :carte="c.cle" />
        </label>
      </fieldset>
      <div v-if="!sansNom" class="champ">
        <label for="carte-pour">Pour</label>
        <input id="carte-pour" v-model="cadeau.destinataire" maxlength="120" autocomplete="off" placeholder="Awa Sidibé">
      </div>
      <div class="champ">
        <label for="carte-message">Votre message (facultatif)</label>
        <textarea id="carte-message" v-model="cadeau.message" rows="4" :maxlength="MESSAGE_MAX" :placeholder="modele.exemple" />
        <span v-if="tropDeLignes" class="aide erreur-lignes" role="alert">La carte tient {{ LIGNES_MAX }} lignes au plus : retirez des retours à la ligne.</span>
        <span v-else class="aide">La carte est imprimée : les émojis n'y paraissent pas. N'indiquez aucune information médicale.</span>
        <button v-if="!cadeau.message" type="button" class="bouton bouton-discret exemple" @click="cadeau.message = modele.exemple">Reprendre l'exemple</button>
      </div>
      <div class="champ">
        <label for="carte-signature">Signature (facultatif)</label>
        <input id="carte-signature" v-model="cadeau.signature" maxlength="60" autocomplete="off" placeholder="De la part de Moussa et des enfants">
      </div>
    </div>
    <div class="apercu" role="group" aria-label="Aperçu de la carte">
      <CarteCadeau :carte="cadeau.carte" class="devant" />
      <CarteCadeau :carte="cadeau.carte" verso :destinataire="cadeau.destinataire" :message="cadeau.message" :signature="cadeau.signature" class="derriere" />
    </div>
  </div>
</template>

<style scoped>
.composer-carte { display: grid; gap: 24px; }
.composer-carte > * { min-width: 0; }
.modeles { border: 0; margin: 0 0 14px; padding: 0; display: grid; gap: 10px; grid-template-columns: repeat(4, minmax(0, 1fr)); }
.modeles legend { margin-bottom: 8px; font-weight: 700; }
.modeles label { cursor: pointer; border-radius: 12px; outline: 2px solid transparent; outline-offset: 3px; }
.modeles label.actif { outline-color: var(--primaire); }
.modeles label:focus-within { outline-color: var(--accent); }
.modeles .carte-cadeau { box-shadow: 0 0 0 1px var(--bordure); }
.exemple { justify-self: start; min-height: 40px; padding: 0; color: var(--primaire); }
.erreur-lignes { color: var(--danger, #a4161a); }
.apercu { display: grid; gap: 16px; align-content: center; }
.apercu .devant { transform: rotate(-1.5deg); }
.apercu .derriere { transform: rotate(1deg); }
@media (max-width: 560px) { .modeles { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (min-width: 900px) {
  .apercu .devant { width: 88%; }
  .apercu .derriere { width: 88%; margin: -34px 0 0 12%; }
}
</style>
