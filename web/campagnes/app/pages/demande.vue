<script setup lang="ts">
import type { Demande, MaDemande } from '~/types/campagnes'

// Demander son espace : la notice se lit avant le formulaire, les cases d'accord sont décochées
// au départ, et rien n'est accordé avant la décision de la direction. Un bénévole nomme la
// campagne qu'il rejoint, propose sa fiche et lit la charte ; son numéro est celui de son compte.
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
const campagneChoisie = computed(() => etat.value?.campagnes_ouvertes.find(c => c.reference === formulaire.campagne) ?? null)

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
      <p>Créez d'abord votre compte Yasal, ou connectez-vous : la demande se fait ensuite, ici.</p>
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
          La direction de la campagne examine votre demande ; elle peut vous rappeler au numéro de votre compte.
          Vous serez prévenu par votre référent : revenez sur cette page pour voir la réponse.
        </p>
        <p v-else-if="demande.statut === 'en_attente'">Cette demande n'a plus d'objet : votre espace est ouvert. Vous pouvez la retirer.</p>
        <p v-if="demande.statut === 'refusee'">
          Votre demande n'a pas été acceptée<template v-if="demande.note_decision"> : « {{ demande.note_decision }} »</template>.
        </p>
        <p v-if="etat?.motif && !moi?.role" class="aide">{{ etat.motif }}</p>
        <div v-if="demande.statut !== 'approuvee'" class="boutons">
          <button v-if="etat?.peut_demander && !moi?.role" type="button" class="bouton bouton-secondaire" @click="corrige = true">Corriger et renvoyer</button>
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
        <!-- Une seule question d'abord, en images ; la notice et le formulaire suivent. -->
        <fieldset class="profils">
          <legend>Comment voulez-vous participer ?</legend>
          <label v-for="p in PROFILS" :key="p.cle" class="carte profil" :class="{ choisi: formulaire.type === p.cle }">
            <ImageScene :scene="p.scene" />
            <input v-model="formulaire.type" type="radio" name="profil" :value="p.cle" :aria-labelledby="`profil-${p.cle}`" :aria-describedby="`aide-${p.cle}`">
            <span class="textes">
              <strong :id="`profil-${p.cle}`">{{ p.nom }}</strong>
              <span :id="`aide-${p.cle}`" class="aide">{{ p.aide }}</span>
            </span>
          </label>
        </fieldset>
        <article class="carte fiche notice" aria-labelledby="titre-notice">
          <h2 id="titre-notice">{{ etat.notice.titre }}</h2>
          <p v-for="(paragraphe, i) in etat.notice.paragraphes" :key="i">{{ paragraphe }}</p>
          <p class="aide">Version {{ etat.notice.version }}</p>
        </article>
        <form class="carte fiche" @submit.prevent="envoyer">
          <h2>Votre demande</h2>
          <p class="rappel">{{ moi?.avertissement ?? 'N\'écrivez jamais d\'information de santé, ni sur vous, ni sur une autre personne.' }}</p>
          <div v-if="etat.campagnes_ouvertes.length" class="champ">
            <label for="campagne">Campagne</label>
            <select id="campagne" v-model="formulaire.campagne">
              <option value="">Je ne sais pas encore</option>
              <option v-for="c in etat.campagnes_ouvertes" :key="c.reference" :value="c.reference">{{ c.nom }}<template v-if="c.commune"> ({{ c.commune }})</template></option>
            </select>
            <MarqueCampagne v-if="campagneChoisie" class="campagne-choisie" :reference="campagneChoisie.reference" :nom="campagneChoisie.nom" :identite="campagneChoisie.identite" niveau="p" :taille="40">
              <span class="aide">{{ periode(campagneChoisie.debut_le, campagneChoisie.fin_le) }}</span>
            </MarqueCampagne>
          </div>

          <template v-if="benevole">
            <div class="grille-champs">
              <div class="champ">
                <label for="prenom">Prénom</label>
                <input id="prenom" v-model="formulaire.prenom" required maxlength="80" autocomplete="given-name">
              </div>
              <div class="champ">
                <label for="famille">Nom</label>
                <input id="famille" v-model="formulaire.famille" required maxlength="80" autocomplete="family-name">
              </div>
            </div>
            <p v-if="etat.telephone" class="aide">
              Votre numéro : {{ formaterTelephone(etat.telephone) }}, celui de votre compte. C'est lui qui servira à vous joindre pour vos missions.
            </p>
          </template>
          <div v-else class="champ">
            <label for="nom">Prénom et nom</label>
            <input id="nom" v-model="formulaire.nom" required minlength="2" maxlength="120" autocomplete="name">
          </div>

          <div class="champ">
            <label for="localite">Quartier ou zone (facultatif)</label>
            <input id="localite" v-model="formulaire.localite" maxlength="100" placeholder="Lafiabougou">
          </div>

          <template v-if="benevole">
            <fieldset>
              <legend>Quand êtes-vous le plus souvent disponible ? (facultatif)</legend>
              <div class="choix">
                <label v-for="d in disponibilites" :key="d.cle">
                  <input v-model="formulaire.disponibilites" type="checkbox" :value="d.cle"> {{ d.libelle }}
                </label>
              </div>
            </fieldset>
            <article class="charte" aria-labelledby="titre-charte">
              <h3 id="titre-charte">{{ etat.charte.titre }}</h3>
              <ol>
                <li v-for="(engagement, i) in etat.charte.engagements" :key="i">{{ engagement }}</li>
              </ol>
              <p class="aide">
                Version {{ etat.charte.version }}<template v-if="etat.charte.a_valider"> · projet à faire valider par la direction</template>
              </p>
            </article>
            <label class="case">
              <input v-model="formulaire.charte" type="checkbox" required>
              <span>{{ etat.charte.texte_accord }}</span>
            </label>
            <label class="case">
              <input v-model="formulaire.majeur" type="checkbox" required>
              <span>{{ etat.charte.texte_majorite }}</span>
            </label>
          </template>

          <label class="case">
            <input v-model="formulaire.accord" type="checkbox" required>
            <span>{{ etat.notice.texte_accord }}</span>
          </label>
          <div class="boutons">
            <button type="submit" class="bouton" :disabled="envoi">Envoyer ma demande</button>
            <button v-if="corrige" type="button" class="bouton bouton-discret" @click="corrige = false">Annuler</button>
          </div>
        </form>
      </template>
    </template>
  </section>
</template>

<style scoped>
.champ .campagne-choisie { margin-top: 8px; }
.etroit { max-width: 720px; }
h1 { font-size: 1.6rem; }
.etat { display: flex; gap: 10px; align-items: center; justify-content: space-between; }
.profils { display: grid; gap: 10px; margin-bottom: 16px; }
.profils legend { margin-bottom: 8px; font-family: var(--police-titres); font-size: 1.25rem; }
.profil { display: grid; grid-template-columns: 116px auto minmax(0, 1fr); align-items: center; gap: 12px; padding: 0 12px 0 0; overflow: hidden; cursor: pointer; }
.profil .image-scene { height: 100%; min-height: 84px; aspect-ratio: auto; }
.profil input { width: 22px; height: 22px; margin: 0; accent-color: var(--primaire); }
.profil .textes { display: grid; gap: 2px; padding: 10px 0; }
.profil.choisi { border-color: var(--primaire); box-shadow: inset 0 0 0 2px var(--primaire); }
.profil:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
@media (min-width: 640px) {
  .profils { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .profil { grid-template-columns: auto minmax(0, 1fr); align-content: start; padding: 0; }
  .profil .image-scene { grid-column: 1 / -1; height: auto; aspect-ratio: 400 / 220; }
  .profil input { margin-left: 12px; }
  .profil .textes { padding-right: 10px; }
}
.notice { background: var(--fond-doux); box-shadow: none; }
.notice p { margin: 0 0 6px; }
.grille-champs { display: grid; gap: 0 14px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); }
.charte { background: var(--fond-doux); border-radius: 10px; padding: 12px 16px; }
.charte h3 { margin: 0 0 6px; font-size: 1.05rem; }
.charte ol { margin: 0 0 6px; padding-left: 1.3em; display: grid; gap: 4px; }
</style>
