<script setup lang="ts">
import type { Analyse, Contenu, Fichier, LigneReseaux, ListeFichiers, Rattrapage } from '~/types/campagnes'

// Les fichiers de la campagne : supports à diffuser, scripts, quiz, logos, preuves en totaux.
// Le pilotage dépose et décide à qui chaque fichier est remis ; la coordination lit. Un fichier
// joint à un contenu fait partie de sa version : le déposer ou le retirer la remet à valider.
// Une vidéo porte une miniature (l'aperçu montré aux bénévoles) ; vidéos et miniatures
// s'effacent du serveur un jour après la clôture de la campagne.
//
// On dépose un dossier entier sans le trier : le navigateur mesure chaque fichier, le serveur
// propose ses réseaux (vertical : TikTok, Reels, stories, statut WhatsApp…) et son jour (lu dans
// « J16_Mer-16-dec »), et un tableau les montre avant l'envoi. Un même fichier ne part qu'une fois.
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
  miniature: null as File | null, categorie: 'support', contenu_id: '', pour_benevoles: false,
  pour_partenaires: false, atteste: false,
})
const reglages = reactive({ nom: '', categorie: 'support', pour_benevoles: false, pour_partenaires: false, cibles: [] as string[], jour: '' })
const avancement = ref<{ fait: number; total: number } | null>(null)
const echecs = ref<string[]>([])
const deposable = computed(() => pilote.value && campagne.value?.cycle !== 'archivee')
const estVideo = (f: File | null) => !!f && (f.type === 'video/mp4' || /\.(mp4|m4v)$/i.test(f.name))
const estImage = (f: File) => /^image\/(png|jpeg|webp)$/.test(f.type) || /\.(png|jpe?g|webp)$/i.test(f.name)
const ADMIS = /\.(png|jpe?g|webp|pdf|mp3|m4a|ogg|mp4|m4v)$/i
const TYPES: Record<string, string> = {
  png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp', pdf: 'application/pdf',
  mp3: 'audio/mpeg', m4a: 'audio/mp4', ogg: 'audio/ogg', mp4: 'video/mp4', m4v: 'video/mp4',
}
const typeDe = (f: File) => f.type || TYPES[f.name.split('.').pop()?.toLowerCase() ?? ''] || ''
const cheminDe = (f: File) => f.webkitRelativePath || f.name
const dossierDe = (chemin: string) => chemin.split('/').slice(0, -1).join('/')
const racine = (nom: string) => nom.replace(/\.[^./]+$/, '').toLowerCase()
const plafondDe = (f: File) => (liste.value ? (estVideo(f) ? liste.value.video_taille_max : liste.value.taille_max) : 0)

// Les cibles du catalogue, regroupées par réseau, pour les cases à cocher des réglages.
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

// Le lot préparé : une ligne du tableau par fichier à déposer, avec son fichier et sa miniature.
const lignes = ref<LigneReseaux[]>([])
const envois = new Map<string, { fichier: File; miniature: File | null; chemin: string }>()
const ignores = ref<string[]>([])
const doublons = ref(0)
const analyse = ref(false)
const unSeulFichier = computed(() => lignes.value.length === 1)
const uneSeuleVideo = computed(() => unSeulFichier.value && estVideo(envois.get(lignes.value[0]?.cle ?? '')?.fichier ?? null))
const aEnvoyer = computed(() => lignes.value.filter(l => l.garder))
const tropLourds = computed(() => aEnvoyer.value.map(l => envois.get(l.cle)!.fichier).filter(f => f.size > plafondDe(f)))
const miniaturesTrouvees = computed(() => aEnvoyer.value.filter(l => l.miniature).length)

async function charger() {
  try {
    liste.value = await appeler<ListeFichiers>(`/api/v1/campagnes/${reference.value}/fichiers`)
    if (pilote.value) contenus.value = await appeler<Contenu[]>(`/api/v1/campagnes/${reference.value}/contenus`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

/** Largeur et hauteur, mesurées dans le navigateur sans rien envoyer (rien pour un PDF ou un son). */
async function mesurer(f: File): Promise<[number, number] | null> {
  try {
    if (estImage(f)) {
      const image = await createImageBitmap(f)
      const taille: [number, number] = [image.width, image.height]
      image.close()
      return taille
    }
    if (estVideo(f)) {
      return await new Promise((resoudre) => {
        const video = document.createElement('video')
        const adresse = URL.createObjectURL(f)
        let fini = false
        const finir = (taille: [number, number] | null) => {
          if (fini) return
          fini = true
          URL.revokeObjectURL(adresse)
          video.removeAttribute('src')
          resoudre(taille)
        }
        video.preload = 'metadata'
        video.muted = true
        video.onloadedmetadata = () => finir(video.videoWidth && video.videoHeight ? [video.videoWidth, video.videoHeight] : null)
        video.onerror = () => finir(null)
        setTimeout(() => finir(null), 8000)
        video.src = adresse
      })
    }
  } catch {
    return null
  }
  return null
}

/** Mesurer tout un dossier, quatre fichiers à la fois. */
async function mesurerTout(fichiers: File[]): Promise<([number, number] | null)[]> {
  const tailles: ([number, number] | null)[] = new Array(fichiers.length).fill(null)
  let suivant = 0
  const ouvrier = async () => {
    while (suivant < fichiers.length) {
      const i = suivant++
      tailles[i] = await mesurer(fichiers[i]!)
    }
  }
  await Promise.all([ouvrier(), ouvrier(), ouvrier(), ouvrier()])
  return tailles
}

function viderLeLot() {
  lignes.value = []
  envois.clear()
  ignores.value = []
  doublons.value = 0
}

async function choisir(evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  // Les fichiers cachés d'un dossier (.DS_Store, Thumbs.db) ne sont pas des supports.
  const tous = [...(champ.files ?? [])].filter(f => !f.name.startsWith('.') && f.name !== 'Thumbs.db')
  if (champ === champFichier.value && champDossier.value) champDossier.value.value = ''
  if (champ === champDossier.value && champFichier.value) champFichier.value.value = ''
  viderLeLot()
  depot.miniature = null
  echecs.value = []
  erreur.value = message.value = ''
  // Légendes, fiches à faire valider (.txt) : rien à déposer, on le dit.
  ignores.value = tous.filter(f => !ADMIS.test(f.name)).map(cheminDe)
  const admis = tous.filter(f => ADMIS.test(f.name))
  if (!admis.length) return
  analyse.value = true
  try {
    const tailles = await mesurerTout(admis)
    const propositions: Analyse['fichiers'] = []
    for (let i = 0; i < admis.length; i += 500) {
      const morceau = admis.slice(i, i + 500).map((f, j) => ({
        chemin: cheminDe(f), type: typeDe(f), largeur: tailles[i + j]?.[0] ?? null, hauteur: tailles[i + j]?.[1] ?? null,
      }))
      const reponse = await appeler<Analyse>(`/api/v1/campagnes/${reference.value}/fichiers/analyse`, { method: 'POST', body: { fichiers: morceau } })
      propositions.push(...reponse.fichiers)
    }
    preparer(admis.map((f, i) => ({ fichier: f, taille: tailles[i] ?? null, proposition: propositions[i]! })))
  } catch (e) {
    erreur.value = messageApi(e)
    viderLeLot()
  } finally {
    analyse.value = false
  }
}

type Element = { fichier: File; taille: [number, number] | null; proposition: Analyse['fichiers'][number] }

/**
 * Du dossier choisi au tableau : un fichier présent deux fois (même nom, même poids : le dossier
 * du jour et sa copie triée) ne part qu'une fois, en gardant la copie qui dit son jour ; une
 * couverture rejoint la vidéo de son dossier, une image au nom d'une vidéo (clip.mp4 et clip.jpg)
 * aussi ; le reste devient une ligne.
 */
function preparer(elements: Element[]) {
  const uniques = new Map<string, Element>()
  for (const e of elements) {
    const cle = `${e.fichier.name}|${e.fichier.size}`
    const deja = uniques.get(cle)
    if (!deja) uniques.set(cle, e)
    else {
      doublons.value += 1
      if (!deja.proposition.jour && e.proposition.jour) uniques.set(cle, e)
    }
  }
  const restants = [...uniques.values()]
  const videos = restants.filter(e => estVideo(e.fichier))
  const miniatures = new Map<Element, Element>()
  const prises = new Set<Element>()
  // Une couverture, dans un dossier qui n'a qu'une vidéo, en devient la miniature.
  for (const e of restants.filter(x => x.proposition.couverture)) {
    const voisines = videos.filter(v => dossierDe(cheminDe(v.fichier)) === dossierDe(cheminDe(e.fichier)))
    if (voisines.length === 1 && !miniatures.has(voisines[0]!)) {
      miniatures.set(voisines[0]!, e)
      prises.add(e)
    }
  }
  // Une image qui porte le nom d'une vidéo : sa miniature, ou un doublon si elle en a déjà une.
  const parNom = new Map(videos.map(v => [racine(v.fichier.name), v]))
  for (const e of restants.filter(x => estImage(x.fichier) && !prises.has(x))) {
    const video = parNom.get(racine(e.fichier.name))
    if (!video) continue
    if (!miniatures.has(video)) miniatures.set(video, e)
    else doublons.value += 1
    prises.add(e)
  }
  const nouvelles: LigneReseaux[] = []
  restants.filter(e => !prises.has(e)).forEach((e, i) => {
    const chemin = cheminDe(e.fichier)
    const cle = `${i}:${chemin}`
    const miniature = miniatures.get(e)?.fichier ?? null
    envois.set(cle, { fichier: e.fichier, miniature, chemin })
    nouvelles.push({
      cle, nom: e.fichier.name, dossier: dossierDe(chemin), type: typeDe(e.fichier),
      largeur: e.taille?.[0] ?? null, hauteur: e.taille?.[1] ?? null,
      libelle_forme: e.proposition.libelle_forme, compatibles: e.proposition.compatibles,
      cibles: [...e.proposition.cibles], jour: e.proposition.jour, garder: true,
      miniature: miniature?.name ?? '', corrigee: false,
    })
  })
  // Rangées par jour, puis par dossier et par nom : le tableau se lit comme le calendrier.
  nouvelles.sort((a, b) => (a.jour ?? '9999').localeCompare(b.jour ?? '9999') || a.dossier.localeCompare(b.dossier) || a.nom.localeCompare(b.nom))
  lignes.value = nouvelles
}

function choisirMiniature(evenement: Event) {
  depot.miniature = (evenement.target as HTMLInputElement).files?.[0] ?? null
}

async function deposer() {
  const parts = aEnvoyer.value.filter(l => !tropLourds.value.includes(envois.get(l.cle)!.fichier))
  if (!parts.length) return
  erreur.value = message.value = ''
  echecs.value = []
  envoi.value = true
  avancement.value = { fait: 0, total: parts.length }
  let reussis = 0
  let deja = 0
  let dernier = ''
  let nouvelleVersion = ''
  try {
    // Un fichier à la fois : sur un réseau mobile, mieux vaut une file qu'un embouteillage.
    for (const l of parts) {
      const e = envois.get(l.cle)!
      const corps = new FormData()
      corps.append('fichier', e.fichier)
      const miniature = e.miniature ?? (unSeulFichier.value && estVideo(e.fichier) ? depot.miniature : null)
      if (miniature) corps.append('miniature', miniature)
      corps.append('categorie', depot.categorie)
      if (depot.contenu_id) corps.append('contenu_id', depot.contenu_id)
      corps.append('pour_benevoles', String(depot.pour_benevoles))
      corps.append('pour_partenaires', String(depot.pour_partenaires))
      for (const c of l.cibles) corps.append('cibles', c)
      if (l.jour) corps.append('jour', l.jour)
      corps.append('chemin', e.chemin.slice(-500))
      // Une ligne que personne n'a touchée et qui n'a rien de proposé : le serveur mesure à son tour.
      corps.append('detecter', String(!l.corrigee && !l.cibles.length))
      corps.append('une_fois', 'true')
      corps.append('atteste', String(depot.atteste))
      try {
        const depose = await appeler<Fichier>(`/api/v1/campagnes/${reference.value}/fichiers`, { method: 'POST', body: corps })
        if (depose.deja_depose) deja += 1
        else reussis += 1
        dernier = depose.nom
        if (depose.contenu) nouvelleVersion = depose.contenu
      } catch (err) {
        echecs.value.push(`${l.nom} : ${messageApi(err)}`)
        if (estConflit(err)) break // place pleine ou nombre maximal : inutile d'insister
      }
      avancement.value = { fait: avancement.value.fait + 1, total: parts.length }
    }
    message.value = [
      reussis === 1 && !deja ? `« ${dernier} » déposé.` : reussis ? `${reussis} fichier${reussis > 1 ? 's' : ''} déposé${reussis > 1 ? 's' : ''}.` : '',
      deja ? `${deja} ${deja > 1 ? 'étaient' : 'était'} déjà sur le site : gardé${deja > 1 ? 's' : ''} une fois, réseaux et jour complétés s'il en manquait.` : '',
      nouvelleVersion ? `Le contenu « ${nouvelleVersion} » a une nouvelle version, à valider.` : '',
    ].filter(Boolean).join(' ')
    if (!echecs.value.length) {
      viderLeLot()
      Object.assign(depot, { miniature: null, contenu_id: '', atteste: false })
      for (const champ of [champFichier.value, champDossier.value, champMiniature.value]) if (champ) champ.value = ''
    }
  } finally {
    envoi.value = false
    avancement.value = null
    await charger()
  }
}

// Le rattrapage : les supports déjà déposés sans réseau, mesurés sur le serveur, à vérifier.
const aRattraper = computed(() => (liste.value?.fichiers ?? []).filter(f => f.categorie === 'support' && !f.cibles.length
  && (/^(image|video)\//.test(f.type) || f.type === 'application/pdf')).length)
const rattrapage = ref<LigneReseaux[] | null>(null)
const revisions = new Map<string, number>()

async function proposerRattrapage() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const reponse = await appeler<Rattrapage>(`/api/v1/campagnes/${reference.value}/fichiers/rattrapage`)
    revisions.clear()
    rattrapage.value = reponse.fichiers.map((p) => {
      revisions.set(p.id, p.revision)
      return {
        cle: p.id, nom: p.nom, dossier: '', type: p.type, largeur: p.largeur, hauteur: p.hauteur,
        libelle_forme: p.libelle_forme, compatibles: p.compatibles, cibles: [...p.cibles], jour: p.jour,
        garder: true, miniature: '', corrigee: false,
      }
    })
    if (!rattrapage.value.length) {
      message.value = 'Aucun support sans réseau.'
      rattrapage.value = null
    }
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

const enregistrerRattrapage = () => envoyer(async () => {
  const fichiers = (rattrapage.value ?? []).filter(l => l.garder)
    .map(l => ({ id: l.cle, cibles: l.cibles, jour: l.jour, revision_attendue: revisions.get(l.cle) }))
  await appeler(`/api/v1/campagnes/${reference.value}/fichiers/reglages`, { method: 'POST', body: { fichiers } })
  rattrapage.value = null
}, 'Réseaux et jours enregistrés.')

// La liste, rangée par jour de publication ; les fichiers sans jour à la fin.
const jourLong = new Intl.DateTimeFormat('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' })
const nomDuJour = (iso: string) => {
  const texte = jourLong.format(new Date(`${iso.slice(0, 10)}T00:00:00Z`))
  return texte.charAt(0).toUpperCase() + texte.slice(1)
}
const groupes = computed(() => {
  const parJour = new Map<string, Fichier[]>()
  for (const f of liste.value?.fichiers ?? []) {
    const cle = f.jour ?? ''
    if (!parJour.has(cle)) parJour.set(cle, [])
    parJour.get(cle)!.push(f)
  }
  return [...parJour.entries()]
    .sort(([a], [b]) => (a || '9999').localeCompare(b || '9999'))
    .map(([jour, fichiers]) => ({ jour, titre: jour ? nomDuJour(jour) : 'Sans jour', fichiers }))
})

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
  Object.assign(reglages, { nom: f.nom, categorie: f.categorie, pour_benevoles: f.pour_benevoles, pour_partenaires: f.pour_partenaires, cibles: [...f.cibles], jour: f.jour ?? '' })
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
  () => appeler(`/api/v1/fichiers/${f.id}`, { method: 'PATCH', body: { ...reglages, jour: reglages.jour || null, revision_attendue: f.revision } }),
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
        <h3>Déposer des fichiers</h3>
        <div class="grille-champs">
          <div class="champ large">
            <label for="dossier">Tout un dossier, sans le trier</label>
            <input id="dossier" ref="champDossier" type="file" webkitdirectory multiple :disabled="analyse || envoi" @change="choisir">
            <label for="fichier" class="aide">Ou des fichiers :</label>
            <input id="fichier" ref="champFichier" type="file" multiple accept="image/png,image/jpeg,image/webp,application/pdf,audio/mpeg,audio/mp4,audio/ogg,video/mp4,.m4a,.mp3,.ogg" :disabled="analyse || envoi" @change="choisir">
            <span class="aide">
              Glissez la semaine entière : chaque fichier est mesuré, et ses réseaux sont proposés d'après son format (vertical 9:16 : TikTok, Reels, stories, Shorts, statut WhatsApp ; 4:5 ou carré : fils Instagram et Facebook ; horizontal : Facebook, LinkedIn, YouTube ; PDF : LinkedIn) et son nom. Le jour se lit dans le dossier (« J16_Mer-16-dec »). Un fichier présent deux fois ne part qu'une fois ; une couverture devient la miniature de la vidéo de son dossier.
              {{ liste.types_admis }}, {{ poids(liste.taille_max) }} au plus ({{ poids(liste.video_taille_max) }} pour une vidéo). Une image est réenregistrée sans ses métadonnées (position, appareil).
            </span>
            <span v-if="analyse" class="aide" role="status">Mesure des fichiers et lecture des formats…</span>
            <span v-if="lignes.length || ignores.length || doublons" class="aide" role="status">
              {{ lignes.length }} fichier{{ lignes.length > 1 ? 's' : '' }} à vérifier<template v-if="miniaturesTrouvees">, dont {{ miniaturesTrouvees }} vidéo{{ miniaturesTrouvees > 1 ? 's' : '' }} avec sa miniature</template>.
              <template v-if="doublons"> {{ doublons }} en double, laissé{{ doublons > 1 ? 's' : '' }} de côté.</template>
              <template v-if="ignores.length"> {{ ignores.length }} non déposable{{ ignores.length > 1 ? 's' : '' }} (légendes, textes) : {{ ignores.slice(0, 3).map(c => c.split('/').pop()).join(', ') }}{{ ignores.length > 3 ? '…' : '' }}</template>
            </span>
            <span v-if="tropLourds.length" class="alerte alerte-erreur" role="alert">
              Trop lourd{{ tropLourds.length > 1 ? 's' : '' }}, ne {{ tropLourds.length > 1 ? 'seront' : 'sera' }} pas déposé{{ tropLourds.length > 1 ? 's' : '' }} : {{ tropLourds.map(f => `${f.name} (${poids(f.size)})`).join(', ') }}. Partagez-les plutôt par un lien.
            </span>
          </div>
          <div v-if="uneSeuleVideo && !lignes[0]?.miniature" class="champ large">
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
        <template v-if="lignes.length">
          <h4>À vérifier avant de déposer</h4>
          <TableauReseaux :lignes="lignes" :cibles="liste.cibles" legende="Fichiers à déposer, avec leurs réseaux et leur jour" />
        </template>
        <label class="case"><input v-model="depot.pour_benevoles" type="checkbox"><span>Les remettre aux bénévoles de la campagne.</span></label>
        <label class="case"><input v-model="depot.pour_partenaires" type="checkbox"><span>Les remettre aux partenaires, dans leur espace.</span></label>
        <label class="case attestation"><input v-model="depot.atteste" type="checkbox" required><span>{{ liste.attestation }}</span></label>
        <div class="boutons"><button type="submit" class="bouton" :disabled="envoi || analyse || !aEnvoyer.length || aEnvoyer.length === tropLourds.length || !depot.atteste">
          {{ avancement ? `Dépôt ${avancement.fait} sur ${avancement.total}…` : aEnvoyer.length > 1 ? `Valider et déposer les ${aEnvoyer.length} fichiers` : 'Valider et déposer' }}
        </button></div>
        <div v-if="echecs.length" class="alerte alerte-erreur" role="alert">
          <p>Non déposés :</p>
          <ul><li v-for="e in echecs" :key="e">{{ e }}</li></ul>
        </div>
      </form>

      <section v-if="deposable && liste && (aRattraper || rattrapage)" class="carte fiche">
        <h3>Supports déposés sans réseau</h3>
        <template v-if="!rattrapage">
          <p class="aide">{{ aRattraper }} support{{ aRattraper > 1 ? 's' : '' }} sans réseau {{ aRattraper > 1 ? 'valent' : 'vaut' }} aujourd'hui pour tous. Le site peut les mesurer et proposer leurs réseaux ; vous vérifiez avant d'enregistrer. Pour leur jour, déposez de nouveau le dossier de la semaine : les fichiers déjà là ne sont pas copiés, ils sont complétés.</p>
          <div class="boutons"><button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="proposerRattrapage">Proposer leurs réseaux</button></div>
        </template>
        <template v-else>
          <TableauReseaux :lignes="rattrapage" :cibles="liste.cibles" legende="Supports déjà déposés, réseaux proposés" />
          <div class="boutons">
            <button type="button" class="bouton" :disabled="envoi || !rattrapage.some(l => l.garder)" @click="enregistrerRattrapage">Valider et enregistrer</button>
            <button type="button" class="bouton bouton-discret" @click="rattrapage = null">Fermer</button>
          </div>
        </template>
      </section>

      <p v-if="liste && !liste.fichiers.length" class="aide">Aucun fichier dans cette campagne.</p>
      <section v-for="g in groupes" :key="g.jour" class="groupe-jour">
        <h3 v-if="groupes.length > 1 || g.jour" class="titre-jour">{{ g.titre }} <span class="aide">· {{ g.fichiers.length }} fichier{{ g.fichiers.length > 1 ? 's' : '' }}</span></h3>
      <div class="liste-cartes">
        <article v-for="f in g.fichiers" :key="f.id" class="carte ligne">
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
            <template v-if="f.libelles_cibles.length">{{ f.libelles_cibles.join(', ') }} · </template><template v-else>Pour tous les réseaux · </template><template v-if="f.largeur && f.hauteur">{{ f.largeur }} × {{ f.hauteur }} · </template>{{ f.libelle_categorie }} · déposé le {{ formaterDate(f.depose_le) }}<template v-if="f.contenu"> · joint à « {{ f.contenu }} »</template>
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
              <div class="champ">
                <label :for="`jour-${f.id}`">Jour de publication</label>
                <ChampDate :id="`jour-${f.id}`" v-model="reglages.jour" />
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
      </section>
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
.groupe-jour { margin-top: 16px; }
.titre-jour { margin: 0 0 8px; font-size: 1.05rem; }
.fiche h4 { margin: 12px 0 4px; }
</style>
