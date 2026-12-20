<script setup lang="ts">
import type { Offre, SupportMission } from '~/types/campagnes'

// Ce qu'il faut pour publier sur le réseau choisi : les miniatures et visuels faits pour lui, la
// légende (texte validé, mots-clés, lien de la page de la structure quand elle a déjà publié), et
// tout télécharger d'un geste. Quand rien n'est fait pour ce réseau, un texte le dit de lui-même et
// nomme les réseaux pour lesquels des contenus sont prêts.
const props = defineProps<{
  offre: Offre
  // Les autres réseaux de la même mission, pour dire où des contenus sont prêts.
  autres?: Offre[]
}>()
const { telecharger } = useApiCampagnes()
const erreur = ref('')
const copie = ref(false)
const enCours = ref(false)
const faits = ref(0)

const supports = computed(() => props.offre.supports ?? [])
const estVideo = (s: SupportMission) => s.type_mime.startsWith('video/')
const estImage = (s: SupportMission) => s.type_mime.startsWith('image/')
const genre = (s: SupportMission) =>
  estVideo(s) ? 'Vidéo' : estImage(s) ? 'Visuel' : s.type_mime.startsWith('audio/') ? 'Son' : 'Fichier'

const legende = computed(() => {
  const o = props.offre
  const morceaux = [o.texte_publication, o.mots_cles]
  if (o.lien_page) morceaux.push(`👉 Suivez notre page : ${o.lien_page}`)
  // Le statut WhatsApp rend les liens cliquables : on y ajoute toujours notre compte TikTok.
  if (o.reseau === 'whatsapp' && o.lien_tiktok && o.lien_tiktok !== o.lien_page) morceaux.push(`Notre TikTok : ${o.lien_tiktok}`)
  return morceaux.filter(Boolean).join('\n\n')
})

/** Les réseaux pour lesquels des contenus sont prêts : ceux visés par les fichiers, et les autres
 * réseaux de la mission qui ont un contenu fait pour eux. */
const disponibles = computed(() => {
  const noms = new Set<string>()
  for (const o of [props.offre, ...(props.autres ?? [])]) {
    for (const s of o.supports ?? []) s.libelles_cibles.forEach(l => noms.add(l))
    if (o.fait_pour_le_reseau && o.id !== props.offre.id) noms.add(`${o.nom_reseau} · ${o.nom_format}`)
  }
  return [...noms]
})
const aucunFichier = computed(() => [props.offre, ...(props.autres ?? [])].every(o => !(o.supports ?? []).length))

// Les fichiers à télécharger : chaque support, la miniature de chaque vidéo, puis la légende.
const aTelecharger = computed(() => supports.value.flatMap(s => s.miniature ? [s, s.miniature] : [s]))
const nomLegende = computed(() => `legende-${props.offre.reseau}-${props.offre.format}.txt`)

async function copier() {
  erreur.value = ''
  try {
    await navigator.clipboard.writeText(legende.value)
    copie.value = true
    setTimeout(() => (copie.value = false), 4000)
  } catch {
    erreur.value = 'La copie automatique est bloquée sur ce téléphone : sélectionnez la légende à la main.'
  }
}

function enregistrerLegende() {
  const lien = document.createElement('a')
  lien.href = URL.createObjectURL(new Blob([legende.value], { type: 'text/plain;charset=utf-8' }))
  lien.download = nomLegende.value
  lien.click()
  setTimeout(() => URL.revokeObjectURL(lien.href), 60_000)
}

/** Un fichier après l'autre : un téléphone refuse souvent plusieurs téléchargements à la fois. */
async function toutTelecharger() {
  erreur.value = ''
  enCours.value = true
  faits.value = 0
  try {
    for (const f of aTelecharger.value) {
      await telecharger(`/api/v1/fichiers/${f.id}`, f.nom)
      faits.value += 1
    }
    if (legende.value) enregistrerLegende()
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    enCours.value = false
  }
}

async function un(f: { id: string; nom: string }) {
  erreur.value = ''
  try {
    await telecharger(`/api/v1/fichiers/${f.id}`, f.nom)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
</script>

<template>
  <div class="partage">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!offre.fait_pour_le_reseau" class="alerte alerte-info" role="note">
      <template v-if="aucunFichier">Cette mission n'a pas de vidéo ni de visuel : publiez la légende ci-dessous, seule.</template>
      <template v-else-if="disponibles.length">
        Aucun contenu n'est fait pour {{ offre.nom_reseau }} · {{ offre.nom_format }} dans cette mission.
        Des contenus sont prêts pour : {{ disponibles.join(', ') }}. Choisissez l'un de ces réseaux, ou publiez ici ce qui est proposé ci-dessous.
      </template>
      <template v-else>Aucun contenu n'est fait pour {{ offre.nom_reseau }} · {{ offre.nom_format }} : voici ce que la mission propose.</template>
    </p>

    <ul v-if="supports.length" class="vignettes" aria-label="Miniatures et visuels">
      <li v-for="s in supports" :key="s.id">
        <button type="button" class="vignette" :aria-label="`Télécharger ${s.nom}`" @click="un(s)">
          <MiniatureVideo v-if="estVideo(s) && s.miniature" :fichier-id="s.miniature.id" :nom="`Miniature de ${s.nom}`" />
          <MiniatureVideo v-else-if="estImage(s)" :fichier-id="s.id" :nom="s.nom" />
          <span v-else class="miniature-video miniature-vide" aria-hidden="true">{{ estVideo(s) ? '▶' : '♪' }}</span>
        </button>
        <span class="aide">{{ genre(s) }} · {{ poids(s.taille) }}</span>
        <button v-if="s.miniature" type="button" class="bouton-lien aide" @click="un(s.miniature)">Miniature seule</button>
      </li>
    </ul>

    <template v-if="offre.texte_publication">
      <h5>Légende</h5>
      <blockquote>{{ legende }}</blockquote>
    </template>
    <p v-else class="alerte alerte-info" role="note">Le texte est en cours de nouvelle validation : attendez avant de publier.</p>

    <div class="boutons">
      <button
        v-if="aTelecharger.length || offre.texte_publication" type="button" class="bouton bouton-petit"
        :disabled="enCours" @click="toutTelecharger"
      >
        <template v-if="enCours">Téléchargement {{ faits }}/{{ aTelecharger.length }}…</template>
        <template v-else>Tout télécharger ({{ aTelecharger.length + (offre.texte_publication ? 1 : 0) }} fichier{{ aTelecharger.length + (offre.texte_publication ? 1 : 0) > 1 ? 's' : '' }})</template>
      </button>
      <button v-if="offre.texte_publication" type="button" class="bouton bouton-secondaire bouton-petit" @click="copier">
        {{ copie ? 'Légende copiée' : 'Copier la légende' }}
      </button>
      <a v-if="offre.lien_ressource" :href="offre.lien_ressource" target="_blank" rel="noopener noreferrer">Ouvrir le visuel</a>
      <slot />
    </div>
  </div>
</template>

<style scoped>
.partage { display: grid; gap: 8px; }
h5 { margin: 4px 0 0; font-size: 0.95rem; }
blockquote { margin: 0; padding: 8px 12px; border-left: 3px solid var(--primaire); background: var(--fond-doux); border-radius: 0 8px 8px 0; white-space: pre-line; overflow-wrap: anywhere; user-select: all; }
.vignettes { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 10px; }
.vignettes li { display: grid; gap: 2px; justify-items: start; }
.vignette { padding: 0; border: 0; background: none; cursor: pointer; }
.miniature-vide { display: grid; place-items: center; width: 112px; aspect-ratio: 16 / 9; border-radius: 8px; border: 1px solid var(--bordure); background: var(--fond-doux, #f2f2f2); font-size: 1.4rem; }
</style>
