<script setup lang="ts">
import type { EtatOrdre, Ordre } from '~/types/atelier'
import type { CommandePartenaire } from '~/types/equipe'

// Espace du partenaire (atelier de couture, imprimeur) : les commandes que Bibou lui confie,
// avec ce qu'il faut pour fabriquer, et les boutons pour dire où en est le travail.
useSeoMeta({ title: 'Mes travaux pour Bibou', robots: 'noindex' })
const ROLES = ['boutique:partenaire']
const ACTIONS: Record<EtatOrdre, string> = {
  en_cours: 'Commencer', controle: 'Au contrôle', termine: 'Terminé', a_faire: 'Remettre à faire', annule: '',
}
const { appeler, telecharger } = useApiBoutique()
const { verifie, autorise } = useEquipe(ROLES)
const commandes = ref<CommandePartenaire[]>([])
const charge = ref(false)
const erreur = ref('')
const enCours = ref<string | null>(null)

async function charger() {
  if (!autorise.value) return
  try {
    commandes.value = await appeler<CommandePartenaire[]>('/api/v1/partenaire/commandes')
    erreur.value = ''
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    charge.value = true
  }
}

async function avancer(ordre: Ordre, etat: EtatOrdre) {
  enCours.value = ordre.id
  try {
    await appeler(`/api/v1/partenaire/ordres/${ordre.id}/etat`, { method: 'POST', body: { etat } })
    await charger()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    enCours.value = null
  }
}

const libelleAction = (ordre: Ordre, etat: EtatOrdre) => (ordre.etat === 'controle' && etat === 'en_cours' ? 'Retouche' : ACTIONS[etat])
watch(verifie, charger)
</script>

<template>
  <section class="conteneur partenaire">
    <AccesEquipe :roles="ROLES">
      <h1>Mes travaux pour Bibou</h1>
      <p class="aide">Les commandes que Bibou vous confie. Indiquez où en est chaque pièce : la boutique le voit tout de suite.</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="charge && !commandes.length" class="vide">Aucune commande ne vous est confiée pour le moment.</p>

      <article v-for="c in commandes" :key="c.reference" class="carte commande">
        <div class="haut">
          <h2>{{ c.reference }}</h2>
          <span class="pastille">{{ c.statut_libelle }}</span>
        </div>
        <p class="pour">
          Pour {{ c.client }}<template v-if="c.date_promise">, promis le {{ formaterDate(c.date_promise) }}</template>
        </p>
        <ul class="lignes">
          <li v-for="l in c.lignes" :key="l.id">
            <p class="quoi"><span class="quantite">{{ l.quantite }} ×</span> {{ l.libelle }}</p>
            <p v-if="l.personnalisation" class="texte-a-broder">« {{ l.personnalisation }} »</p>
            <p v-if="l.finition" class="finition">{{ l.finition }}</p>
            <EnTeteImprime :en-tete="l.en_tete" :debut="l.numero_debut" :fin="l.numero_fin" />
            <ResumeCreation :creation="l.creation" ouvert />
            <div v-if="l.logo" class="logo-a-broder">
              <ImageDuFil :chemin="`/api/v1/partenaire/commandes/${c.reference}/lignes/${l.id}/logo`" :description="`Logo du client, ${l.logo}`" class="image-logo" />
              <span>Logo du client : <strong>{{ l.logo }}</strong></span>
            </div>
          </li>
        </ul>
        <button
          v-if="c.bon_a_tirer" type="button" class="bouton bouton-secondaire"
          @click="telecharger(`/api/v1/partenaire/commandes/${c.reference}/epreuve.pdf`, `bon-a-tirer-${c.reference}.pdf`)"
        >
          Bon à tirer validé par le client (PDF)
        </button>
        <p v-else-if="c.lignes.some(l => l.en_tete)" class="aide">Épreuve pas encore validée par le client : n'imprimez pas encore.</p>
        <div v-for="o in c.ordres" :key="o.id" class="ordre">
          <span>{{ o.quantite }} × {{ o.libelle }} : <strong>{{ o.etat_libelle }}</strong></span>
          <div class="actions">
            <button
              v-for="etat in o.passages_possibles" :key="etat" type="button"
              :class="etat === 'a_faire' || (o.etat === 'controle' && etat === 'en_cours') ? 'bouton bouton-secondaire' : 'bouton'"
              :disabled="enCours === o.id" @click="avancer(o, etat)"
            >{{ libelleAction(o, etat) }}</button>
          </div>
        </div>
      </article>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.lignes .finition { margin: 0; font-weight: 650; }
.partenaire { padding-top: 20px; }
.vide { font-size: 1.1rem; color: var(--texte-doux); }
.commande { padding: 16px; margin-bottom: 14px; display: grid; gap: 8px; }
.haut { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.haut h2 { margin: 0; font-size: 1.2rem; }
.commande p { margin: 0; }
.pour { color: var(--texte-doux); }
.lignes { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.quoi { font-size: 1.1rem; font-weight: 650; }
.quantite { color: var(--primaire); font-size: 1.3rem; font-weight: 800; }
.texte-a-broder { margin-top: 6px; padding: 8px 12px; border-radius: 10px; background: var(--accent-clair); font-size: 1.2rem; font-weight: 700; overflow-wrap: anywhere; }
.logo-a-broder { display: flex; align-items: center; gap: 12px; margin-top: 6px; }
/* Plus précis que la règle du composant enfant (ImageDuFil). */
.logo-a-broder .image-logo { max-width: 110px; background: var(--fond-doux); }
.ordre { border-top: 1px solid var(--bordure); padding-top: 10px; display: grid; gap: 8px; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; }
.actions .bouton { min-height: 50px; flex: 1; }
</style>
