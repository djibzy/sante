<script setup lang="ts">
import type { FicheEquipe, QuestionSerie } from '~/types/formation'

// Ce que l'équipe peut ajouter à une question, tout facultatif : un thème pour la retrouver, un
// cas pratique, une image, une explication parlée, une fiche de cours.
const q = defineModel<QuestionSerie>({ required: true })
defineProps<{ n: number, themes: string[], fiches: FicheEquipe[] }>()
const emit = defineEmits<{ etape: [] }>()
const { appeler } = useApiFormation()
const envoi = ref(false)
const erreur = ref('')
const rempli = q.value.cas || q.value.image_id || q.value.audio_id || q.value.audio_bambara_id || q.value.fiche_id
const SONS = [{ cle: 'audio_id', nom: 'en français' }, { cle: 'audio_bambara_id', nom: 'en bambara' }] as const

async function deposer(evenement: Event, cle: 'image_id' | 'audio_id' | 'audio_bambara_id') {
  const champ = evenement.target as HTMLInputElement
  const fichier = champ.files?.[0]
  if (!fichier) return
  erreur.value = ''
  envoi.value = true
  try {
    const body = new FormData()
    body.append('fichier', cle === 'image_id' ? await reduireImage(fichier) : fichier, fichier.name)
    const { id, type_mime: type } = await appeler<{ id: string, type_mime: string }>('/api/v1/equipe/medias', { method: 'POST', body })
    if (type.startsWith('image/') !== (cle === 'image_id')) erreur.value = cle === 'image_id' ? 'Ce fichier est un son, pas une image.' : 'Ce fichier est une image, pas un son.'
    else q.value[cle] = id
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
    champ.value = ''
  }
}
</script>

<template>
  <details :open="!!rempli">
    <summary>Thème, cas pratique, image, son, fiche</summary>
    <div class="champ">
      <label :for="`theme-${n}`">Thème (facultatif)</label>
      <input :id="`theme-${n}`" v-model="q.theme" :list="`themes-${n}`" maxlength="80" placeholder="Paludisme">
      <datalist :id="`themes-${n}`"><option v-for="t in themes" :key="t" :value="t" /></datalist>
      <span class="aide">Il sert à retrouver la question dans la réserve.</span>
    </div>
    <div class="champ">
      <label :for="`cas-${n}`">Cas pratique (facultatif)</label>
      <textarea :id="`cas-${n}`" v-model="q.cas" rows="4" maxlength="2000" />
      <span class="aide">Un cas inventé, jamais celui d'un vrai patient. Les questions qui portent le même cas se suivent toujours.</span>
    </div>
    <button v-if="q.cas.trim()" type="button" class="bouton bouton-secondaire etape" @click="emit('etape')">Ajouter une étape à ce cas</button>

    <div class="champ">
      <label :for="`image-${n}`">Image (facultatif)</label>
      <template v-if="q.image_id">
        <MediaFormation :id="q.image_id" genre="image" :texte="q.image_description || 'Image de la question'" />
        <button type="button" class="bouton bouton-discret danger" @click="q.image_id = null; q.image_description = ''">Enlever l'image</button>
      </template>
      <input v-else :id="`image-${n}`" type="file" accept="image/jpeg,image/png,image/webp" :disabled="envoi" @change="deposer($event, 'image_id')">
      <span class="aide">Un schéma ou une photo que vous avez le droit d'utiliser. Jamais la photo d'un patient.</span>
    </div>
    <div v-if="q.image_id" class="champ">
      <label :for="`description-${n}`">Que montre l'image ?</label>
      <input :id="`description-${n}`" v-model="q.image_description" required minlength="3" maxlength="300">
      <span class="aide">Lu à voix haute à qui ne la voit pas. Ne donnez pas la réponse.</span>
    </div>

    <div v-for="s in SONS" :key="s.cle" class="champ">
      <label :for="`${s.cle}-${n}`">Explication parlée {{ s.nom }} (facultatif)</label>
      <template v-if="q[s.cle]">
        <MediaFormation :id="q[s.cle]!" genre="son" texte="Écouter" />
        <button type="button" class="bouton bouton-discret danger" @click="q[s.cle] = null">Enlever le son {{ s.nom }}</button>
      </template>
      <input v-else :id="`${s.cle}-${n}`" type="file" accept="audio/*" :disabled="envoi" @change="deposer($event, s.cle)">
    </div>
    <p class="aide">Une à deux minutes au plus (2 Mo). Un message vocal enregistré sur le téléphone convient. Le professionnel de santé l'écoute aussi avant de valider.</p>

    <div v-if="fiches.length" class="champ">
      <label :for="`fiche-${n}`">Fiche de cours à lire après la correction (facultatif)</label>
      <select :id="`fiche-${n}`" v-model="q.fiche_id">
        <option :value="null">Aucune</option>
        <option v-for="f in fiches" :key="f.id" :value="f.id">{{ f.titre }}{{ f.statut === 'publiee' ? '' : ' (pas encore publiée)' }}</option>
      </select>
    </div>
    <p v-if="envoi" class="aide" role="status">Envoi du fichier…</p>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
  </details>
</template>

<style scoped>
summary { cursor: pointer; font-weight: 650; min-height: 44px; display: list-item; padding: 8px 0; }
.champ .bouton { justify-self: start; align-self: flex-start; }
.etape { margin-bottom: 16px; }
input[type='file'] { max-width: 100%; }
</style>
