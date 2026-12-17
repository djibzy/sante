<script setup lang="ts">
import type { Offre, SupportMission } from '~/types/campagnes'

// Le kit d'une publication, pour le bénévole : les vidéos et affiches faites pour son réseau, la
// légende de ce réseau, les comptes à identifier, puis un seul bouton « Partager ». Sur un
// téléphone, le partage ouvre l'appli choisie avec les fichiers ; la légende est copiée en même
// temps, car certaines applis (Instagram, TikTok) n'acceptent pas le texte joint. Sans partage
// possible, les fichiers se téléchargent et WhatsApp s'ouvre avec la légende.
const props = defineProps<{ offre: Offre; apercu?: boolean }>()
const emit = defineEmits<{ partage: [] }>()
const { appeler, telecharger } = useApiCampagnes()

const erreur = ref('')
const note = ref('')
const prepare = ref(false)
const pretsAPartager = ref<File[] | null>(null)
const copie = ref<'legende' | 'comptes' | null>(null)

const supports = computed(() => props.offre.supports ?? [])
const estVideo = (s: SupportMission) => s.type_mime.startsWith('video/')
const estImage = (s: SupportMission) => s.type_mime.startsWith('image/')
const genre = (s: SupportMission) =>
  estVideo(s) ? 'Vidéo' : estImage(s) ? 'Affiche' : s.type_mime.startsWith('audio/') ? 'Son' : s.type_mime === 'application/pdf' ? 'Document' : 'Fichier'
const comptes = computed(() => props.offre.comptes ?? [])

/** La légende complète, prête à coller : le texte du réseau, les mots-dièse, les comptes, le lien. */
const legende = computed(() => {
  const o = props.offre
  const morceaux = [o.legende || o.texte_publication, o.mots_cles, comptes.value.join(' ')]
  if (o.lien_page) morceaux.push(`👉 Suivez notre page : ${o.lien_page}`)
  return morceaux.filter(Boolean).join('\n\n')
})

async function copier(quoi: 'legende' | 'comptes') {
  erreur.value = ''
  try {
    await navigator.clipboard.writeText(quoi === 'legende' ? legende.value : comptes.value.join(' '))
    copie.value = quoi
    setTimeout(() => { if (copie.value === quoi) copie.value = null }, 4000)
    return true
  } catch {
    if (quoi === 'comptes') erreur.value = 'La copie est bloquée sur ce téléphone : appuyez longuement sur les comptes pour les copier.'
    return false
  }
}

/** Les fichiers du kit, lus avec la session : aucun n'a d'adresse publique. */
async function fichiers(): Promise<File[]> {
  return Promise.all(supports.value.map(async s =>
    new File([await appeler<Blob>(`/api/v1/fichiers/${s.id}`, { responseType: 'blob' })], s.nom, { type: s.type_mime })))
}

function ouvrirWhatsApp() {
  window.open(`https://wa.me/?text=${encodeURIComponent(legende.value)}`, '_blank', 'noopener')
}

/** Un toucher : la légende copiée, les fichiers prêts, puis l'appli du téléphone. */
async function partager() {
  erreur.value = note.value = ''
  if (props.apercu) {
    note.value = 'Aperçu : chez un bénévole, ce bouton ouvre WhatsApp, Facebook ou TikTok avec le kit.'
    return
  }
  const copiee = await copier('legende')
  prepare.value = true
  try {
    const prets = pretsAPartager.value ?? await fichiers()
    pretsAPartager.value = prets
    const donnees: ShareData = prets.length ? { files: prets, text: legende.value } : { text: legende.value }
    if (navigator.share && (!prets.length || navigator.canShare?.(donnees))) {
      try {
        await navigator.share(donnees)
      } catch (e) {
        // La préparation a pris trop longtemps : le téléphone demande un nouveau toucher.
        if (e instanceof DOMException && e.name === 'NotAllowedError') {
          note.value = 'Tout est prêt : touchez encore « Partager ».'
          return
        }
        if (e instanceof DOMException && e.name === 'AbortError') return // partage annulé
        throw e
      }
      if (prets.length && copiee) note.value = 'La légende est copiée : collez-la si l\'appli ne l\'a pas mise.'
      emit('partage')
      return
    }
    // Pas de partage sur cet appareil (un ordinateur) : les fichiers se téléchargent.
    for (const s of supports.value) await telecharger(`/api/v1/fichiers/${s.id}`, s.nom)
    if (props.offre.reseau === 'whatsapp') ouvrirWhatsApp()
    note.value = supports.value.length
      ? `Fichiers téléchargés${copiee ? ', légende copiée' : ''} : publiez-les sur ${props.offre.nom_reseau}.`
      : `${copiee ? 'Légende copiée' : 'Copiez la légende'} : collez-la sur ${props.offre.nom_reseau}.`
    emit('partage')
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    prepare.value = false
  }
}

async function un(s: SupportMission) {
  erreur.value = ''
  try {
    await telecharger(`/api/v1/fichiers/${s.id}`, s.nom)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
</script>

<template>
  <div class="kit">
    <ul v-if="supports.length" class="galerie" aria-label="Vidéos et affiches à partager">
      <li v-for="s in supports" :key="s.id">
        <button type="button" class="vignette" :aria-label="`Enregistrer ${genre(s).toLowerCase()} ${s.nom}`" @click="un(s)">
          <MiniatureVideo v-if="estVideo(s) && s.miniature" :fichier-id="s.miniature.id" :nom="`Miniature de ${s.nom}`" class="image-kit" />
          <MiniatureVideo v-else-if="estImage(s)" :fichier-id="s.id" :nom="s.nom" class="image-kit" />
          <span v-else class="image-kit vide" aria-hidden="true">{{ estVideo(s) ? '▶' : s.type_mime.startsWith('audio/') ? '♪' : 'PDF' }}</span>
          <span v-if="estVideo(s)" class="lecture" aria-hidden="true">▶</span>
        </button>
        <span class="type">{{ genre(s) }} · {{ poids(s.taille) }}</span>
      </li>
    </ul>

    <div class="bloc">
      <div class="entete-bloc">
        <span class="etiquette">Légende pour {{ offre.nom_reseau }}</span>
        <button type="button" class="bouton-texte" @click="copier('legende')">{{ copie === 'legende' ? '✓ Copiée' : 'Copier' }}</button>
      </div>
      <p class="legende">{{ legende }}</p>
    </div>

    <div v-if="comptes.length" class="bloc">
      <div class="entete-bloc">
        <span class="etiquette">Comptes à identifier</span>
        <button type="button" class="bouton-texte" @click="copier('comptes')">{{ copie === 'comptes' ? '✓ Copiés' : 'Copier' }}</button>
      </div>
      <ul class="comptes">
        <li v-for="c in comptes" :key="c">{{ c }}</li>
      </ul>
      <p class="aide">Sur Facebook, tapez @ puis le nom et choisissez la page dans la liste : l'identification ne marche qu'ainsi.</p>
    </div>

    <p v-if="offre.consignes" class="aide">{{ offre.consignes }}</p>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="note" class="alerte alerte-info" role="status">{{ note }}</p>

    <button type="button" class="bouton bouton-large partager" :disabled="prepare" @click="partager">
      {{ prepare ? 'Préparation du kit…' : `Partager sur ${offre.nom_reseau}` }}
    </button>
    <a v-if="offre.lien_ressource" :href="offre.lien_ressource" target="_blank" rel="noopener noreferrer" class="lien-ressource">Ouvrir le visuel en ligne</a>
  </div>
</template>

<style scoped>
.kit { display: grid; gap: 12px; }
.galerie { list-style: none; margin: 0; padding: 0 0 4px; display: flex; gap: 10px; overflow-x: auto; scroll-snap-type: x mandatory; }
.galerie li { flex: none; display: grid; gap: 4px; scroll-snap-align: start; }
.vignette { position: relative; padding: 0; border: 0; background: none; cursor: pointer; border-radius: 14px; }
.kit .image-kit { display: grid; place-items: center; width: 150px; height: 190px; aspect-ratio: auto; object-fit: cover; border-radius: 14px; border: 1px solid var(--bordure); background: var(--fond-doux); font-weight: 700; color: var(--texte-doux); }
.lecture { position: absolute; inset: 0; display: grid; place-items: center; color: #fff; font-size: 2rem; text-shadow: 0 2px 8px rgba(0, 0, 0, 0.5); }
.type { font-size: 0.8rem; color: var(--texte-doux); }
.bloc { display: grid; gap: 6px; padding: 12px 14px; border-radius: 14px; background: var(--fond-doux); }
.entete-bloc { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.etiquette { font-size: 0.8rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--texte-doux); }
.bouton-texte { min-height: 36px; padding: 0 12px; border: 0; border-radius: 999px; background: var(--surface); color: var(--primaire-fonce); font: inherit; font-weight: 700; cursor: pointer; }
.legende { margin: 0; white-space: pre-line; overflow-wrap: anywhere; font-size: 1.02rem; line-height: 1.45; }
.comptes { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 6px; }
.comptes li { padding: 6px 12px; border-radius: 999px; background: var(--primaire-clair); color: var(--primaire-fonce); font-weight: 700; font-size: 0.95rem; }
.partager { min-height: 54px; border-radius: 999px; font-size: 1.1rem; }
.lien-ressource { justify-self: center; font-size: 0.95rem; }
</style>
