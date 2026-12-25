<script setup lang="ts">
import type { Proposition, StatutProposition } from '~/types/campagnes'

// Ce que les partenaires proposent : prendre part à une mission, ou mener leur campagne. Accepter
// une participation note le partenariat ; accepter une campagne l'ouvre en brouillon, à cadrer.
useSeoMeta({ title: 'Propositions des partenaires', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { moi, quandPret } = useMoi()
const statut = ref<StatutProposition>('en_attente')
const page = ref<{ en_attente: number; propositions: Proposition[] } | null>(null)
const notes = reactive<Record<string, string>>({})
const erreur = ref('')
const message = ref<{ texte: string; campagne: string | null } | null>(null)
const envoi = ref(false)
const ONGLETS: { cle: StatutProposition; nom: string }[] = [
  { cle: 'en_attente', nom: 'À répondre' }, { cle: 'acceptee', nom: 'Acceptées' }, { cle: 'declinee', nom: 'Déclinées' },
]

async function charger() {
  try {
    page.value = await appeler('/api/v1/admin/propositions', { query: { statut: statut.value } })
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
quandPret(async () => { if (moi.value?.gere_les_acces) await charger() }, PILOTAGE)
function voir(cle: StatutProposition) {
  statut.value = cle
  message.value = null
  void charger()
}

async function repondre(p: Proposition, reponse: 'accepter' | 'decliner') {
  erreur.value = ''
  message.value = null
  envoi.value = true
  try {
    const faite = await appeler<Proposition>(`/api/v1/admin/propositions/${p.id}/reponse`, {
      method: 'POST', body: { reponse, note: notes[p.id] ?? '', revision_attendue: p.revision },
    })
    message.value = reponse === 'decliner'
      ? { texte: 'C\'est noté. Le partenaire lit votre réponse dans son espace.', campagne: null }
      : { texte: p.genre === 'campagne' ? 'Acceptée. La campagne est ouverte en brouillon.' : 'Acceptée. Le partenariat est noté dans le budget de la campagne.', campagne: faite.campagne }
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
    await charger()
  }
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesRole :roles="PILOTAGE">
      <h1>Propositions des partenaires</h1>
      <p v-if="!moi?.gere_les_acces" class="aide">Le propriétaire répond à ces propositions.</p>
      <template v-else>
        <div class="onglets">
          <button v-for="o in ONGLETS" :key="o.cle" type="button" :class="{ actif: statut === o.cle }" :aria-pressed="statut === o.cle" @click="voir(o.cle)">
            {{ o.nom }}<template v-if="o.cle === 'en_attente' && page?.en_attente"> ({{ page.en_attente }})</template>
          </button>
        </div>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <div v-if="message" class="alerte alerte-succes" role="status">
          {{ message.texte }} <NuxtLink v-if="message.campagne" :to="`/campagnes/${message.campagne}`">Ouvrir la campagne</NuxtLink>
        </div>
        <p v-if="page && !page.propositions.length" class="aide">{{ statut === 'en_attente' ? 'Aucune proposition n\'attend votre réponse.' : 'Rien ici.' }}</p>
        <div class="liste-cartes">
          <article v-for="p in page?.propositions ?? []" :key="p.id" class="carte">
            <CarteProposition :proposition="p" equipe />
            <form v-if="p.statut === 'en_attente'" @submit.prevent="repondre(p, 'accepter')">
              <div class="champ">
                <label :for="`note-${p.id}`">Votre réponse (facultatif)</label>
                <input :id="`note-${p.id}`" v-model="notes[p.id]" maxlength="200" placeholder="Merci ! Nous vous appelons demain.">
              </div>
              <div class="boutons">
                <button type="submit" class="bouton bouton-petit" :disabled="envoi">Accepter</button>
                <button type="button" class="bouton bouton-discret bouton-petit" :disabled="envoi" @click="repondre(p, 'decliner')">Décliner</button>
              </div>
            </form>
          </article>
        </div>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
.etroit { max-width: 720px; }
form { margin-top: 12px; }
</style>
