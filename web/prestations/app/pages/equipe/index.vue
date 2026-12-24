<script setup lang="ts">
import type { ATraiter, PageDemandes, Synthese, Tournee } from '~/types/prestations'

useSeoMeta({ title: 'Aujourd\'hui', robots: 'noindex' })
const { appeler } = useApiPrestations()
const { verifie, autorise, estGestionnaire, utilisateur } = useEquipe()
const tournee = ref<Tournee | null>(null)
const demandes = ref<PageDemandes | null>(null)
const synthese = ref<Synthese | null>(null)
const aTraiter = ref<ATraiter | null>(null)
const recherche = ref('')
const erreur = ref('')

const aEnlever = computed(() => (tournee.value?.passages ?? [])
  .filter(p => !p.collecte || p.collecte.statut === 'prevue').length)
const resteAOuvrir = computed(() => (aTraiter.value?.ouverture ?? []).filter(p => !p.fait).length)
const sansSecondCode = computed(() => utilisateur.value?.second_facteur_actif === false)
const retards = computed(() => (tournee.value?.a_rendre ?? []).filter(c => c.en_retard).length)

async function charger() {
  if (!autorise.value) return
  try {
    tournee.value = await appeler<Tournee>('/api/v1/tournee')
    if (estGestionnaire.value) {
      ;[demandes.value, synthese.value, aTraiter.value] = await Promise.all([
        appeler<PageDemandes>('/api/v1/admin/demandes', { query: { statut: 'nouvelle' } }),
        appeler<Synthese>(`/api/v1/admin/releves/${moisCourant()}`),
        appeler<ATraiter>('/api/v1/admin/a-traiter'),
      ])
    }
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
watch(verifie, charger)
</script>

<template>
  <section class="conteneur">
    <AccesEquipe>
      <h1>Bonjour {{ utilisateur?.nom?.split(' ')[0] }}</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <form v-if="estGestionnaire" class="recherche" role="search" @submit.prevent="navigateTo({ path: '/equipe/collectes', query: { q: recherche.trim() || undefined } })">
        <label for="recherche" class="visuellement-cache">Chercher un bon : numéro ou structure</label>
        <input id="recherche" v-model="recherche" type="search" placeholder="Chercher un bon : BC-1001, clinique…">
        <button type="submit" class="bouton bouton-secondaire">Chercher</button>
      </form>
      <div v-if="tournee" class="tuiles">
        <NuxtLink v-if="tournee.oublies.length" to="/equipe/tournee#oublies" class="carte tuile alerte">
          <span class="chiffre">{{ tournee.oublies.length }}</span>
          <span>passage{{ tournee.oublies.length > 1 ? 's' : '' }} non fait{{ tournee.oublies.length > 1 ? 's' : '' }}</span>
        </NuxtLink>
        <NuxtLink to="/equipe/tournee" class="carte tuile">
          <span class="chiffre">{{ aEnlever }}</span>
          <span>passage{{ aEnlever > 1 ? 's' : '' }} à faire aujourd'hui</span>
        </NuxtLink>
        <NuxtLink to="/equipe/tournee#a-deposer" class="carte tuile">
          <span class="chiffre">{{ tournee.a_deposer.length }}</span>
          <span>collecte{{ tournee.a_deposer.length > 1 ? 's' : '' }} à déposer chez un partenaire</span>
        </NuxtLink>
        <NuxtLink to="/equipe/tournee#a-rendre" class="carte tuile" :class="{ alerte: retards }">
          <span class="chiffre">{{ tournee.a_rendre.length }}</span>
          <span>à rendre<template v-if="retards">, dont {{ retards }} en retard</template></span>
        </NuxtLink>
        <NuxtLink v-if="demandes" to="/equipe/demandes" class="carte tuile">
          <span class="chiffre">{{ demandes.nouvelles }}</span>
          <span>nouvelle{{ demandes.nouvelles > 1 ? 's' : '' }} demande{{ demandes.nouvelles > 1 ? 's' : '' }} à rappeler</span>
        </NuxtLink>
        <NuxtLink v-if="aTraiter?.pieces_a_regler" :to="{ path: '/equipe/collectes', query: { a_regler: 'oui' } }" class="carte tuile alerte">
          <span class="chiffre">{{ aTraiter.pieces_a_regler }}</span>
          <span>pièce{{ aTraiter.pieces_a_regler > 1 ? 's' : '' }} manquante{{ aTraiter.pieces_a_regler > 1 ? 's' : '' }} à régler</span>
        </NuxtLink>
        <NuxtLink v-if="aTraiter?.factures_en_retard" to="/equipe/releves#a-encaisser" class="carte tuile alerte">
          <span class="chiffre">{{ aTraiter.factures_en_retard }}</span>
          <span>facture{{ aTraiter.factures_en_retard > 1 ? 's' : '' }} en retard, {{ formaterFcfa(aTraiter.reste_en_retard) }}</span>
        </NuxtLink>
        <NuxtLink v-for="m in aTraiter?.messages ?? []" :key="m.reference" :to="`/equipe/contrats/${m.reference}#titre-fil`" class="carte tuile">
          <span class="chiffre">{{ m.nombre }}</span>
          <span>message{{ m.nombre > 1 ? 's' : '' }} de {{ m.structure }}</span>
        </NuxtLink>
      </div>
      <div v-if="synthese" class="carte mois">
        <h2>{{ synthese.libelle_mois }}, à ce jour</h2>
        <dl>
          <div><dt>Montant dû par les structures</dt><dd>{{ formaterFcfa(synthese.chiffre) }}</dd></div>
          <div><dt>Coût des partenaires</dt><dd>{{ formaterFcfa(synthese.cout) }}</dd></div>
          <div><dt>Marge</dt><dd>{{ formaterFcfa(synthese.marge) }}</dd></div>
          <div><dt>Pièces sorties, pas encore rendues</dt><dd>{{ synthese.en_cours }}</dd></div>
        </dl>
        <NuxtLink to="/equipe/releves">Voir les relevés</NuxtLink>
      </div>
      <section v-if="aTraiter && resteAOuvrir" class="carte annexe" aria-labelledby="titre-ouverture">
        <h2 id="titre-ouverture">Avant vos premiers clients</h2>
        <ul class="liste-simple">
          <li v-for="p in aTraiter.ouverture" :key="p.titre" class="point" :class="{ fait: p.fait }">
            <span aria-hidden="true">{{ p.fait ? '✓' : '○' }}</span>
            <span>
              <NuxtLink v-if="p.lien && !p.fait" :to="p.lien">{{ p.titre }}</NuxtLink>
              <strong v-else>{{ p.titre }}</strong><span class="visuellement-cache"> : {{ p.fait ? 'fait' : 'à faire' }}</span>
              <span v-if="!p.fait" class="aide">{{ p.detail }}</span>
            </span>
          </li>
        </ul>
      </section>
      <details class="carte annexe">
        <summary>Mon second code de connexion{{ sansSecondCode ? ' : à activer' : '' }}</summary>
        <CharteSecondFacteur />
      </details>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.recherche { display: flex; gap: 8px; margin-bottom: 14px; max-width: 520px; }
.recherche input { flex: 1; min-width: 0; min-height: 46px; border: 1.5px solid var(--bordure); border-radius: 10px; padding: 0 0.8em; font: inherit; }
.point { display: flex; gap: 10px; }
.point .aide { display: block; }
.point.fait { color: var(--texte-doux); }
h1 { font-size: 1.6rem; }
.tuiles { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 210px), 1fr)); margin-bottom: 20px; }
.tuile { padding: 16px; display: grid; gap: 4px; text-decoration: none; color: var(--texte); }
.tuile:hover { border-color: var(--primaire); }
.tuile.alerte { border-color: var(--danger); background: var(--danger-clair); margin: 0; }
.chiffre { font-size: 2rem; line-height: 1; color: var(--primaire); }
.tuile.alerte .chiffre { color: var(--danger); }
.mois { padding: 18px; }
.mois h2 { margin: 0 0 10px; font-size: 1.15rem; }
.mois h2::first-letter { text-transform: uppercase; }
.mois dl { display: grid; gap: 8px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr)); margin: 0 0 10px; }
.mois dt { color: var(--texte-doux); font-size: 0.9rem; }
.mois dd { margin: 0; font-weight: 750; font-size: 1.15rem; }
</style>
