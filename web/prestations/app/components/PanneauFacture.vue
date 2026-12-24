<script setup lang="ts">
import type { EnvoiFacture, Facture } from '~/types/prestations'
import { classeFacture } from '~/types/prestations'

// Une facture : l'envoyer par lien, noter ce qui est payé, l'annuler. Son numéro ne se réutilise pas.
const props = defineProps<{ facture: Facture }>()
const emit = defineEmits<{ change: [] }>()
const { appeler, telecharger } = useApiPrestations()
const base = computed(() => `/api/v1/admin/factures/${props.facture.reference}`)
const MOYENS = [
  { code: 'especes', libelle: 'Espèces' },
  { code: 'orange_money', libelle: 'Orange Money' },
  { code: 'moov_money', libelle: 'Moov Money' },
  { code: 'virement', libelle: 'Virement' },
  { code: 'cheque', libelle: 'Chèque' },
]
const ouvert = ref<'' | 'paiement' | 'annuler' | string>('')
const paiement = reactive({ montant: props.facture.reste, moyen: 'especes', recu_le: aujourdHui(), reference: '' })
const motif = ref('')
const lien = ref<EnvoiFacture | null>(null)
const envoi = ref(false)
const erreur = ref('')
const id = `facture-${props.facture.reference}`

async function agir(action: () => Promise<unknown>) {
  erreur.value = ''
  envoi.value = true
  try {
    await action()
    ouvert.value = motif.value = paiement.reference = ''
    emit('change')
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
const envoyer = () => agir(async () => { lien.value = await appeler<EnvoiFacture>(`${base.value}/envoi`, { method: 'POST' }) })
const payer = () => agir(() => appeler(`${base.value}/paiements`, { method: 'POST', body: { ...paiement } }))
const annulerPaiement = (identifiant: string) => agir(() => appeler(`${base.value}/paiements/${identifiant}/annulation`, { method: 'POST', body: { motif: motif.value } }))
const annuler = () => agir(() => appeler(`${base.value}/annulation`, { method: 'POST', body: { motif: motif.value } }))

async function pdf() {
  try {
    await telecharger(`${base.value}.pdf`, `${props.facture.reference}.pdf`)
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
watch(() => props.facture.reste, (reste) => { paiement.montant = reste })
</script>

<template>
  <article class="carte facture pile">
    <header>
      <div>
        <h3>{{ facture.structure }}</h3>
        <p class="aide">
          {{ facture.reference }} · {{ facture.libelle_mois }} · à régler avant le {{ formaterDate(facture.echeance_le) }} ·
          {{ facture.envoyee_le ? `lien donné le ${formaterDate(facture.envoyee_le)}` : 'pas encore envoyée' }}
        </p>
      </div>
      <span :class="classeFacture(facture.etat)">{{ facture.libelle_etat }}</span>
    </header>
    <p>
      <strong>{{ formaterFcfa(facture.montant) }}</strong>
      <template v-if="facture.paye && facture.reste"> · payé {{ formaterFcfa(facture.paye) }} · reste <strong>{{ formaterFcfa(facture.reste) }}</strong></template>
    </p>
    <ul v-if="facture.paiements.length" class="liste-simple">
      <li v-for="p in facture.paiements" :key="p.id">
        <span :class="{ barre: p.annule }">{{ formaterFcfa(p.montant) }}, {{ p.libelle_moyen }}, le {{ formaterDate(p.recu_le) }}<template v-if="p.reference"> ({{ p.reference }})</template></span>
        <span v-if="p.annule" class="aide"> annulé : {{ p.motif_annulation }}</span>
        <button v-else-if="ouvert !== p.id" type="button" class="bouton bouton-discret" @click="ouvert = p.id; motif = ''">Noté par erreur</button>
        <form v-if="ouvert === p.id" class="motif" @submit.prevent="annulerPaiement(p.id)">
          <div class="champ"><label :for="`${id}-${p.id}`">Pourquoi l'annuler ?</label><input :id="`${id}-${p.id}`" v-model="motif" required minlength="3" maxlength="200"></div>
          <div class="boutons">
            <button type="submit" class="bouton" :disabled="envoi">Annuler ce paiement</button>
            <button type="button" class="bouton bouton-discret" @click="ouvert = ''">Garder</button>
          </div>
        </form>
      </li>
    </ul>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <LienAEnvoyer v-if="lien" :lien="lien" libelle="Lien de la facture" />

    <form v-if="ouvert === 'paiement'" @submit.prevent="payer">
      <div class="grille-champs">
        <div class="champ"><label :for="`${id}-montant`">Montant reçu (FCFA)</label><input :id="`${id}-montant`" v-model.number="paiement.montant" type="number" inputmode="numeric" min="1" :max="facture.reste" required></div>
        <div class="champ">
          <label :for="`${id}-moyen`">Moyen</label>
          <select :id="`${id}-moyen`" v-model="paiement.moyen"><option v-for="m in MOYENS" :key="m.code" :value="m.code">{{ m.libelle }}</option></select>
        </div>
        <div class="champ"><label :for="`${id}-jour`">Reçu le</label><input :id="`${id}-jour`" v-model="paiement.recu_le" type="date" :max="aujourdHui()" required></div>
        <div class="champ"><label :for="`${id}-ref`">Numéro du reçu <span class="aide">(facultatif)</span></label><input :id="`${id}-ref`" v-model="paiement.reference" maxlength="80"></div>
      </div>
      <div class="boutons">
        <button type="submit" class="bouton" :disabled="envoi">Enregistrer le paiement</button>
        <button type="button" class="bouton bouton-discret" @click="ouvert = ''">Fermer</button>
      </div>
    </form>
    <form v-else-if="ouvert === 'annuler'" class="motif" @submit.prevent="annuler">
      <div class="champ"><label :for="`${id}-motif`">Pourquoi annuler cette facture ?</label><input :id="`${id}-motif`" v-model="motif" required minlength="3" maxlength="200" placeholder="Un tarif était faux…"></div>
      <div class="boutons">
        <button type="submit" class="bouton" :disabled="envoi">Annuler la facture</button>
        <button type="button" class="bouton bouton-discret" @click="ouvert = ''">Garder</button>
      </div>
    </form>
    <div v-else class="boutons">
      <template v-if="facture.etat !== 'annulee'">
        <button v-if="facture.reste" type="button" class="bouton" @click="ouvert = 'paiement'">Noter un paiement</button>
        <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="envoyer">{{ facture.envoyee_le ? 'Renvoyer le lien' : 'Envoyer la facture' }}</button>
      </template>
      <button type="button" class="bouton bouton-discret" @click="pdf">Facture (PDF)</button>
      <button v-if="facture.etat !== 'annulee' && !facture.paye" type="button" class="bouton bouton-discret" @click="ouvert = 'annuler'; motif = ''">Annuler</button>
    </div>
    <p v-if="lien && facture.envoyee_le" class="aide">Renvoyer le lien remplace le précédent, qui ne s'ouvre plus.</p>
  </article>
</template>

<style scoped>
.facture { padding: 14px 16px; }
.facture header { display: flex; justify-content: space-between; gap: 10px; align-items: start; }
.facture h3 { margin: 0; font-size: 1.1rem; }
.facture p { margin: 0; }
.barre { text-decoration: line-through; }
.motif { margin-top: 6px; }
</style>
