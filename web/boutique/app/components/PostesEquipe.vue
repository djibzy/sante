<script setup lang="ts">
import type { Autorisation, PosteEquipe, Postes } from '~/types/equipe'

// Postes de l'équipe : un nom, et les autorisations cochées. On ne coche que ce que l'on a
// soi-même ; l'API refuse le reste.
const props = defineProps<{ postes: Postes, modifiable: boolean }>()
const emit = defineEmits<{ change: [Postes] }>()
const { appeler } = useApiBoutique()
const erreur = ref('')
const envoi = ref(false)
const ouvert = ref<string | 'nouveau' | null>(null)
const brouillon = reactive({ nom: '', description: '', autorisations: [] as Autorisation[] })

const libelles = computed(() => new Map(
  props.postes.groupes.flatMap(g => g.autorisations.map(a => [a.code, a.libelle] as const)),
))
const permise = (code: Autorisation) => props.postes.mes_autorisations.includes(code)

function ouvrir(poste: PosteEquipe | null) {
  erreur.value = ''
  ouvert.value = poste ? poste.id : 'nouveau'
  brouillon.nom = poste?.nom ?? ''
  brouillon.description = poste?.description ?? ''
  brouillon.autorisations = [...(poste?.autorisations ?? [])]
}

async function envoyer(chemin: string, method: 'POST' | 'PATCH' | 'DELETE', body?: Record<string, unknown>) {
  envoi.value = true
  try {
    emit('change', await appeler<Postes>(chemin, { method, body }))
    ouvert.value = null
    erreur.value = ''
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}

function enregistrer() {
  const body = {
    nom: brouillon.nom,
    description: brouillon.description || null,
    autorisations: brouillon.autorisations,
  }
  if (ouvert.value === 'nouveau') return envoyer('/api/v1/admin/postes-equipe', 'POST', body)
  return envoyer(`/api/v1/admin/postes-equipe/${ouvert.value}`, 'PATCH', body)
}
</script>

<template>
  <div class="postes">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!postes.postes.length && ouvert !== 'nouveau'" class="aide">
      Aucun poste pour l'instant : une personne de la gestion sans poste a tous les droits.
    </p>
    <ul class="liste">
      <li v-for="p in postes.postes" :key="p.id" class="carte poste">
        <template v-if="ouvert !== p.id">
          <div class="tete">
            <div>
              <strong>{{ p.nom }}</strong>
              <span class="aide"> · {{ p.membres }} personne{{ p.membres > 1 ? 's' : '' }}</span>
              <p v-if="p.description" class="aide">{{ p.description }}</p>
            </div>
            <button v-if="modifiable" type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="ouvrir(p)">Modifier</button>
          </div>
          <ul class="droits">
            <li v-for="a in p.autorisations" :key="a">{{ libelles.get(a) }}</li>
            <li v-if="!p.autorisations.length" class="aide">Aucune autorisation cochée</li>
          </ul>
        </template>
        <form v-else class="edition" @submit.prevent="enregistrer">
          <FormulairePoste v-model:nom="brouillon.nom" v-model:description="brouillon.description" v-model:autorisations="brouillon.autorisations" :groupes="postes.groupes" :permise="permise" />
          <div class="boutons">
            <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
            <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="ouvert = null">Annuler</button>
            <button
              v-if="!p.membres" type="button" class="bouton bouton-discret supprimer" :disabled="envoi"
              @click="envoyer(`/api/v1/admin/postes-equipe/${p.id}`, 'DELETE')"
            >
              Supprimer ce poste
            </button>
          </div>
        </form>
      </li>
    </ul>
    <form v-if="ouvert === 'nouveau'" class="carte poste edition" @submit.prevent="enregistrer">
      <h3>Nouveau poste</h3>
      <FormulairePoste v-model:nom="brouillon.nom" v-model:description="brouillon.description" v-model:autorisations="brouillon.autorisations" :groupes="postes.groupes" :permise="permise" />
      <div class="boutons">
        <button type="submit" class="bouton" :disabled="envoi">Créer le poste</button>
        <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="ouvert = null">Annuler</button>
      </div>
    </form>
    <button v-else-if="modifiable" type="button" class="bouton bouton-secondaire" @click="ouvrir(null)">Créer un poste</button>
  </div>
</template>

<style scoped>
.postes { display: grid; gap: 10px; justify-items: start; }
.liste { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; width: 100%; }
.poste { padding: 14px 16px; width: 100%; }
.tete { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; flex-wrap: wrap; }
.tete p { margin: 2px 0 0; }
.droits { margin: 8px 0 0; padding-left: 20px; display: grid; gap: 2px; }
.edition { display: grid; gap: 12px; }
.edition h3 { margin: 0; font-size: 1rem; }
.boutons { display: flex; gap: 8px; flex-wrap: wrap; }
.supprimer { color: var(--erreur, #b42318); }
</style>
