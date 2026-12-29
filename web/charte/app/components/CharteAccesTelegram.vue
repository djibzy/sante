<script setup lang="ts">
// Inscription et mot de passe oublié par Telegram : le numéro, le code donné par le bot, puis le mot
// de passe. Le formulaire habituel (emplacement par défaut) reste dessous pour qui n'a pas Telegram ;
// il s'efface dès que la personne a commencé ici. Sans bot réglé, il est seul.
const props = defineProps<{
  /** « Mot de passe oublié » : les mots changent, le parcours est le même. */
  oublie?: boolean
  /** Dans une mini-app : les données signées par Telegram, et l'espace où revenir. */
  initData?: string
  espace?: 'boutique' | 'marche' | 'formation'
}>()
const emit = defineEmits<{ pret: [] }>()
const { demande, garder, retrouver, disponible, demander, verifierCode, choisirMotDePasse } = useAccesTelegram()

const possible = ref(false)
const etape = ref<'choix' | 'numero' | 'code' | 'mot-de-passe'>('choix')
const telephone = ref('')
const code = ref('')
const compte = ref<CodeVerifie | null>(null)
const nom = ref('')
const motDePasse = ref('')
const confirmation = ref('')
const accord = ref(false)
const secondFacteur = ref('')
const secondDemande = ref(false)
const erreur = ref('')
const envoi = ref(false)

onMounted(async () => {
  retrouver()
  if (demande.value) etape.value = 'code'
  possible.value = !!demande.value || await disponible()
})

async function montrer(suivante: typeof etape.value, champ?: string) {
  etape.value = suivante
  await nextTick()
  if (champ) document.getElementById(champ)?.focus()
}

async function agir(action: () => Promise<void>) {
  erreur.value = ''
  envoi.value = true
  try {
    await action()
  } catch (e) {
    const attendu = secondFacteurAttendu(e)
    if (attendu) {
      secondDemande.value = true
      secondFacteur.value = ''
      await nextTick()
      document.getElementById('second-facteur')?.focus()
    }
    // La demande ne vaut plus : on repart du numéro, le message dit pourquoi.
    if ((e as { status?: number }).status === 410) recommencer()
    if (attendu !== 'requis') erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}

const envoyerNumero = () => agir(async () => {
  await demander(telephone.value, props.initData, props.espace)
  code.value = ''
  await montrer('code')
})

const envoyerCode = () => agir(async () => {
  compte.value = await verifierCode(code.value.trim())
  await montrer('mot-de-passe', compte.value.nouveau ? 'tg-nom' : 'tg-mot-de-passe')
})

const terminer = () => agir(async () => {
  if (motDePasse.value !== confirmation.value) {
    erreur.value = 'Les deux mots de passe ne sont pas identiques.'
    return
  }
  await choisirMotDePasse(code.value.trim(), {
    mot_de_passe: motDePasse.value,
    ...(compte.value?.nouveau ? { nom: nom.value, accepte_conditions: accord.value } : {}),
    ...(secondDemande.value && secondFacteur.value.trim() ? { second_facteur: secondFacteur.value.trim() } : {}),
  })
  emit('pret')
})

function recommencer() {
  telephone.value ||= demande.value?.telephone ?? ''
  garder(null)
  code.value = ''
  compte.value = null
  secondDemande.value = false
  void montrer('numero', 'tg-telephone')
}

function abandonner() {
  garder(null)
  erreur.value = ''
  etape.value = 'choix'
}
</script>

<template>
  <div class="acces">
    <div v-if="possible" class="telegram">
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>

      <template v-if="etape === 'choix'">
        <button type="button" class="bouton bouton-large" @click="montrer('numero', 'tg-telephone')">
          {{ oublie ? 'Utiliser Telegram' : 'Continuer avec Telegram' }}
        </button>
        <p class="aide">Votre code arrive gratuitement dans Telegram.</p>
        <p class="ou"><span>ou, sans Telegram</span></p>
      </template>

      <form v-else-if="etape === 'numero'" @submit.prevent="envoyerNumero">
        <div class="champ">
          <label for="tg-telephone">Votre numéro Telegram</label>
          <input id="tg-telephone" v-model="telephone" type="tel" inputmode="tel" autocomplete="tel" placeholder="76 12 34 56" required>
          <span class="aide">Celui de votre compte Telegram. Hors du Mali, ajoutez l'indicatif (+226…).</span>
        </div>
        <button type="submit" class="bouton bouton-large" :disabled="envoi">Recevoir mon code Telegram</button>
        <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="abandonner">Sans Telegram</button>
      </form>

      <form v-else-if="etape === 'code' && demande" @submit.prevent="envoyerCode">
        <p v-if="initData" class="consigne">
          Le bot vous a écrit dans la conversation. Fermez cette fenêtre, appuyez sur
          <strong>Partager mon numéro</strong> s'il vous le demande, puis sur <strong>Écrire mon code</strong> pour revenir ici.
        </p>
        <ol v-else class="etapes">
          <li>
            <a class="bouton" :href="demande.lien" target="_blank" rel="noopener">Ouvrir Telegram</a>
            <span class="aide">Déjà relié à @{{ demande.bot }} ? Le code y est déjà.</span>
          </li>
          <li>Appuyez sur <strong>Démarrer</strong>, puis sur <strong>Partager mon numéro</strong>.</li>
          <li>Revenez ici avec le code.</li>
        </ol>
        <div class="champ">
          <label for="tg-code">Code reçu dans Telegram</label>
          <input
            id="tg-code" v-model="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}"
            maxlength="6" placeholder="6 chiffres" required
          >
          <span class="aide">Pour le {{ demande.telephone }}. Il vaut {{ demande.minutes }} minutes.</span>
        </div>
        <button type="submit" class="bouton bouton-large" :disabled="envoi">Vérifier le code</button>
        <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="recommencer">Changer de numéro ou de code</button>
      </form>

      <form v-else-if="etape === 'mot-de-passe' && compte" @submit.prevent="terminer">
        <p v-if="!compte.nouveau" class="alerte alerte-info" role="status">
          Ce numéro a déjà un compte, au nom de {{ compte.nom }}. Choisissez son nouveau mot de passe.
        </p>
        <div v-if="compte.nouveau" class="champ">
          <label for="tg-nom">Prénom et nom</label>
          <input id="tg-nom" v-model="nom" autocomplete="name" required minlength="2" maxlength="120">
          <slot name="aide-nom" />
        </div>
        <div class="champ">
          <label for="tg-mot-de-passe">{{ compte.nouveau ? 'Mot de passe' : 'Nouveau mot de passe' }}</label>
          <input
            id="tg-mot-de-passe" v-model="motDePasse" type="password" autocomplete="new-password"
            :minlength="compte.longueur_min" maxlength="128" required
          >
          <span class="aide">{{ compte.longueur_min }} caractères au moins.</span>
        </div>
        <div class="champ">
          <label for="tg-confirmation">Confirmer le mot de passe</label>
          <input id="tg-confirmation" v-model="confirmation" type="password" autocomplete="new-password" maxlength="128" required>
        </div>
        <CharteChampSecondFacteur
          v-if="secondDemande" v-model="secondFacteur"
          aide="Votre compte est protégé par un second code : il est demandé en plus du code reçu."
        />
        <label v-if="compte.nouveau" class="accord">
          <input v-model="accord" type="checkbox" required>
          <span><slot name="conditions">J'accepte les conditions d'utilisation du compte Yasal.</slot></span>
        </label>
        <button type="submit" class="bouton bouton-large" :disabled="envoi">
          {{ compte.nouveau ? 'Créer mon compte' : 'Enregistrer et me connecter' }}
        </button>
      </form>
    </div>
    <div v-if="etape === 'choix'"><slot /></div>
  </div>
</template>

<style scoped>
.telegram { display: grid; gap: 8px; }
.telegram p { margin: 0; }
.telegram form { display: grid; gap: 4px; }
.telegram .bouton-discret { justify-self: center; margin-top: 8px; }
.telegram .aide { text-align: center; }
.champ .aide, .etapes .aide { text-align: left; }
.etapes { margin: 0 0 12px; padding-left: 1.3em; display: grid; gap: 10px; }
.etapes .aide { display: block; margin-top: 4px; }
.telegram .consigne { margin-bottom: 12px; }
.ou { display: flex; align-items: center; gap: 12px; color: var(--texte-doux, inherit); }
.telegram .ou { margin: 8px 0 14px; }
.ou::before, .ou::after { content: ''; flex: 1; border-top: 1px solid currentcolor; opacity: 0.25; }
.accord { display: flex; gap: 10px; align-items: flex-start; margin: 4px 0 18px; font-size: 0.95rem; }
.accord input { margin-top: 4px; width: 18px; height: 18px; flex: none; }
</style>
