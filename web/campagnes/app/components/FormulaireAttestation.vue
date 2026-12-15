<script setup lang="ts">
import type { Campagne, OuvertureAttestation } from '~/types/campagnes'

// Quand l'attestation se débloque (jours de participation) et s'ouvre au téléchargement, et si la
// campagne est rémunérée (ses bénévoles se choisissent alors d'abord par leurs points).
const props = defineProps<{ campagne: Campagne }>()
const emit = defineEmits<{ enregistree: [campagne: Campagne] }>()
const { appeler } = useApiCampagnes()

const form = reactive({ jours_requis: 1, ouverture: 'automatique' as OuvertureAttestation, ouverte: false, remuneree: false })
const erreur = ref('')
const message = ref('')
const envoi = ref(false)

function depuisCampagne(c: Campagne) {
  Object.assign(form, {
    jours_requis: c.attestation?.jours_requis ?? 1,
    ouverture: c.attestation?.ouverture ?? 'automatique',
    ouverte: !!c.attestation?.ouverte_le,
    remuneree: !!c.remuneree,
  })
}
depuisCampagne(props.campagne)

const duree = computed(() => props.campagne.attestation?.jours_campagne ?? null)
const OUVERTURES: { valeur: OuvertureAttestation; libelle: string; aide: string }[] = [
  { valeur: 'automatique', libelle: 'Dès que le bénévole atteint le seuil', aide: 'Il la télécharge lui-même, sans attendre.' },
  { valeur: 'fin', libelle: 'À la fin de la campagne', aide: 'Pour ceux qui ont atteint le seuil, le lendemain du dernier jour.' },
  { valeur: 'manuelle', libelle: 'Quand j\'ouvre les téléchargements', aide: 'Fermée tant que vous ne l\'ouvrez pas ici.' },
]

async function enregistrer(ouverte?: boolean) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const campagne = await appeler<Campagne>(`/api/v1/campagnes/${props.campagne.reference}/regle-attestation`, {
      method: 'PUT',
      body: { ...form, ouverte: ouverte ?? form.ouverte, revision_attendue: props.campagne.revision },
    })
    depuisCampagne(campagne)
    message.value = ouverte === true
      ? 'Téléchargements ouverts : les bénévoles qui ont atteint le seuil peuvent télécharger leur attestation.'
      : ouverte === false ? 'Téléchargements fermés.' : 'Règle de l\'attestation enregistrée.'
    emit('enregistree', campagne)
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <form class="carte fiche attestation-form" @submit.prevent="enregistrer()">
    <h2>Quand l'attestation se débloque</h2>
    <p class="aide">
      Un jour compte dès qu'une présence est notée ou qu'une publication est déclarée. Le bénévole voit
      sa progression dans son espace, avec un message qui l'encourage à aller jusqu'au bout.
    </p>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="message" class="alerte alerte-succes" role="status">{{ message }}</p>

    <div class="champ">
      <label for="jours-requis">Jours de participation pour débloquer l'attestation</label>
      <input id="jours-requis" v-model.number="form.jours_requis" type="number" min="1" :max="duree ?? 366" required>
      <span class="aide">
        <template v-if="duree">La campagne dure {{ duree }} jours. Par exemple 8 sur {{ duree }} : un bénévole qui a tenu 8 jours obtient son attestation.</template>
        <template v-else>Renseignez les dates de la campagne pour voir sa durée.</template>
        1 : dès une première mission tenue.
      </span>
    </div>

    <fieldset>
      <legend>Quand le bénévole peut la télécharger</legend>
      <label v-for="o in OUVERTURES" :key="o.valeur" class="choix">
        <input v-model="form.ouverture" type="radio" name="ouverture" :value="o.valeur">
        <span><strong>{{ o.libelle }}</strong><br><span class="aide">{{ o.aide }}</span></span>
      </label>
    </fieldset>

    <fieldset>
      <legend>Campagne rémunérée</legend>
      <label class="case">
        <input v-model="form.remuneree" type="checkbox">
        <span>Les bénévoles de cette campagne sont rémunérés (par un partenaire ou par l'organisation) : ceux qui ont le plus de points passent d'abord.</span>
      </label>
      <span class="aide">La liste des bénévoles prioritaires s'affiche alors dans l'onglet Bénévoles. L'outil ne gère pas les paiements.</span>
    </fieldset>

    <div class="actions">
      <button type="submit" class="bouton" :disabled="envoi">Enregistrer la règle</button>
      <template v-if="campagne.attestation?.ouverture === 'manuelle'">
        <button v-if="!campagne.attestation.ouverte_le" type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="enregistrer(true)">Ouvrir les téléchargements</button>
        <button v-else type="button" class="bouton bouton-discret" :disabled="envoi" @click="enregistrer(false)">Fermer les téléchargements</button>
      </template>
    </div>
    <p v-if="campagne.attestation?.ouverture === 'manuelle'" class="aide">
      {{ campagne.attestation.ouverte_le ? `Téléchargements ouverts depuis le ${jourLong(campagne.attestation.ouverte_le.slice(0, 10))}.` : 'Téléchargements fermés pour le moment.' }}
      La coordination peut toujours remettre l'attestation d'un bénévole qui a atteint le seuil.
    </p>
  </form>
</template>

<style scoped>
.attestation-form { margin-top: 24px; }
.attestation-form h2 { margin-top: 0; }
fieldset { margin: 14px 0; padding: 0; border: 0; display: grid; gap: 8px; }
legend { margin-bottom: 6px; font-weight: 700; }
#jours-requis { max-width: 120px; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
</style>
