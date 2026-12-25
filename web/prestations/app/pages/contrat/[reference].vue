<script setup lang="ts">
import type { Suivi } from '~/types/prestations'
import { classeFacture } from '~/types/prestations'

// Page de la structure, ouverte depuis son lien : son linge, ses factures, ses messages. La clé du
// lien dit qui elle est ; la page n'est ni référencée ni gardée en mémoire par les caches.
useSeoMeta({ title: 'Mon contrat', robots: 'noindex' })
const route = useRoute()
const boutique = useRuntimeConfig().public.siteBoutique
const reference = computed(() => String(route.params.reference))
const { cle, donnees: suivi, erreur, pdf } = usePageDuLien<Suivi>(() => `/api/v1/contrat/${reference.value}/suivi`)
const pieces = (n: number) => `${n} pièce${n > 1 ? 's' : ''}`
</script>

<template>
  <section class="conteneur contrat-structure">
    <h1>{{ suivi?.structure ?? 'Votre contrat' }} <span class="aide">Contrat {{ reference }}</span></h1>
    <p v-if="!cle" class="alerte alerte-erreur" role="alert">
      Ce lien est incomplet. Ouvrez-le depuis le message que nous vous avons envoyé, ou appelez-nous.
    </p>
    <p v-else-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <template v-if="suivi">
      <section class="carte bloc pile" aria-labelledby="titre-linge">
        <h2 id="titre-linge">Votre linge</h2>
        <p v-if="suivi.suspendu"><strong>Contrat en pause.</strong> Aucun passage prévu.</p>
        <p v-else-if="suivi.prochain_passage"><strong>Prochain passage le {{ formaterDate(suivi.prochain_passage) }}.</strong> <span class="aide">{{ suivi.libelle_jours }}</span></p>
        <p v-else>Nous passons quand vous nous appelez.</p>
        <p>{{ suivi.pieces_dehors ? `${pieces(suivi.pieces_dehors)} chez nous en ce moment.` : 'Tout votre linge est chez vous.' }}</p>
        <p v-if="!suivi.collectes.length" class="aide">Votre première collecte s'affichera ici, pièce par pièce.</p>
        <details v-for="c in suivi.collectes" :key="c.reference" class="collecte">
          <summary>
            {{ formaterDate(c.prevue_le) }} · {{ pieces(c.pieces_enlevees) }}
            <span class="pastille" :class="{ 'pastille-danger': c.en_retard || c.pieces_a_regler, 'pastille-succes': c.rendue_le && !c.pieces_a_regler }">{{ c.pieces_a_regler ? `${c.pieces_a_regler} à retrouver` : c.en_retard ? 'En retard' : c.libelle_statut }}</span>
          </summary>
          <p class="aide">
            Bon {{ c.reference }}<template v-if="c.rendue_le"> · rendu le {{ formaterDate(c.rendue_le) }}</template>
            <template v-else-if="c.retour_prevu_le"> · retour promis le {{ formaterDate(c.retour_prevu_le) }}</template>
          </p>
          <ul class="lignes">
            <li v-for="l in c.lignes" :key="l.libelle">
              {{ l.libelle }} : {{ l.enlevees }} enlevée{{ l.enlevees > 1 ? 's' : '' }}<template v-if="l.rendues !== null">, {{ l.rendues }} rendue{{ l.rendues > 1 ? 's' : '' }}</template><template v-if="l.reglements.length"> ({{ l.reglements.join(', ') }})</template>
              <strong v-if="l.a_regler" class="manque">, {{ l.a_regler }} recherchée{{ l.a_regler > 1 ? 's' : '' }}</strong>
            </li>
          </ul>
        </details>
        <p v-if="suivi.regle_pieces_perdues" class="aide">Pièce perdue : {{ suivi.regle_pieces_perdues }}</p>
        <p class="aide">Des draps ou des blouses usés ? <a :href="`${boutique}/commande-equipe`">Les remplacer chez Bibou, notre boutique</a></p>
      </section>

      <section v-if="suivi.factures.length" class="carte bloc pile" aria-labelledby="titre-factures">
        <h2 id="titre-factures">Vos factures</h2>
        <ul class="liste-simple">
          <li v-for="f in suivi.factures" :key="f.reference" class="facture">
            <span>
              <strong>{{ f.libelle_mois }}</strong> : {{ formaterFcfa(f.montant) }}
              <span v-if="f.reste" class="aide">{{ f.paye ? `reste ${formaterFcfa(f.reste)}, ` : '' }}à régler avant le {{ formaterDate(f.echeance_le) }}</span>
            </span>
            <span class="boutons">
              <span :class="classeFacture(f.etat)">{{ f.libelle_etat }}</span>
              <a :href="pdf(`/api/v1/contrat/${reference}/factures/${f.reference}.pdf`)" :aria-label="`Facture ${f.reference} en PDF`">PDF</a>
            </span>
          </li>
        </ul>
      </section>
    </template>
    <FilContrat v-if="suivi" class="carte bloc" :base="`/api/v1/contrat/${reference}`" :requete="{ cle }" />
  </section>
</template>

<style scoped>
.contrat-structure { padding-top: 24px; max-width: 720px; display: grid; gap: 16px; }
h1, .contrat-structure > .alerte { margin: 0; }
h1 .aide { display: block; font-size: 1rem; font-weight: 500; }
.bloc { padding: 16px; }
.bloc h2 { margin: 0; font-size: 1.15rem; }
.collecte { border-top: 1px solid var(--bordure); padding-top: 8px; }
.collecte p { margin: 4px 0; }
.lignes { margin: 0; padding-left: 1.2em; }
.manque { color: var(--danger); }
.facture { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px 12px; align-items: center; }
.facture .aide { display: block; }
</style>
