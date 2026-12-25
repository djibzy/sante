<script setup lang="ts">
import type { MonEspace } from '~/types/professionnels'

// Envoyer son diplôme, le renvoyer après un refus ou, déjà vérifié, en envoyer un nouveau (autre
// métier, autre nom) : l'espace reste alors ouvert en attendant la réponse. Les photos sont réduites sur le téléphone.
useSeoMeta({ title: 'Faire vérifier mon diplôme', robots: 'noindex' })
const PHOTOS_MAX = 3
const { appeler } = useApiProfessionnels()
const { utilisateur } = useSession()
const espace = ref<MonEspace | null>(null)
const nouveau = computed(() => espace.value?.profil?.statut === 'valide')
const fiche = reactive({ nom: '', metier: '', specialite: '', lieu_travail: '', service: '', ville: '', numero_ordre: '', alertes_emploi: false, alertes_formation: false })
const photos = ref<{ fichier: Blob, apercu: string }[]>([])
const accepte = ref(false)
const erreur = ref('')
const envoi = ref(false)

async function charger() {
  erreur.value = ''
  try {
    espace.value = await appeler<MonEspace>('/api/v1/moi')
    const profil = espace.value.profil
    if (profil?.statut === 'suspendu') await navigateTo('/espace')
    else if (profil) for (const cle of Object.keys(fiche)) Object.assign(fiche, { [cle]: profil[cle as keyof typeof fiche] })
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

async function ajouter(evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  const choisies = [...(champ.files ?? [])].slice(0, PHOTOS_MAX - photos.value.length)
  for (const choisie of choisies) {
    // Assez grande pour que le modérateur lise le tampon et le numéro.
    const fichier = await reduireImage(choisie, 2200, 0.85)
    photos.value.push({ fichier, apercu: URL.createObjectURL(fichier) })
  }
  champ.value = ''
}
function enlever(rang: number) {
  URL.revokeObjectURL(photos.value[rang]!.apercu)
  photos.value.splice(rang, 1)
}
onBeforeUnmount(() => photos.value.forEach(p => URL.revokeObjectURL(p.apercu)))

async function valider() {
  erreur.value = ''
  if (!photos.value.length) {
    erreur.value = 'Ajoutez au moins une photo de votre diplôme.'
    return
  }
  envoi.value = true
  try {
    const corps = new FormData()
    const { nom, metier, specialite, numero_ordre, ...lieu } = fiche
    corps.append('donnees', JSON.stringify({ metier, specialite, numero_ordre, ...(nouveau.value ? { nom } : lieu) }))
    corps.append('accepte_notice', String(accepte.value))
    photos.value.forEach((p, n) => corps.append('photos', p.fichier, `diplome-${n + 1}.jpg`))
    await appeler(nouveau.value ? '/api/v1/moi/changement' : '/api/v1/demande', { method: 'POST', body: corps })
    await navigateTo('/espace')
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="charger">
      <h1>{{ nouveau ? 'Envoyer un nouveau diplôme' : 'Faire vérifier mon diplôme' }}</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="!espace" class="aide" role="status">Chargement…</p>
      <p v-else-if="!espace.depots_ouverts" class="alerte alerte-info" role="status">
        Les demandes ne sont pas encore ouvertes. Votre compte est prêt : revenez bientôt.
      </p>
      <form v-else class="carte bloc" @submit.prevent="valider">
        <p v-if="espace.profil?.statut === 'refuse'" class="alerte alerte-info">Votre demande précédente n'a pas été acceptée : {{ espace.profil.motif }}</p>
        <p v-else-if="espace.changement?.statut === 'refuse'" class="alerte alerte-info">Votre dernier envoi n'a pas été accepté : {{ espace.changement.motif }}</p>
        <p v-else-if="espace.changement || (espace.profil && !nouveau)" class="alerte alerte-info">Une demande est déjà envoyée. Celle-ci la remplacera.</p>
        <template v-if="nouveau">
          <p>Vous changez de métier ou de nom ? Votre espace reste ouvert pendant la vérification.</p>
          <div class="champ"><label for="nom">Prénom et nom</label><input id="nom" v-model="fiche.nom" required minlength="2" maxlength="120"><span class="aide">Celui écrit sur le diplôme.</span></div>
        </template>
        <p v-else>Demande au nom de <strong>{{ utilisateur?.nom }}</strong>. Il doit être celui du diplôme.</p>
        <div class="champ">
          <label for="metier">Métier</label>
          <select id="metier" v-model="fiche.metier" required>
            <option value="" disabled>Choisissez</option>
            <option v-for="(nom, cle) in METIERS" :key="cle" :value="cle">{{ nom }}</option>
          </select>
        </div>
        <div class="champ"><label for="specialite">Spécialité (facultatif)</label><input id="specialite" v-model="fiche.specialite" maxlength="120"></div>
        <div v-if="!nouveau" class="champ"><label for="lieu">Lieu de travail</label><input id="lieu" v-model="fiche.lieu_travail" required minlength="2" maxlength="160" placeholder="Hôpital, CSCom, clinique, ou « sans poste »"></div>
        <div v-if="!nouveau" class="grille-champs">
          <div class="champ"><label for="service">Service (facultatif)</label><input id="service" v-model="fiche.service" maxlength="120"></div>
          <div class="champ"><label for="ville">Ville</label><input id="ville" v-model="fiche.ville" required minlength="2" maxlength="80"></div>
        </div>
        <div class="champ">
          <label for="ordre">Numéro au tableau de l'Ordre (facultatif)</label>
          <input id="ordre" v-model="fiche.numero_ordre" maxlength="40">
          <span class="aide">Il aide le modérateur à vérifier plus vite.</span>
        </div>
        <h2>Photo du diplôme</h2>
        <p class="aide">À plat, bien éclairé, avec le nom, le tampon et le numéro lisibles. {{ PHOTOS_MAX }} photos au plus. N'envoyez aucun autre document.</p>
        <ul v-if="photos.length" class="photos">
          <li v-for="(p, n) in photos" :key="p.apercu">
            <img :src="p.apercu" :alt="`Photo ${n + 1} de votre diplôme`">
            <button type="button" class="bouton bouton-discret danger" :aria-label="`Enlever la photo ${n + 1}`" @click="enlever(n)">Enlever</button>
          </li>
        </ul>
        <div v-if="photos.length < PHOTOS_MAX" class="champ">
          <label for="photos">Ajouter une photo</label>
          <input id="photos" type="file" accept="image/jpeg,image/png,image/webp" multiple @change="ajouter">
        </div>
        <template v-if="!nouveau">
          <h2>Alertes par Telegram</h2>
          <label class="case"><input v-model="fiche.alertes_emploi" type="checkbox"> <span>Me prévenir des offres d'emploi pour mon métier</span></label>
          <label class="case"><input v-model="fiche.alertes_formation" type="checkbox"> <span>Me prévenir des formations continues</span></label>
        </template>
        <hr>
        <label class="case">
          <input v-model="accepte" type="checkbox" required>
          <span>J'ai lu <NuxtLink to="/confidentialite" target="_blank">ce que devient mon diplôme</NuxtLink>, je l'accepte, et ce diplôme est bien le mien.</span>
        </label>
        <button type="submit" class="bouton bouton-large" :disabled="envoi">{{ envoi ? 'Envoi en cours…' : 'Envoyer ma demande' }}</button>
      </form>
    </AccesCompte>
  </section>
</template>

<style scoped>
.photos { list-style: none; margin: 0 0 16px; padding: 0; display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); }
.photos img { width: 100%; height: 150px; object-fit: cover; border-radius: 10px; border: 1px solid var(--bordure); }
.champ input[type='file'] { padding: 9px; }
hr { border: 0; border-top: 1px solid var(--bordure); margin: 4px 0 18px; }
</style>
