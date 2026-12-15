<script setup lang="ts">
import type { Contenu, Fichier, ListeFichiers } from '~/types/campagnes'

// Les fichiers de la campagne : supports à diffuser, scripts, quiz, logos, preuves en totaux.
// Le pilotage dépose et décide à qui chaque fichier est remis ; la coordination lit. Un fichier
// joint à un contenu fait partie de sa version : le déposer ou le retirer la remet à valider.
// Une vidéo porte une miniature (l'aperçu montré aux bénévoles) ; vidéos et miniatures
// s'effacent du serveur un jour après la clôture de la campagne.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Fichiers', robots: 'noindex' })
const { appeler, telecharger } = useApiCampagnes()
const { quandPret, pilote } = useMoi()
const liste = ref<ListeFichiers | null>(null)
const contenus = ref<Contenu[]>([])
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const edite = ref<string | null>(null)
const champFichier = ref<HTMLInputElement | null>(null)
const champDossier = ref<HTMLInputElement | null>(null)
const champMiniature = ref<HTMLInputElement | null>(null)
const depot = reactive({
  fichiers: [] as File[], miniature: null as File | null, categorie: 'support', contenu_id: '', pour_benevoles: false,
  pour_partenaires: false, cibles: [] as string[], atteste: false,
})
const reglages = reactive({ nom: '', categorie: 'support', pour_benevoles: false, pour_partenaires: false, cibles: [] as string[] })
const avancement = ref<{ fait: number; total: number } | null>(null)
const echecs = ref<string[]>([])
const deposable = computed(() => pilote.value && campagne.value?.cycle !== 'archivee')
const estVideo = (f: File | null) => !!f && (f.type === 'video/mp4' || /\.(mp4|m4v)$/i.test(f.name))
const estImage = (f: File) => /^image\/(png|jpeg|webp)$/.test(f.type) || /\.(png|jpe?g|webp)$/i.test(f.name)
const racine = (f: File) => (f.webkitRelativePath || f.name).replace(/\.[^./]+$/, '').toLowerCase()
const plafondDe = (f: File) => (liste.value ? (estVideo(f) ? liste.value.video_taille_max : liste.value.taille_max) : 0)

// Les cibles du catalogue, regroupées par réseau, pour les cases à cocher.
const reseaux = computed(() => {
  const groupes = new Map<string, { nom: string; cibles: { cle: string; format: string }[] }>()
  for (const c of liste.value?.cibles ?? []) {
    const [nom = '', format = ''] = c.libelle.split(' · ')
    const cle = c.cle.split(':')[0] ?? c.cle
    if (!groupes.has(cle)) groupes.set(cle, { nom, cibles: [] })
    groupes.get(cle)!.cibles.push({ cle: c.cle, format })
  }
  return [...groupes.entries()].map(([cle, g]) => ({ cle, ...g }))
})

/**
 * Le lot à envoyer : dans un dossier, une image qui porte le nom d'une vidéo (clip.mp4 et
 * clip.jpg) devient sa miniature au lieu d'être déposée seule.
 */
const lot = computed(() => {
  const videos = new Map(depot.fichiers.filter(estVideo).map(v => [racine(v), v]))
  const vignettes = new Map<File, File>()
  for (const f of depot.fichiers) {
    const video = estImage(f) ? videos.get(racine(f)) : undefined
    if (video) vignettes.set(video, f)
  }
  const pris = new Set(vignettes.values())
  return depot.fichiers
    .filter(f => !pris.has(f))
    .map(f => ({ fichier: f, miniature: vignettes.get(f) ?? (depot.fichiers.length === 1 && estVideo(f) ? depot.miniature : null) }))
})
const tropLourds = computed(() => lot.value.filter(e => e.fichier.size > plafondDe(e.fichier)).map(e => e.fichier))
const uneSeuleVideo = computed(() => depot.fichiers.length === 1 && estVideo(depot.fichiers[0] ?? null))
const miniaturesTrouvees = computed(() => lot.value.filter(e => e.miniature && depot.fichiers.length > 1).length)

async function charger() {
  try {
    liste.value = await appeler<ListeFichiers>(`/api/v1/campagnes/${reference.value}/fichiers`)
    if (pilote.value) contenus.value = await appeler<Contenu[]>(`/api/v1/campagnes/${reference.value}/contenus`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

function choisir(evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  // Les fichiers cachés d'un dossier (.DS_Store, Thumbs.db) ne sont pas des supports.
  depot.fichiers = [...(champ.files ?? [])].filter(f => !f.name.startsWith('.') && f.name !== 'Thumbs.db')
  if (champ === champFichier.value && champDossier.value) champDossier.value.value = ''
  if (champ === champDossier.value && champFichier.value) champFichier.value.value = ''
  if (!uneSeuleVideo.value) depot.miniature = null
  echecs.value = []
}

function choisirMiniature(evenement: Event) {
  depot.miniature = (evenement.target as HTMLInputElement).files?.[0] ?? null
}

async function deposer() {
  const envois = lot.value.filter(e => !tropLourds.value.includes(e.fichier))
  if (!envois.length) return
  erreur.value = message.value = ''
  echecs.value = []
  envoi.value = true
  avancement.value = { fait: 0, total: envois.length }
  let reussis = 0
  let dernier = ''
  let nouvelleVersion = ''
  try {
    // Un fichier à la fois : sur un réseau mobile, mieux vaut une file qu'un embouteillage.
    for (const e of envois) {
      const corps = new FormData()
      corps.append('fichier', e.fichier)
      if (e.miniature) corps.append('miniature', e.miniature)
      corps.append('categorie', depot.categorie)
      if (depot.contenu_id) corps.append('contenu_id', depot.contenu_id)
      corps.append('pour_benevoles', String(depot.pour_benevoles))
      corps.append('pour_partenaires', String(depot.pour_partenaires))
      for (const c of depot.cibles) corps.append('cibles', c)
      corps.append('atteste', String(depot.atteste))
      try {
        const depose = await appeler<Fichier>(`/api/v1/campagnes/${reference.value}/fichiers`, { method: 'POST', body: corps })
        reussis += 1
        dernier = depose.nom
        if (depose.contenu) nouvelleVersion = depose.contenu
      } catch (err) {
        echecs.value.push(`${e.fichier.name} : ${messageApi(err)}`)
        if (estConflit(err)) break // place pleine ou nombre maximal : inutile d'insister
      }
      avancement.value = { fait: avancement.value.fait + 1, total: envois.length }
    }
    message.value = (reussis === 1 ? `« ${dernier} » déposé.` : `${reussis} fichiers déposés.`)
      + (nouvelleVersion ? ` Le contenu « ${nouvelleVersion} » a une nouvelle version, à valider.` : '')
    if (!echecs.value.length) {
      Object.assign(depot, { fichiers: [], miniature: null, contenu_id: '', atteste: false })
      for (const champ of [champFichier.value, champDossier.value, champMiniature.value]) if (champ) champ.value = ''
    }
  } finally {
    envoi.value = false
    avancement.value = null
    await charger()
  }
}

async function obtenir(f: Fichier) {
  erreur.value = ''
  try {
    await telecharger(`/api/v1/fichiers/${f.id}`, f.nom)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

function editer(f: Fichier) {
  erreur.value = message.value = ''
  edite.value = f.id
  Object.assign(reglages, { nom: f.nom, categorie: f.categorie, pour_benevoles: f.pour_benevoles, pour_partenaires: f.pour_partenaires, cibles: [...f.cibles] })
}

async function envoyer(action: () => Promise<unknown>, fait: string) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await action()
    message.value = fait
    edite.value = null
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) edite.value = null
  } finally {
    envoi.value = false
    await charger()
  }
}

const regler = (f: Fichier) => envoyer(
  () => appeler(`/api/v1/fichiers/${f.id}`, { method: 'PATCH', body: { ...reglages, revision_attendue: f.revision } }),
  `« ${reglages.nom} » : réglages enregistrés.`,
)

function changerMiniature(f: Fichier, evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  const image = champ.files?.[0]
  if (!image) return
  const corps = new FormData()
  corps.append('miniature', image)
  champ.value = ''
  return envoyer(
    () => appeler(`/api/v1/fichiers/${f.id}/miniature`, { method: 'PUT', body: corps }),
    `« ${f.nom} » : miniature enregistrée.`,
  )
}

const supprimer = (f: Fichier) => envoyer(
  () => appeler(`/api/v1/fichiers/${f.id}`, { method: 'DELETE' }),
  `« ${f.nom} » retiré.${f.contenu ? ` Le contenu « ${f.contenu} » est à valider de nouveau.` : ''}`,
)

quandPret(() => Promise.all([chargerCampagne(), charger()]), COORDINATION)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <h2>Fichiers</h2>
      <p class="rappel">
        Supports à diffuser, scripts, quiz, logos, preuves en totaux. Un fichier n'a pas d'adresse publique : il se télécharge ici, selon le rôle.
        <template v-if="liste"> {{ liste.place.fichiers }} fichier{{ liste.place.fichiers > 1 ? 's' : '' }}, {{ poids(liste.place.octets) }} sur {{ poids(liste.place.octets_max) }}.</template>
      </p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <form v-if="deposable && liste" class="carte fiche" @submit.prevent="deposer">
        <h3>Déposer un fichier</h3>
        <div class="grille-champs">
          <div class="champ large">
            <label for="fichier">Fichiers</label>
            <input id="fichier" ref="champFichier" type="file" multiple accept="image/png,image/jpeg,image/webp,application/pdf,audio/mpeg,audio/mp4,audio/ogg,video/mp4,.m4a,.mp3,.ogg" @change="choisir">
            <label for="dossier" class="aide">Ou tout un dossier :</label>
            <input id="dossier" ref="champDossier" type="file" webkitdirectory multiple @change="choisir">
            <span class="aide">{{ liste.types_admis }}, {{ poids(liste.taille_max) }} au plus ({{ poids(liste.video_taille_max) }} pour une vidéo). Plusieurs fichiers reçoivent les mêmes réglages. Dans un dossier, une image qui porte le nom d'une vidéo (clip.mp4 et clip.jpg) devient sa miniature. Une image est réenregistrée sans ses métadonnées (position, appareil).</span>
            <span v-if="depot.fichiers.length > 1" class="aide" role="status">
              {{ lot.length }} fichier{{ lot.length > 1 ? 's' : '' }} à déposer<template v-if="miniaturesTrouvees">, dont {{ miniaturesTrouvees }} vidéo{{ miniaturesTrouvees > 1 ? 's' : '' }} avec sa miniature</template>.
            </span>
            <span v-if="tropLourds.length" class="alerte alerte-erreur" role="alert">
              Trop lourd{{ tropLourds.length > 1 ? 's' : '' }}, ne {{ tropLourds.length > 1 ? 'seront' : 'sera' }} pas déposé{{ tropLourds.length > 1 ? 's' : '' }} : {{ tropLourds.map(f => `${f.name} (${poids(f.size)})`).join(', ') }}. Partagez-les plutôt par un lien.
            </span>
          </div>
          <div v-if="uneSeuleVideo" class="champ large">
            <label for="miniature">Miniature de la vidéo (facultatif)</label>
            <input id="miniature" ref="champMiniature" type="file" accept="image/png,image/jpeg,image/webp" @change="choisirMiniature">
            <span class="aide">L'image d'aperçu que les bénévoles voient avant de télécharger. La vidéo et sa miniature seront retirées du serveur {{ liste.videos_jours_apres_cloture > 1 ? `${liste.videos_jours_apres_cloture} jours` : 'un jour' }} après la clôture de la campagne.</span>
          </div>
          <div class="champ">
            <label for="categorie">Rangement</label>
            <select id="categorie" v-model="depot.categorie"><option v-for="c in liste.categories" :key="c.cle" :value="c.cle">{{ c.libelle }}</option></select>
          </div>
          <div v-if="campagne?.ouverte" class="champ">
            <label for="contenu">Joindre à un contenu</label>
            <select id="contenu" v-model="depot.contenu_id">
              <option value="">Aucun : fichier de la campagne</option>
              <option v-for="c in contenus" :key="c.id" :value="c.id">{{ c.titre }}</option>
            </select>
            <span class="aide">Joint à un contenu, le fichier fait partie de sa version : elle sera à valider de nouveau.</span>
          </div>
        </div>
        <fieldset class="cibles">
          <legend>Pour quels réseaux ?</legend>
          <p class="aide">Aucune case : le support vaut pour tous. Chaque bénévole reçoit la version faite pour le réseau et le format de sa publication.</p>
          <div class="reseaux">
            <div v-for="r in reseaux" :key="r.cle" class="reseau">
              <strong>{{ r.nom }}</strong>
              <label v-for="c in r.cibles" :key="c.cle" class="case"><input v-model="depot.cibles" type="checkbox" :value="c.cle"><span>{{ c.format }}</span></label>
            </div>
          </div>
        </fieldset>
        <label class="case"><input v-model="depot.pour_benevoles" type="checkbox"><span>Le remettre aux bénévoles de la campagne.</span></label>
        <label class="case"><input v-model="depot.pour_partenaires" type="checkbox"><span>Le remettre aux partenaires, dans leur espace.</span></label>
        <label class="case attestation"><input v-model="depot.atteste" type="checkbox" required><span>{{ liste.attestation }}</span></label>
        <div class="boutons"><button type="submit" class="bouton" :disabled="envoi || !lot.length || lot.length === tropLourds.length || !depot.atteste">
          {{ avancement ? `Dépôt ${avancement.fait} sur ${avancement.total}…` : lot.length > 1 ? `Déposer les ${lot.length} fichiers` : 'Déposer' }}
        </button></div>
        <div v-if="echecs.length" class="alerte alerte-erreur" role="alert">
          <p>Non déposés :</p>
          <ul><li v-for="e in echecs" :key="e">{{ e }}</li></ul>
        </div>
      </form>

      <p v-if="liste && !liste.fichiers.length" class="aide">Aucun fichier dans cette campagne.</p>
      <div class="liste-cartes">
        <article v-for="f in liste?.fichiers ?? []" :key="f.id" class="carte ligne">
          <header>
            <h3>{{ f.nom }}</h3>
            <span class="pastille">{{ poids(f.taille) }}</span>
          </header>
          <div v-if="f.type.startsWith('video/')" class="video">
            <MiniatureVideo v-if="f.miniature" :fichier-id="f.miniature.id" :nom="`Aperçu de ${f.nom}`" />
            <div>
              <p class="aide">{{ f.miniature ? 'Miniature montrée aux bénévoles.' : 'Pas encore de miniature.' }}</p>
              <p v-if="f.efface_le" class="aide efface">Campagne clôturée : retirée du serveur à partir du {{ formaterDateHeure(f.efface_le) }}.</p>
              <label v-if="deposable" class="bouton bouton-discret bouton-petit">
                {{ f.miniature ? 'Changer la miniature' : 'Ajouter une miniature' }}
                <input type="file" class="visuellement-cache" accept="image/png,image/jpeg,image/webp" :disabled="envoi" @change="changerMiniature(f, $event)">
              </label>
            </div>
          </div>
          <p class="aide">
            <template v-if="f.libelles_cibles.length">{{ f.libelles_cibles.join(', ') }} · </template>{{ f.libelle_categorie }} · déposé le {{ formaterDate(f.depose_le) }}<template v-if="f.contenu"> · joint à « {{ f.contenu }} »</template>
          </p>
          <p class="aide">
            Remis : {{ [f.pour_benevoles ? 'aux bénévoles' : '', f.pour_partenaires ? 'aux partenaires' : ''].filter(Boolean).join(' et ') || 'à la coordination seulement' }}
            · empreinte <code>{{ f.empreinte }}</code>
          </p>
          <form v-if="edite === f.id && liste" class="reglages" @submit.prevent="regler(f)">
            <div class="grille-champs">
              <div class="champ"><label :for="`nom-${f.id}`">Nom</label><input :id="`nom-${f.id}`" v-model="reglages.nom" required maxlength="150"></div>
              <div class="champ">
                <label :for="`categorie-${f.id}`">Rangement</label>
                <select :id="`categorie-${f.id}`" v-model="reglages.categorie"><option v-for="c in liste.categories" :key="c.cle" :value="c.cle">{{ c.libelle }}</option></select>
              </div>
            </div>
            <fieldset class="cibles">
              <legend>Pour quels réseaux ? (aucune case : pour tous)</legend>
              <div class="reseaux">
                <div v-for="r in reseaux" :key="r.cle" class="reseau">
                  <strong>{{ r.nom }}</strong>
                  <label v-for="c in r.cibles" :key="c.cle" class="case"><input v-model="reglages.cibles" type="checkbox" :value="c.cle"><span>{{ c.format }}</span></label>
                </div>
              </div>
            </fieldset>
            <label class="case"><input v-model="reglages.pour_benevoles" type="checkbox"><span>Remis aux bénévoles.</span></label>
            <label class="case"><input v-model="reglages.pour_partenaires" type="checkbox"><span>Remis aux partenaires.</span></label>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
              <button type="button" class="bouton bouton-discret" @click="edite = null">Fermer</button>
              <BoutonSupprimer :envoi="envoi" :question="`Retirer « ${f.nom} » ?`" @confirmer="supprimer(f)" />
            </div>
          </form>
          <div v-else class="boutons">
            <button type="button" class="bouton bouton-secondaire bouton-petit" @click="obtenir(f)">Télécharger</button>
            <button v-if="deposable" type="button" class="bouton bouton-discret" @click="editer(f)">Régler</button>
          </div>
        </article>
      </div>
    </AccesRole>
  </section>
</template>

<style scoped>
h2 { margin: 0 0 4px; }
.ligne h3 { overflow-wrap: anywhere; }
.attestation { margin-top: 6px; padding-top: 10px; border-top: 1px dashed var(--bordure); }
.reglages { border-top: 1px dashed var(--bordure); margin-top: 8px; padding-top: 12px; }
code { font-size: 0.85em; }
.cibles { border: 1px solid var(--bordure); border-radius: 10px; padding: 8px 12px 10px; margin: 8px 0; }
.cibles legend { font-weight: 600; padding: 0 4px; }
.reseaux { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px 16px; }
.reseau { display: grid; gap: 2px; }
.video { display: flex; gap: 12px; align-items: flex-start; margin: 4px 0 8px; }
.video p { margin: 0 0 4px; }
.efface { color: var(--alerte, #8a5a00); }
</style>
