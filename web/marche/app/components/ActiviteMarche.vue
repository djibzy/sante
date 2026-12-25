<script setup lang="ts">
import type { CommandeEquipe, Tableau } from '~/types/marche'

// L'activité du marché : les commandes oubliées d'abord, puis chaque boutique ; et une commande
// retrouvée par sa référence pour aider un client. Chaque ouverture est notée au journal.
const { appeler } = useApiMarche()
const jours = ref(30)
const tableau = ref<Tableau | null>(null)
const { erreur, envoi, charge, ouvrir } = useActions(async () => {
  tableau.value = await appeler<Tableau>('/api/v1/equipe/tableau', { query: { jours: jours.value } })
})
onMounted(ouvrir)
watch(jours, ouvrir)

const reference = ref('')
const commande = ref<CommandeEquipe | null>(null)
const recherche = useActions(async () => {})
const chercher = () => recherche.agir(async () => {
  commande.value = null
  try {
    commande.value = await appeler<CommandeEquipe>(`/api/v1/equipe/commandes/${encodeURIComponent(reference.value.trim())}`)
  } catch (e) {
    if ((e as { status?: number }).status === 404) throw refus('Aucune commande avec cette référence. Elle commence par M, sans le chiffre 0 ni la lettre O.')
    throw e
  }
})
const ETATS = { recue: 'à préparer', prete: 'prête', en_livraison: 'en route', remise: 'remise', annulee: 'annulée' }
</script>

<template>
  <div>
    <section class="carte bloc" aria-labelledby="titre-reference">
      <h2 id="titre-reference">Retrouver une commande</h2>
      <form class="chercher" @submit.prevent="chercher">
        <div class="champ">
          <label for="e-reference">Référence donnée par le client</label>
          <input id="e-reference" v-model="reference" required maxlength="20" placeholder="MABC2345" autocomplete="off" autocapitalize="characters">
        </div>
        <button type="submit" class="bouton" :disabled="recherche.envoi.value">Chercher</button>
      </form>
      <p v-if="recherche.erreur.value" class="alerte alerte-erreur" role="alert">{{ recherche.erreur.value }}</p>
      <div v-if="commande" role="status">
        <p>
          <strong>{{ commande.reference }}</strong>, {{ formaterDateHeure(commande.cree_le) }}<br>
          {{ commande.nom }}<template v-if="commande.telephone">, <a :href="`tel:${commande.telephone}`">{{ formaterTelephone(commande.telephone) }}</a></template>
          <template v-if="commande.adresse"><br>{{ commande.adresse }}</template><br>
          Paiement à la réception : {{ PAIEMENTS[commande.paiement] }}
        </p>
        <ul>
          <li v-for="p in commande.parts" :key="p.id">
            <strong>{{ p.boutique.nom }}</strong> : {{ ETATS[p.statut] }}, {{ p.mode === 'livraison' ? 'à livrer' : 'retrait' }}, {{ prixF(p.total_produits + p.frais_livraison) }}<template v-if="p.motif">. {{ p.motif }}</template><br>
            <a v-if="p.boutique.telephone" :href="`tel:${p.boutique.telephone}`">{{ formaterTelephone(p.boutique.telephone) }}</a><br>
            <span class="aide">{{ p.lignes.map(l => `${l.quantite} × ${l.nom}${l.retiree ? ' (manquait)' : ''}`).join(', ') }}</span>
          </li>
        </ul>
      </div>
    </section>

    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!charge && !erreur" class="aide" role="status">Chargement…</p>
    <template v-else-if="tableau">
      <h2 class="section">Commandes sans réponse</h2>
      <p v-if="!tableau.oubliees.length" class="aide">Aucune : toutes les boutiques répondent.</p>
      <ul v-else class="liste-nue pile oubliees">
        <li v-for="o in tableau.oubliees" :key="`${o.reference}${o.boutique_nom}`" class="carte bloc">
          <strong>{{ o.reference }}</strong>, {{ o.boutique_nom }}<br>
          <span class="aide">Reçue le {{ formaterDateHeure(o.cree_le) }}</span><br>
          <a v-if="o.boutique_telephone" :href="`tel:${o.boutique_telephone}`">Appeler la boutique, {{ formaterTelephone(o.boutique_telephone) }}</a>
        </li>
      </ul>

      <div class="titre-section section">
        <h2>Activité</h2>
        <div class="choix" role="group" aria-label="Période">
          <button v-for="n in [7, 30, 90]" :key="n" type="button" :aria-pressed="jours === n" :disabled="envoi" @click="jours = n">{{ n }} jours</button>
        </div>
      </div>
      <p>{{ pluriel(tableau.commandes, 'commande') }} en {{ tableau.jours }} jours.</p>
      <ul class="liste-nue activites">
        <li v-for="b in tableau.boutiques" :key="b.boutique_id" class="carte bloc">
          <h3>{{ b.nom }}</h3>
          <dl>
            <div><dt>Commandes</dt><dd>{{ b.commandes }}</dd></div>
            <div><dt>En cours</dt><dd>{{ b.en_cours }}</dd></div>
            <div><dt>Remises</dt><dd>{{ b.remises }}, {{ prixF(b.montant) }}</dd></div>
            <div><dt>Annulées</dt><dd>{{ b.annulees }}<template v-if="b.annulees_client">, dont {{ b.annulees_client }} par le client</template></dd></div>
            <div v-if="b.note !== null"><dt>Note</dt><dd>{{ formaterNote(b.note) }} sur 5</dd></div>
          </dl>
        </li>
      </ul>
    </template>
  </div>
</template>

<style scoped>
h2 { margin-bottom: 10px; }
.titre-section { flex-wrap: wrap; align-items: center; }
.chercher { display: flex; flex-wrap: wrap; align-items: end; gap: 10px; }
.chercher .champ { flex: 1 1 220px; margin-bottom: 0; }
.chercher + *, .chercher + p { margin-top: 14px; }
.activites { display: grid; gap: 14px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 300px), 1fr)); align-items: start; }
dl { margin: 0; display: grid; gap: 5px; }
dl div { display: flex; justify-content: space-between; gap: 12px; }
dt { color: var(--texte-doux); }
dd { margin: 0; font-weight: 600; text-align: right; }
</style>
