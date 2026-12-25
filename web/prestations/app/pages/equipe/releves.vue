<script setup lang="ts">
import type { EnvoiDuMois, Facture, FacturesImpayees, Reglages, Synthese, SyntheseContrat } from '~/types/prestations'
import { classeFacture } from '~/types/prestations'

// L'argent : ce que doit chaque structure, ce que l'on doit aux partenaires, la marge ; les
// factures à envoyer et à encaisser. Le CSV va au comptable.
useSeoMeta({ title: 'Relevés', robots: 'noindex' })
const { appeler, telecharger } = useApiPrestations()
const { verifie, estGestionnaire } = useEquipe()
const mois = ref(moisCourant())
const synthese = ref<Synthese | null>(null)
const impayees = ref<FacturesImpayees | null>(null)
const reglages = ref<Reglages | null>(null)
const envoiDuMois = ref<EnvoiDuMois | null>(null)
const ouverte = ref('') // facture payée ou annulée, dépliée sous le tableau
const confirmer = ref(false)
const envoi = ref(false)
const erreur = ref('')
const message = ref('')
const aFacturer = computed(() => (synthese.value?.contrats ?? []).filter(c => !c.prix_manquants && c.chiffre && (!c.facture || (!c.facture.envoyee_le && c.facture.reste))))
const dansLeMois = computed(() => synthese.value?.contrats.map(c => c.facture).find(f => f?.reference === ouverte.value) ?? null)

async function charger() {
  if (!estGestionnaire.value || !/^\d{4}-\d{2}$/.test(mois.value)) return
  try {
    ;[synthese.value, impayees.value, reglages.value] = await Promise.all([
      appeler<Synthese>(`/api/v1/admin/releves/${mois.value}`),
      appeler<FacturesImpayees>('/api/v1/admin/factures/impayees'),
      reglages.value ?? appeler<Reglages>('/api/v1/admin/reglages'),
    ])
    erreur.value = ''
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

async function fichier(chemin: string, nom: string) {
  try {
    await telecharger(chemin, nom)
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

async function agir(action: () => Promise<string>) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    message.value = await action()
    await charger()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = confirmer.value = false
  }
}
const facturer = (c: SyntheseContrat) => agir(async () => {
  const facture = await appeler<Facture>(`/api/v1/admin/contrats/${c.reference}/factures/${mois.value}`, { method: 'POST' })
  return `Facture ${facture.reference} faite pour ${c.structure}. Elle vous attend dans « À encaisser », prête à envoyer.`
})
const envoyerLeMois = () => agir(async () => {
  envoiDuMois.value = await appeler<EnvoiDuMois>(`/api/v1/admin/releves/${mois.value}/envoi`, { method: 'POST' })
  return ''
})
watch([verifie, mois], charger)
watch(mois, () => { envoiDuMois.value = null; ouverte.value = '' })
</script>

<template>
  <section class="conteneur">
    <AccesEquipe gestion>
      <div class="entete-page">
        <h1>Relevés <span v-if="synthese" class="aide">{{ synthese.libelle_mois }}</span></h1>
        <div class="boutons">
          <label for="mois" class="visuellement-cache">Mois</label>
          <input id="mois" v-model="mois" type="month" class="mois">
          <button type="button" class="bouton bouton-secondaire" @click="fichier(`/api/v1/admin/releves/${mois}.csv`, `prestations-${mois}.csv`)">Exporter (CSV)</button>
        </div>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <p v-if="reglages && !reglages.mentions_legales" class="alerte alerte-info">
        Vos numéros RCCM et NIF manquent sur les factures. <NuxtLink to="/equipe/reglages">Les ajouter dans les réglages</NuxtLink>
      </p>
      <template v-if="synthese">
        <dl class="tuiles">
          <div class="carte"><dt>Montant dû par les structures</dt><dd>{{ formaterFcfa(synthese.chiffre) }}</dd></div>
          <div class="carte"><dt>Coût des partenaires</dt><dd>{{ formaterFcfa(synthese.cout) }}</dd></div>
          <div class="carte"><dt>Marge</dt><dd>{{ formaterFcfa(synthese.marge) }}</dd></div>
          <div v-if="synthese.marge_nette !== null" class="carte"><dt>Marge après la tournée</dt><dd>{{ formaterFcfa(synthese.marge_nette) }}</dd><dd class="aide">essence et temps : {{ formaterFcfa(synthese.cout_tournee ?? 0) }}</dd></div>
          <div class="carte"><dt>Pièces rendues</dt><dd>{{ synthese.pieces_rendues }}</dd></div>
          <div class="carte" :class="{ alerte: synthese.pieces_manquantes }"><dt>Pièces manquantes</dt><dd>{{ synthese.pieces_manquantes }}</dd></div>
          <div class="carte"><dt>Pièces dehors aujourd'hui</dt><dd>{{ synthese.en_cours }}</dd></div>
        </dl>

        <section v-if="synthese.mois_fini && (aFacturer.length || envoiDuMois)" class="carte annexe" aria-labelledby="titre-envoi">
          <h2 id="titre-envoi">Factures de {{ synthese.libelle_mois }}</h2>
          <template v-if="aFacturer.length">
            <p>{{ aFacturer.length }} structure{{ aFacturer.length > 1 ? 's' : '' }} à facturer.</p>
            <div v-if="!confirmer" class="boutons"><button type="button" class="bouton" @click="confirmer = true">Tout facturer et envoyer</button></div>
            <div v-else class="boutons">
              <span>Une facture numérotée part à {{ aFacturer.map(c => c.structure).join(', ') }}.</span>
              <button type="button" class="bouton" :disabled="envoi" @click="envoyerLeMois">Oui, envoyer</button>
              <button type="button" class="bouton bouton-discret" @click="confirmer = false">Non</button>
            </div>
          </template>
          <template v-if="envoiDuMois">
            <p v-if="!envoiDuMois.envois.length" class="aide">Rien de nouveau à envoyer.</p>
            <ul class="liste-simple envois">
              <li v-for="e in envoiDuMois.envois" :key="e.facture.reference" class="pile">
                <strong>{{ e.facture.structure }} : {{ e.facture.reference }}, {{ formaterFcfa(e.facture.montant) }}</strong>
                <LienAEnvoyer :lien="e" :libelle="`Lien de la facture ${e.facture.reference}`" />
              </li>
            </ul>
            <p v-for="refus in envoiDuMois.refus" :key="refus" class="alerte alerte-erreur">{{ refus }}</p>
          </template>
        </section>

        <h2 id="a-encaisser">À encaisser <span v-if="impayees?.reste" class="aide">{{ formaterFcfa(impayees.reste) }}</span></h2>
        <p v-if="!impayees?.factures.length" class="aide">Aucune facture en attente de paiement.</p>
        <div class="liste-cartes">
          <PanneauFacture v-for="f in impayees?.factures ?? []" :key="f.reference" :facture="f" @change="charger" />
        </div>

        <h2>Par structure</h2>
        <p v-if="!synthese.contrats.length" class="aide">Aucun linge rendu ni forfait ce mois-ci.</p>
        <div v-else class="tableau-defilant" tabindex="0" role="region" aria-label="Relevé par structure">
          <table class="tableau">
            <thead>
              <tr>
                <th scope="col">Contrat</th><th scope="col">Structure</th><th scope="col" class="nombre">Collectes</th>
                <th scope="col" class="nombre">Rendues</th><th scope="col" class="nombre">Manquantes</th>
                <th scope="col" class="nombre">Montant dû</th><th scope="col" class="nombre">Coût</th><th scope="col" class="nombre">Marge</th>
                <th scope="col">Facture</th><th scope="col">Relevé</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="c in synthese.contrats" :key="c.reference">
                <td><NuxtLink :to="`/equipe/contrats/${c.reference}`">{{ c.reference }}</NuxtLink></td>
                <td>
                  {{ c.structure }}
                  <span v-if="c.prix_manquants" class="pastille pastille-danger">Prix à fixer</span>
                  <span v-if="c.cout_incomplet" class="pastille pastille-accent">Coût incomplet</span>
                  <span v-if="c.jours_dus !== null && c.jours_dus < c.jours_du_mois" class="aide jours">forfait : {{ c.jours_dus }} jours sur {{ c.jours_du_mois }}</span>
                </td>
                <td class="nombre">{{ c.collectes }}</td>
                <td class="nombre">{{ c.pieces_rendues }}</td>
                <td class="nombre">{{ c.pieces_manquantes || '–' }}</td>
                <td class="nombre">{{ formaterFcfa(c.chiffre) }}</td>
                <td class="nombre">{{ formaterFcfa(c.cout) }}</td>
                <td class="nombre">
                  {{ formaterFcfa(c.marge) }}
                  <span v-if="c.marge_nette !== null" class="aide jours">{{ formaterFcfa(c.marge_nette) }} après {{ c.passages }} passage{{ c.passages > 1 ? 's' : '' }}</span>
                </td>
                <td>
                  <template v-if="c.facture">
                    <span :class="classeFacture(c.facture.etat)">{{ c.facture.libelle_etat }}</span>
                    <button v-if="!c.facture.reste || c.facture.etat === 'annulee'" type="button" class="bouton bouton-discret" @click="ouverte = c.facture.reference">{{ c.facture.reference }}</button>
                    <span v-else class="aide jours">{{ c.facture.reference }}</span>
                  </template>
                  <button v-else-if="synthese.mois_fini && !c.prix_manquants && c.chiffre" type="button" class="bouton bouton-discret" :disabled="envoi" :aria-label="`Facturer ${c.structure}`" @click="facturer(c)">Facturer</button>
                  <span v-else class="aide">{{ synthese.mois_fini ? '–' : 'à la fin du mois' }}</span>
                </td>
                <td>
                  <button type="button" class="bouton bouton-discret" @click="fichier(`/api/v1/admin/contrats/${c.reference}/releves/${mois}.pdf`, `releve-${c.reference}-${mois}.pdf`)">PDF</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <PanneauFacture v-if="dansLeMois" :key="dansLeMois.reference" :facture="dansLeMois" class="depliee" @change="charger" />
        <p class="aide">« Prix à fixer » : des articles sans prix au contrat ; ajoutez-les au contrat avant d'envoyer le relevé. « Coût incomplet » : un tarif manque chez le partenaire.</p>

        <h2>Par partenaire</h2>
        <p v-if="!synthese.partenaires.length" class="aide">Aucun linge rendu par un partenaire ce mois-ci.</p>
        <div v-else class="tableau-defilant" tabindex="0" role="region" aria-label="Relevé par partenaire">
          <table class="tableau">
            <thead>
              <tr><th scope="col">Partenaire</th><th scope="col" class="nombre">Collectes</th><th scope="col" class="nombre">Pièces</th><th scope="col" class="nombre">Poids</th><th scope="col" class="nombre">À payer</th></tr>
            </thead>
            <tbody>
              <tr v-for="p in synthese.partenaires" :key="p.id">
                <td>{{ p.nom }} <span v-if="p.cout_incomplet" class="pastille pastille-accent">Coût incomplet</span></td>
                <td class="nombre">{{ p.collectes }}</td>
                <td class="nombre">{{ p.pieces }}</td>
                <td class="nombre">{{ p.mode_tarif === 'kg' ? `${p.poids_kg} kg` : '–' }}</td>
                <td class="nombre">{{ formaterFcfa(p.cout) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </AccesEquipe>
  </section>
</template>

<style scoped>
h1 .aide { font-size: 1rem; font-weight: 500; }
h2 { font-size: 1.2rem; margin-top: 1.6rem; }
.mois { min-height: 46px; border: 1.5px solid var(--bordure); border-radius: 10px; padding: 0 0.6em; font: inherit; }
.tuiles { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 190px), 1fr)); margin: 0; }
.tuiles > div { padding: 14px 16px; }
.tuiles dt { color: var(--texte-doux); font-size: 0.88rem; }
.tuiles dd { margin: 4px 0 0; font-size: 1.35rem; font-weight: 800; font-variant-numeric: tabular-nums; }
.tuiles .alerte { border-color: var(--danger); background: var(--danger-clair); margin: 0; }
.tuiles dd.aide { font-size: 0.85rem; font-weight: 400; }
.tableau .pastille { margin-left: 4px; }
.jours { display: block; font-size: 0.85rem; white-space: nowrap; }
.depliee { margin-top: 12px; }
.envois { margin-top: 12px; gap: 16px; }
</style>
