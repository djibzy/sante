<script setup lang="ts">
import type { EtatOubli } from '~/types/campagnes'

// Mon compte : mes missions et ma progression (bénévole), la sécurité (mot de passe, second code,
// Telegram), puis la confidentialité : qui voit quoi, mes données, et le droit de tout effacer moi-même. Le compte
// vit dans le service Comptes ; Campagnes efface de son côté ma demande, mon accès et ma fiche
// (mes missions déjà tenues restent comme des lignes sans nom).
useSeoMeta({ title: 'Mon compte', robots: 'noindex' })
const route = useRoute()
const config = useRuntimeConfig().public
const { utilisateur, attendre, changerMotDePasse, mesDonnees, verifierAvantSuppression, supprimerCompte, fermer } = useSession()
const { appeler } = useApiCampagnes()
// La boutique Bibou partage le même compte : si son API est connue, elle est prévenue aussi.
const boutique = config.apiBoutique ? useApi(String(config.apiBoutique)) : null
// Formation (étudiants) aussi. Rien n'y empêche un effacement.
const formation = config.apiFormation ? useApi(String(config.apiFormation)) : null
// Professionnels de santé : fiche, photos du diplôme et messages.
const professionnels = config.apiProfessionnels ? useApi(String(config.apiProfessionnels)) : null
// Le marché (boutique de la communauté) : une commande ou une vente en cours l'empêche.
const marche = config.apiMarche ? useApi(String(config.apiMarche)) : null
const { moi, coordonne, charger: chargerMoi } = useMoi()
// « Mes missions » : pour un bénévole, ou un membre de la coordination qui l'est aussi.
const benevole = computed(() => !!moi.value && !moi.value.second_facteur_manquant && (moi.value.role === 'benevole' || moi.value.casquette_benevole))
const chargement = ref(true)
const etat = ref<EtatOubli | null>(null)
const formulaire = reactive({ actuel: '', nouveau: '', confirmation: '' })
const erreur = ref('')
const succes = ref(false)
const envoi = ref(false)

async function changer() {
  erreur.value = ''
  succes.value = false
  if (formulaire.nouveau !== formulaire.confirmation) {
    erreur.value = 'Les deux mots de passe ne sont pas identiques.'
    return
  }
  envoi.value = true
  try {
    await changerMotDePasse(formulaire.actuel, formulaire.nouveau)
    Object.assign(formulaire, { actuel: '', nouveau: '', confirmation: '' })
    succes.value = true
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}

const telechargement = ref(false)
const erreurDonnees = ref('')
async function telechargerMesDonnees() {
  telechargement.value = true
  erreurDonnees.value = ''
  try {
    const [compte, campagnes] = await Promise.all([mesDonnees(), appeler<Record<string, unknown>>('/api/v1/moi/donnees')])
    const fichier = new Blob([JSON.stringify({ compte, campagnes }, null, 2)], { type: 'application/json' })
    const lien = document.createElement('a')
    lien.href = URL.createObjectURL(fichier)
    lien.download = 'mes-donnees-yasal-campagnes.json'
    lien.click()
    setTimeout(() => URL.revokeObjectURL(lien.href), 60_000)
  } catch (e) {
    erreurDonnees.value = messageApi(e)
  } finally {
    telechargement.value = false
  }
}

const suppression = reactive({ ouverte: false, motDePasse: '', confirme: false, envoi: false, erreur: '' })
async function supprimer() {
  suppression.erreur = ''
  suppression.envoi = true
  try {
    // D'abord ce qui pourrait l'empêcher, ici et à la boutique : rien n'est effacé à moitié.
    etat.value = await appeler<EtatOubli>('/api/v1/moi/oubli')
    if (!etat.value.possible) {
      suppression.erreur = etat.value.motif
      return
    }
    if (boutique) {
      const { possible, en_cours: enCours } = await boutique.appeler<{ possible: boolean, en_cours: string[] }>('/api/v1/mes-donnees/oubli')
      if (!possible) {
        suppression.erreur = `Commande Bibou en cours : ${enCours.join(', ')}. Attendez sa remise, ou annulez-la, avant de supprimer votre compte.`
        return
      }
    }
    if (marche) {
      const { possible, motif } = await marche.appeler<EtatOubli>('/api/v1/moi/oubli')
      if (!possible) {
        suppression.erreur = `Boutique de la communauté : ${motif}`
        return
      }
    }
    // Le compte commun se supprime en dernier : s'il l'était d'abord et qu'un produit n'était
    // pas joint ensuite, ses données y resteraient sans que la personne puisse se reconnecter.
    await verifierAvantSuppression(suppression.motDePasse)
    await appeler('/api/v1/moi/oubli', { method: 'POST' })
    if (boutique) await boutique.appeler('/api/v1/mes-donnees/oubli', { method: 'POST' })
    if (formation) await formation.appeler('/api/v1/moi/donnees', { method: 'DELETE' })
    if (professionnels) await professionnels.appeler('/api/v1/moi/donnees', { method: 'DELETE' })
    if (marche) await marche.appeler('/api/v1/moi/oubli', { method: 'POST' })
    await supprimerCompte(suppression.motDePasse)
    fermer()
    await chargerMoi(true)
    await navigateTo({ path: '/', query: { compte: 'supprime' } })
  } catch (e) {
    suppression.erreur = messageApi(e)
  } finally {
    suppression.envoi = false
  }
}

onMounted(async () => {
  await attendre()
  chargement.value = false
  if (!utilisateur.value) return
  try {
    etat.value = await appeler<EtatOubli>('/api/v1/moi/oubli')
  } catch (e) {
    erreurDonnees.value = messageApi(e)
  }
})
</script>

<template>
  <section class="conteneur formulaire">
    <p v-if="chargement" class="aide" role="status">Chargement…</p>
    <div v-else-if="!utilisateur" class="carte">
      <h1>Mon compte</h1>
      <p>Connectez-vous pour voir votre compte.</p>
      <NuxtLink :to="{ path: '/connexion', query: { retour: route.fullPath } }" class="bouton">Se connecter</NuxtLink>
    </div>
    <template v-else>
      <div class="carte">
        <h1>Mon compte</h1>
        <p><strong>{{ utilisateur.nom }}</strong><br>{{ formaterTelephone(utilisateur.telephone) }}</p>
        <p v-if="moi?.libelle_role" class="aide">Dans Campagnes : {{ moi.libelle_role }}<template v-if="moi.casquette_benevole && moi.role !== 'benevole'"> et bénévole</template>.</p>
        <p class="aide">Ce compte est le même pour tous les services de Yasal Santé.</p>
        <nav class="sommaire" aria-label="Rubriques de mon compte">
          <NuxtLink v-if="benevole" to="/benevole">Mes publications et mon attestation</NuxtLink>
          <LiensGestion v-if="coordonne && !moi?.second_facteur_manquant" />
          <a href="#securite">Sécurité</a>
          <a href="#confidentialite">Confidentialité</a>
        </nav>
        <SeDeconnecter v-if="moi?.role" class="sortie-du-compte" />
      </div>
      <h2 id="securite" class="titre-rubrique">Sécurité</h2>
      <form class="carte" @submit.prevent="changer">
        <h2>Changer mon mot de passe</h2>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <p v-if="succes" class="alerte alerte-succes" role="status">Mot de passe changé. Vos autres appareils devront se reconnecter.</p>
        <div class="champ">
          <label for="actuel">Mot de passe actuel</label>
          <input id="actuel" v-model="formulaire.actuel" type="password" autocomplete="current-password" required>
        </div>
        <div class="champ">
          <label for="nouveau">Nouveau mot de passe</label>
          <input id="nouveau" v-model="formulaire.nouveau" type="password" autocomplete="new-password" minlength="8" maxlength="128" required>
          <span class="aide">8 caractères au moins (12 pour un compte de l'équipe).</span>
        </div>
        <div class="champ">
          <label for="confirmation">Confirmer le nouveau mot de passe</label>
          <input id="confirmation" v-model="formulaire.confirmation" type="password" autocomplete="new-password" minlength="8" maxlength="128" required>
        </div>
        <button type="submit" class="bouton" :disabled="envoi">Changer mon mot de passe</button>
      </form>
      <section id="second-code" class="carte" aria-labelledby="titre-second-code">
        <h2 id="titre-second-code">Second code de connexion</h2>
        <p v-if="moi?.second_facteur_manquant" class="alerte alerte-info" role="status">
          Votre rôle ({{ moi.libelle_role }}) demande un second code : activez-le ici, vos écrans se rouvriront aussitôt.
        </p>
        <CharteSecondFacteur @change="chargerMoi(true)" />
      </section>
      <section id="telegram" class="carte" aria-labelledby="titre-telegram">
        <h2 id="titre-telegram">Telegram</h2>
        <CharteTelegram />
      </section>
      <h2 id="confidentialite" class="titre-rubrique">Confidentialité</h2>
      <section class="carte" aria-labelledby="titre-visibilite">
        <h2 id="titre-visibilite">Qui voit quoi</h2>
        <ul class="visibilite">
          <li><strong>Votre mot de passe</strong> : personne, il est gardé chiffré.</li>
          <li><strong>Votre fiche de bénévole</strong> (nom, téléphone de coordination, zone, équipe, disponibilités) : la coordination de vos campagnes. Les autres bénévoles et les partenaires ne la voient pas.</li>
          <li><strong>Vos missions, vos points et votre niveau</strong> : vous et la coordination de la campagne. Ni les autres bénévoles, ni les partenaires.</li>
          <li><strong>Vos publications déclarées</strong> : vous, le propriétaire et la direction ; les partenaires ne voient que des totaux relus, sans nom.</li>
          <li><strong>Votre avis de fin de campagne</strong> : personne, il est compté sans votre nom.</li>
        </ul>
        <p class="aide">Aucune information de santé n'est demandée ni gardée, pour personne. <NuxtLink to="/confidentialite">Lire la politique de confidentialité complète</NuxtLink></p>
      </section>
      <section class="carte" aria-labelledby="titre-donnees">
        <h2 id="titre-donnees">Mes données</h2>
        <p v-if="etat" class="aide">
          Campagnes garde sur vous :
          <template v-if="!etat.garde.demande && !etat.garde.acces && !etat.garde.evenements">rien pour le moment.</template>
          <template v-else>
            {{ [etat.garde.demande ? 'votre demande d\'espace' : '', etat.garde.acces ? 'votre accès' : '', etat.garde.fiche ? 'votre fiche de bénévole' : '', etat.garde.missions ? `${etat.garde.missions} mission${etat.garde.missions > 1 ? 's' : ''}` : '', etat.garde.signalements ? `${etat.garde.signalements} signalement${etat.garde.signalements > 1 ? 's' : ''}` : '', etat.garde.messages ? `${etat.garde.messages} message${etat.garde.messages > 1 ? 's' : ''}` : '', etat.garde.propositions ? `${etat.garde.propositions} proposition${etat.garde.propositions > 1 ? 's' : ''} de votre structure` : '', etat.garde.evenements ? `${etat.garde.evenements} inscription${etat.garde.evenements > 1 ? 's' : ''} à un événement` : ''].filter(Boolean).join(', ') }}.
          </template>
          Aucune information de santé.
        </p>
        <div v-if="erreurDonnees" class="alerte alerte-erreur" role="alert">{{ erreurDonnees }}</div>
        <button type="button" class="bouton bouton-secondaire" :disabled="telechargement" @click="telechargerMesDonnees">
          Télécharger mes données
        </button>
        <button v-if="!suppression.ouverte" type="button" class="bouton bouton-discret danger" @click="suppression.ouverte = true">
          Supprimer mon compte…
        </button>
        <form v-else class="suppression" @submit.prevent="supprimer">
          <p>
            Votre compte sera anonymisé et vos sessions fermées. Votre demande, votre accès et votre fiche de bénévole
            seront effacés ; vos missions à venir annulées. Les missions déjà tenues restent comptées, sans votre nom ;
            un signalement que la direction suit encore reste, sans votre nom lui aussi.
            Des copies de sauvegarde chiffrées gardent encore ces données quelques semaines, avant d'être écrasées. C'est définitif.
          </p>
          <div v-if="suppression.erreur" class="alerte alerte-erreur" role="alert">{{ suppression.erreur }}</div>
          <div class="champ">
            <label for="mdp-suppression">Mot de passe</label>
            <input id="mdp-suppression" v-model="suppression.motDePasse" type="password" autocomplete="current-password" required>
          </div>
          <label class="case"><input v-model="suppression.confirme" type="checkbox" required> <span>Je veux supprimer mon compte</span></label>
          <div class="liens">
            <button type="submit" class="bouton danger-plein" :disabled="suppression.envoi || !suppression.confirme">Supprimer définitivement</button>
            <button type="button" class="bouton bouton-discret" @click="suppression.ouverte = false">Annuler</button>
          </div>
        </form>
      </section>
    </template>
  </section>
</template>

<style scoped>
.formulaire { max-width: 620px; display: grid; gap: 16px; }
.formulaire .carte { padding: 24px; display: grid; gap: 4px; justify-items: start; }
.formulaire .carte .champ { width: 100%; }
h1 { margin: 0 0 6px; }
.formulaire h2 { margin: 0 0 8px; font-size: 1.15rem; }
.liens { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
.danger { color: var(--danger); }
.danger-plein { background: var(--danger); }
.suppression { display: grid; gap: 8px; width: 100%; margin-top: 8px; padding-top: 12px; border-top: 1px solid var(--bordure); }
.suppression p { margin: 0; }
.sommaire { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.sommaire a { padding: 6px 12px; border-radius: 999px; background: var(--primaire-clair); color: var(--primaire-fonce); font-weight: 650; text-decoration: none; }
.sommaire a { display: inline-flex; align-items: center; min-height: 40px; }
.sortie-du-compte { margin: 10px 0 0 -10px; }
/* Sur un grand écran, « Se déconnecter » est déjà dans l'en-tête. */
@media (min-width: 720px) { .sortie-du-compte { display: none; } }
.sommaire a:hover { text-decoration: underline; }
.titre-rubrique { margin: 12px 0 -4px; font-size: 1.3rem; scroll-margin-top: 96px; }
.formulaire .carte { scroll-margin-top: 96px; }
.visibilite { margin: 0; padding-left: 1.2em; display: grid; gap: 6px; }
</style>
