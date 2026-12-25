<script setup lang="ts">
import type { PromotionEquipe } from '~/types/formation'

// Corriger une classe, ou ranger une année finie : ses étudiants y révisent encore, et personne
// n'y entre plus.
const props = defineProps<{ promotion: PromotionEquipe, envoi: boolean }>()
const emit = defineEmits<{ agir: [action: () => Promise<string>] }>()
const { appeler } = useApiFormation()
const ouvert = ref<'' | 'corriger' | 'archiver'>('')
const { ecole, filiere, annee, classe } = props.promotion
const fiche = reactive({ ecole, filiere, annee, classe })
const envoyer = (body: Record<string, unknown>, suite: string) => emit('agir', async () => {
  await appeler(`/api/v1/equipe/promotions/${props.promotion.id}`, { method: 'PATCH', body })
  ouvert.value = ''
  return suite
})
</script>

<template>
  <div class="reglages">
    <form v-if="ouvert === 'corriger'" @submit.prevent="envoyer({ ...fiche }, 'Classe corrigée.')">
      <div class="grille-champs">
        <div class="champ"><label for="classe-ecole">École</label><input id="classe-ecole" v-model="fiche.ecole" required minlength="2" maxlength="160"></div>
        <div class="champ"><label for="classe-filiere">Filière</label><input id="classe-filiere" v-model="fiche.filiere" required minlength="2" maxlength="120"></div>
        <div class="champ">
          <label for="classe-annee">Année</label>
          <select id="classe-annee" v-model.number="fiche.annee"><option v-for="a in [1, 2, 3]" :key="a" :value="a">{{ ANNEES[a] }}</option></select>
        </div>
        <div class="champ"><label for="classe-groupe">Classe ou groupe (facultatif)</label><input id="classe-groupe" v-model="fiche.classe" maxlength="60"></div>
      </div>
      <div class="boutons">
        <button type="submit" class="bouton" :disabled="envoi">Enregistrer la classe</button>
        <button type="button" class="bouton bouton-discret" @click="ouvert = ''">Annuler</button>
      </div>
    </form>
    <div v-else-if="ouvert === 'archiver'" role="alert">
      <p>L'année est finie ? Les inscriptions se ferment et les places de l'école se libèrent. Les étudiants gardent leurs résultats et peuvent encore réviser. Vous pourrez la rouvrir.</p>
      <div class="boutons">
        <button type="button" class="bouton" :disabled="envoi" @click="envoyer({ archivee: true }, 'Année archivée.')">Oui, archiver</button>
        <button type="button" class="bouton bouton-discret" @click="ouvert = ''">Annuler</button>
      </div>
    </div>
    <div v-else class="boutons">
      <button v-if="promotion.genre === 'classe'" type="button" class="bouton bouton-discret" @click="ouvert = 'corriger'">Corriger la classe</button>
      <button v-if="!promotion.archivee_le" type="button" class="bouton bouton-discret" @click="ouvert = 'archiver'">Archiver cette année</button>
      <button v-else type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="envoyer({ archivee: false }, 'Année rouverte. Les inscriptions restent fermées.')">Rouvrir cette année</button>
    </div>
  </div>
</template>

<style scoped>
.reglages { margin-top: 10px; }
</style>
