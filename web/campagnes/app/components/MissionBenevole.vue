<script setup lang="ts">
import type { MissionDigitale, Offre, SupportMission } from '~/types/campagnes'

// Une mission, pour le bénévole, toujours dans le même ordre (décision D52) :
//   0. il la voit (image, titre, contenu du kit, heure limite) et la prend ;
//   1. il dit où il publie : il ne reçoit que ce qui sert à ces réseaux ;
//   2. le kit, numéroté : chaque vidéo avec sa miniature à côté, à regarder et à télécharger dans
//      sa qualité d'origine, un par un ou tout d'un coup ;
//   3. le texte à copier : la légende de chaque réseau avec ses mots-dièse, le lien de la page, les
//      comptes à identifier et leurs liens ;
//   4. publier, réseau par réseau, puis « C'est publié ».
// Aucun fichier n'a d'adresse publique : tout se lit par l'API, avec la session.
const props = defineProps<{
  campagne: string
  titre: string
  /** Toutes les offres de la mission (un réseau chacune), avec leurs supports. */
  offres: Offre[]
  /** Celles que le bénévole a prises aujourd'hui. */
  missions: MissionDigitale[]
  /** Combien de réseaux il peut encore prendre ; 0 : plus aucun. */
  restants: number
  fermeture: string | null
  apercu?: boolean
  envoi?: string | null
  attend: (id: string) => boolean
  recue?: string | null
}>()
const emit = defineEmits<{ prendre: [offres: Offre[]]; publie: [mission: MissionDigitale] }>()
const { appeler, telecharger } = useApiCampagnes()

const erreur = ref('')
const note = ref('')
const occupe = ref('')
const copie = ref('')
const partagee = ref<string[]>([])

// --- Avant de la prendre ----------------------------------------------------------------------
const libres = computed(() => props.offres.filter(o => !o.choisie && !o.mission_id))
const prises = computed(() => props.missions
  .map(m => ({ m, o: props.offres.find(o => o.id === m.offre_id) }))
  .filter((x): x is { m: MissionDigitale; o: Offre } => !!x.o))
const choixOuvert = ref(false)
const reseauxCoches = ref<string[]>([])
function ouvrirLeChoix() {
  reseauxCoches.value = libres.value.slice(0, Math.max(props.restants, 1)).map(o => o.id)
  choixOuvert.value = true
}
const tropDeReseaux = computed(() => reseauxCoches.value.length > props.restants)
function prendre() {
  const offres = libres.value.filter(o => reseauxCoches.value.includes(o.id))
  if (!offres.length || tropDeReseaux.value) return
  emit('prendre', offres)
  choixOuvert.value = false
}

// --- Le kit : les fichiers des réseaux pris (avant : ceux de toute la mission), sans doublon. -----
const estVideo = (s: SupportMission) => s.type_mime.startsWith('video/')
const estImage = (s: SupportMission) => s.type_mime.startsWith('image/')
const genre = (s: SupportMission) =>
  estVideo(s) ? 'Vidéo' : estImage(s) ? 'Affiche' : s.type_mime.startsWith('audio/') ? 'Son' : s.type_mime === 'application/pdf' ? 'Document' : 'Fichier'
const fichiersDe = (offres: Offre[]) => {
  const vus = new Map<string, SupportMission>()
  for (const o of offres) for (const s of o.supports ?? []) vus.set(s.id, s)
  // Les vidéos d'abord, puis les affiches, puis le reste.
  const rang = (s: SupportMission) => (estVideo(s) ? 0 : estImage(s) ? 1 : 2)
  return [...vus.values()].sort((a, b) => rang(a) - rang(b))
}
const kit = computed(() => fichiersDe(prises.value.length ? prises.value.map(x => x.o) : props.offres))
const aTelecharger = computed(() => kit.value.flatMap(s => [
  { id: s.id, nom: s.nom, taille: s.taille },
  ...(s.miniature ? [s.miniature] : []),
]))
const poidsTotal = computed(() => aTelecharger.value.reduce((t, f) => t + f.taille, 0))
const resume = computed(() => {
  const n = (f: (s: SupportMission) => boolean) => kit.value.filter(f).length
  const parties = [
    n(estVideo) && `${n(estVideo)} vidéo${n(estVideo) > 1 ? 's' : ''}`,
    n(estImage) && `${n(estImage)} affiche${n(estImage) > 1 ? 's' : ''}`,
    'la légende prête',
  ].filter(Boolean)
  return parties.join(', ')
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
const comptesAvecLiens = (o: Offre) => (o.comptes ?? []).map(c => ({ nom: c, lien: lienDuCompte(c, o.reseau) }))
const texteDesComptes = (o: Offre) => comptesAvecLiens(o).map(c => (c.lien ? `${c.nom} ${c.lien}` : c.nom)).join('\n')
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
async function partager(o: Offre) {
  erreur.value = note.value = ''
  if (props.apercu) {
    note.value = `Aperçu : chez un bénévole, ce bouton ouvre ${o.nom_reseau} avec le kit.`
    return
  }
  const texte = legende(o)
  const copiee = await copier(`legende-${o.id}`, texte)
  occupe.value = `partage-${o.id}`
  try {
    const supports = o.supports ?? []
    const prets = await Promise.all(supports.map(async s =>
      new File([await appeler<Blob>(`/api/v1/fichiers/${s.id}`, { responseType: 'blob' })], s.nom, { type: s.type_mime })))
    const donnees: ShareData = prets.length ? { files: prets, text: texte } : { text: texte }
    if (navigator.share && (!prets.length || navigator.canShare?.(donnees))) {
      try {
        await navigator.share(donnees)
      } catch (e) {
        // La préparation a pris trop longtemps : le téléphone demande un nouveau toucher.
        if (e instanceof DOMException && e.name === 'NotAllowedError') {
          note.value = `Tout est prêt : touchez encore « Partager sur ${o.nom_reseau} ».`
          return
        }
        if (e instanceof DOMException && e.name === 'AbortError') return
        throw e
      }
      if (prets.length && copiee) note.value = 'La légende est copiée : collez-la si l\'appli ne l\'a pas mise.'
    } else {
      // Pas de partage sur cet appareil (un ordinateur) : les fichiers se téléchargent.
      for (const s of supports) await telecharger(`/api/v1/fichiers/${s.id}`, s.nom)
      if (o.reseau === 'whatsapp') window.open(`https://wa.me/?text=${encodeURIComponent(texte)}`, '_blank', 'noopener')
      note.value = `${supports.length ? 'Fichiers téléchargés' : 'Rien à télécharger'}${copiee ? ', légende copiée' : ''} : publiez sur ${o.nom_reseau}.`
    }
    if (!partagee.value.includes(o.id)) partagee.value.push(o.id)
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    occupe.value = ''
  }
}

const valide = (o: Offre) => !!o.texte_publication
</script>

<template>
  <article class="carte mission">
    <p class="sur-titre">{{ campagne }}</p>
    <h2>{{ titre }}</h2>

    <!-- 0. La mission, avant de la prendre -->
    <template v-if="!prises.length">
      <MiniatureVideo v-if="premiereImage" :fichier-id="premiereImage" :nom="`Aperçu de ${titre}`" class="couverture" />
      <p class="aide">{{ resume }}<template v-if="fermeture && estAujourdHui(fermeture)"> · à prendre avant {{ heureDe(fermeture) }}</template></p>
      <ul class="pastilles" aria-label="Réseaux de la mission">
        <li v-for="o in offres" :key="o.id">{{ o.nom_reseau }}</li>
      </ul>
      <button v-if="!choixOuvert" type="button" class="bouton bouton-large grand" :disabled="!restants || !libres.length" @click="ouvrirLeChoix">
        Je prends cette mission
      </button>
      <fieldset v-else class="choix-reseaux">
        <legend>1. Où allez-vous publier ?</legend>
        <p class="aide">Vous ne recevrez que ce qui sert à ces réseaux.<template v-if="restants < libres.length"> {{ restants }} au plus.</template></p>
        <label v-for="o in libres" :key="o.id" class="reseau" :class="{ coche: reseauxCoches.includes(o.id) }">
          <input v-model="reseauxCoches" type="checkbox" :value="o.id">
          <span>{{ o.nom_reseau }} · {{ o.nom_format }}</span>
        </label>
        <p v-if="tropDeReseaux" class="alerte alerte-erreur" role="alert">Cette mission se publie sur {{ restants }} réseau{{ restants > 1 ? 'x' : '' }} au plus : décochez-en.</p>
        <button type="button" class="bouton bouton-large grand" :disabled="!reseauxCoches.length || tropDeReseaux || envoi === 'prendre'" @click="prendre">
          Voir mon kit
        </button>
      </fieldset>
    </template>

    <!-- 2 à 4. La mission prise : le kit, le texte, publier -->
    <template v-else>
      <section class="etape" :aria-labelledby="`kit-${offres[0]?.id}`">
        <div class="entete-etape">
          <h3 :id="`kit-${offres[0]?.id}`">1. Le kit</h3>
          <button v-if="aTelecharger.length" type="button" class="bouton bouton-petit" :disabled="!!occupe" @click="toutTelecharger">
            {{ occupe === 'tout' ? 'Téléchargement…' : `Tout télécharger (${aTelecharger.length} fichier${aTelecharger.length > 1 ? 's' : ''} · ${poids(poidsTotal)})` }}
          </button>
        </div>
        <p v-if="!kit.length" class="aide">Pas de fichier pour cette mission : le texte suffit.</p>
        <ol v-else class="kit">
          <li v-for="(s, i) in kit" :key="s.id" class="element">
            <span class="numero" aria-hidden="true">{{ i + 1 }}</span>
            <div class="medias" :class="{ double: estVideo(s) && s.miniature }">
              <!-- La vidéo, à regarder avant de la prendre ; sa miniature à côté. -->
              <div class="media">
                <LecteurVideo v-if="estVideo(s)" :video="s" />
                <MiniatureVideo v-else-if="estImage(s)" :fichier-id="s.id" :nom="s.nom" class="image" />
                <span v-else class="image vide" aria-hidden="true">{{ s.type_mime.startsWith('audio/') ? '♪' : 'PDF' }}</span>
                <p class="legende-fichier"><strong>{{ genre(s) }}</strong> · {{ poids(s.taille) }}<template v-if="s.libelles_cibles.length"> · pour {{ s.libelles_cibles.join(', ') }}</template></p>
                <button type="button" class="bouton bouton-secondaire bouton-petit" :disabled="!!occupe" :aria-label="`Télécharger ${genre(s).toLowerCase()} ${s.nom}`" @click="unFichier(s)">
                  {{ occupe === s.id ? 'Téléchargement…' : 'Télécharger' }}
                </button>
              </div>
              <div v-if="estVideo(s) && s.miniature" class="media">
                <MiniatureVideo :fichier-id="s.miniature.id" :nom="`Miniature de ${s.nom}`" class="image" />
                <p class="legende-fichier"><strong>Miniature</strong> · {{ poids(s.miniature.taille) }} · l'image de couverture</p>
                <button type="button" class="bouton bouton-secondaire bouton-petit" :disabled="!!occupe" :aria-label="`Télécharger la miniature de ${s.nom}`" @click="unFichier(s.miniature)">
                  {{ occupe === s.miniature.id ? 'Téléchargement…' : 'Télécharger' }}
                </button>
              </div>
            </div>
          </li>
        </ol>
      </section>

      <section class="etape" :aria-labelledby="`texte-${offres[0]?.id}`">
        <h3 :id="`texte-${offres[0]?.id}`">2. Le texte à copier</h3>
        <template v-for="{ o } in prises" :key="o.id">
          <p v-if="!valide(o)" class="alerte alerte-info" role="note">Le texte pour {{ o.nom_reseau }} est en cours de nouvelle validation : attendez avant de publier.</p>
          <template v-else>
            <div class="bloc">
              <div class="entete-bloc">
                <span class="etiquette">Légende pour {{ o.nom_reseau }}</span>
                <button type="button" class="bouton-texte" @click="copier(`legende-${o.id}`, legende(o))">{{ copie === `legende-${o.id}` ? '✓ Copiée' : 'Copier' }}</button>
              </div>
              <p class="legende">{{ legende(o) }}</p>
            </div>
            <div v-if="o.comptes?.length" class="bloc">
              <div class="entete-bloc">
                <span class="etiquette">Comptes à identifier sur {{ o.nom_reseau }}</span>
                <button type="button" class="bouton-texte" :aria-label="`Copier les comptes à identifier sur ${o.nom_reseau}`" @click="copier(`comptes-${o.id}`, texteDesComptes(o))">{{ copie === `comptes-${o.id}` ? '✓ Copiés' : 'Copier' }}</button>
              </div>
              <ul class="comptes">
                <li v-for="c in comptesAvecLiens(o)" :key="c.nom">
                  <span class="compte">{{ c.nom }}</span>
                  <a v-if="c.lien" :href="c.lien" target="_blank" rel="noopener noreferrer" class="lien-compte">{{ c.lien.replace(/^https:\/\/(www\.)?/, '') }}</a>
                </li>
              </ul>
              <p v-if="o.reseau === 'facebook'" class="aide">Sur Facebook, tapez @ puis le nom et choisissez la page dans la liste : l'identification ne marche qu'ainsi.</p>
            </div>
            <p v-if="o.consignes" class="aide">{{ o.consignes }}</p>
          </template>
        </template>
      </section>

      <section class="etape" :aria-labelledby="`publier-${offres[0]?.id}`">
        <h3 :id="`publier-${offres[0]?.id}`">3. Publier</h3>
        <p class="aide">Sur chaque réseau : ouvrez l'appli, choisissez la vidéo ou l'affiche, collez la légende, identifiez les comptes, puis publiez.</p>
        <ul class="publier">
          <li v-for="{ m, o } in prises" :key="m.id" class="publication">
            <strong class="reseau-nom">{{ o.nom_reseau }}</strong>
            <div v-if="m.releve" class="fait" role="status">
              <span>✓ {{ recue === m.id ? 'Merci ! C\'est noté.' : 'Publié. Merci !' }}</span>
              <NuxtLink to="/benevole/digital">Ajouter mes vues et partages (si vous les voyez)</NuxtLink>
            </div>
            <div v-else-if="attend(m.id)" class="fait attente" role="status">
              <span>✓ Noté sur votre téléphone.</span>
              <span class="aide">Pas de réseau pour l'instant : ce sera envoyé tout seul dès qu'il revient. Revenez avant le {{ formaterDateHeure(m.rapports_jusquau) }}.</span>
            </div>
            <div v-else-if="valide(o)" class="gestes" :class="{ attendu: partagee.includes(o.id) }">
              <button type="button" class="bouton" :disabled="!!occupe" @click="partager(o)">
                {{ occupe === `partage-${o.id}` ? 'Préparation…' : `Partager sur ${o.nom_reseau}` }}
              </button>
              <p v-if="partagee.includes(o.id)" class="question">C'est publié sur {{ o.nom_reseau }} ?</p>
              <button type="button" class="bouton" :class="partagee.includes(o.id) ? '' : 'bouton-secondaire'" :disabled="envoi === m.id" @click="emit('publie', m)">
                {{ partagee.includes(o.id) ? 'Oui, c\'est publié' : 'J\'ai déjà publié' }}
              </button>
            </div>
          </li>
        </ul>
      </section>

      <div v-if="restants && libres.length" class="ajouter">
        <span class="aide">Publier aussi sur :</span>
        <button v-for="o in libres" :key="o.id" type="button" class="bouton bouton-secondaire bouton-petit" :disabled="envoi === 'prendre'" @click="emit('prendre', [o])">
          + {{ o.nom_reseau }}
        </button>
      </div>
    </template>

    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="note" class="alerte alerte-info" role="status">{{ note }}</p>
  </article>
</template>

<style scoped>
.mission { padding: 16px; margin: 14px 0; display: grid; gap: 12px; }
.mission h2 { font-size: 1.25rem; margin: 0; }
.sur-titre { margin: 0; }
.couverture { width: 100%; max-height: 260px; aspect-ratio: auto; object-fit: cover; border-radius: 14px; }
.pastilles { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 6px; }
.pastilles li { padding: 4px 12px; border-radius: 999px; background: var(--fond-doux); font-weight: 700; font-size: 0.9rem; }
.grand { font-size: 1.12rem; padding-block: 14px; }
.choix-reseaux { display: grid; gap: 8px; margin: 0; padding: 12px; border: 1px solid var(--bordure); border-radius: 14px; }
.choix-reseaux legend { font-weight: 800; padding: 0 4px; }
.reseau { display: flex; align-items: center; gap: 10px; min-height: 52px; padding: 0 14px; border: 1.5px solid var(--bordure); border-radius: 12px; font-weight: 700; cursor: pointer; }
.reseau.coche { border-color: var(--primaire); background: var(--primaire-clair); }
.reseau input { width: 22px; height: 22px; }
.etape { display: grid; gap: 10px; padding-top: 10px; border-top: 1px solid var(--bordure); }
.etape h3 { margin: 0; font-size: 1.08rem; }
.entete-etape { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }
.kit { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
.element { display: grid; grid-template-columns: 30px 1fr; gap: 10px; align-items: start; }
.numero { width: 30px; height: 30px; border-radius: 50%; background: var(--texte); color: #fff; font-weight: 800; display: grid; place-items: center; }
.medias { display: grid; gap: 10px; }
.medias.double { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
.media { display: grid; gap: 6px; align-content: start; min-width: 0; }
.media :deep(.image), .media .image { width: 100%; aspect-ratio: auto; max-height: 240px; object-fit: contain; border-radius: 12px; background: var(--fond-doux); }
.media .vide { display: grid; place-items: center; height: 90px; font-weight: 700; color: var(--texte-doux); }
.media :deep(.lecteur) { margin: 0; }
.legende-fichier { margin: 0; font-size: 0.85rem; color: var(--texte-doux); overflow-wrap: anywhere; }
.bloc { display: grid; gap: 6px; padding: 12px 14px; border-radius: 14px; background: var(--fond-doux); }
.entete-bloc { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.etiquette { font-size: 0.8rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--texte-doux); }
.bouton-texte { min-height: 36px; padding: 0 12px; border: 0; border-radius: 999px; background: var(--surface); color: var(--primaire-fonce); font: inherit; font-weight: 700; cursor: pointer; }
.legende { margin: 0; white-space: pre-line; overflow-wrap: anywhere; font-size: 1.02rem; line-height: 1.45; }
.comptes { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.comptes li { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 10px; }
.compte { padding: 4px 12px; border-radius: 999px; background: var(--primaire-clair); color: var(--primaire-fonce); font-weight: 700; }
.lien-compte { font-size: 0.9rem; overflow-wrap: anywhere; }
.publier { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.publication { display: grid; gap: 8px; padding: 12px; border-radius: 14px; border: 1px solid var(--bordure); }
.reseau-nom { font-size: 1.05rem; }
.gestes { display: grid; gap: 8px; }
.gestes.attendu { padding: 12px; border-radius: 12px; background: var(--primaire-clair); }
.gestes .bouton { min-height: 50px; border-radius: 999px; }
.question { margin: 0; font-weight: 800; font-size: 1.1rem; }
.fait { display: grid; gap: 6px; padding: 12px; border-radius: 8px; background: var(--succes-clair, #e8f5ee); color: var(--succes, #1d7a46); font-weight: 700; }
.fait a { color: inherit; font-weight: 500; }
.ajouter { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
@media (max-width: 380px) { .medias.double { grid-template-columns: 1fr; } }
</style>
