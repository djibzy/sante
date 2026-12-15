<script setup lang="ts">
import type { FichierRemis } from '~/types/campagnes'

// Des fichiers à télécharger : un bénévole ou un partenaire n'y voit que ce qui lui est remis.
// Le téléchargement passe par l'API, avec la session : aucun fichier n'a d'adresse publique.
// Une vidéo montre sa miniature ; la campagne clôturée, elle dit jusqu'à quand la récupérer.
defineProps<{ fichiers: FichierRemis[] }>()
const { telecharger } = useApiCampagnes()
const erreur = ref('')
const encours = ref<string | null>(null)

async function obtenir(f: FichierRemis) {
  erreur.value = ''
  encours.value = f.id
  try {
    await telecharger(`/api/v1/fichiers/${f.id}`, f.nom)
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    encours.value = null
  }
}
</script>

<template>
  <div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <ul class="fichiers">
      <li v-for="f in fichiers" :key="f.id">
        <MiniatureVideo v-if="f.miniature" :fichier-id="f.miniature.id" :nom="`Aperçu de ${f.nom}`" />
        <div class="description">
          <strong>{{ f.nom }}</strong>
          <span class="aide"> · {{ poids(f.taille) }}<template v-if="f.contenu"> · pour « {{ f.contenu }} »</template></span>
          <span v-if="f.efface_le" class="efface aide">
            Campagne clôturée : téléchargez cette vidéo avant le {{ formaterDateHeure(f.efface_le) }}, elle sera ensuite retirée du serveur.
          </span>
        </div>
        <button type="button" class="bouton bouton-secondaire bouton-petit" :disabled="encours === f.id" @click="obtenir(f)">
          Télécharger<span class="visuellement-cache"> {{ f.nom }}</span>
        </button>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.fichiers { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.fichiers li { display: flex; flex-wrap: wrap; gap: 8px 14px; align-items: center; justify-content: space-between; padding: 8px 12px; border: 1px solid var(--bordure); border-radius: 10px; }
.fichiers strong { overflow-wrap: anywhere; }
.description { flex: 1 1 200px; min-width: 0; }
.efface { display: block; margin-top: 2px; color: var(--alerte, #8a5a00); }
</style>
