<script setup lang="ts">
import type { Demande, MaDemande } from '~/types/campagnes'

// Demander son espace, une question par page : toucher une réponse avance, la flèche (ou le
// retour du navigateur) recule, et ce qui est écrit reste. Les cases d'accord sont décochées au
// départ, et rien n'est accordé avant la décision de la direction. Le numéro est celui du compte.
useSeoMeta({ title: 'Ma demande d\'espace', robots: 'noindex' })
const route = useRoute()
const { appeler } = useApiCampagnes()
const { referentiel, chargerReferentiel } = useReferentiel()
const { moi, pret, charger, utilisateur } = useMoi()
const etat = ref<MaDemande | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const corrige = ref(false)
const retrait = ref(false)
const formulaire = reactive({
  type: 'benevole' as Demande['type'], nom: '', prenom: '', famille: '', localite: '', campagne: '',
  disponibilites: [] as string[], accord: false, majeur: false, charte: false,
})

const demande = computed(() => etat.value?.demande ?? null)
const afficheFormulaire = computed(() => !!etat.value?.peut_demander && (!demande.value || corrige.value))
const benevole = computed(() => formulaire.type === 'benevole')
const disponibilites = computed(() => (referentiel.value?.disponibilites ?? []).filter(d => d.cle !== 'indisponible'))

type Etape = 'profil' | 'campagne' | 'identite' | 'disponibilites' | 'charte' | 'accord'
const TITRES: Record<Etape, string> = {
  profil: 'Comment voulez-vous participer ?', campagne: 'Quelle campagne ?', identite: 'Qui êtes-vous ?',
  disponibilites: 'Quand êtes-vous disponible ?', charte: 'La charte du bénévole', accord: 'Votre accord',
}
const routeur = useRouter()
const etapes = computed<Etape[]>(() => [
  'profil',
  ...(etat.value?.campagnes_ouvertes.length ? ['campagne' as const] : []),
  'identite',
  ...(benevole.value ? ['disponibilites' as const, 'charte' as const] : []),
  'accord',
])
// L'étape est dans l'adresse, pour que le retour du téléphone recule d'une page. Une adresse
// ouverte au milieu, sans les réponses d'avant, repart du début (`debuter`).
const etape = computed<Etape>(() => etapes.value.find(e => e === route.query.etape) ?? 'profil')
const rang = computed(() => etapes.value.indexOf(etape.value))
const titre = ref<HTMLElement | null>(null)
const vers = (e: Etape) => ({ path: '/demande', query: { ...route.query, etape: e } })
const suivant = () => routeur.push(vers(etapes.value[rang.value + 1] ?? 'accord'))
const precedent = () => routeur.push(vers(etapes.value[rang.value - 1] ?? 'profil'))
function debuter() {
  // Venu d'un bouton « Devenir bénévole » : la première question a déjà sa réponse.
  const connu = !demande.value && PROFILS.some(p => p.cle === route.query.profil)
  return routeur.replace(vers(connu ? etapes.value[1]! : 'profil'))
}
function choisir(profil: Demande['type']) {
  formulaire.type = profil
  void suivant()
}
function prendre(reference: string) {
  formulaire.campagne = reference
  void suivant()
}
function corriger() {
  corrige.value = true
  message.value = ''
  void debuter()
}
watch(etape, async () => {
  if (!afficheFormulaire.value) return
  erreur.value = ''
  await nextTick()
  window.scrollTo({ top: 0 })
  titre.value?.focus({ preventScroll: true })
})

async function lire() {
  await charger()
  if (!utilisateur.value) return
  try {
    await chargerReferentiel()
    etat.value = await appeler<MaDemande>('/api/v1/demande')
    const d = etat.value.demande
    const [prenom = '', ...reste] = (utilisateur.value.nom ?? '').split(' ')
    const invitation = String(route.query.campagne ?? '').toUpperCase()
    const ouvertes = etat.value.campagnes_ouvertes
    Object.assign(formulaire, {
      type: d?.type ?? PROFILS.find(p => p.cle === route.query.profil)?.cle ?? 'benevole',
      nom: d?.nom ?? utilisateur.value.nom ?? '',
      prenom: d?.fiche?.prenom ?? prenom,
      famille: d?.fiche?.nom ?? reste.join(' '),
      localite: d?.fiche?.zone ?? d?.localite ?? '',
      // Le lien d'invitation nomme la campagne ; sinon, la seule qui recrute est proposée.
      campagne: d?.campagne?.reference
        ?? (ouvertes.some(c => c.reference === invitation) ? invitation : ouvertes.length === 1 ? ouvertes[0]!.reference : ''),
      disponibilites: [...(d?.fiche?.disponibilites ?? [])],
      accord: false, majeur: false, charte: false,
    })
    if (afficheFormulaire.value) await debuter()
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function envoyer() {
  if (!etat.value) return
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const commun = {
      type: formulaire.type, localite: formulaire.localite, accord: formulaire.accord,
      notice_version: etat.value.notice.version, notice_empreinte: etat.value.notice.empreinte,
      ...(formulaire.campagne ? { campagne: formulaire.campagne } : {}),
      ...(demande.value ? { revision_attendue: demande.value.revision } : {}),
    }
    const propre = benevole.value
      ? {
          nom: `${formulaire.prenom} ${formulaire.famille}`.trim(),
          fiche: {
            prenom: formulaire.prenom, nom: formulaire.famille, zone: formulaire.localite,
            disponibilites: formulaire.disponibilites,
          },
          majeur: formulaire.majeur,
          charte_version: etat.value.charte.version, charte_empreinte: etat.value.charte.empreinte,
        }
      : { nom: formulaire.nom }
    await appeler<Demande>('/api/v1/demande', { method: 'POST', body: { ...commun, ...propre } })
    corrige.value = false
    message.value = 'Votre demande est envoyée. La direction de la campagne y répondra.'
    await charger(true)
    await lire()
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) await lire()
  } finally {
    envoi.value = false
  }
}

async function retirer() {
  erreur.value = message.value = ''
  try {
    await appeler('/api/v1/demande/retrait', { method: 'POST' })
    retrait.value = false
    message.value = 'Votre demande est retirée et effacée.'
    await charger(true)
    await lire()
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

onMounted(lire)
</script>

<template>
  <section class="conteneur etroit">
    <h1>Ma demande d'espace</h1>
    <p v-if="!pret" class="aide" role="status">Chargement…</p>
    <div v-else-if="!utilisateur" class="carte fiche">
      <p>Il faut d'abord un compte Yasal.</p>
      <div class="boutons">
        <NuxtLink :to="{ path: '/inscription', query: { retour: route.fullPath } }" class="bouton">Créer un compte</NuxtLink>
        <NuxtLink :to="{ path: '/connexion', query: { retour: route.fullPath } }" class="bouton bouton-secondaire">Se connecter</NuxtLink>
      </div>
    </div>
    <template v-else>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <div v-if="moi?.role" class="carte fiche">
        <h2>Votre espace est ouvert</h2>
        <p>Rôle : {{ moi.libelle_role }}.</p>
        <div class="boutons"><NuxtLink to="/" class="bouton">Aller à mon espace</NuxtLink></div>
      </div>

      <!-- Sans espace : l'état de ma demande. Avec un espace : une ancienne demande restée
           sans réponse (le compte a reçu son rôle autrement) peut encore être retirée. -->
      <div v-if="demande && !corrige && (!moi?.role || demande.statut !== 'approuvee')" class="carte fiche">
        <header class="etat">
          <h2>{{ demande.libelle_type }}</h2>
          <span class="pastille" :class="{ 'pastille-attente': demande.statut === 'en_attente', 'pastille-danger': demande.statut === 'refusee', 'pastille-succes': demande.statut === 'approuvee' }">{{ demande.libelle_statut }}</span>
        </header>
        <p>
          {{ demande.nom }}<template v-if="demande.localite"> · {{ demande.localite }}</template>
          <template v-if="demande.campagne"> · {{ demande.campagne.nom }}</template>
        </p>
        <p class="aide">
          Envoyée le {{ formaterDateHeure(demande.modifiee_le) }}.
          Notice lue : version {{ demande.accord.notice_version }}<template v-if="demande.charte_version"> ; charte : version {{ demande.charte_version }}</template>.
        </p>
        <p v-if="demande.statut === 'en_attente' && !moi?.role">
          La direction l'examine et peut vous appeler. La réponse s'affichera ici.
        </p>
        <p v-else-if="demande.statut === 'en_attente'">Votre espace est ouvert : vous pouvez la retirer.</p>
        <p v-if="demande.statut === 'refusee'">
          Votre demande n'a pas été acceptée<template v-if="demande.note_decision"> : « {{ demande.note_decision }} »</template>.
        </p>
        <p v-if="etat?.motif && !moi?.role" class="aide">{{ etat.motif }}</p>
        <div v-if="demande.statut !== 'approuvee'" class="boutons">
          <button v-if="etat?.peut_demander && !moi?.role" type="button" class="bouton bouton-secondaire" @click="corriger">Corriger et renvoyer</button>
          <button v-if="!retrait" type="button" class="bouton bouton-discret" @click="retrait = true">Retirer ma demande</button>
          <template v-else>
            <span>Effacer votre demande ?</span>
            <button type="button" class="bouton bouton-danger bouton-petit" @click="retirer">Oui, la retirer</button>
            <button type="button" class="bouton bouton-discret" @click="retrait = false">Non</button>
          </template>
        </div>
      </div>
      <p v-else-if="etat && !etat.peut_demander && !moi?.role" class="alerte alerte-info" role="note">{{ etat.motif }}</p>

      <template v-if="etat && afficheFormulaire">
        <div class="etapes">
          <button v-if="rang > 0" type="button" class="retour" aria-label="Étape précédente" @click="precedent">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7" /></svg>
          </button>
          <progress :value="rang + 1" :max="etapes.length" aria-hidden="true" />
          <span class="aide">{{ rang + 1 }} sur {{ etapes.length }}</span>
        </div>
        <h2 ref="titre" tabindex="-1" class="question">{{ TITRES[etape] }}</h2>

        <div v-if="etape === 'profil'" class="profils">
          <button v-for="p in PROFILS" :key="p.cle" type="button" class="carte profil" @click="choisir(p.cle)">
            <ImageScene :scene="p.scene" />
            <span class="textes">
              <strong>{{ p.nom }}</strong>
              <span class="aide">{{ p.aide }}</span>
            </span>
          </button>
          <button v-if="corrige" type="button" class="bouton bouton-discret" @click="corrige = false">Annuler</button>
        </div>

        <!-- Une campagne se touche, comme le profil : la page suivante s'ouvre aussitôt. -->
        <div v-else-if="etape === 'campagne'" class="profils campagnes">
          <button
            v-for="c in etat.campagnes_ouvertes" :key="c.reference" type="button" class="carte une-campagne"
            :class="{ choisie: formulaire.campagne === c.reference }" :aria-pressed="formulaire.campagne === c.reference" @click="prendre(c.reference)"
          >
            <LogoCampagne :reference="c.reference" :nom="c.nom" :identite="c.identite" :taille="44" />
            <span class="textes">
              <strong>{{ c.nom }}</strong>
              <span class="aide">{{ [c.commune, periode(c.debut_le, c.fin_le)].filter(Boolean).join(' · ') }}</span>
            </span>
          </button>
          <button type="button" class="carte une-campagne" @click="prendre('')">Je ne sais pas encore</button>
        </div>

        <form v-else class="carte fiche" @submit.prevent="etape === 'accord' ? envoyer() : suivant()">
          <template v-if="etape === 'identite'">
            <div v-if="benevole" class="grille-champs">
              <div class="champ">
                <label for="prenom">Prénom</label>
                <input id="prenom" v-model="formulaire.prenom" required maxlength="80" autocomplete="given-name" placeholder="Awa">
              </div>
              <div class="champ">
                <label for="famille">Nom</label>
                <input id="famille" v-model="formulaire.famille" required maxlength="80" autocomplete="family-name" placeholder="Traoré">
              </div>
            </div>
            <div v-else class="champ">
              <label for="nom">Prénom et nom</label>
              <input id="nom" v-model="formulaire.nom" required minlength="2" maxlength="120" autocomplete="name" placeholder="Awa Traoré">
            </div>
            <div class="champ">
              <label for="localite">Quartier ou zone (facultatif)</label>
              <input id="localite" v-model="formulaire.localite" maxlength="100" placeholder="Lafiabougou">
            </div>
            <p v-if="benevole && etat.telephone" class="aide">
              Votre numéro : {{ formaterTelephone(etat.telephone) }}, celui de votre compte.
            </p>
            <p class="rappel">{{ moi?.avertissement ?? 'N\'écrivez jamais d\'information de santé, ni sur vous, ni sur une autre personne.' }}</p>
          </template>

          <fieldset v-else-if="etape === 'disponibilites'">
            <legend>Vos disponibilités (facultatif)</legend>
            <div class="choix">
              <label v-for="d in disponibilites" :key="d.cle">
                <input v-model="formulaire.disponibilites" type="checkbox" :value="d.cle"> {{ d.libelle }}
              </label>
            </div>
          </fieldset>

          <template v-else-if="etape === 'charte'">
            <TexteALire :titre="etat.charte.titre">
              <ol>
                <li v-for="(engagement, i) in etat.charte.engagements" :key="i">{{ engagement }}</li>
              </ol>
              <p class="aide">
                Version {{ etat.charte.version }}
              </p>
            </TexteALire>
            <label class="case">
              <input v-model="formulaire.charte" type="checkbox" required>
              <span>{{ etat.charte.texte_accord }}</span>
            </label>
            <label class="case">
              <input v-model="formulaire.majeur" type="checkbox" required>
              <span>{{ etat.charte.texte_majorite }}</span>
            </label>
          </template>

          <template v-else>
            <TexteALire :titre="etat.notice.titre">
              <template #essentiel>Votre nom et votre numéro servent à examiner votre demande et à organiser les campagnes. Vous pouvez tout supprimer dans « Mon compte ».</template>
              <p v-for="(paragraphe, i) in etat.notice.paragraphes" :key="i">{{ paragraphe }}</p>
              <p class="aide">Version {{ etat.notice.version }}</p>
            </TexteALire>
            <label class="case">
              <input v-model="formulaire.accord" type="checkbox" required>
              <span>{{ etat.notice.texte_accord }}</span>
            </label>
          </template>

          <div class="boutons">
            <button v-if="etape === 'accord'" type="submit" class="bouton bouton-large" :disabled="envoi">Envoyer ma demande</button>
            <button v-else type="submit" class="bouton bouton-large">Continuer</button>
          </div>
        </form>
      </template>
    </template>
  </section>
</template>

<style scoped>
.etroit { max-width: 720px; }
.etat { display: flex; gap: 10px; align-items: center; justify-content: space-between; }
.etapes { display: flex; align-items: center; gap: 10px; min-height: 44px; }
.etapes progress { flex: 1; height: 6px; border: 0; border-radius: 6px; overflow: hidden; background: var(--sable); appearance: none; }
.etapes progress::-webkit-progress-bar { background: var(--sable); }
.etapes progress::-webkit-progress-value { background: var(--primaire); }
.etapes progress::-moz-progress-bar { background: var(--primaire); }
.retour { display: grid; place-items: center; width: 44px; height: 44px; margin-left: -8px; padding: 0; border: 0; border-radius: 50%; background: none; color: var(--primaire-fonce); cursor: pointer; }
.retour:hover { background: var(--primaire-clair); }
.retour svg { width: 24px; height: 24px; fill: none; stroke: currentColor; stroke-width: 2.4; stroke-linecap: round; stroke-linejoin: round; }
.question { margin: 4px 0 12px; font-size: 1.3rem; outline: none; }
.profils { display: grid; gap: 10px; }
.profil { display: grid; grid-template-columns: 116px minmax(0, 1fr); align-items: center; gap: 12px; padding: 0 12px 0 0; overflow: hidden; color: inherit; font: inherit; text-align: left; cursor: pointer; }
.une-campagne { display: flex; align-items: center; gap: 12px; min-height: 64px; padding: 12px 14px; color: inherit; font: inherit; font-weight: 600; text-align: left; cursor: pointer; }
.une-campagne:hover, .une-campagne.choisie { border-color: var(--primaire); }
.une-campagne.choisie { box-shadow: inset 0 0 0 1px var(--primaire); }
.profil .image-scene { height: 100%; min-height: 84px; aspect-ratio: auto; }
.profil .textes { display: grid; gap: 2px; padding: 10px 0; }
.une-campagne .textes { display: grid; gap: 2px; }
.profil:hover { border-color: var(--primaire); }
@media (min-width: 640px) {
  .profils { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .profils.campagnes { grid-template-columns: minmax(0, 1fr); }
  .profil { grid-template-columns: minmax(0, 1fr); align-content: start; padding: 0; }
  .profil .image-scene { height: auto; aspect-ratio: 400 / 220; }
  .profil .textes { padding: 0 14px 14px; }
}
.grille-champs { display: grid; gap: 0 14px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); }
</style>
