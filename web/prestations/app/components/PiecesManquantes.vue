<script setup lang="ts">
import type { Collecte, IssueManquant, Reglement } from '~/types/prestations'

// Suivre chaque pièce manquante jusqu'au bout : retrouvée, remplacée ou remboursée. La structure
// voit la même chose depuis son lien.
const props = defineProps<{ collecte: Collecte; gestion: boolean }>()
const emit = defineEmits<{ change: [collecte: Collecte, texte: string] }>()
const { appeler } = useApiPrestations()
const base = computed(() => `/api/v1/collectes/${props.collecte.reference}/reglements`)
const manquantes = computed(() => props.collecte.lignes.filter(l => l.a_regler > 0))
const reglements = ref<Reglement[]>([])
const saisie = reactive({ ligne_id: '', issue: 'retrouvee' as IssueManquant, quantite: 1, montant: null as number | null, note: '' })
const envoi = ref(false)
const erreur = ref('')
const reste = computed(() => manquantes.value.find(l => l.id === saisie.ligne_id)?.a_regler ?? 1)
const nombre = (n: number, mot: string) => `${n} ${mot}${n > 1 ? 's' : ''}`

async function charger() {
  saisie.ligne_id = manquantes.value[0]?.id ?? ''
  saisie.quantite = 1
  try {
    reglements.value = await appeler<Reglement[]>(base.value)
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

async function agir(action: () => Promise<Collecte>, texte: string) {
  erreur.value = ''
  envoi.value = true
  try {
    emit('change', await action(), texte)
    saisie.montant = null
    saisie.note = ''
    await nextTick()
    await charger()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
const regler = () => agir(() => appeler<Collecte>(base.value, {
  method: 'POST', body: { ...saisie, montant: saisie.issue === 'remboursee' ? saisie.montant : null },
}), 'Pièce manquante réglée.')
const retirer = (r: Reglement) => agir(
  () => appeler<Collecte>(`/api/v1/admin/collectes/${props.collecte.reference}/reglements/${r.id}`, { method: 'DELETE' }),
  'Règlement retiré.',
)
onMounted(charger)
</script>

<template>
  <section class="manquantes pile" :class="{ regle: !collecte.pieces_a_regler }" aria-labelledby="titre-manquantes">
    <h2 id="titre-manquantes">{{ nombre(collecte.pieces_manquantes ?? 0, 'pièce') }} manquante{{ (collecte.pieces_manquantes ?? 0) > 1 ? 's' : '' }} au retour</h2>
    <p>{{ collecte.pieces_a_regler ? `Reste à régler : ${manquantes.map(l => `${l.a_regler} ${l.libelle.toLowerCase()}`).join(', ')}.` : 'Tout est réglé.' }}</p>
    <ul v-if="reglements.length" class="liste-simple">
      <li v-for="r in reglements" :key="r.id">
        {{ r.libelle_issue }} : {{ r.quantite }} {{ r.libelle_article.toLowerCase() }}<template v-if="r.montant !== null">, {{ formaterFcfa(r.montant) }}</template>{{ ' ' }}
        <span class="aide">le {{ formaterDate(r.cree_le) }}<template v-if="r.note">, {{ r.note }}</template></span>
        <button v-if="gestion" type="button" class="bouton bouton-discret" :disabled="envoi" :aria-label="`Retirer : ${r.libelle_issue} ${r.quantite} ${r.libelle_article}`" @click="retirer(r)">Retirer</button>
      </li>
    </ul>
    <form v-if="manquantes.length" @submit.prevent="regler">
      <div class="grille-champs">
        <div v-if="manquantes.length > 1" class="champ">
          <label for="reglement-ligne">Article</label>
          <select id="reglement-ligne" v-model="saisie.ligne_id" required>
            <option v-for="l in manquantes" :key="l.id" :value="l.id">{{ l.libelle }} ({{ l.a_regler }})</option>
          </select>
        </div>
        <div class="champ">
          <label for="reglement-issue">Ce qu'elle est devenue</label>
          <select id="reglement-issue" v-model="saisie.issue">
            <option value="retrouvee">Retrouvée et rendue</option>
            <option value="remplacee">Remplacée</option>
            <option v-if="gestion" value="remboursee">Remboursée</option>
          </select>
        </div>
        <div v-if="reste > 1" class="champ">
          <label for="reglement-quantite">Combien</label>
          <input id="reglement-quantite" v-model.number="saisie.quantite" type="number" inputmode="numeric" min="1" :max="reste" required>
        </div>
        <div v-if="saisie.issue === 'remboursee'" class="champ">
          <label for="reglement-montant">Montant remboursé (FCFA)</label>
          <input id="reglement-montant" v-model.number="saisie.montant" type="number" inputmode="numeric" min="0" step="25" required>
        </div>
        <div class="champ">
          <label for="reglement-note">Note <span class="aide">(facultatif)</span></label>
          <input id="reglement-note" v-model="saisie.note" maxlength="200" placeholder="Retrouvée chez le pressing…">
        </div>
      </div>
      <button type="submit" class="bouton" :disabled="envoi">Régler</button>
    </form>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
  </section>
</template>

<style scoped>
.manquantes { padding: 14px 16px; border: 1.5px solid var(--danger); border-radius: 12px; }
.manquantes.regle { border-color: var(--bordure); }
.manquantes h2 { margin: 0; font-size: 1.1rem; }
</style>
