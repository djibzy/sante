<script setup lang="ts">
import type { PropositionEquipe, SerieEquipe } from '~/types/formation'

// Les questions envoyées par les étudiants : retenues, elles rejoignent un brouillon à relire.
useSeoMeta({ title: 'Questions reçues', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const propositions = ref<PropositionEquipe[]>([])
const brouillons = ref<SerieEquipe[]>([])
const vues = ref<PropositionEquipe[] | null>(null) // déjà triées, lues à la demande
const serie = ref('')
const refus = reactive({ question: '', motif: '' })
const lireVues = () => appeler<PropositionEquipe[]>(`/api/v1/equipe/promotions/${id}/propositions`, { query: { deja_vues: true } })
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  const [recues, series] = await Promise.all([
    appeler<PropositionEquipe[]>(`/api/v1/equipe/promotions/${id}/propositions`),
    appeler<SerieEquipe[]>(`/api/v1/equipe/promotions/${id}/series`),
  ])
  propositions.value = recues
  if (vues.value) vues.value = await lireVues()
  brouillons.value = series.filter(s => s.statut !== 'publiee')
  if (!brouillons.value.some(s => s.id === serie.value)) serie.value = brouillons.value[0]?.id ?? ''
})
const montrerVues = () => agir(async () => { vues.value = [] })

const decider = (p: PropositionEquipe, body: object, suite: string) => agir(async () => {
  await appeler(`/api/v1/equipe/propositions/${p.id}/decision`, { method: 'POST', body: { ...body } })
  refus.question = refus.motif = ''
  return suite
})
</script>

<template>
  <section class="conteneur">
    <AccesCompte equipe @pret="ouvrir">
      <OngletsPromotion :id="id" />
      <h1>Questions reçues</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <p v-if="charge && !propositions.length">Aucune question à lire pour le moment.</p>
      <template v-if="propositions.length">
        <div v-if="brouillons.length" class="champ serie">
          <label for="serie">Ajouter les questions retenues à</label>
          <select id="serie" v-model="serie"><option v-for="s in brouillons" :key="s.id" :value="s.id">{{ s.titre }}</option></select>
          <span class="aide">La série devra être relue par le professionnel de santé avant d'être publiée.</span>
        </div>
        <p v-else class="alerte alerte-info">Pour retenir une question, écrivez d'abord une série : elle y sera ajoutée.</p>
      </template>
      <article v-for="p in propositions" :key="p.id" class="carte bloc">
        <p class="aide">{{ p.pseudonyme }} · {{ formaterDateHeure(p.cree_le) }}</p>
        <LectureQuestion :question="p" />
        <form v-if="refus.question === p.id" @submit.prevent="decider(p, { statut: 'refusee', motif: refus.motif }, 'Question non retenue.')">
          <div class="champ"><label :for="`motif-${p.id}`">Pourquoi ? (l'étudiant le lira, facultatif)</label><input :id="`motif-${p.id}`" v-model="refus.motif" maxlength="300"></div>
          <div class="boutons">
            <button type="submit" class="bouton" :disabled="envoi">Ne pas retenir</button>
            <button type="button" class="bouton bouton-discret" @click="refus.question = ''">Annuler</button>
          </div>
        </form>
        <div v-else class="boutons">
          <button type="button" class="bouton" :disabled="envoi || !serie" @click="decider(p, { statut: 'retenue', serie_id: serie }, 'Question ajoutée au brouillon. Il est à relire.')">Retenir</button>
          <button type="button" class="bouton bouton-discret danger" @click="refus.question = p.id; refus.motif = ''">Refuser</button>
        </div>
      </article>
      <template v-if="vues">
        <h2>Questions déjà vues</h2>
        <p v-if="!vues.length" class="aide">Aucune pour le moment.</p>
        <article v-for="p in vues" :key="p.id" class="carte bloc">
          <p><span class="pastille" :class="p.statut === 'retenue' ? 'pastille-succes' : 'pastille-attente'">{{ p.statut === 'retenue' ? 'Retenue' : 'Non retenue' }}</span> <span class="aide">{{ p.pseudonyme }} · {{ formaterDateHeure(p.cree_le) }}</span></p>
          <LectureQuestion :question="p" />
          <p v-if="p.motif" class="aide">Votre réponse : {{ p.motif }}</p>
        </article>
      </template>
      <button v-else-if="charge" type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="montrerVues">Voir les questions déjà vues</button>
    </AccesCompte>
  </section>
</template>

<style scoped>
.serie { max-width: 480px; }
</style>
