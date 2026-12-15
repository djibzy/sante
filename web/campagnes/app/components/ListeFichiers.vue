<script setup lang="ts">
import type { FichierRemis } from '~/types/campagnes'

// Des fichiers à télécharger : un bénévole ou un partenaire n'y voit que ce qui lui est remis.
// Le téléchargement passe par l'API, avec la session : aucun fichier n'a d'adresse publique.
// Une vidéo montre sa miniature ; la campagne clôturée, elle dit jusqu'à quand la récupérer.
const props = defineProps<{ fichiers: FichierRemis[] }>()
const { telecharger } = useApiCampagnes()
const erreur = ref('')
const encours = ref<string | null>(null)

// Un support peut être fait pour certains réseaux (TikTok, Reels, LinkedIn…) : le bénévole choisit
// le sien et ne voit que les versions qui lui servent, plus celles valables partout.
const monReseau = ref('')
const reseaux = computed(() => {
  const vus = new Map<string, string>()
  for (const f of props.fichiers) {
    f.cibles.forEach((c, i) => {
      const cle = c.split(':')[0] ?? c
      if (!vus.has(cle)) vus.set(cle, (f.libelles_cibles[i] ?? c).split(' · ')[0] ?? cle)
    })
  }
  return [...vus.entries()].map(([cle, nom]) => ({ cle, nom }))
})
// Les supports d'une semaine sont rangés par jour de publication : le bénévole choisit le sien.
const monJour = ref('')
const nomDuJour = new Intl.DateTimeFormat('fr-FR', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' })
const jourLisible = (iso: string) => nomDuJour.format(new Date(`${iso.slice(0, 10)}T00:00:00Z`))
const jours = computed(() => [...new Set(props.fichiers.map(f => f.jour).filter((j): j is string => !!j))].sort())
const visibles = computed(() => props.fichiers
  .filter(f => !monReseau.value || !f.cibles.length || f.cibles.some(c => c.startsWith(`${monReseau.value}:`)))
  .filter(f => !monJour.value || f.jour === monJour.value)
  .slice()
  .sort((a, b) => (a.jour ?? '9999').localeCompare(b.jour ?? '9999')))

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
    <div v-if="reseaux.length" class="champ filtre">
      <label :for="`reseau-${fichiers[0]?.id}`">Mon réseau</label>
      <select :id="`reseau-${fichiers[0]?.id}`" v-model="monReseau">
        <option value="">Tous les supports</option>
        <option v-for="r in reseaux" :key="r.cle" :value="r.cle">{{ r.nom }}</option>
      </select>
    </div>
    <div v-if="jours.length" class="champ filtre">
      <label :for="`jour-${fichiers[0]?.id}`">Jour</label>
      <select :id="`jour-${fichiers[0]?.id}`" v-model="monJour">
        <option value="">Tous les jours</option>
        <option v-for="j in jours" :key="j" :value="j">{{ jourLisible(j) }}</option>
      </select>
    </div>
    <ul class="fichiers">
      <li v-for="f in visibles" :key="f.id">
        <MiniatureVideo v-if="f.miniature" :fichier-id="f.miniature.id" :nom="`Aperçu de ${f.nom}`" />
        <div class="description">
          <strong>{{ f.nom }}</strong>
          <span class="aide"> · {{ poids(f.taille) }}<template v-if="f.contenu"> · pour « {{ f.contenu }} »</template></span>
          <span v-if="f.libelles_cibles.length || f.jour" class="cibles">
            <span v-if="f.jour" class="pastille pastille-jour">{{ jourLisible(f.jour) }}</span>
            <span v-for="c in f.libelles_cibles" :key="c" class="pastille">{{ c }}</span>
          </span>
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
.filtre { max-width: 260px; margin-bottom: 8px; display: inline-block; margin-right: 12px; vertical-align: top; }
.pastille-jour { font-weight: 600; }
.cibles { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }
.description { flex: 1 1 200px; min-width: 0; }
.efface { display: block; margin-top: 2px; color: var(--alerte, #8a5a00); }
</style>
