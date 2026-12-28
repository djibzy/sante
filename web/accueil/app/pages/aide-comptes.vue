<script setup lang="ts">
// L'équipe aide une personne bloquée : mot de passe oublié sans SMS, second code perdu, numéro changé.
// Réservé au rôle « comptes:aide », avec le second code ; chaque geste est tracé (services/comptes,
// routes/aide.py).
useSeoMeta({ title: 'Aider une personne, Yasal Santé', robots: 'noindex' })
interface Fiche {
  id: string
  nom: string
  telephone: string
  cree_le: string
  derniere_connexion: string | null
  bloque_jusqua: string | null
  second_code: boolean
  telegram: boolean
  numero_confirme: boolean
  equipe: boolean
  modifiable: boolean
}
interface Geste { le: string, par: string, action: string, pour: string, reconnu: string }
type Action = 'code-de-secours' | 'retrait-second-code' | 'deblocage' | 'numero'

const { utilisateur, attendre, connexion, aLeRole } = useSession()
const { appeler } = useApi(useRuntimeConfig().public.apiComptes)
const secondCodeExige = useSecondCodeExige()
const pret = ref(false)
const permis = computed(() => aLeRole('comptes:aide'))
const administrateur = computed(() => utilisateur.value?.roles.includes('admin'))
const RECONNU = { rappel: 'Je l\'ai rappelée à son numéro', en_personne: 'Elle est devant moi', connaissance: 'Je la connais et j\'ai reconnu sa voix' }
const FAITS: Record<string, string> = {
  compte_ouvert: 'a ouvert la fiche', code_de_secours: 'a donné un code de secours', second_code_retire: 'a retiré le second code',
  debloque: 'a débloqué le compte', numero_change: 'a changé le numéro',
}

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

const acces = reactive({ telephone: '', motDePasse: '', code: '', codeDemande: false })
const seConnecter = () => agir(async () => {
  try {
    await connexion(acces.telephone, acces.motDePasse, acces.codeDemande ? acces.code : undefined)
  } catch (e) {
    if (secondFacteurAttendu(e)) acces.codeDemande = true
    if (secondFacteurAttendu(e) !== 'requis') throw e
    return
  }
  acces.motDePasse = acces.code = ''
})

const numero = ref('')
const fiche = ref<Fiche>()
const reconnu = ref('')
const nouveauNumero = ref('')
const secours = ref<{ code: string, minutes: number }>()
const chercher = () => agir(async () => {
  fiche.value = secours.value = undefined
  reconnu.value = nouveauNumero.value = ''
  fiche.value = await appeler<Fiche>('/api/v1/aide-comptes/recherche', { method: 'POST', body: { telephone: numero.value } })
})
const faire = (action: Action) => agir(async () => {
  const chemin = `/api/v1/aide-comptes/${fiche.value!.id}/${action}`
  const body = { reconnu: reconnu.value, ...(action === 'numero' ? { telephone: nouveauNumero.value } : {}) }
  secours.value = undefined
  if (action === 'code-de-secours') {
    secours.value = await appeler<{ code: string, minutes: number }>(chemin, { method: 'POST', body })
    return
  }
  fiche.value = await appeler<Fiche>(chemin, { method: 'POST', body })
  nouveauNumero.value = ''
  message.value = {
    'retrait-second-code': 'Second code retiré. La personne se connecte avec son mot de passe seul, puis en active un nouveau.',
    'deblocage': 'Compte débloqué. La personne peut réessayer tout de suite.',
    'numero': 'Numéro changé, ses appareils sont déconnectés. Donnez-lui un code de secours si elle a aussi oublié son mot de passe.',
  }[action]
})

const gestes = ref<Geste[]>()
const lireGestes = () => agir(async () => { gestes.value = await appeler<Geste[]>('/api/v1/aide-comptes/journal') })
const quand = (iso: string) => new Date(iso).toLocaleString('fr-FR', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit', timeZone: 'Africa/Bamako' })

onMounted(async () => {
  await attendre()
  pret.value = true
})
</script>

<template>
  <div class="page">
    <CharteBandeauEssai />
    <EnTete />
    <main class="conteneur ecran">
      <p v-if="!pret" role="status">Chargement…</p>
      <CharteSecondCodeExige v-else-if="permis && (secondCodeExige || !utilisateur?.second_facteur_actif)" />
      <template v-else-if="permis">
        <h1>Aider une personne</h1>
        <p class="intro">Vérifiez toujours qui vous parle : rappelez au numéro du compte, ne vous fiez pas à celui qui s'affiche.</p>
        <form class="carte bloc" @submit.prevent="chercher">
          <div class="champ"><label for="numero">Numéro du compte</label><input id="numero" v-model="numero" type="tel" inputmode="tel" placeholder="76 12 34 56" autocomplete="off" required></div>
          <button type="submit" class="bouton" :disabled="attente">Chercher</button>
        </form>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

        <section v-if="fiche" class="carte bloc" aria-labelledby="nom-fiche">
          <h2 id="nom-fiche">{{ fiche.nom }}</h2>
          <p>{{ formaterTelephone(fiche.telephone) }}, numéro {{ fiche.numero_confirme ? 'confirmé' : 'pas confirmé' }}</p>
          <ul>
            <li>Dernière connexion : {{ fiche.derniere_connexion ? quand(fiche.derniere_connexion) : 'jamais' }}</li>
            <li>Second code : {{ fiche.second_code ? 'actif' : 'non' }}</li>
            <li>Telegram : {{ fiche.telegram ? 'relié, ses codes y arrivent' : 'pas relié' }}</li>
            <li v-if="fiche.bloque_jusqua"><strong>Bloqué après trop d'essais, jusqu'au {{ quand(fiche.bloque_jusqua) }}</strong></li>
          </ul>
          <p v-if="!fiche.modifiable" class="alerte alerte-info">{{ fiche.id === utilisateur?.id ? 'C\'est votre compte : réglez-le dans « Mon compte ».' : 'Compte de l\'équipe : seul l\'administrateur peut l\'aider.' }}</p>
          <template v-else>
            <fieldset>
              <legend>Comment l'avez-vous reconnue ?</legend>
              <label v-for="(nom, cle) in RECONNU" :key="cle" class="choix"><input v-model="reconnu" type="radio" name="reconnu" :value="cle"> {{ nom }}</label>
            </fieldset>
            <div class="gestes">
              <button type="button" class="bouton" :disabled="attente || !reconnu" @click="faire('code-de-secours')">Donner un code de secours</button>
              <button v-if="fiche.bloque_jusqua" type="button" class="bouton" :disabled="attente || !reconnu" @click="faire('deblocage')">Débloquer le compte</button>
              <button v-if="fiche.second_code" type="button" class="bouton bouton-secondaire" :disabled="attente || !reconnu" @click="faire('retrait-second-code')">Retirer le second code</button>
            </div>
            <div v-if="secours" class="secours" role="status">
              <p>Lisez ce code à la personne :</p>
              <p class="code">{{ secours.code.slice(0, 3) }} {{ secours.code.slice(3) }}</p>
              <p>Valable {{ secours.minutes }} minutes, une seule fois. Elle le saisit sur « Mot de passe oublié », puis « J'ai déjà un code ».<template v-if="fiche.second_code"> Son second code lui sera aussi demandé.</template></p>
            </div>
            <form class="changer" @submit.prevent="faire('numero')">
              <div class="champ"><label for="nouveau">Elle a changé de numéro : le nouveau</label><input id="nouveau" v-model="nouveauNumero" type="tel" inputmode="tel" autocomplete="off" required></div>
              <button type="submit" class="bouton bouton-secondaire" :disabled="attente || !reconnu">Changer son numéro</button>
            </form>
          </template>
        </section>

        <details v-if="administrateur" @toggle="($event.target as HTMLDetailsElement).open && lireGestes()">
          <summary>Ce que l'équipe a fait</summary>
          <p v-if="gestes && !gestes.length">Rien encore.</p>
          <ul v-else>
            <li v-for="(g, i) in gestes" :key="i">{{ quand(g.le) }} : <strong>{{ g.par }}</strong> {{ FAITS[g.action] ?? g.action }} de {{ g.pour }}</li>
          </ul>
        </details>
      </template>

      <section v-else class="carte bloc">
        <h1>Aider une personne</h1>
        <p v-if="utilisateur">Ce compte n'a pas accès à cet écran.</p>
        <form v-else @submit.prevent="seConnecter">
          <p>Réservé à l'équipe. Connectez-vous pour continuer.</p>
          <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
          <div class="champ"><label for="telephone">Votre numéro de téléphone</label><input id="telephone" v-model="acces.telephone" type="tel" inputmode="tel" autocomplete="tel" required></div>
          <div class="champ"><label for="mot-de-passe">Votre mot de passe</label><input id="mot-de-passe" v-model="acces.motDePasse" type="password" autocomplete="current-password" required></div>
          <CharteChampSecondFacteur v-if="acces.codeDemande" v-model="acces.code" />
          <button type="submit" class="bouton" :disabled="attente">Se connecter</button>
        </form>
      </section>
    </main>
    <PiedAccueil />
  </div>
</template>

<style scoped>
.page { min-height: 100vh; display: flex; flex-direction: column; }
main { flex: 1; }
.ecran { max-width: 720px; padding-block: 28px 64px; }
h1 { font-size: 1.9rem; }
h2 { font-size: 1.5rem; }
.intro { margin: 10px 0 20px; }
.bloc { display: grid; gap: 14px; margin-bottom: 18px; padding: 20px; background: #fff; }
.bloc .champ { margin: 0; }
.bloc .bouton { justify-self: start; }
form { display: grid; gap: 14px; }
ul { margin: 0; padding-left: 1.2em; }
fieldset { margin: 0; padding: 0; border: 0; }
legend { padding: 0; font-weight: 700; }
.choix { display: flex; align-items: center; gap: 10px; min-height: 44px; }
.choix input { width: 22px; height: 22px; accent-color: var(--primaire); }
.gestes { display: flex; flex-wrap: wrap; gap: 10px; }
.secours { padding: 16px; border-radius: var(--rayon); background: var(--primaire-clair); }
.code { font-family: var(--police-titres); font-size: 2.6rem; letter-spacing: 0.06em; }
.changer { padding-top: 16px; border-top: 1px solid var(--bordure); }
summary { padding: 10px 0; font-weight: 650; cursor: pointer; }
.alerte-info { background: var(--sable); color: var(--texte); }
</style>
