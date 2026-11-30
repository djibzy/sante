<script setup lang="ts">
import type { Demande, MaDemande } from '~/types/campagnes'

// Demander son espace : la notice se lit avant le formulaire, la case d'accord est décochée au
// départ, et rien n'est accordé avant la décision de la direction.
useSeoMeta({ title: 'Ma demande d\'espace', robots: 'noindex' })
const route = useRoute()
const { appeler } = useApiCampagnes()
const { moi, pret, charger, utilisateur } = useMoi()
const etat = ref<MaDemande | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const corrige = ref(false)
const retrait = ref(false)
const formulaire = reactive({ nom: '', type: 'benevole' as Demande['type'], localite: '', accord: false })

const demande = computed(() => etat.value?.demande ?? null)
const afficheFormulaire = computed(() => !!etat.value?.peut_demander && (!demande.value || corrige.value))

async function lire() {
  await charger()
  if (!utilisateur.value) return
  try {
    etat.value = await appeler<MaDemande>('/api/v1/demande')
    const d = etat.value.demande
    Object.assign(formulaire, {
      nom: d?.nom ?? utilisateur.value.nom ?? '', type: d?.type ?? 'benevole', localite: d?.localite ?? '',
      accord: false,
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
    await appeler<Demande>('/api/v1/demande', {
      method: 'POST',
      body: {
        nom: formulaire.nom, type: formulaire.type, localite: formulaire.localite, accord: formulaire.accord,
        notice_version: etat.value.notice.version, notice_empreinte: etat.value.notice.empreinte,
        ...(demande.value ? { revision_attendue: demande.value.revision } : {}),
      },
    })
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
        <p>{{ demande.nom }}<template v-if="demande.localite"> · {{ demande.localite }}</template></p>
        <p class="aide">
          Envoyée le {{ formaterDateHeure(demande.modifiee_le) }}.
          Notice lue : version {{ demande.accord.notice_version }}.
        </p>
        <p v-if="demande.statut === 'en_attente' && !moi?.role">La direction de la campagne examine votre demande. Vous serez prévenu par votre référent ; revenez sur cette page pour voir la réponse.</p>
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
        <article class="carte fiche notice" aria-labelledby="titre-notice">
          <h2 id="titre-notice">{{ etat.notice.titre }}</h2>
          <p v-for="(paragraphe, i) in etat.notice.paragraphes" :key="i">{{ paragraphe }}</p>
          <p class="aide">Version {{ etat.notice.version }}</p>
        </article>
        <form class="carte fiche" @submit.prevent="envoyer">
          <h2>Votre demande</h2>
          <p class="rappel">{{ moi?.avertissement ?? 'N\'écrivez jamais d\'information de santé, ni sur vous, ni sur une autre personne.' }}</p>
          <div class="champ">
            <label for="nom">Prénom et nom</label>
            <input id="nom" v-model="formulaire.nom" required minlength="2" maxlength="120" autocomplete="name">
          </div>
          <fieldset>
            <legend>Je souhaite participer comme</legend>
            <div class="choix">
              <label><input v-model="formulaire.type" type="radio" value="benevole"> Bénévole</label>
              <label><input v-model="formulaire.type" type="radio" value="partenaire"> Partenaire</label>
              <label><input v-model="formulaire.type" type="radio" value="equipe"> Membre de l'équipe</label>
            </div>
          </fieldset>
          <div class="champ">
            <label for="localite">Quartier ou zone (facultatif)</label>
            <input id="localite" v-model="formulaire.localite" maxlength="100" placeholder="Lafiabougou">
          </div>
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
.etroit { max-width: 720px; }
h1 { font-size: 1.6rem; }
.etat { display: flex; gap: 10px; align-items: center; justify-content: space-between; }
.notice { background: var(--fond-doux); box-shadow: none; }
.notice p { margin: 0 0 6px; }
</style>
