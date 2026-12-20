<script setup lang="ts">
import type { AnalyseFichierKit, ContenuValide, LectureDossier, Plan } from '~/types/campagnes'

// « Nouvelle publication », sur un seul écran, comme on publie sur Facebook : le kit d'abord
// (vidéos, affiches, sons, documents, un fichier ou tout un dossier), le message, les réseaux en
// pastilles, une légende adaptée par réseau si l'on veut, le lien de son compte sur chaque réseau,
// les comptes à identifier, et l'aperçu de ce que le bénévole recevra. Chaque fichier est classé
// tout seul d'après sa forme (vertical : TikTok, Reels, stories, statut ; carré : publication
// Facebook et Instagram) : les réseaux qui l'acceptent se cochent d'eux-mêmes, et un réseau coché
// qu'aucun fichier ne sert est signalé. Un bouton envoie ; « Programmer » et « Brouillon » attendent derrière
// la flèche. L'API décide si la mission s'ouvre tout de suite (le propriétaire, une direction qui
// publie seule) ou si elle attend l'accord du propriétaire.
const props = defineProps<{
  reference: string
  debut: string | null
  fin: string | null
  relecture: boolean
  // Les textes déjà validés, que la coordination peut reprendre ; vide pour un partenaire.
  textes?: ContenuValide[]
  // Les réseaux cochés d'avance (« reseau|format »), ceux de la dernière mission.
  reseauxParDefaut?: string[]
}>()
const emit = defineEmits<{ publiee: [plan: Plan] }>()
const { appeler } = useApiCampagnes()
const { referentiel, chargerReferentiel } = useReferentiel()
onMounted(() => chargerReferentiel().catch(e => (erreur.value = messageApi(e))))

// Un dossier du jour compte souvent une vidéo, un carrousel, des stories et des statuts.
const MAX_FICHIERS = 30
const TOUS = 'tous'
const erreur = ref('')
const envoi = ref(false)
const progression = ref('')
const publiee = ref<Plan | null>(null)
const menu = ref(false)
const champFichier = ref<HTMLInputElement | null>(null)

type Quand = 'maintenant' | 'programmer'
const commenceApres = () => !!props.debut && props.debut > aujourdHui()
interface Compte { nom: string; reseau: string }
const VIDE = () => ({
  source: 'nouveau' as 'nouveau' | 'existant',
  contenu: '',
  titre: '', texte: '', motsCles: '', consignes: '',
  reseaux: [] as string[],
  formats: {} as Record<string, string>,
  legendes: {} as Record<string, string>,
  liensComptes: {} as Record<string, string>,
  comptes: [] as Compte[],
  quand: (commenceApres() ? 'programmer' : 'maintenant') as Quand,
  jour: commenceApres() ? props.debut! : aujourdHui(), heure: HEURE_OUVERTURE,
  plusieursJours: false, fin: '',
  heureFermeture: HEURE_FERMETURE,
  rapports: '', heureRapports: HEURE_FIN_RAPPORTS,
  relu: false, relecteur: '',
  atteste: false,
})
const fiche = reactive(VIDE())
const fichiers = ref<File[]>([])
// Ce que le serveur lit de chaque fichier : sa forme et les réseaux qui l'acceptent.
const analyses = ref(new Map<File, AnalyseFichierKit>())
const legendesOuvertes = ref<string[]>([])
const saisieCompte = ref('')
const reseauCompte = ref(TOUS)
const apercuReseau = ref('')

// --- Les textes déjà validés : la dernière publication donne ses comptes et son relecteur. -----
const textes = computed<ContenuValide[]>(() => props.textes ?? [])
const texteChoisi = computed(() => textes.value.find(c => c.id === fiche.contenu) ?? null)
const dernier = computed(() => textes.value[textes.value.length - 1] ?? null)
function reprendreLeKitDuDernier() {
  const d = dernier.value
  if (!d) return
  if (!fiche.comptes.length) {
    fiche.comptes = Object.entries(d.comptes ?? {}).flatMap(([reseau, noms]) => noms.map(nom => ({ nom, reseau })))
  }
  if (!fiche.relecteur) fiche.relecteur = d.relecteur ?? ''
  if (!Object.keys(fiche.liensComptes).length) fiche.liensComptes = { ...(d.liens_comptes ?? {}) }
}
watch(dernier, reprendreLeKitDuDernier, { immediate: true })

// --- Les réseaux en pastilles ; le format se déduit du kit, et se change d'un geste. ------------
const reseauxConnus = computed(() => referentiel.value?.reseaux ?? [])
const nomReseau = (cle: string) => reseauxConnus.value.find(r => r.cle === cle)?.nom ?? cle
const nomFormat = (f: string) => referentiel.value?.formats[f] ?? f
const formatsDe = (cle: string) => Object.keys(reseauxConnus.value.find(r => r.cle === cle)?.formats ?? {})
const aVideo = computed(() => fichiers.value.some(f => f.type.startsWith('video/')))
const formatsChoisisALaMain = ref<string[]>([])
// Les réseaux et formats que sert le kit (« tiktok:video »), d'après la forme de chaque fichier.
const ciblesDuKit = computed(() => new Set(fichiers.value.flatMap(f => analyses.value.get(f)?.cibles ?? [])))
const kitClasse = computed(() => fichiers.value.some(f => (analyses.value.get(f)?.compatibles.length ?? 0) > 0))
const formatsServis = (cle: string) => formatsDe(cle).filter(f => ciblesDuKit.value.has(`${cle}:${f}`))
const reseauxDuKit = computed(() => reseauxConnus.value.map(r => r.cle).filter(cle => formatsServis(cle).length))
function formatDeduit(cle: string): string {
  const servis = formatsServis(cle)
  const possibles = servis.length ? servis : formatsDe(cle)
  const ordre = aVideo.value
    ? ['reel', 'short', 'video', 'statut', 'story', 'spotlight', 'publication']
    : ['publication', 'statut', 'story', 'video', 'reel', 'short', 'spotlight']
  return ordre.find(f => possibles.includes(f)) ?? possibles[0] ?? ''
}
// Tant qu'on n'a pas touché aux pastilles, elles suivent le kit : les réseaux qui l'acceptent.
const reseauxTouches = ref(false)
function cocherLesReseauxDuKit() {
  if (!reseauxDuKit.value.length) return
  fiche.reseaux = [...reseauxDuKit.value]
  for (const cle of fiche.reseaux) if (!formatsChoisisALaMain.value.includes(cle)) fiche.formats[cle] = formatDeduit(cle)
  if (!fiche.reseaux.includes(apercuReseau.value)) apercuReseau.value = fiche.reseaux[0] ?? ''
}
const BESOINS: Record<string, string> = {
  tiktok: 'une vidéo verticale', youtube: 'une vidéo', whatsapp: 'une image ou une vidéo verticale',
  snapchat: 'une image ou une vidéo verticale', instagram: 'une image carrée ou verticale, ou une vidéo',
  facebook: 'une image ou une vidéo', linkedin: 'une image horizontale, une vidéo ou un PDF',
  x: 'une image horizontale ou une vidéo',
}
/** Ce qui ne va pas pour ce réseau, comme le signalent les applis : rien si un fichier le sert. */
function probleme(cle: string): { texte: string; format?: string } | null {
  if (!kitClasse.value) return null
  const format = fiche.formats[cle] ?? ''
  if (ciblesDuKit.value.has(`${cle}:${format}`)) return null
  const servis = formatsServis(cle)
  if (servis.length) {
    return { texte: `Le kit ne convient pas en ${nomFormat(format)} sur ${nomReseau(cle)}, mais il convient en ${servis.map(nomFormat).join(' ou ')}.`, format: servis[0] }
  }
  return { texte: `Aucun fichier du kit ne convient à ${nomReseau(cle)} : il faut ${BESOINS[cle] ?? 'un autre format'}. Ses bénévoles recevront tout le kit tel quel.` }
}
function basculer(cle: string) {
  reseauxTouches.value = true
  const i = fiche.reseaux.indexOf(cle)
  if (i >= 0) {
    fiche.reseaux.splice(i, 1)
    legendesOuvertes.value = legendesOuvertes.value.filter(r => r !== cle)
  } else {
    fiche.reseaux.push(cle)
    fiche.formats[cle] = fiche.formats[cle] || formatDeduit(cle)
  }
  if (!fiche.reseaux.includes(apercuReseau.value)) apercuReseau.value = fiche.reseaux[0] ?? ''
}
function changerFormat(cle: string, format: string) {
  fiche.formats[cle] = format
  if (!formatsChoisisALaMain.value.includes(cle)) formatsChoisisALaMain.value.push(cle)
}
// Un fichier ajouté ou retiré : les formats non choisis à la main suivent.
watch([aVideo, ciblesDuKit], () => {
  for (const cle of fiche.reseaux) {
    if (!formatsChoisisALaMain.value.includes(cle)) fiche.formats[cle] = formatDeduit(cle)
  }
})
// Les réseaux de la dernière mission, cochés d'avance, une fois le référentiel lu.
watch([referentiel, () => props.reseauxParDefaut], () => {
  if (!referentiel.value || fiche.reseaux.length) return
  const defaut = props.reseauxParDefaut?.length ? props.reseauxParDefaut : ['whatsapp|statut', 'facebook|publication']
  for (const v of defaut) {
    const [cle, format] = v.split('|')
    if (cle && formatsDe(cle).length && !fiche.reseaux.includes(cle)) {
      fiche.reseaux.push(cle)
      fiche.formats[cle] = format && formatsDe(cle).includes(format) ? format : formatDeduit(cle)
    }
  }
  apercuReseau.value = fiche.reseaux[0] ?? ''
}, { immediate: true })

// --- Le kit : jusqu'à dix fichiers, ajoutés par lot ou un par un. ---------------------------
// Le texte (.txt) : le fichier des légendes d'un dossier du jour, lu sans être envoyé.
const ACCEPTES = 'image/png,image/jpeg,image/webp,video/mp4,audio/mpeg,audio/mp4,audio/ogg,application/pdf,text/plain,.txt'
const lecture = ref(false)
async function classer(nouveaux: File[]) {
  if (!nouveaux.length) return
  lecture.value = true
  try {
    const tailles = await mesurerLesFichiers(nouveaux)
    const { fichiers: lus } = await appeler<{ fichiers: AnalyseFichierKit[] }>(`/api/v1/campagnes/${props.reference}/fichiers/analyse`, {
      method: 'POST',
      body: { fichiers: nouveaux.map((f, i) => ({ chemin: cheminDuFichier(f).slice(-500), type: typeDuFichier(f), largeur: tailles[i]?.[0] ?? null, hauteur: tailles[i]?.[1] ?? null })) },
    })
    const suite = new Map(analyses.value)
    lus.forEach((a, i) => suite.set(nouveaux[i]!, a))
    analyses.value = suite
  } catch {
    // Sans lecture, rien n'est perdu : le serveur classe encore chaque fichier à l'envoi.
  } finally {
    lecture.value = false
  }
  if (!reseauxTouches.value) cocherLesReseauxDuKit()
}
// --- Le dossier du jour : le fichier des légendes, lu publication par publication (D53). ---------
const dossierLu = ref<LectureDossier | null>(null)
const A_VALIDER = /a[-_ ]?faire[-_ ]?valider/i
async function lireLeDossier(textes: File[], noms: string[]) {
  const legendes = textes.filter(f => !A_VALIDER.test(f.name))
  if (!legendes.length) return
  // Le fichier « LEGENDES » d'abord ; sinon le premier texte du dossier.
  const fichier = legendes.find(f => /legende/i.test(f.name)) ?? legendes[0]!
  try {
    const lecture = await appeler<LectureDossier>(`/api/v1/campagnes/${props.reference}/fichiers/legendes`, {
      method: 'POST',
      body: { texte: (await fichier.text()).slice(0, 60_000), noms: noms.slice(0, 80) },
    })
    if (!lecture.publications.length) {
      erreur.value = `« ${fichier.name} » ne range aucune publication par réseau : le kit part tel quel.`
      return
    }
    dossierLu.value = lecture
    if (fiche.source === 'nouveau' && !fiche.texte.trim()) fiche.texte = lecture.titre.slice(0, 200)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
const ciblesDuDossier = computed(() => [...new Set((dossierLu.value?.publications ?? []).map(p => p.cible))])
const dossierParCible = computed(() => ciblesDuDossier.value.map(cible => {
  const publications = (dossierLu.value?.publications ?? []).filter(p => p.cible === cible)
  return { cible, libelle: publications[0]?.libelle_cible ?? cible, publications }
}))

async function ajouter(evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  const choisis = [...(champ.files ?? [])].filter(f => !fichierCache(f))
  const dossier = choisis.some(f => f.webkitRelativePath)
  champ.value = ''
  const textes = choisis.filter(f => /\.txt$/i.test(f.name))
  const nouveaux = choisis.filter(f => FICHIER_DEPOSABLE.test(f.name))
  const ignores = choisis.length - nouveaux.length - textes.length
  const place = MAX_FICHIERS - fichiers.value.length
  const messages: string[] = []
  if (ignores) messages.push(`${ignores} fichier${ignores > 1 ? 's' : ''} laissé${ignores > 1 ? 's' : ''} de côté (ni image, ni vidéo, ni son, ni PDF).`)
  if (nouveaux.length > place) {
    messages.push(dossier
      ? `Ce dossier compte ${nouveaux.length} fichiers : un kit en garde ${MAX_FICHIERS}. Pour toute une campagne, importez le dossier dans Fichiers : chaque fichier y est rangé par réseau et par jour.`
      : `Un kit compte ${MAX_FICHIERS} fichiers au plus : les ${nouveaux.length - place} derniers n'ont pas été ajoutés.`)
  }
  erreur.value = messages.join(' ')
  // Dans l'ordre des noms (« 2 » avant « 10 ») : un carrousel arrive avec ses images en ordre.
  const gardes = nouveaux.slice(0, Math.max(place, 0))
    .sort((a, b) => cheminDuFichier(a).localeCompare(cheminDuFichier(b), 'fr', { numeric: true }))
  fichiers.value = [...fichiers.value, ...gardes]
  await classer(gardes)
  apparier()
  await lireLeDossier(textes, choisis.map(f => f.name))
}

// --- Un carrousel : plusieurs images, publiées ensemble, dans l'ordre du kit. ------------------
const imagesDuKit = computed(() => fichiers.value.filter(f => f.type.startsWith('image/')))
// Avec un dossier lu, chaque carrousel est déjà rangé dans sa publication.
const carrousel = computed(() => !dossierLu.value && imagesDuKit.value.length >= 2)
const rangDansCarrousel = (f: File) => imagesDuKit.value.indexOf(f) + 1
/** Le plus d'images qu'une publication accepte, par réseau (les autres n'ont pas de limite utile). */
const IMAGES_AU_PLUS: Record<string, number> = { x: 4, instagram: 20, linkedin: 20 }
const tropDImages = computed(() => fiche.reseaux
  .filter(cle => carrousel.value && imagesDuKit.value.length > (IMAGES_AU_PLUS[cle] ?? Infinity))
  .map(cle => `${nomReseau(cle)} accepte ${IMAGES_AU_PLUS[cle]} images au plus : ses bénévoles publieront les ${IMAGES_AU_PLUS[cle]} premières.`))
function deplacer(f: File, sens: -1 | 1) {
  const images = imagesDuKit.value
  const voisine = images[images.indexOf(f) + sens]
  if (!voisine) return
  const liste = [...fichiers.value]
  const i = liste.indexOf(f)
  const j = liste.indexOf(voisine)
  liste[i] = voisine
  liste[j] = f
  fichiers.value = liste
}

// --- La miniature d'une vidéo : l'image que le bénévole voit à côté d'elle. -------------------
const miniatures = ref(new Map<File, File>())
const racineDuNom = (nom: string) => nom.replace(/\.[^.]+$/, '').toLowerCase()
  .replace(/[-_ ]*(couverture|cover|miniature|vignette|thumbnail)[-_ ]*/g, '').trim()
/**
 * Une image nommée « couverture » ou « miniature » rejoint la vidéo du même nom, ou la seule vidéo
 * du kit ; une image au nom d'une vidéo (clip.mp4 et clip.jpg) aussi. Elle quitte la liste : elle
 * part avec sa vidéo.
 */
function apparier() {
  const videos = fichiers.value.filter(f => f.type.startsWith('video/'))
  if (!videos.length) return
  const suite = new Map(miniatures.value)
  const prises = new Set<File>()
  for (const image of fichiers.value.filter(f => f.type.startsWith('image/'))) {
    const libres = videos.filter(v => !suite.has(v))
    const memeNom = libres.find(v => racineDuNom(v.name) === racineDuNom(image.name))
    const video = memeNom ?? (analyses.value.get(image)?.couverture && libres.length === 1 && videos.length === 1 ? libres[0] : undefined)
    if (!video) continue
    suite.set(video, image)
    prises.add(image)
  }
  if (!prises.size) return
  miniatures.value = suite
  fichiers.value = fichiers.value.filter(f => !prises.has(f))
  const lues = new Map(analyses.value)
  for (const f of prises) lues.delete(f)
  analyses.value = lues
}
function choisirMiniature(video: File, evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  const image = champ.files?.[0]
  champ.value = ''
  if (!image) return
  if (!image.type.startsWith('image/')) {
    erreur.value = 'Une miniature est une image (PNG, JPEG ou WebP).'
    return
  }
  miniatures.value = new Map(miniatures.value).set(video, image)
}
function retirerMiniature(video: File) {
  const suite = new Map(miniatures.value)
  suite.delete(video)
  miniatures.value = suite
}
function retirer(i: number) {
  const parti = fichiers.value[i]
  fichiers.value = fichiers.value.filter((_, j) => j !== i)
  if (parti) {
    const suite = new Map(analyses.value)
    suite.delete(parti)
    analyses.value = suite
    if (miniatures.value.has(parti)) retirerMiniature(parti)
  }
  if (!fichiers.value.length) fiche.atteste = false
}
const apercus = ref<Record<string, string>>({})
watch([fichiers, miniatures], ([liste, minis]) => {
  for (const url of Object.values(apercus.value)) URL.revokeObjectURL(url)
  apercus.value = Object.fromEntries(liste.map((f, i) => {
    const image = f.type.startsWith('image/') ? f : minis.get(f)
    return [`${i}-${f.name}`, image ? URL.createObjectURL(image) : '']
  }))
})
onBeforeUnmount(() => { for (const url of Object.values(apercus.value)) URL.revokeObjectURL(url) })
const cleFichier = (f: File, i: number) => `${i}-${f.name}`
const genre = (f: File) => f.type.startsWith('video/') ? 'Vidéo' : f.type.startsWith('image/') ? 'Affiche' : f.type.startsWith('audio/') ? 'Son' : 'Document'
const FORMES_COURTES: Record<string, string> = { verticale: 'Vertical', portrait: 'Portrait', carree: 'Carré', horizontale: 'Horizontal' }
/** Sous chaque fichier : sa forme et les réseaux qui l'acceptent, lus sans rien cocher. */
function classement(f: File): { texte: string; aucun: boolean } | null {
  const a = analyses.value.get(f)
  if (!a) return null
  if (f.type.startsWith('audio/')) return { texte: 'Pour tous les réseaux', aucun: false }
  const reseaux = [...new Set(a.cibles.map(c => nomReseau(c.split(':')[0]!)))]
  // Une vidéo que ce navigateur ne sait pas lire : le serveur la mesure à l'envoi.
  if (!a.forme && f.type.startsWith('video/')) return { texte: 'Réseaux lus à l\'envoi', aucun: false }
  if (!reseaux.length) return { texte: 'Format non reconnu : pour tous les réseaux', aucun: true }
  const forme = a.forme ? `${FORMES_COURTES[a.forme] ?? a.libelle_forme} · ` : ''
  return { texte: `${forme}${reseaux.join(', ')}`, aucun: false }
}
/** Les fichiers que reçoit le bénévole de ce réseau : ceux faits pour lui, sinon tout le kit. */
function fichiersPour(cle: string): File[] {
  const cible = `${cle}:${fiche.formats[cle] ?? ''}`
  const propres = fichiers.value.filter((f) => {
    const a = analyses.value.get(f)
    return !a || !a.cibles.length || a.cibles.includes(cible)
  })
  return propres.length ? propres : fichiers.value
}

// --- Les comptes à identifier --------------------------------------------------------------
function ajouterCompte() {
  const brut = saisieCompte.value.trim()
  if (!brut) return
  for (const morceau of brut.split(/[,;\s]+(?=@)/)) {
    const nom = morceau.trim().startsWith('@') ? morceau.trim() : `@${morceau.trim()}`
    if (nom.length > 1 && !fiche.comptes.some(c => c.nom === nom && c.reseau === reseauCompte.value)) {
      fiche.comptes.push({ nom, reseau: reseauCompte.value })
    }
  }
  saisieCompte.value = ''
}
const retirerCompte = (i: number) => fiche.comptes.splice(i, 1)
function comptesPour(cle: string): string[] {
  if (fiche.source === 'existant') {
    const c = texteChoisi.value?.comptes ?? {}
    return [...new Set([...(c[TOUS] ?? []), ...(c[cle] ?? [])])]
  }
  return [...new Set(fiche.comptes.filter(c => c.reseau === TOUS || c.reseau === cle).map(c => c.nom))]
}

// --- L'aperçu : ce que le bénévole de ce réseau recevra. ----------------------------------------
const texteDeBase = computed(() => fiche.source === 'existant' ? (texteChoisi.value?.texte ?? '') : fiche.texte)
function legendeDe(cle: string) {
  const propre = fiche.source === 'existant' ? texteChoisi.value?.legendes?.[cle] : fiche.legendes[cle]
  const morceaux = [propre || texteDeBase.value, fiche.source === 'nouveau' ? fiche.motsCles : '', comptesPour(cle).join(' ')]
  const lien = fiche.source === 'existant' ? texteChoisi.value?.liens_comptes?.[cle] : fiche.liensComptes[cle]?.trim()
  if (lien) morceaux.push(`👉 Suivez notre page : ${lien}`)
  return morceaux.filter(Boolean).join('\n\n')
}
const fichiersApercu = computed(() => fichiersPour(apercuReseau.value))
const premiereImage = computed(() => {
  const f = fichiersApercu.value.find(x => x.type.startsWith('image/'))
  if (!f) return ''
  const i = fichiers.value.indexOf(f)
  return apercus.value[cleFichier(f, i)] ?? ''
})

// --- Quand, et la relecture -----------------------------------------------------------------
const nouveauTexte = computed(() => fiche.source === 'nouveau' || fichiers.value.length > 0)
const relectureExigee = computed(() => props.relecture && nouveauTexte.value)
const dates = computed(() => {
  const maintenant = fiche.quand === 'maintenant'
  const jour = maintenant ? aujourdHui() : fiche.jour
  // L'heure de Bamako est l'heure UTC.
  return { jour, fin: fiche.plusieursJours && fiche.fin ? fiche.fin : null, ouvre: maintenant ? null : `${jour}T${fiche.heure}:00Z` }
})
const heurePassee = computed(() => !!dates.value.ouvre && new Date(dates.value.ouvre).getTime() <= Date.now())
// Les horaires, visibles avant l'envoi : ouverture, fermeture le dernier jour, fin des preuves.
const horairesOuverts = ref(false)
const dernierJour = computed(() => dates.value.fin ?? dates.value.jour)
const fermeLe = computed(() => `${dernierJour.value}T${fiche.heureFermeture || HEURE_FERMETURE}:00Z`)
const horaires = computed(() => ({
  ouverture: fiche.quand === 'maintenant' ? 'Dès l\'envoi' : `${jourLong(dates.value.jour)} à ${heureCourte(fiche.heure)}`,
  fermeture: `${jourLong(dernierJour.value)} à ${heureCourte(fiche.heureFermeture || HEURE_FERMETURE)}`,
  preuves: fiche.rapports
    ? `${jourLong(fiche.rapports)} à ${heureCourte(fiche.heureRapports || HEURE_FIN_RAPPORTS)}`
    : `${jourLong(lendemain(dernierJour.value))} à ${heureCourte(HEURE_FIN_RAPPORTS)}`,
}))
const resume = computed(() => {
  const n = fiche.reseaux.length
  const quand = fiche.quand === 'maintenant' ? 'tout de suite' : `le ${jourLong(dates.value.jour)} à ${fiche.heure}`
  const k = fichiers.value.length
  return `${k ? `${k} fichier${k > 1 ? 's' : ''} · ` : ''}${n} réseau${n > 1 ? 'x' : ''} · les bénévoles le reçoivent ${quand}${dates.value.fin ? `, jusqu'au ${jourLong(dates.value.fin)}` : ''}`
})
const libelleEnvoi = computed(() => fiche.quand === 'maintenant' ? 'Envoyer aux bénévoles' : 'Programmer')
function programmer() {
  fiche.quand = 'programmer'
  menu.value = false
  if (fiche.jour === aujourdHui() && heurePassee.value) {
    const demain = lendemain(aujourdHui())
    if (!props.fin || demain <= props.fin) fiche.jour = demain
  }
}

function manque(brouillon: boolean): string {
  if (fiche.source === 'existant' && !fiche.contenu) return 'Choisissez le texte déjà validé.'
  if (fiche.source === 'nouveau' && !fiche.texte.trim()) return 'Écrivez le message que les bénévoles partageront.'
  if (lecture.value) return 'Un instant : le kit est en cours de lecture.'
  if (fichiers.value.length && !fiche.atteste) return 'Confirmez que les personnes qu\'on voit dans le kit ont accepté d\'y apparaître.'
  if (!fiche.reseaux.length && !dossierLu.value) return 'Choisissez au moins un réseau.'
  if (brouillon) return ''
  if (fiche.quand === 'programmer' && (!fiche.jour || !fiche.heure)) return 'Choisissez le jour et l\'heure.'
  if (heurePassee.value) return 'Cette heure est déjà passée : choisissez une heure à venir, ou « Tout de suite ».'
  if (fiche.plusieursJours && !fiche.fin) return 'Choisissez jusqu\'à quel jour la mission reste ouverte.'
  if (!fiche.heureFermeture) return 'Choisissez l\'heure de fermeture.'
  if (new Date(fermeLe.value).getTime() <= (dates.value.ouvre ? new Date(dates.value.ouvre).getTime() : Date.now())) {
    return 'L\'heure de fermeture est déjà passée ou précède l\'ouverture : choisissez-en une plus tardive.'
  }
  if (relectureExigee.value && (!fiche.relu || !fiche.relecteur.trim())) return 'Confirmez la relecture par un professionnel de santé et donnez son nom.'
  return ''
}

/** Le titre de la mission : celui écrit, sinon le début du message. */
const titre = computed(() => {
  if (fiche.titre.trim().length >= 2) return fiche.titre.trim()
  const debut = fiche.texte.trim().split(/\s+/).slice(0, 8).join(' ')
  return (debut.length >= 2 ? debut : 'Publication').slice(0, 80)
})

async function publier(brouillon = false) {
  erreur.value = ''
  menu.value = false
  const m = manque(brouillon)
  if (m) {
    erreur.value = m
    return
  }
  envoi.value = true
  try {
    // Le kit d'abord : chaque fichier est déposé, le serveur propose ses réseaux d'après ses
    // dimensions (vertical : TikTok, Reels, statut WhatsApp).
    const deposes: string[] = []
    for (const [i, f] of fichiers.value.entries()) {
      progression.value = `Envoi du kit : ${i + 1} sur ${fichiers.value.length}…`
      const corps = new FormData()
      corps.append('fichier', f)
      corps.append('categorie', 'support')
      corps.append('pour_benevoles', 'true')
      corps.append('detecter', 'true')
      corps.append('chemin', cheminDuFichier(f).slice(-500))
      corps.append('atteste', 'true')
      const miniature = miniatures.value.get(f)
      if (miniature) corps.append('miniature', miniature)
      deposes.push((await appeler<{ id: string }>(`/api/v1/campagnes/${props.reference}/fichiers`, { method: 'POST', body: corps })).id)
    }
    progression.value = ''
    const comptes: Record<string, string[]> = {}
    for (const c of fiche.comptes) (comptes[c.reseau] ??= []).push(c.nom)
    const legendes = Object.fromEntries(fiche.reseaux.map(r => [r, (fiche.legendes[r] ?? '').trim()]).filter(([, t]) => t))
    // Le compte TikTok est gardé même hors des réseaux de la mission : il part sur les statuts WhatsApp
    // et dans les relais.
    const liensComptes = Object.fromEntries([...new Set([...(dossierLu.value ? ciblesDuDossier.value.map(c => c.split(':')[0]!) : fiche.reseaux), 'tiktok'])].map(r => [r, (fiche.liensComptes[r] ?? '').trim()]).filter(([, t]) => t))
    const d = dates.value
    const plan = await appeler<Plan>(`/api/v1/campagnes/${props.reference}/missions`, {
      method: 'POST',
      body: {
        ...(fiche.source === 'existant'
          ? { contenu_id: fiche.contenu, titre: texteChoisi.value?.titre ?? titre.value }
          : { titre: titre.value, texte_publication: fiche.texte, mots_cles: fiche.motsCles, legendes, comptes, liens_comptes: liensComptes }),
        consignes: fiche.consignes,
        // Un dossier lu : une offre par réseau et par format de ses publications.
        ...(dossierLu.value
          ? {
              reseaux: ciblesDuDossier.value.map((c) => {
                const [reseau, format] = c.split(':')
                return { reseau, format }
              }),
              publications: dossierLu.value.publications.map(({ cible, titre, fichiers: noms, texte, notes }) => ({ cible, titre, fichiers: noms, texte, notes })),
              consignes_reseaux: dossierLu.value.consignes,
            }
          : { reseaux: fiche.reseaux.map(reseau => ({ reseau, format: fiche.formats[reseau] || formatDeduit(reseau) })) }),
        jour: d.jour,
        fin: d.fin,
        ouvre_le: brouillon ? null : d.ouvre,
        // L'heure par défaut (22 h) reste au serveur, qui applique la règle.
        ferme_le: fiche.heureFermeture && fiche.heureFermeture !== HEURE_FERMETURE ? fermeLe.value : null,
        rapports_jusquau: fiche.rapports ? `${fiche.rapports}T${fiche.heureRapports || HEURE_FIN_RAPPORTS}:00Z` : null,
        relu_par_professionnel: relectureExigee.value ? fiche.relu : false,
        relecteur: relectureExigee.value ? fiche.relecteur.trim() : '',
        fichiers: deposes,
        brouillon,
      },
    })
    publiee.value = plan
    const garder = { reseaux: [...fiche.reseaux], formats: { ...fiche.formats }, comptes: [...fiche.comptes], liensComptes: { ...fiche.liensComptes }, relecteur: fiche.relecteur }
    Object.assign(fiche, VIDE(), garder)
    fichiers.value = []
    dossierLu.value = null
    analyses.value = new Map()
    miniatures.value = new Map()
    legendesOuvertes.value = []
    emit('publiee', plan)
    // Le message de réussite est en haut : on y remonte.
    window.scrollTo({ top: 0, behavior: 'smooth' })
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
    progression.value = ''
  }
}

const message = computed(() => {
  const p = publiee.value
  if (!p) return ''
  if (p.statut === 'a_valider') return 'Envoyée pour accord : elle s\'ouvrira aux bénévoles après l\'accord du propriétaire.'
  if (p.statut === 'brouillon') return 'Brouillon enregistré : retrouvez-le dans le calendrier.'
  if (p.etat === 'programme') return 'Programmée : les bénévoles la recevront à l\'heure choisie.'
  return 'C\'est envoyé : les bénévoles ont le kit dans leur écran « Aujourd\'hui ».'
})
</script>

<template>
  <div class="publication">
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <form v-if="referentiel" class="composeur" novalidate @submit.prevent="publier(false)">
      <div class="colonne">
        <!-- Le kit -->
        <section class="carte bloc" aria-labelledby="pub-kit">
          <div class="entete-bloc">
            <h3 id="pub-kit">Le kit</h3>
            <span class="aide">{{ fichiers.length }}/{{ MAX_FICHIERS }}</span>
          </div>
          <ul v-if="fichiers.length" class="kit">
            <li v-for="(f, i) in fichiers" :key="cleFichier(f, i)">
              <img v-if="apercus[cleFichier(f, i)]" :src="apercus[cleFichier(f, i)]" :alt="f.name" class="vignette">
              <span v-else class="vignette vide" aria-hidden="true">{{ f.type.startsWith('video/') ? '▶' : f.type.startsWith('audio/') ? '♪' : 'PDF' }}</span>
              <span v-if="carrousel && f.type.startsWith('image/')" class="rang" :aria-label="`Image ${rangDansCarrousel(f)} du carrousel`">{{ rangDansCarrousel(f) }}</span>
              <span class="nom-fichier">{{ genre(f) }} · {{ poids(f.size) }}</span>
              <span v-if="carrousel && f.type.startsWith('image/')" class="ordre">
                <button type="button" class="bouton-texte" :disabled="rangDansCarrousel(f) === 1" :aria-label="`Avancer ${f.name} dans le carrousel`" @click="deplacer(f, -1)">←</button>
                <button type="button" class="bouton-texte" :disabled="rangDansCarrousel(f) === imagesDuKit.length" :aria-label="`Reculer ${f.name} dans le carrousel`" @click="deplacer(f, 1)">→</button>
              </span>
              <span v-if="classement(f)" class="classement" :class="{ aucun: classement(f)!.aucun }">{{ classement(f)!.texte }}</span>
              <span v-if="f.type.startsWith('video/')" class="miniature-video">
                <template v-if="miniatures.get(f)">
                  <span class="aide">Miniature : {{ miniatures.get(f)!.name }}</span>
                  <label class="bouton-texte">Changer<input type="file" accept="image/png,image/jpeg,image/webp" class="cache" :aria-label="`Changer la miniature de ${f.name}`" @change="choisirMiniature(f, $event)"></label>
                  <button type="button" class="bouton-texte" @click="retirerMiniature(f)">Retirer</button>
                </template>
                <label v-else class="bouton-texte">+ Miniature<input type="file" accept="image/png,image/jpeg,image/webp" class="cache" :aria-label="`Miniature de ${f.name}`" @change="choisirMiniature(f, $event)"></label>
              </span>
              <button type="button" class="retirer" :aria-label="`Retirer ${f.name}`" @click="retirer(i)">×</button>
            </li>
            <li v-if="fichiers.length < MAX_FICHIERS">
              <label class="vignette ajouter-petit">+<input type="file" multiple :accept="ACCEPTES" class="cache" @change="ajouter"></label>
            </li>
          </ul>
          <template v-else>
            <label class="depot">
              <span class="depot-titre">Ajouter vidéos, affiches, sons ou documents</span>
              <span class="aide">Plusieurs à la fois, {{ MAX_FICHIERS }} au plus. Chaque fichier est classé tout seul : vertical pour TikTok, les Reels, les stories et le statut ; carré pour les publications Facebook et Instagram. Avec le dossier du jour et son fichier des légendes, chaque publication est rangée avec son texte.</span>
              <input ref="champFichier" type="file" multiple :accept="ACCEPTES" class="cache" @change="ajouter">
            </label>
            <label class="bouton bouton-secondaire bouton-petit importer-dossier">
              Importer un dossier
              <input type="file" webkitdirectory multiple class="cache" @change="ajouter">
            </label>
          </template>
          <p v-if="carrousel" class="aide">Carrousel de {{ imagesDuKit.length }} images : les bénévoles les publient ensemble, dans cet ordre. Les flèches changent l'ordre. Un autre carrousel, avec sa propre légende, se fait dans une autre publication.</p>
          <p v-for="t in tropDImages" :key="t" class="alerte alerte-info" role="note">{{ t }}</p>
          <p v-if="lecture" class="aide" role="status">Lecture du kit : chaque fichier est classé par réseau…</p>
          <label v-if="fichiers.length" class="case">
            <input v-model="fiche.atteste" type="checkbox">
            <span>Les personnes qu'on voit dans ce kit (intervenants, équipe) ont accepté d'y apparaître. Il ne donne ni liste de noms, ni information de santé sur une personne.</span>
          </label>
        </section>

        <!-- Le message -->
        <section class="carte bloc" aria-labelledby="pub-message">
          <div class="entete-bloc">
            <h3 id="pub-message">Le message</h3>
            <button v-if="textes.length" type="button" class="bouton-texte" @click="fiche.source = fiche.source === 'nouveau' ? 'existant' : 'nouveau'">
              {{ fiche.source === 'nouveau' ? 'Reprendre un texte déjà validé' : 'Écrire un nouveau texte' }}
            </button>
          </div>
          <template v-if="fiche.source === 'existant'">
            <label for="pub-contenu" class="visuellement-cache">Texte déjà validé</label>
            <div class="champ"><select id="pub-contenu" v-model="fiche.contenu">
              <option value="" disabled>Choisir un texte déjà validé…</option>
              <option v-for="c in textes" :key="c.id" :value="c.id">{{ c.titre }}</option>
            </select></div>
            <p class="aide">Déjà validé : il repart sans nouvelle relecture, avec ses légendes et ses comptes.</p>
          </template>
          <template v-else>
            <label for="pub-texte" class="visuellement-cache">Message</label>
            <div class="champ"><textarea id="pub-texte" v-model="fiche.texte" rows="4" maxlength="200" placeholder="Écrivez comme vous le diriez à un ami…" aria-describedby="pub-texte-aide" /></div>
            <span id="pub-texte-aide" class="aide">{{ fiche.texte.length }}/200 · les bénévoles le partagent tel quel.</span>
            <label for="pub-mots" class="visuellement-cache">Mots-dièse</label>
            <div class="champ"><input id="pub-mots" v-model="fiche.motsCles" type="text" maxlength="200" placeholder="#ParlonsVIH #Bamako"></div>
          </template>
        </section>

        <!-- Le dossier du jour, lu dans son fichier des légendes -->
        <section v-if="dossierLu" class="carte bloc" aria-labelledby="pub-dossier">
          <div class="entete-bloc">
            <h3 id="pub-dossier">Lu dans le fichier des légendes</h3>
            <button type="button" class="bouton-texte" @click="dossierLu = null">Ne pas s'en servir</button>
          </div>
          <p class="aide">
            {{ dossierLu.publications.length }} publication{{ dossierLu.publications.length > 1 ? 's' : '' }}, rangées par réseau et par format.
            Chaque bénévole ne voit que celles du réseau et du format qu'il prend, avec leurs fichiers et leur texte.
          </p>
          <ul class="dossier">
            <li v-for="g in dossierParCible" :key="g.cible">
              <strong>{{ g.libelle }}</strong>
              <ol>
                <li v-for="(pub, i) in g.publications" :key="i">
                  {{ pub.titre }} · {{ pub.fichiers.length }} fichier{{ pub.fichiers.length > 1 ? 's' : '' }}{{ pub.texte ? ' · texte à copier' : '' }}{{ pub.notes.length ? ` · ${pub.notes.length} consigne${pub.notes.length > 1 ? 's' : ''}` : '' }}
                </li>
              </ol>
            </li>
          </ul>
          <p v-for="r in dossierLu.reserves" :key="r" class="aide">🔒 « {{ r }} » : gardé pour la relecture, jamais envoyé aux bénévoles.</p>
          <p v-for="n in dossierLu.non_classes" :key="n" class="alerte alerte-info" role="note">Pas rangé : {{ n }}</p>
        </section>

        <!-- Les réseaux -->
        <section v-if="!dossierLu" class="carte bloc" aria-labelledby="pub-reseaux">
          <h3 id="pub-reseaux">Où les bénévoles le partagent</h3>
          <div class="pastilles" role="group" aria-labelledby="pub-reseaux">
            <button
              v-for="r in reseauxConnus" :key="r.cle" type="button" class="pastille"
              :class="{ choisie: fiche.reseaux.includes(r.cle), convient: reseauxDuKit.includes(r.cle) }" :aria-pressed="fiche.reseaux.includes(r.cle)" @click="basculer(r.cle)"
            >
              {{ r.nom }}<span v-if="reseauxDuKit.includes(r.cle)" class="coche-kit" aria-hidden="true"> ✓</span>
            </button>
          </div>
          <p v-if="reseauxDuKit.length" class="aide">
            ✓ Le kit convient à {{ reseauxDuKit.map(nomReseau).join(', ') }}.
            <button v-if="reseauxDuKit.join() !== fiche.reseaux.join()" type="button" class="bouton-texte" @click="reseauxTouches = true; cocherLesReseauxDuKit()">Cocher seulement ceux-là</button>
          </p>
          <ul v-if="fiche.reseaux.length" class="lignes-reseaux">
            <li v-for="cle in fiche.reseaux" :key="cle">
              <div class="ligne-reseau champ">
                <strong>{{ nomReseau(cle) }}</strong>
                <label :for="`pub-format-${cle}`" class="visuellement-cache">Format pour {{ nomReseau(cle) }}</label>
                <select :id="`pub-format-${cle}`" :value="fiche.formats[cle]" class="format" @change="changerFormat(cle, ($event.target as HTMLSelectElement).value)">
                  <option v-for="f in formatsDe(cle)" :key="f" :value="f">{{ nomFormat(f) }}</option>
                </select>
                <button
                  v-if="fiche.source === 'nouveau'" type="button" class="bouton-texte"
                  :aria-expanded="legendesOuvertes.includes(cle)"
                  @click="legendesOuvertes.includes(cle) ? (legendesOuvertes = legendesOuvertes.filter(x => x !== cle)) : legendesOuvertes.push(cle)"
                >
                  {{ fiche.legendes[cle] ? 'Légende adaptée ✓' : 'Adapter la légende' }}
                </button>
              </div>
              <p v-if="probleme(cle)" class="signalement" role="status">
                ⚠ {{ probleme(cle)!.texte }}
                <button v-if="probleme(cle)!.format" type="button" class="bouton-texte" @click="changerFormat(cle, probleme(cle)!.format!)">Passer en {{ nomFormat(probleme(cle)!.format!) }}</button>
              </p>
              <div v-if="fiche.source === 'nouveau'" class="champ lien-compte">
                <label :for="`pub-lien-${cle}`" class="visuellement-cache">Lien de votre compte {{ nomReseau(cle) }}</label>
                <input :id="`pub-lien-${cle}`" v-model="fiche.liensComptes[cle]" type="url" inputmode="url" maxlength="1500" :placeholder="`Lien de votre compte ${nomReseau(cle)} (facultatif)`">
              </div>
              <div v-if="legendesOuvertes.includes(cle) && fiche.source === 'nouveau'" class="champ">
                <label :for="`pub-legende-${cle}`">Légende pour {{ nomReseau(cle) }}</label>
                <textarea :id="`pub-legende-${cle}`" v-model="fiche.legendes[cle]" rows="2" maxlength="200" :placeholder="fiche.texte || 'Une version plus courte, un autre ton…'" />
                <span class="aide">Vide : le message ci-dessus.</span>
              </div>
            </li>
          </ul>
          <div v-if="fiche.source === 'nouveau' && !fiche.reseaux.includes('tiktok')" class="champ lien-compte">
            <label for="pub-lien-tiktok-relais">Votre compte TikTok, ajouté aux statuts WhatsApp et aux relais</label>
            <input id="pub-lien-tiktok-relais" v-model="fiche.liensComptes.tiktok" type="url" inputmode="url" maxlength="1500" placeholder="https://www.tiktok.com/@votrecompte (facultatif)">
          </div>
        </section>

        <!-- Les comptes à identifier -->
        <section class="carte bloc" aria-labelledby="pub-comptes">
          <h3 id="pub-comptes">Comptes à identifier</h3>
          <p class="aide">Les pages publiques à citer : le ministère, vos partenaires, votre page. Jamais une personne sans son accord.</p>
          <ul v-if="fiche.comptes.length" class="comptes">
            <li v-for="(c, i) in fiche.comptes" :key="`${c.reseau}-${c.nom}`">
              {{ c.nom }}<span v-if="c.reseau !== TOUS" class="sur"> · {{ nomReseau(c.reseau) }}</span>
              <button type="button" :aria-label="`Retirer ${c.nom}`" @click="retirerCompte(i)">×</button>
            </li>
          </ul>
          <div class="ajout-compte champ">
            <label for="pub-compte" class="visuellement-cache">Compte à identifier</label>
            <input id="pub-compte" v-model="saisieCompte" type="text" maxlength="61" placeholder="@MinSanteMali" @keydown.enter.prevent="ajouterCompte">
            <label for="pub-compte-reseau" class="visuellement-cache">Sur quel réseau</label>
            <select id="pub-compte-reseau" v-model="reseauCompte">
              <option :value="TOUS">Tous les réseaux</option>
              <option v-for="cle in fiche.reseaux" :key="cle" :value="cle">{{ nomReseau(cle) }}</option>
            </select>
            <button type="button" class="bouton bouton-secondaire bouton-petit" @click="ajouterCompte">Ajouter</button>
          </div>
        </section>

        <details class="carte bloc plus">
          <summary>Plus d'options : titre, consignes</summary>
          <div class="champ">
            <label for="pub-titre">Titre de la mission</label>
            <input id="pub-titre" v-model="fiche.titre" type="text" maxlength="200" :placeholder="titre">
          </div>
          <div class="champ">
            <label for="pub-consignes">Consignes aux bénévoles</label>
            <input id="pub-consignes" v-model="fiche.consignes" type="text" maxlength="200" placeholder="Publiez la vidéo avec la légende, sans la modifier.">
          </div>
        </details>
      </div>

      <!-- L'aperçu, puis l'envoi -->
      <aside class="colonne-apercu">
        <div class="carte bloc apercu">
          <h3>Ce que le bénévole recevra</h3>
          <div v-if="fiche.reseaux.length > 1" class="onglets" role="tablist" aria-label="Aperçu par réseau">
            <button
              v-for="cle in fiche.reseaux" :key="cle" type="button" role="tab"
              :aria-selected="apercuReseau === cle" :class="{ actif: apercuReseau === cle }" @click="apercuReseau = cle"
            >
              {{ nomReseau(cle) }}
            </button>
          </div>
          <div class="telephone">
            <img v-if="premiereImage" :src="premiereImage" alt="" class="visuel-apercu">
            <div v-else-if="fichiersApercu.length" class="visuel-apercu vide">{{ fichiersApercu.some(f => f.type.startsWith('video/')) ? '▶ Vidéo' : genre(fichiersApercu[0]!) }}</div>
            <p v-if="fichiers.length" class="aide compte-fichiers">{{ fichiersApercu.length }} fichier{{ fichiersApercu.length > 1 ? 's' : '' }} sur {{ fichiers.length }} pour {{ nomReseau(apercuReseau) }}</p>
            <p class="legende-apercu">{{ legendeDe(apercuReseau) || 'Votre message apparaîtra ici.' }}</p>
            <span class="faux-bouton">Partager sur {{ nomReseau(apercuReseau) || '…' }}</span>
          </div>
        </div>

        <div class="carte bloc envoi">
          <template v-if="fiche.quand === 'programmer'">
            <div class="grille-champs">
              <div class="champ">
                <label for="pub-jour">Le</label>
                <ChampDate id="pub-jour" v-model="fiche.jour" :min="debut && debut > aujourdHui() ? debut : aujourdHui()" :max="fin ?? undefined" />
              </div>
              <div class="champ">
                <label for="pub-heure">À (heure de Bamako)</label>
                <input id="pub-heure" v-model="fiche.heure" type="time">
              </div>
            </div>
            <button v-if="!commenceApres()" type="button" class="bouton-texte" @click="fiche.quand = 'maintenant'">Plutôt tout de suite</button>
          </template>
          <label class="case">
            <input v-model="fiche.plusieursJours" type="checkbox">
            <span>Laisser ouverte plusieurs jours</span>
          </label>
          <div v-if="fiche.plusieursJours" class="champ">
            <label for="pub-fin">Jusqu'au</label>
            <ChampDate id="pub-fin" v-model="fiche.fin" :min="dates.jour" :max="fin ?? undefined" />
          </div>
          <section class="horaires" aria-labelledby="pub-horaires">
            <h4 id="pub-horaires">Horaires <span class="aide">(heure de Bamako)</span></h4>
            <dl>
              <div><dt>Ouverture</dt><dd>{{ horaires.ouverture }}</dd></div>
              <div><dt>Fermeture</dt><dd>{{ horaires.fermeture }}</dd></div>
              <div><dt>Preuves jusqu'au</dt><dd>{{ horaires.preuves }}</dd></div>
            </dl>
            <button type="button" class="bouton-texte" :aria-expanded="horairesOuverts" @click="horairesOuverts = !horairesOuverts">
              {{ horairesOuverts ? 'Garder ces horaires' : 'Changer les horaires' }}
            </button>
            <template v-if="horairesOuverts">
              <div v-if="fiche.quand === 'maintenant'" class="aide">Pour une autre heure d'ouverture, choisissez « Programmer » sous la flèche du bouton d'envoi.</div>
              <div class="champ">
                <label for="pub-fermeture">Heure de fermeture, le dernier jour</label>
                <input id="pub-fermeture" v-model="fiche.heureFermeture" type="time">
              </div>
              <div class="grille-champs">
                <div class="champ">
                  <label for="pub-rapports">Preuves acceptées jusqu'au</label>
                  <ChampDate id="pub-rapports" v-model="fiche.rapports" :min="dernierJour" />
                </div>
                <div class="champ">
                  <label for="pub-rapports-heure">À</label>
                  <input id="pub-rapports-heure" v-model="fiche.heureRapports" type="time">
                </div>
              </div>
            </template>
          </section>
          <template v-if="relectureExigee">
            <label class="case">
              <input v-model="fiche.relu" type="checkbox">
              <span>Relu par un professionnel de santé</span>
            </label>
            <div class="champ">
              <label for="pub-relecteur">Son nom</label>
              <input id="pub-relecteur" v-model="fiche.relecteur" type="text" maxlength="120">
            </div>
          </template>
          <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
          <p class="aide resume" role="status">{{ progression || resume }}</p>
          <div class="bouton-double">
            <button type="submit" class="bouton principal" :disabled="envoi">{{ envoi ? 'Envoi…' : libelleEnvoi }}</button>
            <button type="button" class="bouton fleche" aria-label="Autres choix d'envoi" :aria-expanded="menu" :disabled="envoi" @click="menu = !menu">▾</button>
          </div>
          <div v-if="menu" class="menu-envoi">
            <button v-if="fiche.quand === 'maintenant'" type="button" @click="programmer">Programmer un jour et une heure</button>
            <button v-else-if="!commenceApres()" type="button" @click="fiche.quand = 'maintenant'; menu = false">Envoyer tout de suite</button>
            <button type="button" @click="publier(true)">Enregistrer en brouillon</button>
          </div>
        </div>
      </aside>
    </form>
  </div>
</template>

<style scoped>
.composeur { display: flex; flex-wrap: wrap; gap: 16px; align-items: flex-start; }
.colonne { flex: 999 1 460px; min-width: 0; display: grid; gap: 14px; }
.colonne-apercu { flex: 1 1 300px; min-width: 0; display: grid; gap: 14px; }
@media (min-width: 900px) { .colonne-apercu { position: sticky; top: 90px; } }
.bloc { padding: 16px; display: grid; gap: 10px; margin: 0; }
.bloc h3 { margin: 0; font-size: 1.05rem; }
.entete-bloc { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }
.bouton-texte { min-height: 36px; padding: 0 12px; border: 0; border-radius: 999px; background: var(--primaire-clair); color: var(--primaire-fonce); font: inherit; font-size: 0.9rem; font-weight: 700; cursor: pointer; justify-self: start; }
.cache { position: absolute; width: 1px; height: 1px; opacity: 0; }
.depot { position: relative; display: grid; justify-items: center; gap: 6px; padding: 28px 16px; border: 2px dashed var(--bordure); border-radius: 16px; background: var(--fond-doux); text-align: center; cursor: pointer; }
.depot:focus-within { outline: 3px solid var(--primaire); outline-offset: 2px; }
.depot-titre { font-weight: 700; color: var(--primaire-fonce); }
.kit { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(104px, 1fr)); gap: 10px; }
.kit li { position: relative; display: grid; gap: 4px; }
.vignette { display: grid; place-items: center; width: 100%; aspect-ratio: 4 / 5; object-fit: cover; border-radius: 12px; border: 1px solid var(--bordure); background: var(--fond-doux); font-weight: 700; color: var(--texte-doux); }
.ajouter-petit { position: relative; font-size: 2rem; color: var(--primaire); cursor: pointer; border-style: dashed; }
.nom-fichier { font-size: 0.8rem; color: var(--texte-doux); }
.classement { font-size: 0.78rem; font-weight: 700; color: var(--primaire-fonce); line-height: 1.25; }
.classement.aucun { color: var(--alerte, #9a5b00); }
.rang { position: absolute; top: 6px; left: 6px; min-width: 24px; height: 24px; padding: 0 6px; border-radius: 999px; background: var(--texte); color: #fff; font-weight: 800; font-size: 0.8rem; display: grid; place-items: center; }
.ordre { display: flex; gap: 4px; }
.ordre .bouton-texte { min-height: 28px; padding: 0 10px; }
.dossier { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.dossier ol { margin: 2px 0 0; padding-left: 20px; color: var(--texte-doux); font-size: 0.9rem; }
.miniature-video { display: flex; flex-wrap: wrap; gap: 2px 8px; align-items: baseline; font-size: 0.78rem; }
.miniature-video .aide { overflow-wrap: anywhere; }
.miniature-video label { position: relative; cursor: pointer; }
.miniature-video .bouton-texte { min-height: 28px; padding: 0 8px; font-size: 0.78rem; }
.importer-dossier { position: relative; justify-self: start; cursor: pointer; }
.pastille.convient:not(.choisie) { border-style: dashed; border-color: var(--primaire); }
.coche-kit { color: var(--primaire); }
.signalement { margin: 0; padding: 8px 12px; border-radius: 10px; background: #fff6e0; color: #6b4300; font-size: 0.9rem; }
.lien-compte input { min-height: 40px; }
.compte-fichiers { margin: 0; }
.retirer { position: absolute; top: 4px; right: 4px; width: 30px; height: 30px; border: 0; border-radius: 50%; background: rgba(21, 36, 29, 0.75); color: #fff; font-size: 1.1rem; cursor: pointer; }
.pastilles { display: flex; flex-wrap: wrap; gap: 8px; }
.pastille { min-height: 42px; padding: 0 16px; border-radius: 999px; border: 1.5px solid var(--bordure); background: var(--surface); font: inherit; font-weight: 700; color: var(--texte); cursor: pointer; }
.pastille.choisie { border-color: var(--primaire); background: var(--primaire-clair); color: var(--primaire-fonce); }
.lignes-reseaux { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.ligne-reseau { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.ligne-reseau strong { min-width: 90px; }
.ligne-reseau .format { width: auto; min-height: 40px; padding: 4px 10px; }
.comptes { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 6px; }
.comptes li { display: inline-flex; align-items: center; gap: 4px; padding: 4px 4px 4px 12px; border-radius: 999px; background: var(--primaire-clair); color: var(--primaire-fonce); font-weight: 700; }
.comptes .sur { font-weight: 500; }
.comptes button { width: 28px; height: 28px; border: 0; border-radius: 50%; background: transparent; color: inherit; font-size: 1rem; cursor: pointer; }
.ajout-compte { display: flex; flex-wrap: wrap; gap: 8px; margin: 0; }
.bloc .champ { margin: 0; }
.ligne-reseau.champ { flex-direction: row; }
.ajout-compte input { flex: 1 1 160px; width: auto; }
.ajout-compte select { flex: 0 1 180px; width: auto; }
.plus summary { cursor: pointer; font-weight: 600; }
.onglets { display: flex; flex-wrap: wrap; gap: 6px; }
.onglets button { min-height: 34px; padding: 0 12px; border-radius: 999px; border: 1px solid var(--bordure); background: var(--surface); font: inherit; font-size: 0.85rem; cursor: pointer; }
.onglets .actif { border-color: var(--primaire); background: var(--primaire-clair); color: var(--primaire-fonce); font-weight: 700; }
.telephone { display: grid; gap: 10px; padding: 12px; border-radius: 20px; background: var(--fond-doux); }
.visuel-apercu { width: 100%; max-height: 260px; object-fit: cover; border-radius: 14px; }
.visuel-apercu.vide { display: grid; place-items: center; height: 140px; background: var(--texte); color: #fff; font-weight: 700; }
.legende-apercu { margin: 0; white-space: pre-line; overflow-wrap: anywhere; }
.faux-bouton { display: block; padding: 12px; border-radius: 999px; background: var(--primaire); color: #fff; font-weight: 700; text-align: center; }
.envoi { gap: 8px; }
.horaires { display: grid; gap: 6px; padding: 10px 12px; border-radius: 12px; background: var(--fond-doux); }
.horaires h4 { margin: 0; font-size: 0.95rem; }
.horaires dl { margin: 0; display: grid; gap: 4px; }
.horaires dl div { display: flex; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.horaires dt { color: var(--texte-doux); }
.horaires dd { margin: 0; font-weight: 700; text-align: right; }
.resume { margin: 0; }
.bouton-double { display: flex; gap: 2px; }
.bouton-double .principal { flex: 1; min-height: 52px; border-radius: 999px 0 0 999px; font-size: 1.05rem; }
.bouton-double .fleche { width: 52px; min-height: 52px; padding: 0; border-radius: 0 999px 999px 0; background: var(--primaire-fonce); font-size: 1.1rem; }
.menu-envoi { display: grid; border: 1px solid var(--bordure); border-radius: 12px; overflow: hidden; }
.menu-envoi button { min-height: 48px; padding: 0 14px; border: 0; border-bottom: 1px solid var(--bordure); background: var(--surface); font: inherit; text-align: left; cursor: pointer; }
.menu-envoi button:last-child { border-bottom: 0; }
.menu-envoi button:hover { background: var(--primaire-clair); }
.visuellement-cache { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
