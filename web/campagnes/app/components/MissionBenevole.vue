<script setup lang="ts">
import type { MissionDigitale, Offre, PublicationRemise, SupportMission } from '~/types/campagnes'

// Une mission, pour le bénévole (décision D74) : l'affiche, puis un bouton par réseau.
//   1. « Publier sur TikTok » : la mission est prise du même geste, le fichier part dans l'appli et
//      la légende est copiée ;
//   2. « C'est publié ? Oui » ;
//   3. le reste (kit numéroté, légendes, comptes à identifier) est replié sous « Voir les fichiers
//      et le texte ».
// Un dossier du jour (D53) a plusieurs publications par réseau : le bouton les ouvre dans l'ordre.
// Aucun fichier n'a d'adresse publique : tout se lit par l'API, avec la session.
const props = defineProps<{
  titre: string
  /** Toutes les offres de la mission (un réseau chacune), avec leurs supports. */
  offres: Offre[]
  /** Celles que le bénévole a prises aujourd'hui. */
  missions: MissionDigitale[]
  /** Combien de réseaux il peut encore prendre ; 0 : plus aucun. */
  restants: number
  fermeture: string | null
  /** Où il publie ; rien : la question n'a pas été posée, tout est montré. */
  mesReseaux: string[] | null
  /** Prend ces offres pour lui ; faux si le serveur a refusé. */
  prendre: (offres: Offre[]) => Promise<boolean>
  apercu?: boolean
  envoi?: string | null
  attend: (id: string) => boolean
  recue?: string | null
}>()
const emit = defineEmits<{ publie: [mission: MissionDigitale] }>()
const { appeler, telecharger } = useApiCampagnes()

const erreur = ref('')
const note = ref('')
const occupe = ref('')
const copie = ref('')
const partagee = ref<string[]>([])
const textesCopies = ref<string[]>([]) // les offres dont le texte est bien dans le presse-papiers

// --- Avant de la prendre ----------------------------------------------------------------------
const libres = computed(() => props.offres.filter(o => !o.choisie && !o.mission_id))
const prises = computed(() => props.missions
  .map(m => ({ m, o: props.offres.find(o => o.id === m.offre_id) }))
  .filter((x): x is { m: MissionDigitale; o: Offre } => !!x.o))
const aMoi = (o: Offre) => !props.mesReseaux || props.mesReseaux.includes(o.reseau)
/** Ses réseaux d'abord ; les autres restent possibles, plus bas. */
const proposees = computed(() => props.restants ? libres.value.filter(aMoi) : [])
const ailleurs = computed(() => props.restants ? libres.value.filter(o => !aMoi(o)) : [])
/** Ce que montrent le kit et les légendes : ce qu'il a pris, et ce qu'il peut encore prendre. */
const concernees = computed(() => {
  const siennes = [...prises.value.map(x => x.o), ...proposees.value]
  return siennes.length ? siennes : props.offres
})
// Un dossier du jour (D53) : chaque réseau et format a ses publications ; le bénévole choisit
// lui-même ce qu'il publie (« Statut WhatsApp ») et ne voit que cela.
const avecDossier = computed(() => props.offres.some(o => o.publications?.length))
/** « WhatsApp · Statut », « Instagram · Carrousel » : le réseau et ce qu'on y publie. */
function nomOffre(o: Offre) {
  if (!avecDossier.value && props.offres.filter(x => x.reseau === o.reseau).length < 2) return o.nom_reseau
  const carrousel = o.format === 'publication' && (o.publications ?? []).some(p => p.fichiers.length > 1)
  return `${o.nom_reseau} · ${carrousel ? 'Carrousel' : o.nom_format}`
}
const tropTard = 'Cette mission ne se prend plus : regardez les autres, ou revenez demain.'

/** Le dossier du jour : prendre un réseau ouvre ses publications. */
async function ouvrirLeDossier(o: Offre) {
  erreur.value = note.value = ''
  if (props.apercu) {
    note.value = `Aperçu : chez un bénévole, ce bouton ouvre les publications ${nomOffre(o)}, une par une.`
    return
  }
  occupe.value = `partage-${o.id}`
  if (!await props.prendre([o])) erreur.value = tropTard
  occupe.value = ''
}

// --- Le kit : les fichiers des réseaux pris (avant : ceux de toute la mission), sans doublon. -----
const estVideo = (s: SupportMission) => s.type_mime.startsWith('video/')
const estImage = (s: SupportMission) => s.type_mime.startsWith('image/')
const genre = (s: SupportMission) =>
  estVideo(s) ? 'Vidéo' : estImage(s) ? (avecDossier.value ? 'Image' : 'Affiche') : s.type_mime.startsWith('audio/') ? 'Son' : s.type_mime === 'application/pdf' ? 'Document' : 'Fichier'
const fichiersDe = (offres: Offre[]) => {
  const vus = new Map<string, SupportMission>()
  for (const o of offres) for (const s of o.supports ?? []) vus.set(s.id, s)
  // Les vidéos d'abord, puis les affiches, puis le reste.
  const rang = (s: SupportMission) => (estVideo(s) ? 0 : estImage(s) ? 1 : 2)
  return [...vus.values()].sort((a, b) => rang(a) - rang(b))
}
// Tout le kit de la mission, quels que soient les réseaux cochés : chaque fichier une fois.
const kit = computed(() => fichiersDe(props.offres))
// Ce que le bénévole a pris, dans un dossier : seulement ces fichiers-là.
const kitPris = computed(() => avecDossier.value && prises.value.length ? fichiersDe(prises.value.map(x => x.o)) : kit.value)
/** Deux images ou plus : un carrousel, à publier ensemble et dans l'ordre du kit. */
const carrousel = computed(() => avecDossier.value ? [] : kit.value.filter(estImage))
async function telechargerLeCarrousel() {
  erreur.value = note.value = ''
  if (props.apercu) {
    note.value = 'Aperçu : chez un bénévole, les images du carrousel se téléchargent dans l\'ordre.'
    return
  }
  occupe.value = 'carrousel'
  try {
    for (const s of carrousel.value) await telecharger(`/api/v1/fichiers/${s.id}`, s.nom)
    note.value = `Les ${carrousel.value.length} images sont dans vos fichiers : ajoutez-les dans cet ordre.`
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    occupe.value = ''
  }
}
const VERTICAUX = new Set(['story', 'reel', 'video', 'short', 'statut', 'spotlight'])
/** « 9:16 » quand tous les formats visés sont verticaux ; rien sinon. */
const formeDe = (s: SupportMission) =>
  estVideo(s) && s.cibles.length && s.cibles.every(c => VERTICAUX.has(c.split(':')[1] ?? '')) ? ' 9:16' : ''
/** Les réseaux qui acceptent ce fichier, chacun une fois, dans l'ordre de la mission. */
const reseauxDe = (s: SupportMission) => {
  if (!s.cibles.length) return props.offres.map(o => o.nom_reseau)
  const codes = new Set(s.cibles.map(c => c.split(':')[0]))
  return props.offres.filter(o => codes.has(o.reseau)).map(o => o.nom_reseau)
}
const aTelecharger = computed(() => kitPris.value.flatMap(s => [
  { id: s.id, nom: s.nom, taille: s.taille },
  ...(s.miniature ? [s.miniature] : []),
]))
const poidsTotal = computed(() => aTelecharger.value.reduce((t, f) => t + f.taille, 0))
const resume = computed(() => {
  const n = (f: (s: SupportMission) => boolean) => kit.value.filter(f).length
  const parties = [
    n(estVideo) && `${n(estVideo)} vidéo${n(estVideo) > 1 ? 's' : ''}`,
    n(estImage) && `${n(estImage)} ${avecDossier.value ? 'image' : 'affiche'}${n(estImage) > 1 ? 's' : ''}`,
    'texte prêt',
  ].filter(Boolean)
  const liste = parties.join(', ')
  return liste.charAt(0).toUpperCase() + liste.slice(1)
})
const premiereImage = computed(() => {
  const s = kit.value[0]
  if (!s) return ''
  return estVideo(s) ? s.miniature?.id ?? '' : estImage(s) ? s.id : ''
})

async function unFichier(f: { id: string; nom: string }) {
  erreur.value = note.value = ''
  if (props.apercu) {
    note.value = 'Aperçu : chez un bénévole, le fichier se télécharge dans sa qualité d\'origine.'
    return
  }
  occupe.value = f.id
  try {
    await telecharger(`/api/v1/fichiers/${f.id}`, f.nom)
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    occupe.value = ''
  }
}
async function toutTelecharger() {
  erreur.value = note.value = ''
  if (props.apercu) {
    note.value = 'Aperçu : chez un bénévole, tout le kit se télécharge d\'un coup.'
    return
  }
  occupe.value = 'tout'
  try {
    for (const f of aTelecharger.value) await telecharger(`/api/v1/fichiers/${f.id}`, f.nom)
    note.value = 'Tout le kit est téléchargé : il est dans vos fichiers ou votre galerie.'
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    occupe.value = ''
  }
}

// --- Le texte à copier, réseau par réseau -------------------------------------------------------
function legende(o: Offre): string {
  const morceaux = [o.legende || o.texte_publication, o.mots_cles, (o.comptes ?? []).join(' ')]
  if (o.lien_page) morceaux.push(`👉 Suivez notre page : ${o.lien_page}`)
  return morceaux.filter(Boolean).join('\n\n')
}
const enListe = (noms: string[]) => noms.length > 1 ? `${noms.slice(0, -1).join(', ')} et ${noms.at(-1)}` : (noms[0] ?? '')
/** Les légendes des réseaux pris : une légende identique sur plusieurs réseaux ne s'écrit qu'une fois. */
const legendes = computed(() => {
  const groupes = new Map<string, { cle: string; texte: string; reseaux: string[] }>()
  for (const o of concernees.value.filter(valide)) {
    const texte = legende(o)
    const g = groupes.get(texte) ?? { cle: `legende-${o.id}`, texte, reseaux: [] }
    g.reseaux.push(o.nom_reseau)
    groupes.set(texte, g)
  }
  return [...groupes.values()]
})
/** Les comptes à identifier, une fois chacun, avec le lien de leur profil sur chaque réseau pris. */
const comptes = computed(() => {
  const parNom = new Map<string, { nom: string; liens: { reseau: string; lien: string }[]; reseaux: string[] }>()
  for (const o of concernees.value.filter(valide)) {
    for (const nom of o.comptes ?? []) {
      const c = parNom.get(nom) ?? { nom, liens: [], reseaux: [] }
      c.reseaux.push(o.nom_reseau)
      const lien = lienDuCompte(nom, o.reseau)
      if (lien) c.liens.push({ reseau: o.nom_reseau, lien })
      parNom.set(nom, c)
    }
  }
  return [...parNom.values()]
})
const texteDesComptes = computed(() => comptes.value
  .map(c => [c.nom, ...c.liens.map(l => `${l.reseau} : ${l.lien}`)].join('\n')).join('\n\n'))
const surFacebook = computed(() => concernees.value.some(o => o.reseau === 'facebook' && o.comptes?.length))
const consignes = computed(() => [...new Set(concernees.value.map(o => o.consignes).filter(Boolean))])
const enRevalidation = computed(() => prises.value.filter(x => !valide(x.o)).map(x => x.o.nom_reseau))
async function copier(cle: string, texte: string) {
  erreur.value = ''
  try {
    await navigator.clipboard.writeText(texte)
    copie.value = cle
    setTimeout(() => { if (copie.value === cle) copie.value = '' }, 4000)
    return true
  } catch {
    erreur.value = 'La copie est bloquée sur ce téléphone : appuyez longuement sur le texte pour le copier.'
    return false
  }
}

// --- Publier : le partage du téléphone avec les fichiers de ce réseau et sa légende. -----------
async function partager(o: Offre, pub?: PublicationRemise, cle = `partage-${o.id}`) {
  erreur.value = note.value = ''
  if (props.apercu) {
    note.value = `Aperçu : chez un bénévole, ce bouton ouvre ${o.nom_reseau} avec le kit.`
    return
  }
  // Publier, c'est aussi prendre la mission : les deux partent ensemble.
  const prise = prises.value.some(x => x.o.id === o.id) ? Promise.resolve(true) : props.prendre([o])
  const texte = pub ? pub.texte : legende(o)
  const copiee = texte ? await copier(`legende-${o.id}`, texte) : false
  if (copiee && !textesCopies.value.includes(o.id)) textesCopies.value.push(o.id)
  // Une copie refusée n'arrête rien : le texte part avec le partage, et reste lisible plus bas.
  erreur.value = ''
  occupe.value = cle
  try {
    if (!await prise) {
      erreur.value = tropTard
      return
    }
    const supports = pub ? pub.fichiers : (o.supports ?? [])
    const prets = await Promise.all(supports.map(async s =>
      new File([await appeler<Blob>(`/api/v1/fichiers/${s.id}`, { responseType: 'blob' })], s.nom, { type: s.type_mime })))
    const donnees: ShareData = prets.length ? { files: prets, text: texte } : { text: texte }
    if (navigator.share && (!prets.length || navigator.canShare?.(donnees))) {
      try {
        await navigator.share(donnees)
      } catch (e) {
        // La préparation a pris trop longtemps : le téléphone demande un nouveau toucher.
        if (e instanceof DOMException && e.name === 'NotAllowedError') {
          note.value = `Tout est prêt : touchez encore « Publier sur ${o.nom_reseau} ».`
          return
        }
        if (e instanceof DOMException && e.name === 'AbortError') return
        throw e
      }
    } else {
      // Pas de partage sur cet appareil (un ordinateur) : les fichiers se téléchargent.
      for (const s of supports) await telecharger(`/api/v1/fichiers/${s.id}`, s.nom)
      if (o.reseau === 'whatsapp') window.open(`https://wa.me/?text=${encodeURIComponent(texte)}`, '_blank', 'noopener')
      note.value = supports.length
        ? `Fichiers téléchargés${copiee ? ', texte copié' : ''} : publiez sur ${o.nom_reseau}.`
        : copiee ? `Texte copié : collez-le sur ${o.nom_reseau}.` : `Copiez le texte, puis collez-le sur ${o.nom_reseau}.`
    }
    if (!partagee.value.includes(o.id)) partagee.value.push(o.id)
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    occupe.value = ''
  }
}

const valide = (o: Offre) => !!o.texte_publication

// --- Rien pour ses réseaux : une vidéo se relaie quand même en statut ou à un proche. ---------
const relais = computed(() => {
  if (props.apercu || prises.value.length || proposees.value.length || !props.mesReseaux?.includes('whatsapp')) return ''
  const o = props.offres.find(valide)
  if (!o) return ''
  const tiktok = props.offres.find(x => x.lien_tiktok)?.lien_tiktok
  const texte = [o.texte_publication, tiktok && `Regardez la vidéo et abonnez-vous à notre TikTok : ${tiktok}`].filter(Boolean).join('\n\n')
  return `https://wa.me/?text=${encodeURIComponent(texte)}`
})
</script>

<template>
  <article class="carte mission">
    <h2>{{ titre }}</h2>

    <MiniatureVideo v-if="premiereImage" :fichier-id="premiereImage" :nom="`Aperçu de ${titre}`" class="couverture" />
    <ImageScene v-else scene="publier" class="couverture" />
    <p v-if="!prises.length" class="aide">{{ resume }}<template v-if="fermeture && estAujourdHui(fermeture)"> · avant {{ heureDe(fermeture) }}</template></p>

    <!-- Un dossier du jour pris : ce que le bénévole a choisi, publication par publication -->
    <template v-if="avecDossier && prises.length">
      <div class="entete-etape">
        <span class="aide">Ce que vous avez choisi, dans l'ordre.</span>
        <button v-if="aTelecharger.length" type="button" class="bouton bouton-petit" :disabled="!!occupe" @click="toutTelecharger">
          {{ occupe === 'tout' ? 'Téléchargement…' : `Tout télécharger (${aTelecharger.length} fichier${aTelecharger.length > 1 ? 's' : ''} · ${poids(poidsTotal)})` }}
        </button>
      </div>
      <section v-for="{ m, o } in prises" :key="m.id" class="etape" :aria-labelledby="`offre-${o.id}`">
        <h3 :id="`offre-${o.id}`">{{ nomOffre(o) }}</h3>
        <p v-if="!valide(o)" class="alerte alerte-info" role="note">Ce texte est en cours de nouvelle validation : attendez avant de publier.</p>
        <ol v-else class="kit">
          <li v-for="(pub, i) in o.publications ?? []" :key="i" class="element">
            <span class="numero" aria-hidden="true">{{ i + 1 }}</span>
            <div class="publication-dossier">
              <strong>{{ pub.titre }}</strong>
              <p v-if="pub.fichiers.length > 1" class="aide">{{ pub.fichiers.length }} fichiers, à publier ensemble, dans cet ordre.</p>
              <SupportDuKit
                v-for="(s, k) in pub.fichiers" :key="s.id" :support="s"
                :genre="pub.fichiers.length > 1 ? `${genre(s)} ${k + 1}/${pub.fichiers.length}` : genre(s)"
                :description="poids(s.taille)" :occupe="occupe" @telecharger="unFichier"
              />
              <div v-if="pub.texte" class="bloc">
                <div class="entete-bloc">
                  <span class="etiquette">Texte à copier</span>
                  <button type="button" class="bouton-texte" :aria-label="`Copier le texte : ${pub.titre}`" @click="copier(`pub-${o.id}-${i}`, pub.texte)">{{ copie === `pub-${o.id}-${i}` ? '✓ Copié' : 'Copier' }}</button>
                </div>
                <p class="legende">{{ pub.texte }}</p>
              </div>
              <ul v-if="pub.notes.length" class="notes">
                <li v-for="n in pub.notes" :key="n">{{ n }}</li>
              </ul>
              <button v-if="pub.fichiers.length || pub.texte" type="button" class="bouton bouton-secondaire" :disabled="!!occupe" @click="partager(o, pub, `partage-${o.id}-${i}`)">
                {{ occupe === `partage-${o.id}-${i}` ? 'Préparation…' : `Partager sur ${o.nom_reseau}` }}
              </button>
            </div>
          </li>
        </ol>
        <div v-if="o.consignes_reseau" class="bloc">
          <span class="etiquette">À savoir</span>
          <p class="legende">{{ o.consignes_reseau }}</p>
        </div>
        <div class="publication">
          <div v-if="m.releve" class="fait" role="status">
            <span>✓ {{ recue === m.id ? 'Merci ! C\'est noté.' : 'Publié. Merci !' }}</span>
          </div>
          <div v-else-if="attend(m.id)" class="fait attente" role="status">
            <span>✓ Noté sur votre téléphone.</span>
            <span class="aide">Pas de réseau pour l'instant : ce sera envoyé tout seul dès qu'il revient. Revenez avant le {{ formaterDateHeure(m.rapports_jusquau) }}.</span>
          </div>
          <button v-else-if="valide(o)" type="button" class="bouton" :disabled="envoi === m.id" @click="emit('publie', m)">
            C'est publié sur {{ nomOffre(o) }}
          </button>
        </div>
      </section>
    </template>

    <!-- Une réponse par réseau pris : est-ce publié ? -->
    <ul v-if="!avecDossier && prises.length" class="publier">
      <li v-for="{ m, o } in prises" :key="m.id" class="publication">
        <div v-if="m.releve" class="fait" role="status">
          <span>✓ {{ o.nom_reseau }} : {{ recue === m.id ? 'merci, c\'est noté.' : 'publié. Merci !' }}</span>
        </div>
        <div v-else-if="attend(m.id)" class="fait attente" role="status">
          <span>✓ {{ o.nom_reseau }} : noté sur votre téléphone.</span>
          <span class="aide">Pas de réseau pour l'instant : ce sera envoyé tout seul dès qu'il revient. Revenez avant le {{ formaterDateHeure(m.rapports_jusquau) }}.</span>
        </div>
        <template v-else-if="valide(o)">
          <p class="question">C'est publié sur {{ o.nom_reseau }} ?</p>
          <p v-if="textesCopies.includes(o.id)" class="aide">Le texte est copié : dans l'appli, appuyez longtemps, puis « Coller ».</p>
          <p v-else-if="partagee.includes(o.id)" class="aide">Si le texte n'est pas déjà dans l'appli, il est à copier dans « Voir les fichiers et le texte ».</p>
          <button type="button" class="bouton bouton-large" :disabled="envoi === m.id" @click="emit('publie', m)">Oui, c'est publié</button>
          <button type="button" class="bouton bouton-secondaire" :disabled="!!occupe" @click="partager(o)">
            {{ occupe === `partage-${o.id}` ? 'Préparation…' : `Publier sur ${o.nom_reseau}` }}
          </button>
        </template>
        <p v-else class="alerte alerte-info" role="note">{{ o.nom_reseau }} : le texte est en cours de nouvelle validation, attendez avant de publier.</p>
      </li>
    </ul>

    <!-- Un bouton par réseau : le premier geste, et souvent le seul. -->
    <div v-if="proposees.length" class="gestes">
      <button
        v-for="(o, i) in proposees" :key="o.id" type="button" class="bouton" :disabled="!!occupe"
        :class="i || prises.length ? 'bouton-secondaire' : 'bouton-large'"
        @click="avecDossier ? ouvrirLeDossier(o) : partager(o)"
      >
        {{ occupe === `partage-${o.id}` ? 'Préparation…' : `Publier sur ${nomOffre(o)}` }}
      </button>
    </div>
    <p v-else-if="!prises.length && ailleurs.length" class="aide">Cette mission est faite pour {{ enListe([...new Set(ailleurs.map(o => o.nom_reseau))]) }}.</p>
    <a v-if="relais" class="bouton" :href="relais" target="_blank" rel="noopener noreferrer">Relayer sur WhatsApp</a>
    <details v-if="ailleurs.length" class="replie">
      <summary>Publier sur un autre réseau</summary>
      <div class="gestes">
        <button v-for="o in ailleurs" :key="o.id" type="button" class="bouton bouton-secondaire" :disabled="!!occupe" @click="avecDossier ? ouvrirLeDossier(o) : partager(o)">Publier sur {{ nomOffre(o) }}</button>
      </div>
    </details>

    <details v-if="!avecDossier" class="replie">
      <summary>Voir les fichiers et le texte</summary>
      <section class="etape" :aria-labelledby="`kit-${offres[0]?.id}`">
        <div class="entete-etape">
          <h3 :id="`kit-${offres[0]?.id}`">Les fichiers</h3>
          <button v-if="aTelecharger.length" type="button" class="bouton bouton-petit" :disabled="!!occupe" @click="toutTelecharger">
            {{ occupe === 'tout' ? 'Téléchargement…' : `Tout télécharger (${aTelecharger.length} fichier${aTelecharger.length > 1 ? 's' : ''} · ${poids(poidsTotal)})` }}
          </button>
        </div>
        <p v-if="!kit.length" class="aide">Pas de fichier pour cette mission : le texte suffit.</p>
        <div v-if="carrousel.length > 1" class="carrousel">
          <span><strong>Carrousel de {{ carrousel.length }} images</strong> : publiez-les ensemble, dans l'ordre des numéros.</span>
          <button type="button" class="bouton bouton-secondaire bouton-petit" :disabled="!!occupe" @click="telechargerLeCarrousel">
            {{ occupe === 'carrousel' ? 'Téléchargement…' : 'Télécharger le carrousel' }}
          </button>
        </div>
        <ol v-if="kit.length" class="kit">
          <li v-for="(s, i) in kit" :key="s.id" class="element">
            <span class="numero" aria-hidden="true">{{ i + 1 }}</span>
            <SupportDuKit :support="s" :genre="genre(s) + formeDe(s)" :description="`${poids(s.taille)} · pour ${enListe(reseauxDe(s))}`" :occupe="occupe" @telecharger="unFichier" />
          </li>
        </ol>
      </section>

      <section class="etape" :aria-labelledby="`texte-${offres[0]?.id}`">
        <h3 :id="`texte-${offres[0]?.id}`">Le texte</h3>
        <p v-if="enRevalidation.length" class="alerte alerte-info" role="note">Le texte pour {{ enListe(enRevalidation) }} est en cours de nouvelle validation : attendez avant d'y publier.</p>
        <div v-for="g in legendes" :key="g.cle" class="bloc">
          <div class="entete-bloc">
            <span class="etiquette">Légende pour {{ enListe(g.reseaux) }}</span>
            <button type="button" class="bouton-texte" :aria-label="`Copier la légende pour ${enListe(g.reseaux)}`" @click="copier(g.cle, g.texte)">{{ copie === g.cle ? '✓ Copiée' : 'Copier' }}</button>
          </div>
          <p class="legende">{{ g.texte }}</p>
        </div>
        <div v-if="comptes.length" class="bloc">
          <div class="entete-bloc">
            <span class="etiquette">Comptes à identifier</span>
            <button type="button" class="bouton-texte" aria-label="Copier les comptes à identifier" @click="copier('comptes', texteDesComptes)">{{ copie === 'comptes' ? '✓ Copiés' : 'Copier' }}</button>
          </div>
          <ul class="comptes">
            <li v-for="c in comptes" :key="c.nom">
              <span class="compte">{{ c.nom }}</span>
              <span class="liens-compte">
                <a v-for="l in c.liens" :key="l.reseau" :href="l.lien" target="_blank" rel="noopener noreferrer" class="lien-compte" :aria-label="`${c.nom} sur ${l.reseau}`">{{ l.reseau }}</a>
              </span>
            </li>
          </ul>
          <p v-if="surFacebook" class="aide">Sur Facebook, tapez @ puis le nom et choisissez la page dans la liste : l'identification ne marche qu'ainsi.</p>
        </div>
        <p v-for="c in consignes" :key="c" class="aide">{{ c }}</p>
      </section>

    </details>

    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="note" class="alerte alerte-info" role="status">{{ note }}</p>
  </article>
</template>

<style scoped>
.mission { padding: 16px; margin: 14px 0; display: grid; gap: 12px; }
.mission h2 { font-size: 1.25rem; margin: 0; }
.couverture { width: 100%; max-height: 260px; aspect-ratio: auto; object-fit: cover; border-radius: 14px; }
.replie summary { min-height: 44px; display: flex; align-items: center; font-weight: 650; color: var(--primaire-fonce); cursor: pointer; text-decoration: underline; text-underline-offset: 3px; }
.replie[open] summary { margin-bottom: 8px; }
.replie .etape + .etape { margin-top: 12px; }
.etape { display: grid; gap: 10px; padding-top: 10px; border-top: 1px solid var(--bordure); }
.etape h3 { margin: 0; font-size: 1.08rem; }
.entete-etape { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }
.publication-dossier { display: grid; gap: 10px; min-width: 0; }
.notes { margin: 0; padding-left: 18px; display: grid; gap: 4px; font-size: 0.92rem; }
.carrousel { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; padding: 10px 12px; border-radius: 12px; background: var(--fond-doux); }
.kit { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
.element { display: grid; grid-template-columns: 30px 1fr; gap: 10px; align-items: start; }
.numero { width: 30px; height: 30px; border-radius: 50%; background: var(--texte); color: #fff; font-weight: 800; display: grid; place-items: center; }
.bloc { display: grid; gap: 6px; padding: 12px 14px; border-radius: 14px; background: var(--fond-doux); }
.entete-bloc { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.etiquette { font-size: 0.8rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--texte-doux); }
.bouton-texte { min-height: 36px; padding: 0 12px; border: 0; border-radius: 999px; background: var(--surface); color: var(--primaire-fonce); font: inherit; font-weight: 700; cursor: pointer; }
.legende { margin: 0; white-space: pre-line; overflow-wrap: anywhere; font-size: 1.02rem; line-height: 1.45; }
.comptes { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.comptes li { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 10px; }
.compte { padding: 4px 12px; border-radius: 999px; background: var(--primaire-clair); color: var(--primaire-fonce); font-weight: 700; }
.lien-compte { font-size: 0.9rem; overflow-wrap: anywhere; }
.liens-compte { display: flex; flex-wrap: wrap; gap: 4px 12px; }
.publier { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.publication { display: grid; gap: 8px; padding: 12px; border-radius: 14px; border: 1px solid var(--bordure); }
.gestes { display: grid; gap: 8px; }
.gestes .bouton { min-height: 50px; border-radius: 999px; }
.question { margin: 0; font-weight: 800; font-size: 1.1rem; }
.fait { display: grid; gap: 6px; padding: 12px; border-radius: 8px; background: var(--succes-clair, #e8f5ee); color: var(--succes, #1d7a46); font-weight: 700; }
</style>
