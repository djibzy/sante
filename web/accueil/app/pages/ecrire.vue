<script setup lang="ts">
// Écrire à l'équipe et lire la réponse ici, avec ou sans compte. Sans compte, ce navigateur garde la
// clé de la conversation ; elle ne part jamais dans une adresse envoyée au serveur.
useSeoMeta({ title: 'Écrire à l\'équipe, Yasal Santé', description: 'Laissez un message à l\'équipe de Yasal Santé et lisez la réponse sur le site.' })
interface Resume { id: string, sujet: string, dernier_le: string, reponse_non_lue: boolean }
const GARDE = 'yasal-conversation'
const { utilisateur, attendre } = useSession()
const { appeler } = useApi(useRuntimeConfig().public.apiComptes)
const pret = ref(false)
const erreur = ref('')
const attente = ref(false)
const acces = ref<{ cle: string } | { id: string }>()
const conversation = ref<ConversationVue>()
const miennes = ref<Resume[]>([])
const saisie = reactive({ nom: '', telephone: '', sujet: '', texte: '' })
const suite = ref('')
const effacer = ref(false)

const memoire = {
  lire: () => { try { return localStorage.getItem(GARDE) ?? '' } catch { return '' } },
  garder: (cle: string) => { try { localStorage.setItem(GARDE, cle) } catch { /* navigation privée : la conversation vit jusqu'à la fermeture */ } },
  oublier: () => { try { localStorage.removeItem(GARDE) } catch { /* rien à oublier */ } },
}
async function agir(faire: () => Promise<void>) {
  erreur.value = ''
  attente.value = true
  try {
    await faire()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    attente.value = false
  }
}
async function lire(avec: { cle: string } | { id: string }) {
  conversation.value = await appeler<ConversationVue>('/api/v1/ecrire/lecture', { method: 'POST', body: avec })
  acces.value = avec
}
const listerMiennes = async () => {
  if (utilisateur.value) miennes.value = await appeler<Resume[]>('/api/v1/ecrire/miennes')
}
const envoyer = () => agir(async () => {
  const { cle, ...ouverte } = await appeler<ConversationVue & { cle: string }>('/api/v1/ecrire', { method: 'POST', body: { ...saisie } })
  conversation.value = ouverte
  if (utilisateur.value) {
    acces.value = { id: ouverte.id }
  } else {
    acces.value = { cle }
    memoire.garder(cle)
  }
  Object.assign(saisie, { sujet: '', texte: '' })
})
const continuer = () => agir(async () => {
  conversation.value = await appeler<ConversationVue>('/api/v1/ecrire/suite', { method: 'POST', body: { ...acces.value, texte: suite.value } })
  suite.value = ''
})
const actualiser = () => agir(async () => { if (acces.value) await lire(acces.value) })
const supprimer = () => agir(async () => {
  await appeler('/api/v1/ecrire/effacement', { method: 'POST', body: { ...acces.value } })
  await fermer(true)
})
async function fermer(oublier = false) {
  if (oublier) memoire.oublier()
  conversation.value = acces.value = undefined
  effacer.value = false
  await listerMiennes()
}
onMounted(async () => {
  await attendre()
  if (utilisateur.value) {
    saisie.nom = utilisateur.value.nom
    await agir(listerMiennes)
  } else if (memoire.lire()) {
    // Effacée au bout de 90 jours, ou par la personne : la page repart de zéro.
    await lire({ cle: memoire.lire() }).catch((e: unknown) => {
      if ((e as { status?: number }).status === 404) memoire.oublier()
      else erreur.value = messageErreur(e)
    })
  }
  pret.value = true
})
</script>

<template>
  <div class="page">
    <CharteBandeauEssai />
    <EnTete />
    <main class="conteneur ecran">
      <h1>Écrire à l'équipe</h1>
      <p v-if="!pret" role="status">Chargement…</p>
      <template v-else>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <section v-if="conversation" class="carte bloc" aria-labelledby="titre-conversation">
          <h2 id="titre-conversation">{{ SUJETS[conversation.sujet] }}</h2>
          <p v-if="!conversation.messages.some(m => m.equipe)" class="alerte alerte-succes" role="status">
            Votre message est arrivé. Revenez sur cette page pour lire la réponse<template v-if="utilisateur">, avec votre compte</template><template v-else>, avec ce même téléphone ou ordinateur</template>.
          </p>
          <FilConversation :messages="conversation.messages" />
          <form @submit.prevent="continuer">
            <div class="champ"><label for="suite">Ajouter un message</label><textarea id="suite" v-model="suite" rows="3" maxlength="2000" required /></div>
            <div class="gestes">
              <button type="submit" class="bouton" :disabled="attente || !suite.trim()">Envoyer</button>
              <button type="button" class="bouton bouton-secondaire" :disabled="attente" @click="actualiser">Voir s'il y a une réponse</button>
            </div>
          </form>
          <div v-if="effacer" class="gestes" role="alert">
            <p>Effacer toute la conversation, ici et chez l'équipe ?</p>
            <button type="button" class="bouton" :disabled="attente" @click="supprimer">Oui, effacer</button>
            <button type="button" class="bouton bouton-secondaire" @click="effacer = false">Annuler</button>
          </div>
          <div v-else class="gestes">
            <button v-if="utilisateur" type="button" class="bouton bouton-secondaire" @click="agir(() => fermer())">Mes autres messages</button>
            <button type="button" class="bouton bouton-secondaire" @click="effacer = true">Effacer cette conversation</button>
          </div>
        </section>

        <template v-else>
          <section v-if="miennes.length" class="carte bloc" aria-labelledby="titre-miennes">
            <h2 id="titre-miennes">Mes messages</h2>
            <ul>
              <li v-for="c in miennes" :key="c.id"><button type="button" class="ouvrir" :disabled="attente" @click="agir(() => lire({ id: c.id }))">{{ SUJETS[c.sujet] }}, {{ quandMessage(c.dernier_le) }}<strong v-if="c.reponse_non_lue"> Nouvelle réponse</strong></button></li>
            </ul>
          </section>
          <p class="intro">Votre message arrive à l'équipe, sans WhatsApp ni Telegram. Vous lirez la réponse sur cette page.</p>
          <p class="alerte alerte-info"><strong>N'écrivez rien sur votre santé ni sur celle d'un proche.</strong> L'équipe ne donne pas d'avis médical et effacera ce message. En cas d'urgence, allez au centre de santé le plus proche.</p>
          <form class="carte bloc" @submit.prevent="envoyer">
            <div class="champ"><label for="nom">Votre nom</label><input id="nom" v-model="saisie.nom" autocomplete="name" required minlength="2" maxlength="120"></div>
            <div class="champ"><label for="sujet">De quoi s'agit-il ?</label><select id="sujet" v-model="saisie.sujet" required><option value="" disabled>Choisir</option><option v-for="(nom, cle) in SUJETS" :key="cle" :value="cle">{{ nom }}</option></select></div>
            <div class="champ"><label for="texte">Votre message</label><textarea id="texte" v-model="saisie.texte" rows="5" maxlength="2000" required /></div>
            <div class="champ"><label for="telephone">Votre numéro, si vous voulez être rappelé (facultatif)</label><input id="telephone" v-model="saisie.telephone" type="tel" inputmode="tel" autocomplete="tel" maxlength="30"></div>
            <button type="submit" class="bouton" :disabled="attente || !saisie.texte.trim()">Envoyer mon message</button>
            <p class="detail">Seule l'équipe d'aide lit votre message. Il est effacé 90 jours après le dernier échange, ou quand vous le décidez.</p>
          </form>
        </template>
      </template>
    </main>
    <PiedAccueil />
  </div>
</template>

<style scoped>
.page { min-height: 100vh; display: flex; flex-direction: column; }
main { flex: 1; }
.ecran { width: 100%; max-width: 720px; padding-block: 28px 64px; }
h1 { font-size: 1.9rem; }
h2 { font-size: 1.4rem; }
.intro { margin: 10px 0 16px; }
.bloc { display: grid; gap: 16px; margin: 16px 0; padding: 20px; background: #fff; }
.bloc .champ, .bloc p { margin: 0; }
.bloc > .bouton { justify-self: start; }
form { display: grid; gap: 14px; }
ul { display: grid; margin: 0; padding: 0; list-style: none; }
.gestes { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.ouvrir { width: 100%; min-height: 48px; padding: 8px 0; border: 0; border-top: 1px solid var(--bordure); background: none; color: var(--primaire-fonce); font: inherit; text-align: left; text-decoration: underline; cursor: pointer; }
.detail { font-size: 0.92rem; }
.alerte-info { background: var(--sable); color: var(--texte); }
</style>
