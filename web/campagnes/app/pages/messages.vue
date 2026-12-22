<script setup lang="ts">
import type { ContactMessagerie, ConversationResume, Fil, ListeConversations, MessageFil, ResultatRecherche } from '~/types/campagnes'

// Centre de messagerie : les salons de chaque campagne (équipe, bénévoles, partenaires) et les
// conversations privées avec la coordination. Tout droit est vérifié par l'API ; l'écran relit
// le fil ouvert toutes les 8 secondes et la liste toutes les 20 secondes, tant qu'il est visible.
useSeoMeta({ title: 'Messages', robots: 'noindex' })
const route = useRoute()
const router = useRouter()
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const { relire: relirePastille } = useMessagerie()

const ROLES = ['proprietaire', 'direction', 'responsable_benevoles', 'benevole', 'partenaire'] as const
const MAX = 1000

const liste = ref<ListeConversations | null>(null)
const fil = ref<Fil | null>(null)
const ouvert = ref<string | null>(null)
const erreur = ref('')
const erreurFil = ref('')
const filtre = ref('')
const recherche = ref('')
const resultats = ref<ResultatRecherche[] | null>(null)
const texte = ref('')
const important = ref(false)
const reponse = ref<MessageFil | null>(null)
const envoi = ref(false)
const chargementAnciens = ref(false)
const surligne = ref<string | null>(null)
const zone = ref<HTMLElement | null>(null)
const saisie = ref<HTMLTextAreaElement | null>(null)
const nouvelle = reactive({ ouverte: false, campagne: '', contacts: [] as ContactMessagerie[], chargement: false, erreur: '' })
const retrait = reactive({ message: null as MessageFil | null, motif: '', erreur: '' })

const conversations = computed(() =>
  (liste.value?.conversations ?? []).filter(c => !filtre.value || c.campagne === filtre.value),
)
const parCampagne = computed(() => (liste.value?.campagnes.length ?? 0) > 1)

function heure(iso: string | null): string {
  if (!iso) return ''
  const d = new Date(iso)
  const maintenant = new Date()
  const deux = (n: number) => String(n).padStart(2, '0')
  if (d.toISOString().slice(0, 10) === maintenant.toISOString().slice(0, 10)) return `${deux(d.getUTCHours())}:${deux(d.getUTCMinutes())}`
  return formaterDateHeure(iso)
}

function jourDe(iso: string): string {
  return formaterDate(iso)
}

function icone(c: ConversationResume): string {
  if (c.nature === 'prive') return c.titre.trim().charAt(0).toUpperCase() || '?'
  return { equipe: '★', benevoles: '♥', partenaires: '◆' }[c.salon ?? 'equipe']
}

async function chargerListe() {
  try {
    liste.value = await appeler<ListeConversations>('/api/v1/messagerie')
    erreur.value = ''
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

function enBas(doux = false) {
  nextTick(() => {
    const z = zone.value
    if (z) z.scrollTo({ top: z.scrollHeight, behavior: doux ? 'smooth' : 'auto' })
  })
}

function presqueEnBas(): boolean {
  const z = zone.value
  return !z || z.scrollHeight - z.scrollTop - z.clientHeight < 120
}

async function ouvrir(id: string, { garder = false } = {}) {
  const autre = ouvert.value !== id
  ouvert.value = id
  if (autre) {
    fil.value = null
    reponse.value = null
    texte.value = ''
    important.value = false
    erreurFil.value = ''
  }
  if (route.query.fil !== id) router.replace({ query: { ...route.query, fil: id } })
  try {
    const restait = presqueEnBas()
    const recu = await appeler<Fil>(`/api/v1/messagerie/conversations/${id}`)
    if (ouvert.value !== id) return
    // Les pages plus anciennes déjà chargées restent affichées au-dessus.
    if (garder && fil.value && fil.value.conversation.id === id) {
      const premier = recu.messages[0]?.numero ?? Infinity
      const anciens = fil.value.messages.filter(m => m.numero < premier)
      recu.messages = [...anciens, ...recu.messages]
      recu.plus_anciens = fil.value.plus_anciens
      recu.lu_jusqu_a = fil.value.lu_jusqu_a
    }
    const avant = fil.value?.messages.length ?? 0
    fil.value = recu
    erreurFil.value = ''
    const resume = liste.value?.conversations.find(c => c.id === id)
    if (resume) resume.non_lus = 0
    void relirePastille()
    if (autre || (restait && recu.messages.length !== avant)) enBas(!autre)
  } catch (e) {
    erreurFil.value = messageApi(e)
  }
}

async function plusAnciens() {
  if (!fil.value || !fil.value.messages.length) return
  chargementAnciens.value = true
  const z = zone.value
  const hauteur = z?.scrollHeight ?? 0
  try {
    const recu = await appeler<Fil>(`/api/v1/messagerie/conversations/${fil.value.conversation.id}`, {
      query: { avant: fil.value.messages[0]!.numero },
    })
    fil.value.messages = [...recu.messages, ...fil.value.messages]
    fil.value.plus_anciens = recu.plus_anciens
    nextTick(() => { if (z) z.scrollTop = z.scrollHeight - hauteur })
  } catch (e) {
    erreurFil.value = messageApi(e)
  } finally {
    chargementAnciens.value = false
  }
}

function fermerFil() {
  ouvert.value = null
  fil.value = null
  const { fil: _, ...reste } = route.query
  router.replace({ query: reste })
}

async function envoyer() {
  if (!fil.value || !texte.value.trim() || envoi.value) return
  envoi.value = true
  erreurFil.value = ''
  try {
    const message = await appeler<MessageFil>(`/api/v1/messagerie/conversations/${fil.value.conversation.id}/messages`, {
      method: 'POST',
      body: { texte: texte.value, reponse_a: reponse.value?.id ?? null, important: important.value },
    })
    fil.value.messages.push(message)
    texte.value = ''
    important.value = false
    reponse.value = null
    enBas(true)
    void chargerListe()
    nextTick(() => saisie.value?.focus())
  } catch (e) {
    erreurFil.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

function touche(evenement: KeyboardEvent) {
  // Entrée envoie (sur ordinateur) ; Maj+Entrée va à la ligne. Sur téléphone, le bouton envoie.
  if (evenement.key === 'Enter' && !evenement.shiftKey && !evenement.isComposing && window.matchMedia('(pointer: fine)').matches) {
    evenement.preventDefault()
    void envoyer()
  }
}

function repondre(message: MessageFil) {
  reponse.value = message
  nextTick(() => saisie.value?.focus())
}

function aller(id: string) {
  const cible = document.getElementById(`message-${id}`)
  if (!cible) return
  cible.scrollIntoView({ behavior: 'smooth', block: 'center' })
  surligne.value = id
  setTimeout(() => { if (surligne.value === id) surligne.value = null }, 2000)
}

function remplacer(message: MessageFil) {
  if (!fil.value) return
  const i = fil.value.messages.findIndex(m => m.id === message.id)
  if (i >= 0) fil.value.messages[i] = { ...fil.value.messages[i]!, ...message, lu_par: fil.value.messages[i]!.lu_par }
}

async function epingler(message: MessageFil) {
  try {
    const recu = await appeler<MessageFil>(`/api/v1/messagerie/messages/${message.id}/epingle`, {
      method: 'POST', body: { epingle: !message.epingle },
    })
    remplacer(recu)
    await ouvrir(fil.value!.conversation.id, { garder: true })
  } catch (e) {
    erreurFil.value = messageApi(e)
  }
}

function demanderRetrait(message: MessageFil) {
  Object.assign(retrait, { message, motif: message.mien ? 'Envoyé par erreur' : '', erreur: '' })
}

async function retirer() {
  if (!retrait.message) return
  try {
    const recu = await appeler<MessageFil>(`/api/v1/messagerie/messages/${retrait.message.id}/retrait`, {
      method: 'POST', body: { motif: retrait.motif },
    })
    remplacer(recu)
    retrait.message = null
    if (fil.value) fil.value.epingles = fil.value.epingles.filter(m => m.id !== recu.id)
    void chargerListe()
  } catch (e) {
    retrait.erreur = messageApi(e)
  }
}

async function regler(corps: { muet?: boolean; ecriture?: 'tous' | 'coordination' }) {
  if (!fil.value) return
  try {
    const recu = await appeler<{ muet: boolean; ecriture: 'tous' | 'coordination' }>(
      `/api/v1/messagerie/conversations/${fil.value.conversation.id}/reglages`, { method: 'PUT', body: corps },
    )
    fil.value.conversation.muet = recu.muet
    fil.value.conversation.ecriture = recu.ecriture
    await Promise.all([ouvrir(fil.value.conversation.id, { garder: true }), chargerListe()])
    void relirePastille()
  } catch (e) {
    erreurFil.value = messageApi(e)
  }
}

async function chercher() {
  const q = recherche.value.trim()
  if (q.length < 2) { resultats.value = null; return }
  try {
    resultats.value = (await appeler<{ resultats: ResultatRecherche[] }>('/api/v1/messagerie/recherche', {
      query: { q, ...(filtre.value ? { campagne: filtre.value } : {}) },
    })).resultats
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function ouvrirResultat(r: ResultatRecherche) {
  resultats.value = null
  recherche.value = ''
  await ouvrir(r.conversation_id)
  // Le message cherché peut être dans une page plus ancienne : on remonte jusqu'à lui.
  let tours = 0
  while (fil.value && !fil.value.messages.some(m => m.id === r.message_id) && fil.value.plus_anciens && tours++ < 20) {
    await plusAnciens()
  }
  nextTick(() => aller(r.message_id))
}

async function demarrer() {
  nouvelle.ouverte = true
  nouvelle.erreur = ''
  if (!nouvelle.campagne) nouvelle.campagne = filtre.value || liste.value?.campagnes[0]?.reference || ''
  await chargerContacts()
}

async function chargerContacts() {
  nouvelle.contacts = []
  if (!nouvelle.campagne) return
  nouvelle.chargement = true
  try {
    nouvelle.contacts = (await appeler<{ contacts: ContactMessagerie[] }>('/api/v1/messagerie/contacts', {
      query: { campagne: nouvelle.campagne },
    })).contacts
  } catch (e) {
    nouvelle.erreur = messageApi(e)
  } finally {
    nouvelle.chargement = false
  }
}

async function ecrireA(contact: ContactMessagerie) {
  try {
    const conversation = await appeler<ConversationResume>('/api/v1/messagerie/prives', {
      method: 'POST', body: { campagne: nouvelle.campagne, compte_id: contact.compte_id },
    })
    nouvelle.ouverte = false
    await chargerListe()
    await ouvrir(conversation.id)
  } catch (e) {
    nouvelle.erreur = messageApi(e)
  }
}

function nouveauJour(i: number): boolean {
  const messages = fil.value?.messages ?? []
  return i === 0 || messages[i]!.envoye_le.slice(0, 10) !== messages[i - 1]!.envoye_le.slice(0, 10)
}

function premierNonLu(i: number): boolean {
  const messages = fil.value?.messages ?? []
  const lu = fil.value?.lu_jusqu_a ?? 0
  const m = messages[i]!
  return !m.mien && m.numero > lu && (i === 0 || messages[i - 1]!.numero <= lu) && lu > 0
}

let releve: ReturnType<typeof setInterval> | null = null
let releveListe: ReturnType<typeof setInterval> | null = null
function visible() { return document.visibilityState === 'visible' }

quandPret(async () => {
  await chargerListe()
  const demande = typeof route.query.fil === 'string' ? route.query.fil : null
  if (demande) await ouvrir(demande)
  releve = setInterval(() => { if (visible() && ouvert.value && !envoi.value) void ouvrir(ouvert.value, { garder: true }) }, 8_000)
  releveListe = setInterval(() => { if (visible()) void chargerListe() }, 20_000)
}, [...ROLES])

onBeforeUnmount(() => {
  if (releve) clearInterval(releve)
  if (releveListe) clearInterval(releveListe)
})
</script>

<template>
  <section class="conteneur messagerie-page">
    <AccesRole :roles="[...ROLES]">
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div class="messagerie" :class="{ 'fil-ouvert': !!ouvert }">
        <!-- Colonne des fils -->
        <aside class="colonne-fils" aria-label="Conversations">
          <div class="tete-fils">
            <h1>Messages</h1>
            <button type="button" class="bouton bouton-secondaire petit" @click="demarrer">Nouveau message</button>
          </div>
          <form class="outils" role="search" @submit.prevent="chercher">
            <label class="visuellement-cache" for="recherche">Chercher dans mes messages</label>
            <input id="recherche" v-model="recherche" type="search" placeholder="Chercher un mot…" maxlength="80" @input="!recherche && (resultats = null)">
            <template v-if="parCampagne">
              <label class="visuellement-cache" for="filtre">Campagne</label>
              <select id="filtre" v-model="filtre">
                <option value="">Toutes les campagnes</option>
                <option v-for="c in liste?.campagnes" :key="c.reference" :value="c.reference">{{ c.nom }}</option>
              </select>
            </template>
          </form>

          <div v-if="resultats" class="resultats" aria-live="polite">
            <p class="aide">{{ resultats.length ? `${resultats.length} message${resultats.length > 1 ? 's' : ''} trouvé${resultats.length > 1 ? 's' : ''}` : 'Aucun message ne contient ce mot.' }}</p>
            <button v-for="r in resultats" :key="r.message_id" type="button" class="resultat" @click="ouvrirResultat(r)">
              <span class="ligne-1"><strong>{{ r.titre }}</strong><span class="quand">{{ heure(r.envoye_le) }}</span></span>
              <span class="ligne-2">{{ r.auteur }} : {{ r.extrait }}</span>
            </button>
          </div>

          <p v-if="liste && !conversations.length" class="aide vide">Aucune conversation pour le moment.</p>
          <ul v-else class="fils">
            <li v-for="c in conversations" :key="c.id">
              <button type="button" class="fil" :class="{ actif: c.id === ouvert, 'a-lire': c.non_lus && !c.muet }" :aria-current="c.id === ouvert ? 'true' : undefined" @click="ouvrir(c.id)">
                <span class="avatar" :class="c.nature" :style="c.couleur && c.nature === 'salon' ? { background: c.couleur } : undefined" aria-hidden="true">{{ icone(c) }}</span>
                <span class="corps-fil">
                  <span class="ligne-1">
                    <strong>{{ c.titre }}</strong>
                    <span class="quand">{{ heure(c.dernier_le) }}</span>
                  </span>
                  <span class="ligne-2">
                    <span class="extrait">
                      <template v-if="c.extrait"><template v-if="c.nature === 'salon' && c.dernier_auteur">{{ c.dernier_auteur }} : </template>{{ c.extrait }}</template>
                      <em v-else>Pas encore de message</em>
                    </span>
                    <span v-if="c.muet" class="sourdine" title="Alertes coupées" aria-label="Alertes coupées">🔕</span>
                    <span v-if="c.non_lus" class="compteur" :class="{ discret: c.muet }">{{ c.non_lus > 99 ? '99+' : c.non_lus }}</span>
                  </span>
                  <span v-if="parCampagne && !filtre" class="campagne-fil">{{ c.nom_campagne }}</span>
                </span>
              </button>
            </li>
          </ul>
          <p v-if="liste" class="aide note">{{ liste.avertissement }}</p>
        </aside>

        <!-- Fil ouvert -->
        <div class="colonne-fil">
          <div v-if="!ouvert" class="accueil-fil">
            <p class="grand" aria-hidden="true">💬</p>
            <p>Choisissez une conversation, ou écrivez un nouveau message.</p>
          </div>
          <template v-else>
            <header class="tete-fil">
              <button type="button" class="retour" aria-label="Revenir à la liste" @click="fermerFil">←</button>
              <div class="titre-fil">
                <h2>{{ fil?.conversation.titre ?? '…' }}</h2>
                <p v-if="fil" class="aide">
                  {{ fil.conversation.nom_campagne }}
                  <template v-if="fil.conversation.nature === 'salon'"> · {{ fil.participants }} personne{{ fil.participants > 1 ? 's' : '' }}</template>
                  <template v-if="fil.conversation.ecriture === 'coordination'"> · annonces de la coordination</template>
                </p>
              </div>
              <div v-if="fil" class="actions-fil">
                <button type="button" class="bouton bouton-discret petit" :aria-pressed="fil.conversation.muet" @click="regler({ muet: !fil.conversation.muet })">
                  {{ fil.conversation.muet ? '🔕 Alertes coupées' : '🔔 Alertes' }}
                </button>
                <button v-if="fil.peut_regler" type="button" class="bouton bouton-discret petit" @click="regler({ ecriture: fil.conversation.ecriture === 'tous' ? 'coordination' : 'tous' })">
                  {{ fil.conversation.ecriture === 'tous' ? 'Réserver à la coordination' : 'Ouvrir à tous' }}
                </button>
              </div>
            </header>

            <div v-if="fil?.epingles.length" class="epingles">
              <button v-for="m in fil.epingles" :key="m.id" type="button" class="epingle" @click="aller(m.id)">
                📌 <strong>{{ m.auteur }} :</strong> {{ m.texte.length > 140 ? m.texte.slice(0, 139) + '…' : m.texte }}
              </button>
            </div>

            <div ref="zone" class="zone-messages" aria-live="polite">
              <div v-if="erreurFil" class="alerte alerte-erreur" role="alert">{{ erreurFil }}</div>
              <p v-if="!fil && !erreurFil" class="aide">Chargement…</p>
              <template v-if="fil">
                <div v-if="fil.plus_anciens" class="plus-anciens">
                  <button type="button" class="bouton bouton-discret petit" :disabled="chargementAnciens" @click="plusAnciens">Messages plus anciens</button>
                </div>
                <p v-if="!fil.messages.length" class="aide vide">Aucun message ici pour l'instant. Écrivez le premier.</p>
                <template v-for="(m, i) in fil.messages" :key="m.id">
                  <p v-if="nouveauJour(i)" class="separateur"><span>{{ jourDe(m.envoye_le) }}</span></p>
                  <p v-if="premierNonLu(i)" class="separateur nouveaux"><span>Nouveaux messages</span></p>
                  <article :id="`message-${m.id}`" class="message" :class="{ mien: m.mien, important: m.important, retire: m.retire, surligne: surligne === m.id }">
                    <div class="bulle">
                      <p v-if="!m.mien && (fil.conversation.nature === 'salon' || m.retire)" class="auteur">
                        {{ m.auteur }}<span v-if="m.role" class="role" :class="{ coordination: m.coordination }">{{ m.role }}</span>
                      </p>
                      <p v-if="m.important && !m.retire" class="drapeau">⚠️ Important</p>
                      <button v-if="m.reponse_a" type="button" class="citation" @click="aller(m.reponse_a.id)">
                        <strong>{{ m.reponse_a.auteur }}</strong>
                        <span>{{ m.reponse_a.extrait }}</span>
                      </button>
                      <p v-if="m.retire" class="texte retrait"><em>{{ m.retrait }}</em></p>
                      <p v-else class="texte">{{ m.texte }}</p>
                      <p class="meta">
                        <span v-if="m.epingle" title="Épinglé">📌</span>
                        <time :datetime="m.envoye_le">{{ heure(m.envoye_le) }}</time>
                        <span v-if="m.lu_par !== undefined && !m.retire" class="lu">
                          <template v-if="fil.conversation.nature === 'prive'">{{ m.lu_par ? '✓✓ Lu' : '✓ Envoyé' }}</template>
                          <template v-else>✓ Lu par {{ m.lu_par }}</template>
                        </span>
                      </p>
                    </div>
                    <div v-if="!m.retire" class="actions-message">
                      <button v-if="fil.peut_ecrire" type="button" @click="repondre(m)">Répondre</button>
                      <button v-if="fil.peut_epingler" type="button" @click="epingler(m)">{{ m.epingle ? 'Détacher' : 'Épingler' }}</button>
                      <button v-if="m.peut_retirer" type="button" @click="demanderRetrait(m)">Retirer</button>
                    </div>
                  </article>
                </template>
              </template>
            </div>

            <form v-if="fil?.peut_ecrire" class="redaction" @submit.prevent="envoyer">
              <div v-if="reponse" class="en-reponse">
                <span>Réponse à <strong>{{ reponse.auteur }}</strong> : {{ reponse.texte.slice(0, 80) }}{{ reponse.texte.length > 80 ? '…' : '' }}</span>
                <button type="button" class="bouton bouton-discret petit" aria-label="Annuler la réponse" @click="reponse = null">✕</button>
              </div>
              <div class="ligne-saisie">
                <label class="visuellement-cache" for="saisie">Votre message</label>
                <textarea id="saisie" ref="saisie" v-model="texte" rows="2" :maxlength="MAX" placeholder="Écrire un message…" @keydown="touche" />
                <button type="submit" class="bouton" :disabled="envoi || !texte.trim()">Envoyer</button>
              </div>
              <div class="pied-saisie">
                <label v-if="fil.peut_marquer_important" class="case"><input v-model="important" type="checkbox"> Important (alerte marquée ⚠️)</label>
                <span class="aide">{{ texte.length }}/{{ MAX }} · {{ fil.avertissement }}</span>
              </div>
            </form>
            <p v-else-if="fil" class="alerte alerte-info ferme">{{ fil.refus_ecriture }}</p>
          </template>
        </div>
      </div>

      <!-- Nouveau message privé -->
      <div v-if="nouvelle.ouverte" class="voile" role="dialog" aria-modal="true" aria-labelledby="titre-nouveau" @click.self="nouvelle.ouverte = false">
        <div class="carte boite">
          <h2 id="titre-nouveau">Nouveau message privé</h2>
          <div v-if="nouvelle.erreur" class="alerte alerte-erreur" role="alert">{{ nouvelle.erreur }}</div>
          <div v-if="(liste?.campagnes.length ?? 0) > 1" class="champ">
            <label for="campagne-nouvelle">Campagne</label>
            <select id="campagne-nouvelle" v-model="nouvelle.campagne" @change="chargerContacts">
              <option v-for="c in liste?.campagnes" :key="c.reference" :value="c.reference">{{ c.nom }}</option>
            </select>
          </div>
          <p class="aide">{{ liste?.coordination ? 'Écrivez à une personne de l\'équipe, à un bénévole ou à un partenaire de la campagne.' : 'Écrivez en privé à la coordination de la campagne.' }}</p>
          <p v-if="nouvelle.chargement" class="aide">Chargement…</p>
          <p v-else-if="!nouvelle.contacts.length" class="aide">Personne à qui écrire dans cette campagne pour le moment.</p>
          <ul v-else class="contacts">
            <li v-for="c in nouvelle.contacts" :key="c.compte_id">
              <button type="button" class="contact" @click="ecrireA(c)">
                <span class="avatar prive" aria-hidden="true">{{ c.nom.charAt(0).toUpperCase() }}</span>
                <span><strong>{{ c.nom }}</strong><span class="aide"> · {{ c.role }}</span></span>
              </button>
            </li>
          </ul>
          <div class="boutons"><button type="button" class="bouton bouton-secondaire" @click="nouvelle.ouverte = false">Fermer</button></div>
        </div>
      </div>

      <!-- Retrait d'un message -->
      <div v-if="retrait.message" class="voile" role="dialog" aria-modal="true" aria-labelledby="titre-retrait" @click.self="retrait.message = null">
        <form class="carte boite" @submit.prevent="retirer">
          <h2 id="titre-retrait">Retirer ce message</h2>
          <p class="aide">Le texte disparaît pour tout le monde. Restent l'auteur, la date et le motif, notés au journal.</p>
          <div v-if="retrait.erreur" class="alerte alerte-erreur" role="alert">{{ retrait.erreur }}</div>
          <div class="champ">
            <label for="motif">Motif</label>
            <input id="motif" v-model="retrait.motif" required minlength="3" maxlength="200">
          </div>
          <div class="boutons">
            <button type="submit" class="bouton">Retirer</button>
            <button type="button" class="bouton bouton-secondaire" @click="retrait.message = null">Annuler</button>
          </div>
        </form>
      </div>
    </AccesRole>
  </section>
</template>

<style scoped>
.messagerie-page { max-width: 1180px; }
.messagerie {
  display: grid; grid-template-columns: minmax(280px, 360px) 1fr;
  height: calc(100vh - 150px); min-height: 520px;
  background: var(--surface); border: 1px solid var(--bordure); border-radius: var(--rayon); box-shadow: var(--ombre); overflow: hidden;
}
.colonne-fils { display: flex; flex-direction: column; min-width: 0; border-right: 1px solid var(--bordure); min-height: 0; background: var(--fond-doux); }
.tete-fils { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 14px 14px 6px; }
.tete-fils h1 { font-size: 1.35rem; margin: 0; }
.petit { padding: 6px 12px; font-size: 0.9rem; }
.outils { display: flex; flex-direction: column; gap: 6px; padding: 6px 14px 10px; }
.outils input, .outils select { width: 100%; padding: 8px 10px; border: 1px solid var(--bordure); border-radius: 10px; font: inherit; background: var(--surface); }
.fils { list-style: none; margin: 0; padding: 0 6px 6px; overflow-y: auto; flex: 1; }
.fil, .resultat, .contact {
  display: flex; gap: 10px; align-items: center; width: 100%; padding: 10px 8px; border: 0; border-radius: 10px;
  background: none; font: inherit; color: var(--texte); text-align: left; cursor: pointer;
}
.fil:hover, .resultat:hover, .contact:hover { background: var(--primaire-clair); }
.fil.actif { background: var(--surface); box-shadow: inset 3px 0 0 var(--primaire); }
.avatar {
  flex: none; width: 42px; height: 42px; border-radius: 50%; display: grid; place-items: center;
  background: var(--primaire); color: #fff; font-weight: 700; font-size: 1.05rem;
}
.avatar.prive { background: var(--or-du-mali, #c98a1b); border-radius: 50%; }
.corps-fil { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.ligne-1, .ligne-2 { display: flex; align-items: center; gap: 6px; min-width: 0; }
.ligne-1 strong { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ligne-2 { color: var(--texte-doux); font-size: 0.9rem; }
.extrait { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.a-lire .extrait { color: var(--texte); font-weight: 600; }
.quand { flex: none; font-size: 0.78rem; color: var(--texte-doux); }
.a-lire .quand { color: var(--primaire-fonce); font-weight: 700; }
.compteur { flex: none; min-width: 22px; height: 22px; padding: 0 6px; border-radius: 11px; background: var(--primaire); color: #fff; font-size: 0.75rem; font-weight: 700; line-height: 22px; text-align: center; }
.compteur.discret { background: var(--texte-doux); }
.campagne-fil { font-size: 0.75rem; color: var(--texte-doux); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.resultats { padding: 0 6px 8px; border-bottom: 1px solid var(--bordure); max-height: 45%; overflow-y: auto; }
.resultats .aide { padding: 0 8px; }
.resultat { flex-direction: column; align-items: stretch; gap: 2px; }
.vide { padding: 12px 16px; }
.note { padding: 8px 14px 12px; margin: 0; font-size: 0.78rem; border-top: 1px solid var(--bordure); }

.colonne-fil { display: flex; flex-direction: column; min-width: 0; min-height: 0; background: var(--fond); }
.accueil-fil { margin: auto; text-align: center; color: var(--texte-doux); padding: 24px; }
.accueil-fil .grand { font-size: 3rem; margin: 0; }
.tete-fil { display: flex; align-items: center; gap: 10px; padding: 10px 14px; border-bottom: 1px solid var(--bordure); background: var(--surface); }
.titre-fil { flex: 1; min-width: 0; }
.titre-fil h2 { font-size: 1.1rem; margin: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.titre-fil .aide { margin: 0; font-size: 0.82rem; }
.actions-fil { display: flex; gap: 4px; flex-wrap: wrap; justify-content: flex-end; }
.retour { display: none; border: 0; background: none; font-size: 1.4rem; padding: 4px 8px; cursor: pointer; color: var(--texte); }
.epingles { display: flex; flex-direction: column; gap: 2px; padding: 6px 14px; background: #fff8e6; border-bottom: 1px solid var(--bordure); }
.epingle { border: 0; background: none; text-align: left; font: inherit; font-size: 0.88rem; cursor: pointer; color: var(--texte); padding: 3px 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.zone-messages { flex: 1; overflow-y: auto; padding: 12px 14px 4px; display: flex; flex-direction: column; gap: 2px; }
.plus-anciens { text-align: center; margin-bottom: 8px; }
.separateur { display: flex; align-items: center; gap: 10px; margin: 12px 0 6px; color: var(--texte-doux); font-size: 0.8rem; }
.separateur::before, .separateur::after { content: ''; flex: 1; height: 1px; background: var(--bordure); }
.separateur.nouveaux { color: var(--accent-texte); font-weight: 700; }
.separateur.nouveaux::before, .separateur.nouveaux::after { background: var(--accent); }

.message { display: flex; flex-direction: column; align-items: flex-start; margin: 3px 0; max-width: 100%; }
.message.mien { align-items: flex-end; }
.bulle {
  max-width: min(78%, 620px); padding: 8px 12px 6px; border-radius: 14px 14px 14px 4px;
  background: var(--surface); border: 1px solid var(--bordure); box-shadow: 0 1px 1px rgba(0, 0, 0, 0.03);
  transition: box-shadow 0.3s;
}
.mien .bulle { background: var(--primaire-clair); border-color: #c5e6d4; border-radius: 14px 14px 4px 14px; }
.important .bulle { border-left: 4px solid var(--accent); }
.retire .bulle { background: var(--fond-doux); }
.surligne .bulle { box-shadow: 0 0 0 3px var(--or-du-mali, #c98a1b); }
.auteur { margin: 0 0 2px; font-weight: 700; font-size: 0.85rem; color: var(--primaire-fonce); }
.role { margin-left: 6px; font-weight: 500; font-size: 0.72rem; color: var(--texte-doux); }
.role.coordination { color: var(--accent-texte); }
.drapeau { margin: 0 0 2px; font-size: 0.78rem; font-weight: 700; color: var(--accent-texte); }
.citation {
  display: flex; flex-direction: column; width: 100%; margin: 2px 0 4px; padding: 4px 8px; border: 0; border-left: 3px solid var(--primaire);
  background: rgba(0, 0, 0, 0.04); border-radius: 6px; text-align: left; font: inherit; font-size: 0.82rem; cursor: pointer; color: var(--texte);
}
.citation span { color: var(--texte-doux); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.texte { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.4; }
.retrait { color: var(--texte-doux); font-size: 0.9rem; }
.meta { display: flex; justify-content: flex-end; gap: 8px; margin: 2px 0 0; font-size: 0.72rem; color: var(--texte-doux); }
.lu { color: var(--primaire-fonce); }
.actions-message { display: flex; gap: 2px; opacity: 0; transition: opacity 0.15s; }
.message:hover .actions-message, .message:focus-within .actions-message { opacity: 1; }
.actions-message button { border: 0; background: none; font: inherit; font-size: 0.76rem; color: var(--texte-doux); padding: 2px 6px; cursor: pointer; border-radius: 6px; }
.actions-message button:hover { background: var(--primaire-clair); color: var(--primaire-fonce); }
@media (hover: none) { .actions-message { opacity: 1; } }

.redaction { border-top: 1px solid var(--bordure); padding: 8px 14px 10px; background: var(--surface); }
.en-reponse { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 4px 8px; margin-bottom: 6px; border-left: 3px solid var(--primaire); background: var(--fond-doux); border-radius: 6px; font-size: 0.85rem; }
.ligne-saisie { display: flex; gap: 8px; align-items: flex-end; }
.ligne-saisie textarea { flex: 1; resize: vertical; min-height: 44px; max-height: 200px; padding: 10px 12px; border: 1px solid var(--bordure); border-radius: 12px; font: inherit; }
.pied-saisie { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 4px 12px; margin-top: 4px; font-size: 0.78rem; }
.case { display: inline-flex; align-items: center; gap: 6px; font-weight: 600; }
.ferme { margin: 10px 14px; }

.voile { position: fixed; inset: 0; z-index: 50; background: rgba(21, 36, 29, 0.45); display: grid; place-items: center; padding: 16px; }
.boite { width: min(480px, 100%); padding: 20px; max-height: 85vh; overflow-y: auto; }
.boite h2 { margin-top: 0; font-size: 1.2rem; }
.contacts { list-style: none; margin: 8px 0; padding: 0; }
.boutons { display: flex; gap: 8px; justify-content: flex-end; margin-top: 10px; }

/* Téléphone : une colonne à la fois, la liste ou le fil ouvert. */
@media (max-width: 759px) {
  .messagerie { grid-template-columns: minmax(0, 1fr); height: calc(100vh - 190px); border-radius: 0; margin-inline: -16px; border-inline: 0; }
  .colonne-fils { border-right: 0; }
  .colonne-fil { display: none; }
  .fil-ouvert .colonne-fils { display: none; }
  .fil-ouvert .colonne-fil { display: flex; }
  .retour { display: block; }
  .bulle { max-width: 88%; }
  .actions-fil .bouton-discret { font-size: 0.8rem; padding: 4px 6px; }
}
</style>
