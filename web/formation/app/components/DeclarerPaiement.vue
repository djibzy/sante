<script setup lang="ts">
import type { Inscription, MoyenDistance } from '~/types/formation'

// « J'ai payé » : l'étudiant donne la référence de son transfert, l'équipe la vérifie. Rien ne
// s'ouvre sur sa seule parole, et aucun argent ne passe par le site.
const props = defineProps<{ inscription: Inscription }>()
const emit = defineEmits<{ fait: [inscription: Inscription] }>()
const { appeler } = useApiFormation()
const uid = useId()
const ouvert = ref(false)
const fiche = reactive({ moyen: 'orange_money' as MoyenDistance, reference: '' })
const MOYENS_A_DISTANCE: MoyenDistance[] = ['orange_money', 'moov_money', 'wave', 'virement']
const erreur = ref('')
const envoi = ref(false)
const d = computed(() => props.inscription.declaration)

async function declarer() {
  erreur.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/inscriptions/${props.inscription.id}/declaration`, { method: 'POST', body: { ...fiche } })
    const toutes = await appeler<Inscription[]>('/api/v1/inscriptions')
    ouvert.value = false
    const suite = toutes.find(i => i.id === props.inscription.id)
    if (suite) emit('fait', suite)
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <div class="declarer">
    <p v-if="d?.statut === 'en_attente'" class="alerte alerte-info" role="status">
      Vous avez déclaré un paiement {{ MOYENS[d.moyen] }}, référence {{ d.reference }}. L'équipe le vérifie.
    </p>
    <template v-else>
      <p v-if="d?.statut === 'refusee'" class="alerte alerte-erreur">Votre paiement {{ d.reference }} n'a pas été trouvé : {{ d.motif }}</p>
      <form v-if="ouvert" @submit.prevent="declarer">
        <div class="grille-champs">
          <div class="champ"><label :for="`${uid}-moyen`">J'ai payé par</label><select :id="`${uid}-moyen`" v-model="fiche.moyen"><option v-for="m in MOYENS_A_DISTANCE" :key="m" :value="m">{{ MOYENS[m] }}</option></select></div>
          <div class="champ"><label :for="`${uid}-reference`">Référence du transfert</label><input :id="`${uid}-reference`" v-model="fiche.reference" required minlength="4" maxlength="80" autocomplete="off"><span class="aide">Le numéro de transaction du SMS reçu. Ne donnez jamais votre code secret.</span></div>
        </div>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Envoyer la référence</button>
          <button type="button" class="bouton bouton-discret" @click="ouvert = false">Annuler</button>
        </div>
      </form>
      <button v-else type="button" class="bouton" @click="ouvert = true">J'ai payé</button>
    </template>
  </div>
</template>

<style scoped>
.declarer { margin: 12px 0; }
</style>
