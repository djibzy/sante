<script setup lang="ts">
import type { ApercuImport, ArticleApercu, PhotoAEnvoyer, ResultatImport } from '~/types/gestion'

useSeoMeta({ title: 'Importer depuis Excel', robots: 'noindex' })
const { appeler, telecharger } = useApiBoutique()

const apercu = ref<ApercuImport | null>(null)
const resultat = ref<ResultatImport | null>(null)
const erreur = ref('')
const travail = ref('') // ce qui est en cours, dit à l'écran
const photosChoisies = ref<File[]>([])
const envoi = reactive({ faites: 0, total: 0 })
const photosAjoutees = ref(0)
const photosRatees = ref<{ photo: PhotoAEnvoyer, raison: string }[]>([])

const ACTIONS: Record<ArticleApercu['action'], { nom: string, classe: string }> = {
  nouveau: { nom: 'Nouveau', classe: 'pastille-succes' },
  modifie: { nom: 'À compléter', classe: '' },
  inchange: { nom: 'Sans changement', classe: 'pastille-attente' },
  erreur: { nom: 'À corriger', classe: 'pastille-danger' },
}
const nombre = (action: ArticleApercu['action']) => (apercu.value?.articles ?? []).filter(a => a.action === action).length
const prets = computed(() => nombre('nouveau') + nombre('modifie'))
const pluriel = (n: number, mot: string) => `${n} ${mot.split(' ').map(m => (n > 1 ? `${m}s` : m)).join(' ')}`
// Ce qui bloque se lit en premier.
const articles = computed(() => [...(apercu.value?.articles ?? [])].sort((a, b) => Number(b.action === 'erreur') - Number(a.action === 'erreur')))

const resume = (a: ArticleApercu) => [
  a.rayon, a.prix !== null && formaterFcfa(a.prix), a.couleurs.join(', '), a.tailles.join(', '),
].filter(Boolean).join(' · ')

/** « Blouse Face.JPG » et « blouse face » désignent la même photo. */
const cleDeFichier = (nom: string) => nom.split(/[\\/]/).pop()!.normalize('NFC').trim().toLowerCase().replace(/\.(jpe?g|png|webp)$/, '')
const parNom = computed(() => new Map(photosChoisies.value.map(f => [cleDeFichier(f.name), f])))
const attendues = computed(() => [...new Set((apercu.value?.articles ?? []).filter(a => a.action !== 'erreur').flatMap(a => a.fichiers))])
const manquantes = computed(() => attendues.value.filter(nom => !parNom.value.has(cleDeFichier(nom))))

async function modele() {
  erreur.value = ''
  try {
    await telecharger('/api/v1/admin/import/modele.xlsx', 'articles-bibou.xlsx')
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

async function lire(evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  const fichier = champ.files?.[0]
  if (!fichier) return
  erreur.value = ''
  apercu.value = null
  resultat.value = null
  photosChoisies.value = []
  travail.value = 'Lecture du fichier…'
  try {
    const donnees = new FormData()
    donnees.append('fichier', fichier)
    apercu.value = await appeler<ApercuImport>('/api/v1/admin/import/apercu', { method: 'POST', body: donnees })
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    travail.value = ''
    champ.value = '' // le même fichier corrigé peut être choisi de nouveau
  }
}

async function enregistrer() {
  if (!apercu.value) return
  erreur.value = ''
  travail.value = 'Enregistrement des articles…'
  try {
    const fait = await appeler<ResultatImport>(`/api/v1/admin/import/${apercu.value.import_id}/enregistrer`, { method: 'POST' })
    resultat.value = fait
    apercu.value = null
    photosAjoutees.value = fait.photos
    await envoyerPhotos(fait.a_envoyer)
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    travail.value = ''
  }
}

/** Une photo à la fois : si la connexion coupe, seules les photos ratées sont à refaire. */
async function envoyerPhotos(liste: PhotoAEnvoyer[]) {
  photosRatees.value = []
  envoi.faites = 0
  envoi.total = liste.length
  travail.value = liste.length ? 'Envoi des photos…' : ''
  for (const photo of liste) {
    const donnees = new FormData()
    if (photo.couleur) donnees.append('couleur', photo.couleur)
    const fichier = photo.fichier ? parNom.value.get(cleDeFichier(photo.fichier)) : undefined
    if (photo.lien) donnees.append('lien', photo.lien)
    else if (fichier) donnees.append('fichier', fichier)
    try {
      if (!photo.lien && !fichier) throw new Error('photo non choisie')
      const { ajoutee } = await appeler<{ ajoutee: boolean }>(`/api/v1/admin/import/photos/${photo.produit_id}`, { method: 'POST', body: donnees })
      if (ajoutee) photosAjoutees.value++
    } catch (e) {
      photosRatees.value.push({ photo, raison: !photo.lien && !fichier ? 'Photo non choisie' : messageErreur(e) })
    }
    envoi.faites++
  }
  travail.value = ''
}

const choisirPhotos = (evenement: Event) => {
  photosChoisies.value = [...photosChoisies.value, ...((evenement.target as HTMLInputElement).files ?? [])]
}
</script>

<template>
  <section class="conteneur import">
    <AccesEquipe>
      <NuxtLink to="/gestion/catalogue" class="retour">Tout le catalogue</NuxtLink>
      <h1>Importer depuis Excel</h1>

      <div class="etapes">
        <div class="carte etape">
          <h2>1. Remplir le fichier</h2>
          <p>Une ligne par article. Collez la photo directement sur la ligne, ou écrivez le nom de son fichier.</p>
          <button type="button" class="bouton bouton-secondaire" @click="modele">Télécharger le modèle Excel</button>
        </div>
        <div class="carte etape">
          <h2>2. Choisir le fichier rempli</h2>
          <p>Vous verrez ce qui va changer avant d'enregistrer. Rien n'est supprimé de la boutique.</p>
          <label class="bouton" :class="{ occupe: travail }">
            {{ apercu || resultat ? 'Choisir un autre fichier' : 'Choisir le fichier' }}
            <input class="visuellement-cache" type="file" accept=".xlsx,.csv" :disabled="!!travail" @change="lire">
          </label>
        </div>
      </div>

      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="travail" class="carte travail" role="status">
        <strong>{{ travail }}</strong>
        <template v-if="envoi.total && resultat">
          <progress :value="envoi.faites" :max="envoi.total" aria-label="Photos envoyées" />
          <span>{{ envoi.faites }} sur {{ envoi.total }}. Gardez cette page ouverte.</span>
        </template>
      </div>

      <template v-if="apercu">
        <h2>3. Vérifier et enregistrer</h2>
        <p class="bilan">
          <span class="pastille pastille-succes">{{ nombre('nouveau') }} {{ nombre('nouveau') > 1 ? 'nouveaux' : 'nouveau' }}</span>
          <span v-if="nombre('modifie')" class="pastille">{{ nombre('modifie') }} à compléter</span>
          <span v-if="nombre('inchange')" class="pastille pastille-attente">{{ nombre('inchange') }} sans changement</span>
          <span v-if="nombre('erreur')" class="pastille pastille-danger">{{ nombre('erreur') }} à corriger</span>
        </p>
        <div v-if="apercu.erreurs.length" class="alerte alerte-erreur">
          <p v-for="e in apercu.erreurs" :key="e">{{ e }}</p>
        </div>

        <div v-if="attendues.length" class="carte photos-attendues">
          <h3>{{ pluriel(attendues.length, 'photo') }} à joindre</h3>
          <p>Votre fichier cite des photos par leur nom. Sélectionnez-les toutes ensemble.</p>
          <label class="bouton bouton-secondaire">
            Choisir les photos
            <input class="visuellement-cache" type="file" multiple accept="image/jpeg,image/png,image/webp" @change="choisirPhotos">
          </label>
          <p v-if="!manquantes.length" class="complet" role="status">Toutes les photos sont là.</p>
          <p v-else-if="photosChoisies.length" class="manque" role="status">Il manque : {{ manquantes.slice(0, 12).join(', ') }}<template v-if="manquantes.length > 12"> et {{ manquantes.length - 12 }} autres</template></p>
        </div>

        <ul class="articles">
          <li v-for="a in articles" :key="a.lignes[0]" class="carte article" :class="`article-${a.action}`">
            <div class="vignettes">
              <img v-for="(v, i) in a.vignettes" :key="i" :src="v" :alt="`Photo ${i + 1} de ${a.nom}`">
              <span v-if="!a.vignettes.length" class="sans-photo">{{ a.fichiers.length || a.liens ? pluriel(a.fichiers.length + a.liens, 'photo') : a.action === 'nouveau' || a.action === 'erreur' ? 'Sans photo' : 'Déjà en boutique' }}</span>
            </div>
            <div class="detail">
              <h3>{{ a.nom }} <span class="pastille" :class="ACTIONS[a.action].classe">{{ ACTIONS[a.action].nom }}</span></h3>
              <p class="resume">{{ resume(a) }}</p>
              <p v-for="e in a.erreurs" :key="e" class="erreur">{{ e }}</p>
              <p v-if="a.changements.length" class="changement">{{ a.changements.join(' · ') }}</p>
              <p v-for="t in a.alertes" :key="t" class="attention">{{ t }}</p>
            </div>
          </li>
        </ul>

        <div class="carte valider">
          <p v-if="nombre('erreur')">Les articles à corriger seront laissés de côté. Corrigez-les dans Excel, puis importez le fichier de nouveau : les autres ne seront pas créés en double.</p>
          <p v-if="manquantes.length">{{ pluriel(manquantes.length, 'photo') }} {{ manquantes.length > 1 ? 'ne sont pas jointes' : "n'est pas jointe" }} . Vous pourrez l'ajouter plus tard en important de nouveau ce fichier.</p>
          <button type="button" class="bouton" :disabled="!prets || !!travail" @click="enregistrer">
            {{ prets ? `Enregistrer ${pluriel(prets, 'article')}` : 'Rien à enregistrer' }}
          </button>
        </div>
      </template>

      <div v-if="resultat && !travail" class="carte fin" role="status">
        <h2>C'est enregistré</h2>
        <p>{{ pluriel(resultat.crees, 'article créé') }}, {{ pluriel(resultat.modifies, 'article complété') }}, {{ pluriel(photosAjoutees, 'photo ajoutée') }}.</p>
        <p v-if="resultat.laisses">{{ pluriel(resultat.laisses, 'article') }} {{ resultat.laisses > 1 ? 'laissés' : 'laissé' }} de côté, en erreur ou sans changement.</p>
        <p v-for="a in resultat.alertes" :key="a" class="attention">{{ a }}</p>
        <template v-if="photosRatees.length">
          <h3>{{ pluriel(photosRatees.length, 'photo') }} à refaire</h3>
          <ul class="ratees">
            <li v-for="(r, i) in photosRatees" :key="i"><strong>{{ r.photo.nom }}</strong> · {{ r.photo.fichier ?? r.photo.lien }} : {{ r.raison }}</li>
          </ul>
          <div class="actions">
            <label class="bouton bouton-secondaire">
              Choisir les photos
              <input class="visuellement-cache" type="file" multiple accept="image/jpeg,image/png,image/webp" @change="choisirPhotos">
            </label>
            <button type="button" class="bouton" @click="envoyerPhotos(photosRatees.map(r => r.photo))">Renvoyer ces photos</button>
          </div>
        </template>
        <NuxtLink to="/gestion/catalogue">Voir le catalogue</NuxtLink>
      </div>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.import { padding-top: 20px; }
.import h1 { margin: 8px 0 16px; }
.import h3 { margin: 0 0 4px; font-size: 1rem; }
.etapes { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); margin-bottom: 16px; }
.etape, .photos-attendues, .valider, .fin, .travail { padding: 20px; display: grid; justify-items: start; gap: 8px; align-content: start; }
.etape h2, .fin h2 { margin: 0; font-size: 1.15rem; }
.etape p, .valider p, .photos-attendues p, .fin p { margin: 0; }
.etape .bouton { margin-top: 4px; }
label.bouton { position: relative; }
label.bouton:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
label.occupe { opacity: 0.6; cursor: wait; }
.travail { margin-bottom: 16px; }
.travail progress { width: 100%; accent-color: var(--primaire); }
.bilan { display: flex; flex-wrap: wrap; gap: 8px; }
.photos-attendues { margin-bottom: 16px; }
.complet { color: var(--succes); font-weight: 650; }
.manque { color: var(--danger); overflow-wrap: anywhere; }
.articles { list-style: none; margin: 0 0 16px; padding: 0; display: grid; gap: 10px; }
.article { padding: 12px 16px; display: grid; grid-template-columns: 124px minmax(0, 1fr); gap: 16px; align-items: start; }
.vignettes { display: flex; flex-wrap: wrap; gap: 4px; }
.vignettes img { width: 60px; height: 60px; object-fit: contain; border-radius: 8px; background: var(--fond-doux); }
.vignettes img:only-child { width: 100%; height: 84px; }
.sans-photo { width: 100%; min-height: 60px; display: grid; place-items: center; border-radius: 8px; background: var(--fond-doux); color: var(--texte-doux); font-size: 0.85rem; }
.article h3 { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.article p { margin: 0 0 2px; font-size: 0.92rem; overflow-wrap: anywhere; }
.article .resume, .article .attention { color: var(--texte-doux); }
.article .erreur { color: var(--danger); font-weight: 600; }
.article-erreur { border-color: var(--danger); }
.ratees { margin: 0; padding-left: 18px; overflow-wrap: anywhere; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; }
@media (max-width: 560px) { .article { grid-template-columns: 72px minmax(0, 1fr); gap: 12px; } .vignettes img:only-child { height: 72px; } }
</style>
