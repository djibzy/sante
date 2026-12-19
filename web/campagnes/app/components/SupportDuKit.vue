<script setup lang="ts">
import type { SupportMission } from '~/types/campagnes'

// Un fichier du kit, tel que le bénévole le reçoit : la vidéo à regarder, sa miniature à côté,
// ou l'image ; chacun se télécharge dans sa qualité d'origine.
const props = defineProps<{
  support: SupportMission
  /** Ce qui suit le genre : « 4 Ko · pour Facebook et Instagram ». */
  description: string
  /** Le genre (« Vidéo 9:16 », « Affiche ») ; par défaut, lu dans le type. */
  genre?: string
  occupe: string
}>()
const emit = defineEmits<{ telecharger: [fichier: { id: string; nom: string }] }>()
const s = computed(() => props.support)
const video = computed(() => s.value.type_mime.startsWith('video/'))
const image = computed(() => s.value.type_mime.startsWith('image/'))
const nature = computed(() => props.genre
  ?? (video.value ? 'Vidéo' : image.value ? 'Affiche' : s.value.type_mime.startsWith('audio/') ? 'Son' : 'Document'))
</script>

<template>
  <div class="medias" :class="{ double: video && s.miniature }">
    <div class="media">
      <LecteurVideo v-if="video" :video="s" />
      <MiniatureVideo v-else-if="image" :fichier-id="s.id" :nom="s.nom" class="image" />
      <span v-else class="image vide" aria-hidden="true">{{ s.type_mime.startsWith('audio/') ? '♪' : 'PDF' }}</span>
      <p class="legende-fichier"><strong>{{ nature }}</strong> · {{ description }}</p>
      <button type="button" class="bouton bouton-secondaire bouton-petit" :disabled="!!occupe" :aria-label="`Télécharger ${nature.toLowerCase()} ${s.nom}`" @click="emit('telecharger', s)">
        {{ occupe === s.id ? 'Téléchargement…' : 'Télécharger' }}
      </button>
    </div>
    <div v-if="video && s.miniature" class="media">
      <MiniatureVideo :fichier-id="s.miniature.id" :nom="`Miniature de ${s.nom}`" class="image" />
      <p class="legende-fichier"><strong>Miniature</strong> · {{ poids(s.miniature.taille) }} · l'image de couverture</p>
      <button type="button" class="bouton bouton-secondaire bouton-petit" :disabled="!!occupe" :aria-label="`Télécharger la miniature de ${s.nom}`" @click="emit('telecharger', s.miniature)">
        {{ occupe === s.miniature.id ? 'Téléchargement…' : 'Télécharger' }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.medias { display: grid; gap: 10px; }
.medias.double { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
.media { display: grid; gap: 6px; align-content: start; min-width: 0; }
.media :deep(.image), .media .image { width: 100%; aspect-ratio: auto; max-height: 240px; object-fit: contain; border-radius: 12px; background: var(--fond-doux); }
.media .vide { display: grid; place-items: center; height: 90px; font-weight: 700; color: var(--texte-doux); }
.media :deep(.lecteur) { margin: 0; }
.legende-fichier { margin: 0; font-size: 0.85rem; color: var(--texte-doux); overflow-wrap: anywhere; }
</style>
