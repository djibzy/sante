<script setup lang="ts">
import type { MonEspace } from '~/types/professionnels'

// L'état de la demande, puis les portes de l'espace privé et la fiche.
useSeoMeta({ title: 'Mon espace', robots: 'noindex' })
const { appeler } = useApiProfessionnels()
const espace = ref<MonEspace | null>(null)
const profil = computed(() => espace.value?.profil ?? null)
const modifie = ref(false)
const lieu = reactive({ lieu_travail: '', service: '', ville: '', alertes_emploi: false, alertes_formation: false })
const { erreur, message, envoi, agir, ouvrir } = useActions(async () => {
  espace.value = await appeler<MonEspace>('/api/v1/moi')
  if (profil.value) for (const cle of Object.keys(lieu)) Object.assign(lieu, { [cle]: profil.value[cle as keyof typeof lieu] })
})
// Le prix professionnel de Bibou : la personne le demande, son compte commun le porte ensuite.
const siteBoutique = useRuntimeConfig().public.siteBoutique
const { aLeRole, rafraichir } = useSession()
const prixPro = computed(() => aLeRole('boutique:pro'))
async function demanderPrix() {
  await agir(async () => {
    await appeler('/api/v1/moi/prix-professionnel', { method: 'POST' })
    await rafraichir()
    return 'Le prix professionnel est ouvert chez Bibou. Connectez-vous-y avec ce compte.'
  })
}
async function enregistrer() {
  modifie.value = !await agir(async () => {
    await appeler('/api/v1/moi', { method: 'PATCH', body: { ...lieu } })
    return 'Votre fiche est à jour.'
  })
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="ouvrir">
      <h1>Mon espace</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <p v-if="!espace && !erreur" class="aide" role="status">Chargement…</p>
      <div v-else-if="espace && !profil" class="carte bloc">
        <h2>Faites vérifier votre diplôme</h2>
        <p v-if="espace.depots_ouverts">Envoyez une photo de votre diplôme. Votre espace s'ouvre dès qu'un modérateur l'a vérifiée.</p>
        <p v-else>Les demandes ne sont pas encore ouvertes. Votre compte est prêt : revenez bientôt.</p>
        <NuxtLink v-if="espace.depots_ouverts" to="/demande" class="bouton">Envoyer mon diplôme</NuxtLink>
      </div>
      <template v-else-if="profil">
        <div v-if="profil.statut === 'en_attente'" class="carte bloc">
          <h2>Votre demande est envoyée</h2>
          <p>Un modérateur vérifie votre diplôme. Reliez Telegram dans <NuxtLink to="/compte">votre compte</NuxtLink> pour être prévenu de la réponse.</p>
          <NuxtLink v-if="espace?.depots_ouverts" to="/demande">Corriger ma demande</NuxtLink>
        </div>
        <div v-else-if="profil.statut === 'refuse'" class="carte bloc">
          <h2>Votre demande n'a pas été acceptée</h2>
          <p>Motif : {{ profil.motif }}</p>
          <NuxtLink v-if="espace?.depots_ouverts" to="/demande" class="bouton">Envoyer une nouvelle demande</NuxtLink>
        </div>
        <div v-else-if="profil.statut === 'suspendu'" class="carte bloc">
          <h2>Votre accès est suspendu</h2>
          <p>Motif : {{ profil.motif }}</p>
          <p>Si c'est une erreur, écrivez au contact indiqué dans <NuxtLink to="/confidentialite">la notice</NuxtLink>.</p>
        </div>
        <nav v-else class="portes" aria-label="Mon espace privé">
          <NuxtLink to="/annonces?type=emploi" class="carte"><strong>Offres d'emploi</strong><span class="aide">Celles de votre métier d'abord</span></NuxtLink>
          <NuxtLink to="/annonces?type=formation" class="carte"><strong>Formations continues</strong><span class="aide">Dates, coût et contact</span></NuxtLink>
          <NuxtLink to="/canal" class="carte"><strong>Canal privé</strong><span class="aide">Échanger sous son nom, entre professionnels vérifiés</span></NuxtLink>
          <NuxtLink to="/groupes" class="carte"><strong>Groupes anonymes</strong><span class="aide">S'entraider sans montrer son nom</span></NuxtLink>
          <NuxtLink to="/proposer" class="carte"><strong>Proposer une annonce</strong><span class="aide">Un poste ou une formation à faire connaître</span></NuxtLink>
          <a v-if="espace?.lien_telegram" :href="espace.lien_telegram" target="_blank" rel="noopener" class="carte"><strong>Groupe Telegram</strong><span class="aide">Ce lien est pour vous : ne le partagez pas</span></a>
        </nav>

        <template v-if="profil.statut === 'valide'">
          <MaCarte :key="profil.nom + profil.metier" />
          <JeChercheUnPoste :profil="profil" :agir="agir" :envoi="envoi" />
        </template>

        <section v-if="profil.statut === 'valide'" class="carte bloc" aria-labelledby="titre-prix">
          <h2 id="titre-prix">Le prix professionnel chez Bibou</h2>
          <template v-if="prixPro">
            <p>Il est ouvert pour votre compte. Connectez-vous chez Bibou : le prix baisse dans votre panier, sur les articles concernés.</p>
            <a :href="siteBoutique" class="bouton bouton-secondaire">Aller chez Bibou</a>
          </template>
          <template v-else>
            <p>Votre diplôme est vérifié : vous pouvez acheter vos tenues au prix professionnel. Bibou saura seulement que vous y avez droit, pas votre métier ni votre diplôme.</p>
            <button type="button" class="bouton" :disabled="envoi" @click="demanderPrix">Demander le prix professionnel</button>
          </template>
        </section>

        <section class="carte bloc" aria-labelledby="titre-fiche">
          <h2 id="titre-fiche">Ma fiche</h2>
          <p>
            <strong>{{ profil.nom }}</strong><br>{{ nomMetier(profil.metier) }}<template v-if="profil.specialite">, {{ profil.specialite }}</template>
            <template v-if="profil.identifiant"><br>Identifiant professionnel <strong class="identifiant">{{ profil.identifiant }}</strong></template>
          </p>
          <template v-if="!modifie">
            <p>{{ [profil.service, profil.lieu_travail, profil.ville].filter(Boolean).join(', ') }}</p>
            <p class="aide">
              Alertes : {{ [profil.alertes_emploi ? 'emplois' : '', profil.alertes_formation ? 'formations' : ''].filter(Boolean).join(' et ') || 'aucune' }}.
            </p>
            <p v-if="espace?.changement?.statut === 'en_attente'" class="alerte alerte-info">Votre nouveau diplôme ({{ nomMetier(espace.changement.metier) }}) est en cours de vérification.</p>
            <p v-else-if="espace?.changement" class="alerte alerte-info">Votre nouveau diplôme n'a pas été accepté : {{ espace.changement.motif }}</p>
            <div class="boutons">
              <button type="button" class="bouton bouton-secondaire" @click="modifie = true">Modifier ma fiche</button>
              <NuxtLink v-if="profil.statut === 'valide' && espace?.depots_ouverts" to="/demande" class="bouton bouton-discret">Changer de métier ou de nom</NuxtLink>
            </div>
          </template>
          <form v-else @submit.prevent="enregistrer">
            <div class="champ"><label for="lieu">Lieu de travail</label><input id="lieu" v-model="lieu.lieu_travail" required minlength="2" maxlength="160"></div>
            <div class="grille-champs">
              <div class="champ"><label for="service">Service (facultatif)</label><input id="service" v-model="lieu.service" maxlength="120"></div>
              <div class="champ"><label for="ville">Ville</label><input id="ville" v-model="lieu.ville" required minlength="2" maxlength="80"></div>
            </div>
            <label class="case"><input v-model="lieu.alertes_emploi" type="checkbox"> <span>Me prévenir des offres d'emploi pour mon métier</span></label>
            <label class="case"><input v-model="lieu.alertes_formation" type="checkbox"> <span>Me prévenir des formations continues</span></label>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
              <button type="button" class="bouton bouton-discret" @click="modifie = false">Annuler</button>
            </div>
          </form>
        </section>
      </template>
    </AccesCompte>
  </section>
</template>

<style scoped>
.portes { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 260px), 1fr)); margin-bottom: 20px; }
.portes a { display: grid; gap: 2px; padding: 18px 20px; text-decoration: none; color: var(--texte); border-left: 5px solid var(--or-du-mali); }
.portes a:hover { background: var(--primaire-clair); }
.portes strong { font-size: 1.08rem; color: var(--primaire-fonce); }
.identifiant { white-space: nowrap; font-variant-numeric: tabular-nums; }
</style>
