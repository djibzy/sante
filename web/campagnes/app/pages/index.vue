<script setup lang="ts">
import type { CampagneResume, PageDemandes } from '~/types/campagnes'

// Accueil : la présentation pour un visiteur ; pour une personne connectée, ce qui l'attend
// selon son rôle (le bénévole et le partenaire vont droit à leur espace).
useSeoMeta({
  title: 'Campagnes de sensibilisation',
  description: 'Préparer une campagne de sensibilisation, mobiliser des bénévoles, travailler avec des partenaires et mesurer ce qui a été fait, sans aucune donnée de santé.',
})
const { appeler } = useApiCampagnes()
const { moi, pret, charger, coordonne, utilisateur, ouvre, espaces } = useMoi()
const campagnes = ref<CampagneResume[] | null>(null)
const demandes = ref<number | null>(null) // demandes en attente
const erreur = ref('')
const message = ref('')

// Le tableau de bord montre les campagnes de travail ; les clôturées et archivées sont rangées.
const actives = computed(() => (campagnes.value ?? []).filter(c => !estArchivee(c)))
const rangees = computed(() => (campagnes.value ?? []).filter(estArchivee).length)
const enCours = computed(() => (campagnes.value ?? []).filter(c => c.cycle === 'en_cours').length)
const prenom = computed(() => (moi.value?.nom || utilisateur.value?.nom || '').split(/[ ,]/)[0])

// `ouvrir` part deux fois (à l'affichage, puis quand la session est lue) : la seconde ne ramène
// jamais ici quelqu'un qui est déjà entré, ce qui annulerait l'ouverture de son espace.
const routeur = useRouter()
const entrer = (vers: string) => routeur.currentRoute.value.path === '/' ? navigateTo(vers, { replace: true }) : undefined

async function ouvrir() {
  await charger()
  const role = moi.value?.role
  if (role === 'benevole') return entrer('/benevole/aujourdhui')
  if (role === 'partenaire') return entrer('/partenaire')
  // Rôle de coordination sans le second code exigé : rien ne se charge, l'écran dit quoi faire.
  if (!coordonne.value || moi.value?.second_facteur_manquant) return
  try {
    const [liste, page] = await Promise.all([
      appeler<CampagneResume[]>('/api/v1/campagnes'),
      moi.value?.gere_les_acces
        ? appeler<PageDemandes>('/api/v1/admin/demandes', { query: { statut: 'en_attente', limite: 1 } })
        : null,
    ])
    // Une seule campagne, et rien d'autre à gérer : on y entre directement.
    const seule = liste.filter(c => !estArchivee(c))
    if (seule.length === 1 && !moi.value?.gere_les_acces && !(moi.value?.annuaire_sans_editeur && ouvre('benevoles')))
      return entrer(adressePage(seule[0]!.reference, espaces.value.length === 1 ? espaces.value[0] : ''))
    campagnes.value = liste
    demandes.value = page?.en_attente ?? null
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function tenirLAnnuaire() {
  try {
    await appeler('/api/v1/admin/editeur-annuaire', { method: 'PUT', body: { membre_id: null } })
    await charger(true)
    message.value = 'Vous tenez l\'annuaire des bénévoles. Vous pourrez nommer quelqu\'un d\'autre dans « Accès ».'
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

const PRESENTATIONS = {
  benevole: 'Des missions près de chez vous, avec le lieu, l\'heure et votre référent. Des publications prêtes à partager.',
  partenaire: 'Les activités que l\'organisateur partage avec vous et les résultats, en totaux. Jamais les noms des bénévoles.',
  equipe: 'L\'objectif, les messages, les bénévoles, le budget et le bilan au même endroit.',
}

onMounted(ouvrir)
watch(() => utilisateur.value?.id, ouvrir)
</script>

<template>
  <section class="conteneur">
    <!-- Coordination : propriétaire, direction, responsable des bénévoles -->
    <template v-if="pret && coordonne && moi">
      <h1>Bonjour {{ prenom }}</h1>
      <p class="rappel">
        {{ moi.libelle_role }} ·
        {{ moi.toutes_campagnes ? 'toutes les campagnes' : `campagne${moi.campagnes.length > 1 ? 's' : ''} ${moi.campagnes.join(', ')}` }}
      </p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <div v-if="moi.second_facteur_manquant" class="alerte alerte-info" role="note">
        <p>
          <strong>Activez votre second code de connexion.</strong> Votre rôle voit les données d'autres personnes : vos écrans
          s'ouvriront dès que votre compte sera protégé par le code d'une application sur votre téléphone.
        </p>
        <NuxtLink to="/compte#second-code" class="bouton bouton-petit">Activer le second code</NuxtLink>
      </div>
      <p v-else-if="!utilisateur?.second_facteur_actif" class="aide conseil">
        Conseil : protégez votre compte par un <NuxtLink to="/compte#second-code">second code de connexion</NuxtLink>, vous voyez les données d'autres personnes.
      </p>
      <!-- Sans le second code exigé, rien ne se charge : le tableau de bord ne s'affiche pas à vide. -->
      <template v-if="!moi.second_facteur_manquant">
      <div v-if="moi.annuaire_sans_editeur && ouvre('benevoles')" class="alerte alerte-info" role="note">
        <p><strong>Personne ne tient encore l'annuaire des bénévoles.</strong> Un seul compte ajoute et corrige les fiches : c'est ce qui évite que deux personnes s'écrasent.</p>
        <div v-if="moi.role === 'proprietaire'" class="boutons">
          <button type="button" class="bouton bouton-petit" @click="tenirLAnnuaire">Je tiens l'annuaire</button>
          <NuxtLink to="/acces?onglet=annuaire">Nommer quelqu'un d'autre</NuxtLink>
        </div>
        <p v-else>Le propriétaire doit nommer ce responsable avant toute fiche.</p>
      </div>
      <div class="entete-page">
        <h2>Campagnes</h2>
        <NuxtLink v-if="moi.toutes_campagnes && moi.role !== 'responsable_benevoles'" to="/campagnes/nouvelle" class="bouton bouton-secondaire bouton-petit">Ouvrir une campagne</NuxtLink>
      </div>
      <p v-if="campagnes && !actives.length" class="aide">Aucune campagne en cours ou à venir.</p>
      <div class="cartes-images">
        <CarteCampagne v-for="c in actives" :key="c.reference" :campagne="c" niveau="h3" />
      </div>
      <p v-if="rangees" class="aide"><NuxtLink :to="{ path: '/campagnes', query: { vue: 'archives' } }">Voir les archives ({{ rangees }})</NuxtLink></p>
      <div class="tuiles">
        <NuxtLink to="/campagnes" class="carte tuile">
          <span class="chiffre">{{ campagnes ? enCours : '…' }}</span>
          <span>campagne{{ enCours > 1 ? 's' : '' }} en cours<template v-if="rangees"> · {{ rangees }} aux archives</template></span>
        </NuxtLink>
        <NuxtLink v-if="moi.gere_les_acces" to="/acces" class="carte tuile">
          <span class="chiffre">{{ demandes ?? '…' }}</span>
          <span>demande{{ (demandes ?? 0) > 1 ? 's' : '' }} d'accès à examiner</span>
        </NuxtLink>
        <NuxtLink v-if="ouvre('benevoles')" to="/annuaire" class="carte tuile">
          <span class="chiffre">Bénévoles</span>
          <span>{{ moi.editeur_annuaire ? 'Vous tenez l\'annuaire' : 'Consulter l\'annuaire' }}</span>
        </NuxtLink>
      </div>
      </template>
    </template>

    <!-- Connecté, sans espace : la demande -->
    <template v-else-if="pret && utilisateur && !moi?.role">
      <h1>Bonjour {{ prenom }}</h1>
      <div class="carte fiche attente">
        <template v-if="moi?.demande?.statut === 'en_attente'">
          <h2>Votre demande est en attente</h2>
          <p>La direction de la campagne l'examine. Vous n'avez rien d'autre à faire pour le moment.</p>
        </template>
        <template v-else-if="moi?.demande?.statut === 'refusee'">
          <h2>Votre demande n'a pas été acceptée</h2>
          <p>Vous pouvez la corriger et la renvoyer, ou la retirer.</p>
        </template>
        <template v-else>
          <h2>Demandez votre espace</h2>
          <p>Votre compte est créé. Pour participer à une campagne comme bénévole, partenaire ou membre de l'équipe, envoyez votre demande : la direction y répond.</p>
        </template>
        <NuxtLink to="/demande" class="bouton">{{ moi?.demande ? 'Voir ma demande' : 'Demander mon espace' }}</NuxtLink>
      </div>
    </template>

    <!-- Connecté, espace en cours de lecture -->
    <p v-else-if="utilisateur" class="aide" role="status">Chargement de votre espace…</p>

    <!-- Visiteur -->
    <template v-else>
      <p v-if="$route.query.compte === 'supprime'" class="alerte alerte-succes" role="status">
        Votre compte est supprimé, et vos données de coordination sont effacées.
      </p>
      <div class="accroche">
        <ImageScene scene="ensemble" class="grande-image" />
        <h1>Une campagne de sensibilisation, de l'idée au bilan</h1>
        <p class="chapeau">
          Cadrez la campagne, faites valider les messages, mobilisez vos bénévoles sur le terrain et
          sur les réseaux, travaillez avec vos partenaires, puis mesurez ce qui a été fait.
        </p>
        <div class="boutons">
          <NuxtLink to="/inscription" class="bouton">Créer un compte</NuxtLink>
          <NuxtLink to="/connexion" class="bouton bouton-secondaire">Se connecter</NuxtLink>
        </div>
      </div>
      <h2 class="titre-profils">Comment voulez-vous participer&nbsp;?</h2>
      <div class="cartes-images">
        <article v-for="p in PROFILS" :key="p.cle" class="carte profil">
          <ImageScene :scene="p.scene" />
          <div class="corps">
            <h3>{{ p.accroche }}</h3>
            <p>{{ PRESENTATIONS[p.cle] }}</p>
            <NuxtLink :to="{ path: '/inscription', query: { retour: `/demande?profil=${p.cle}` } }" class="bouton bouton-secondaire">{{ p.geste }}</NuxtLink>
          </div>
        </article>
      </div>
      <div class="carte principe">
        <h2>Ce que l'outil ne recueille jamais</h2>
        <p>
          Aucun statut, résultat de test, diagnostic ou traitement, pour personne : ni pour le
          public, ni pour les bénévoles. Les personnes touchées par une campagne ne sont comptées
          que par des nombres, et un nombre de 0 à 4 s'écrit « moins de 5 ».
        </p>
        <NuxtLink to="/confidentialite">Ce que l'outil garde sur vous</NuxtLink>
      </div>
    </template>
  </section>
</template>

<style scoped>
h1 { font-size: clamp(1.6rem, 4.5vw, 2.4rem); }
.accroche { padding: 0 0 24px; }
.grande-image { margin-bottom: 18px; border-radius: var(--rayon); }
@media (min-width: 860px) {
  .accroche { display: grid; grid-template-columns: 1fr 1fr; column-gap: 36px; align-content: center; padding-top: 12px; }
  .grande-image { grid-column: 2; grid-row: 1 / 4; align-self: center; margin: 0; }
  .accroche h1 { align-self: end; }
}
.chapeau { font-size: 1.12rem; color: var(--texte-doux); }
.titre-profils { margin: 8px 0 12px; font-size: 1.4rem; }
.profil { display: flex; flex-direction: column; padding: 0; overflow: hidden; }
.profil .corps { flex: 1; display: flex; flex-direction: column; align-items: flex-start; gap: 8px; padding: 16px 18px 18px; }
.profil h3 { margin: 0; font-size: 1.25rem; }
.profil p { margin: 0; flex: 1; }
.principe { padding: 20px; }
.principe h2 { margin: 0 0 8px; font-size: 1.2rem; }
.principe { margin-top: 14px; background: var(--primaire-clair); border-color: transparent; box-shadow: none; }
.attente { max-width: 620px; justify-items: start; }
.entete-page h2 { margin: 0; }
.conseil { margin: 0 0 14px; }
.alerte p { margin: 0 0 8px; }
.alerte p:last-child { margin: 0; }
</style>
