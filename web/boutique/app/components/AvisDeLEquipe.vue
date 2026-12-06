<script setup lang="ts">
import type { AvisEquipe, SensAvis } from '~/types/equipe'
import { SENS_AVIS } from '~/types/equipe'

// Avis de l'équipe sur la commande ou le devis : chacun dit s'il est favorable, et pourquoi.
// Le client ne le voit jamais.
const props = defineProps<{ base: string, peutDonner: boolean }>()
const { appeler } = useApiBoutique()
const avis = ref<AvisEquipe[]>([])
const erreur = ref('')
const envoi = ref(false)
const sens = ref<SensAvis>('favorable')
const commentaire = ref('')
const id = useId()
const mien = computed(() => avis.value.find(a => a.est_le_mien) ?? null)

function retenir(liste: AvisEquipe[]) {
  avis.value = liste
  sens.value = mien.value?.sens ?? sens.value
  commentaire.value = mien.value?.commentaire ?? ''
}

async function envoyer(method: 'PUT' | 'DELETE') {
  envoi.value = true
  try {
    const body = method === 'PUT' ? { sens: sens.value, commentaire: commentaire.value } : undefined
    retenir(await appeler<AvisEquipe[]>(`${props.base}/avis-equipe`, { method, body }))
    erreur.value = ''
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}

onMounted(async () => {
  try {
    retenir(await appeler<AvisEquipe[]>(`${props.base}/avis-equipe`))
  } catch (e) {
    erreur.value = messageErreur(e)
  }
})
</script>

<template>
  <div class="avis-equipe">
    <h2>Avis de l'équipe</h2>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!avis.length" class="aide">Personne n'a encore donné son avis. Le client ne voit pas ces avis.</p>
    <ul v-else class="liste">
      <li v-for="a in avis" :key="a.id">
        <span class="sens" :class="`sens-${a.sens}`">{{ a.sens_libelle }}</span>
        <strong>{{ a.est_le_mien ? 'Vous' : a.auteur }}</strong>
        <p v-if="a.commentaire">{{ a.commentaire }}</p>
      </li>
    </ul>
    <form v-if="peutDonner" class="formulaire" @submit.prevent="envoyer('PUT')">
      <fieldset class="choix">
        <legend>{{ mien ? 'Changer mon avis' : 'Mon avis' }}</legend>
        <label v-for="s in SENS_AVIS" :key="s.code" :class="{ actif: sens === s.code }">
          <input v-model="sens" type="radio" :name="`${id}-sens`" :value="s.code">{{ s.nom }}
        </label>
      </fieldset>
      <div class="champ">
        <label :for="`${id}-commentaire`">Pourquoi (facultatif)</label>
        <textarea :id="`${id}-commentaire`" v-model="commentaire" rows="2" maxlength="1000" />
      </div>
      <div class="boutons">
        <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Donner mon avis</button>
        <button v-if="mien" type="button" class="bouton bouton-discret" :disabled="envoi" @click="envoyer('DELETE')">Retirer</button>
      </div>
    </form>
  </div>
</template>

<style scoped>
.avis-equipe h2 { margin-top: 0; }
.liste { list-style: none; margin: 0 0 12px; padding: 0; display: grid; gap: 8px; }
.liste li { display: flex; flex-wrap: wrap; gap: 6px; align-items: baseline; }
.liste p { flex-basis: 100%; margin: 0; color: var(--texte-doux); }
.sens { font-size: 0.8rem; font-weight: 700; padding: 2px 8px; border-radius: 999px; background: var(--fond-doux, #f1f3f5); }
.sens-favorable { background: #e3f4e8; color: #1e6b3a; }
.sens-a_revoir { background: #fff4d6; color: #7a5200; }
.sens-defavorable { background: #fde4e1; color: #a1261a; }
.formulaire { display: grid; gap: 10px; }
.choix { border: 0; padding: 0; margin: 0; display: flex; flex-wrap: wrap; gap: 6px; }
.choix legend { font-weight: 650; margin-bottom: 6px; }
.choix label { display: inline-flex; gap: 6px; align-items: center; min-height: 40px; padding: 0 12px; border: 1.5px solid var(--bordure); border-radius: 999px; cursor: pointer; }
.choix label.actif { border-color: var(--primaire); background: var(--primaire-clair); }
.boutons { display: flex; gap: 8px; flex-wrap: wrap; }
</style>
