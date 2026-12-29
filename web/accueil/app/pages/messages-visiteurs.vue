<script setup lang="ts">
// La boîte de l'équipe : ce que les visiteurs écrivent sur /ecrire. Chaque lecture est tracée.
useSeoMeta({ title: 'Messages des visiteurs, Yasal Santé', robots: 'noindex' })
interface Resume { id: string, nom: string, sujet: string, a_traiter: boolean, dernier_le: string, apercu: string }
interface Conversation extends ConversationVue { nom: string, telephone: string | null, avec_compte: boolean, a_traiter: boolean }
const BASE = '/api/v1/aide-messages'
const { appeler } = useApi(useRuntimeConfig().public.apiComptes)
const liste = ref<Resume[]>()
const lue = ref<Conversation>()
const reponse = ref('')
const erreur = ref('')
const message = ref('')
const attente = ref(false)
async function agir(faire: () => Promise<void>) {
  erreur.value = message.value = ''
  attente.value = true
  try {
    await faire()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    attente.value = false
  }
}
const lister = async () => { liste.value = await appeler<Resume[]>(BASE) }
const ouvrir = (id: string) => agir(async () => {
  reponse.value = ''
  lue.value = await appeler<Conversation>(`${BASE}/${id}`)
})
const repondre = () => agir(async () => {
  lue.value = await appeler<Conversation>(`${BASE}/${lue.value!.id}/reponse`, { method: 'POST', body: { texte: reponse.value } })
  reponse.value = ''
  message.value = 'Réponse envoyée.'
})
const classer = () => agir(async () => {
  await appeler(`${BASE}/${lue.value!.id}/classement`, { method: 'POST' })
  await fermer()
})
const effacer = (id: string) => agir(async () => {
  lue.value = await appeler<Conversation>(`${BASE}/${lue.value!.id}/messages/${id}`, { method: 'DELETE' })
})
async function fermer() {
  lue.value = undefined
  await lister()
}
</script>

<template>
  <EspaceAide titre="Messages des visiteurs" @pret="agir(lister)">
    <h1>Messages des visiteurs</h1>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <section v-if="lue" class="carte bloc" aria-labelledby="titre-lue">
      <div>
        <h2 id="titre-lue">{{ lue.nom }}</h2>
        <p>{{ SUJETS[lue.sujet] }}<template v-if="lue.telephone"> · à rappeler au <a :href="`tel:${lue.telephone}`">{{ formaterTelephone(lue.telephone) }}</a></template></p>
        <p v-if="!lue.avec_compte" class="detail">Sans compte : la personne lira la réponse seulement si elle revient sur la page.</p>
      </div>
      <FilConversation :messages="lue.messages" equipe :attente="attente" @effacer="effacer" />
      <form @submit.prevent="repondre">
        <div class="champ"><label for="reponse">Votre réponse</label><textarea id="reponse" v-model="reponse" rows="4" maxlength="2000" required /></div>
        <div class="gestes">
          <button type="submit" class="bouton" :disabled="attente || !reponse.trim()">Répondre</button>
          <button v-if="lue.a_traiter" type="button" class="bouton bouton-secondaire" :disabled="attente" @click="classer">Classer sans répondre</button>
          <button type="button" class="bouton bouton-secondaire" :disabled="attente" @click="agir(fermer)">Tous les messages</button>
        </div>
      </form>
    </section>
    <template v-else-if="liste">
      <p v-if="!liste.length">Aucun message pour le moment.</p>
      <ul v-else class="liste">
        <li v-for="c in liste" :key="c.id">
          <button type="button" class="carte" :disabled="attente" @click="ouvrir(c.id)">
            <strong>{{ c.nom }}</strong>
            <span v-if="c.a_traiter" class="pastille pastille-attente">À répondre</span>
            <span class="detail">{{ SUJETS[c.sujet] }}, {{ quandMessage(c.dernier_le) }}</span>
            <span class="apercu">{{ c.apercu }}</span>
          </button>
        </li>
      </ul>
    </template>
  </EspaceAide>
</template>

<style scoped>
h1 { margin-bottom: 14px; font-size: 1.9rem; }
h2 { font-size: 1.5rem; }
.bloc { display: grid; gap: 16px; padding: 20px; background: #fff; }
.bloc p, .bloc .champ { margin: 0; }
form { display: grid; gap: 14px; }
.gestes { display: flex; flex-wrap: wrap; gap: 10px; }
.liste { display: grid; gap: 10px; margin: 0; padding: 0; list-style: none; }
.liste button { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; width: 100%; padding: 14px 18px; border: 1px solid var(--bordure); background: #fff; color: var(--texte); font: inherit; text-align: left; cursor: pointer; }
.liste button:hover { background: var(--primaire-clair); }
.detail { font-size: 0.92rem; }
.liste .detail, .apercu { flex-basis: 100%; overflow-wrap: anywhere; }
</style>
