<script setup lang="ts">
import type { ContenuValide, Plan } from '~/types/campagnes'

// « Nouvelle publication », sur un seul écran, comme on publie sur Facebook : le kit d'abord
// (vidéos, affiches, sons, documents), le message, les réseaux en pastilles (le format se déduit
// du kit), une légende adaptée par réseau si l'on veut, les comptes à identifier, et l'aperçu de
// ce que le bénévole recevra. Un bouton envoie ; « Programmer » et « Brouillon » attendent derrière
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

const MAX_FICHIERS = 10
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
  titre: '', texte: '', motsCles: '', lienPage: '', consignes: '',
  reseaux: [] as string[],
  formats: {} as Record<string, string>,
  legendes: {} as Record<string, string>,
  comptes: [] as Compte[],
  quand: (commenceApres() ? 'programmer' : 'maintenant') as Quand,
  jour: commenceApres() ? props.debut! : aujourdHui(), heure: HEURE_OUVERTURE,
  plusieursJours: false, fin: '',
  rapports: '', heureRapports: HEURE_FIN_RAPPORTS,
  relu: false, relecteur: '',
  atteste: false,
})
const fiche = reactive(VIDE())
const fichiers = ref<File[]>([])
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
}
watch(dernier, reprendreLeKitDuDernier, { immediate: true })

// --- Les réseaux en pastilles ; le format se déduit du kit, et se change d'un geste. ------------
const reseauxConnus = computed(() => referentiel.value?.reseaux ?? [])
const nomReseau = (cle: string) => reseauxConnus.value.find(r => r.cle === cle)?.nom ?? cle
const nomFormat = (f: string) => referentiel.value?.formats[f] ?? f
const formatsDe = (cle: string) => Object.keys(reseauxConnus.value.find(r => r.cle === cle)?.formats ?? {})
const aVideo = computed(() => fichiers.value.some(f => f.type.startsWith('video/')))
const formatsChoisisALaMain = ref<string[]>([])
function formatDeduit(cle: string): string {
  const possibles = formatsDe(cle)
  const ordre = aVideo.value
    ? ['reel', 'short', 'video', 'statut', 'story', 'spotlight', 'publication']
    : ['publication', 'statut', 'story', 'video', 'reel', 'short', 'spotlight']
  return ordre.find(f => possibles.includes(f)) ?? possibles[0] ?? ''
}
function basculer(cle: string) {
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
// Une vidéo ajoutée ou retirée : les formats non choisis à la main suivent.
watch(aVideo, () => {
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
const ACCEPTES = 'image/png,image/jpeg,image/webp,video/mp4,audio/mpeg,audio/mp4,audio/ogg,application/pdf'
function ajouter(evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  const nouveaux = [...(champ.files ?? [])]
  const place = MAX_FICHIERS - fichiers.value.length
  if (nouveaux.length > place) erreur.value = `Un kit compte ${MAX_FICHIERS} fichiers au plus : les ${nouveaux.length - place} derniers n'ont pas été ajoutés.`
  fichiers.value = [...fichiers.value, ...nouveaux.slice(0, Math.max(place, 0))]
  champ.value = ''
}
function retirer(i: number) {
  fichiers.value = fichiers.value.filter((_, j) => j !== i)
  if (!fichiers.value.length) fiche.atteste = false
}
const apercus = ref<Record<string, string>>({})
watch(fichiers, (liste) => {
  for (const url of Object.values(apercus.value)) URL.revokeObjectURL(url)
  apercus.value = Object.fromEntries(liste.map((f, i) => [`${i}-${f.name}`, f.type.startsWith('image/') ? URL.createObjectURL(f) : '']))
})
onBeforeUnmount(() => { for (const url of Object.values(apercus.value)) URL.revokeObjectURL(url) })
const cleFichier = (f: File, i: number) => `${i}-${f.name}`
const genre = (f: File) => f.type.startsWith('video/') ? 'Vidéo' : f.type.startsWith('image/') ? 'Affiche' : f.type.startsWith('audio/') ? 'Son' : 'Document'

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
  const lien = fiche.source === 'existant' ? texteChoisi.value?.lien : fiche.lienPage.trim()
  if (lien) morceaux.push(`👉 Suivez notre page : ${lien}`)
  return morceaux.filter(Boolean).join('\n\n')
}
const premiereImage = computed(() => {
  const i = fichiers.value.findIndex(f => f.type.startsWith('image/'))
  return i >= 0 ? apercus.value[cleFichier(fichiers.value[i]!, i)] ?? '' : ''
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
  if (fichiers.value.length && !fiche.atteste) return 'Confirmez que le kit ne montre ni nom, ni visage sans accord écrit, ni information de santé.'
  if (!fiche.reseaux.length) return 'Choisissez au moins un réseau.'
  if (brouillon) return ''
  if (fiche.quand === 'programmer' && (!fiche.jour || !fiche.heure)) return 'Choisissez le jour et l\'heure.'
  if (heurePassee.value) return 'Cette heure est déjà passée : choisissez une heure à venir, ou « Tout de suite ».'
  if (fiche.plusieursJours && !fiche.fin) return 'Choisissez jusqu\'à quel jour la mission reste ouverte.'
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
      corps.append('atteste', 'true')
      deposes.push((await appeler<{ id: string }>(`/api/v1/campagnes/${props.reference}/fichiers`, { method: 'POST', body: corps })).id)
    }
    progression.value = ''
    const comptes: Record<string, string[]> = {}
    for (const c of fiche.comptes) (comptes[c.reseau] ??= []).push(c.nom)
    const legendes = Object.fromEntries(fiche.reseaux.map(r => [r, (fiche.legendes[r] ?? '').trim()]).filter(([, t]) => t))
    const d = dates.value
    const plan = await appeler<Plan>(`/api/v1/campagnes/${props.reference}/missions`, {
      method: 'POST',
      body: {
        ...(fiche.source === 'existant'
          ? { contenu_id: fiche.contenu, titre: texteChoisi.value?.titre ?? titre.value }
          : { titre: titre.value, texte_publication: fiche.texte, mots_cles: fiche.motsCles, lien: fiche.lienPage.trim(), legendes, comptes }),
        consignes: fiche.consignes,
        reseaux: fiche.reseaux.map(reseau => ({ reseau, format: fiche.formats[reseau] || formatDeduit(reseau) })),
        jour: d.jour,
        fin: d.fin,
        ouvre_le: brouillon ? null : d.ouvre,
        rapports_jusquau: fiche.rapports ? `${fiche.rapports}T${fiche.heureRapports || HEURE_FIN_RAPPORTS}:00Z` : null,
        relu_par_professionnel: relectureExigee.value ? fiche.relu : false,
        relecteur: relectureExigee.value ? fiche.relecteur.trim() : '',
        fichiers: deposes,
        brouillon,
      },
    })
    publiee.value = plan
    const garder = { reseaux: [...fiche.reseaux], formats: { ...fiche.formats }, comptes: [...fiche.comptes], relecteur: fiche.relecteur }
    Object.assign(fiche, VIDE(), garder)
    fichiers.value = []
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
              <span class="nom-fichier">{{ genre(f) }} · {{ poids(f.size) }}</span>
              <button type="button" class="retirer" :aria-label="`Retirer ${f.name}`" @click="retirer(i)">×</button>
            </li>
            <li v-if="fichiers.length < MAX_FICHIERS">
              <label class="vignette ajouter-petit">+<input type="file" multiple :accept="ACCEPTES" class="cache" @change="ajouter"></label>
            </li>
          </ul>
          <label v-else class="depot">
            <span class="depot-titre">Ajouter vidéos, affiches, sons ou documents</span>
            <span class="aide">Plusieurs à la fois, {{ MAX_FICHIERS }} au plus. Le réseau de chaque fichier se déduit de son format.</span>
            <input ref="champFichier" type="file" multiple :accept="ACCEPTES" class="cache" @change="ajouter">
          </label>
          <label v-if="fichiers.length" class="case">
            <input v-model="fiche.atteste" type="checkbox">
            <span>Ce kit ne montre ni nom, ni visage sans accord écrit, ni information de santé sur une personne.</span>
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

        <!-- Les réseaux -->
        <section class="carte bloc" aria-labelledby="pub-reseaux">
          <h3 id="pub-reseaux">Où les bénévoles le partagent</h3>
          <div class="pastilles" role="group" aria-labelledby="pub-reseaux">
            <button
              v-for="r in reseauxConnus" :key="r.cle" type="button" class="pastille"
              :class="{ choisie: fiche.reseaux.includes(r.cle) }" :aria-pressed="fiche.reseaux.includes(r.cle)" @click="basculer(r.cle)"
            >
              {{ r.nom }}
            </button>
          </div>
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
              <div v-if="legendesOuvertes.includes(cle) && fiche.source === 'nouveau'" class="champ">
                <label :for="`pub-legende-${cle}`">Légende pour {{ nomReseau(cle) }}</label>
                <textarea :id="`pub-legende-${cle}`" v-model="fiche.legendes[cle]" rows="2" maxlength="200" :placeholder="fiche.texte || 'Une version plus courte, un autre ton…'" />
                <span class="aide">Vide : le message ci-dessus.</span>
              </div>
            </li>
          </ul>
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
          <summary>Plus d'options : titre, lien de votre page, consignes, limite des preuves</summary>
          <div class="champ">
            <label for="pub-titre">Titre de la mission</label>
            <input id="pub-titre" v-model="fiche.titre" type="text" maxlength="200" :placeholder="titre">
          </div>
          <div v-if="fiche.source === 'nouveau'" class="champ">
            <label for="pub-lien">Lien de votre page, si vous avez déjà publié</label>
            <input id="pub-lien" v-model="fiche.lienPage" type="url" inputmode="url" maxlength="1500" placeholder="https://whatsapp.com/channel/…">
          </div>
          <div class="champ">
            <label for="pub-consignes">Consignes aux bénévoles</label>
            <input id="pub-consignes" v-model="fiche.consignes" type="text" maxlength="200" placeholder="Publiez la vidéo avec la légende, sans la modifier.">
          </div>
          <div class="grille-champs">
            <div class="champ">
              <label for="pub-rapports">Preuves acceptées jusqu'au</label>
              <ChampDate id="pub-rapports" v-model="fiche.rapports" :min="dates.fin ?? dates.jour" />
            </div>
            <div class="champ">
              <label for="pub-rapports-heure">Heure limite (heure de Bamako)</label>
              <input id="pub-rapports-heure" v-model="fiche.heureRapports" type="time">
            </div>
          </div>
          <span class="aide">Date vide : le lendemain du dernier jour, à {{ heureCourte(HEURE_FIN_RAPPORTS) }}.</span>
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
            <div v-else-if="fichiers.length" class="visuel-apercu vide">{{ aVideo ? '▶ Vidéo' : genre(fichiers[0]!) }}</div>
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
