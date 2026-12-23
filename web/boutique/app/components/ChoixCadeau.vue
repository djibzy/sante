<script setup lang="ts">
// Au moment de commander : « c'est un cadeau », à qui il est remis et la carte jointe.
defineProps<{ livre: boolean }>()
const { cadeau } = useCadeau()
</script>

<template>
  <section class="cadeau" :class="{ actif: cadeau.actif }" aria-label="Cadeau">
    <label class="case-cadeau">
      <input v-model="cadeau.actif" type="checkbox">
      <span><strong>C'est un cadeau</strong><small>Nous joignons votre carte imprimée, et aucun prix dans le colis. C'est offert.</small></span>
    </label>
    <template v-if="cadeau.actif">
      <div class="champ">
        <label for="cadeau-pour">Prénom et nom de la personne qui reçoit</label>
        <input id="cadeau-pour" v-model="cadeau.destinataire" required minlength="2" maxlength="120" autocomplete="off">
      </div>
      <div v-if="livre" class="champ">
        <label for="cadeau-telephone">Son téléphone (facultatif)</label>
        <input id="cadeau-telephone" v-model="cadeau.telephone" type="tel" inputmode="tel" maxlength="30" autocomplete="off" placeholder="76 12 34 56">
        <span class="aide">Pour le livreur seulement. Sans ce numéro, il vous appelle, vous.</span>
      </div>
      <ComposerCarte sans-nom />
    </template>
  </section>
</template>

<style scoped>
.cadeau { margin: 8px 0 14px; padding: 14px 16px; border-radius: 16px; background: var(--rose-pastel); display: grid; gap: 12px; }
.cadeau .champ { margin: 0; }
.case-cadeau { display: flex; gap: 12px; align-items: flex-start; cursor: pointer; }
.case-cadeau input { flex: none; width: 22px; height: 22px; margin-top: 2px; accent-color: var(--primaire); }
.case-cadeau strong, .case-cadeau small { display: block; }
.case-cadeau small { font-size: 0.9rem; }
</style>
