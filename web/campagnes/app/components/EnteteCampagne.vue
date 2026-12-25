<script setup lang="ts">
import type { Campagne } from '~/types/campagnes'

// Titre d'une campagne et ses cinq onglets.
const props = defineProps<{ campagne: Campagne | null; reference: string; erreur?: string; page: PageEquipe }>()
const digital = computed(() => props.campagne?.mode !== 'physique')
const couleur = computed(() => ({
  'pastille-attente': props.campagne?.cycle === 'brouillon' || props.campagne?.cycle === 'archivee',
  'pastille-accent': props.campagne?.cycle === 'pret' || props.campagne?.cycle === 'en_pause',
  'pastille-succes': props.campagne?.cycle === 'en_cours',
}))

// Cinq onglets, les mêmes pour toutes les campagnes : ce qui se fait aujourd'hui d'abord, la
// préparation en dernier. Chaque page n'offre que ce que mon rôle permet (l'API vérifie).
const onglets = computed(() => (Object.keys(PAGES_EQUIPE) as PageEquipe[])
  .filter(p => p !== 'publier' || digital.value)
  .map(p => ({ cle: p, nom: PAGES_EQUIPE[p], lien: adressePage(props.reference, p) })))
</script>

<template>
  <div class="entete-campagne" :style="campagne?.identite?.couleur ? { '--campagne': campagne.identite.couleur } : undefined">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p class="sur-titre"><NuxtLink to="/campagnes">Campagnes</NuxtLink> · {{ reference }}</p>
    <div class="entete-page identite">
      <LogoCampagne v-if="campagne" :reference="reference" :nom="campagne.nom" :identite="campagne.identite" :version="campagne.revision" :taille="52" />
      <div class="titres">
        <h1>{{ campagne?.nom ?? 'Campagne' }}</h1>
        <p v-if="campagne?.identite?.slogan" class="slogan">{{ campagne.identite.slogan }}</p>
      </div>
      <span v-if="campagne" class="pastille" :class="couleur">{{ campagne.libelle_cycle }}</span>
    </div>
    <p v-if="campagne" class="rappel">
      {{ periode(campagne.debut_le, campagne.fin_le) }}<template v-if="campagne.commune"> · {{ campagne.commune }}</template>
      <template v-if="!campagne.ouverte"> · clôturée : plus de modification</template>
    </p>
    <p v-if="campagne?.nominatif_efface_le" class="alerte alerte-info" role="note">
      Fin de conservation : les missions, les relevés et les accès des bénévoles de cette campagne
      ont été effacés le {{ formaterDate(campagne.nominatif_efface_le) }}. Le bilan reste, figé à cette date.
    </p>
    <template v-if="campagne">
      <nav class="pages" aria-label="Pages de la campagne">
        <NuxtLink
          v-for="o in onglets" :key="o.cle" :to="o.lien"
          :class="{ actif: o.cle === page }" :aria-current="o.cle === page ? 'page' : undefined"
        >{{ o.nom }}</NuxtLink>
      </nav>
    </template>
  </div>
</template>

<style scoped>
.entete-campagne { --campagne: var(--primaire); }
.identite { align-items: center; gap: 12px; padding-bottom: 10px; border-bottom: 4px solid var(--campagne); }
.titres { flex: 1; min-width: 0; }
.titres h1 { margin: 0; }
.slogan { margin: 2px 0 0; color: var(--campagne); font-weight: 700; }
.pages { display: flex; gap: 4px; margin: 6px 0 16px; padding: 4px; border-radius: 12px; background: var(--fond-doux); overflow-x: auto; scrollbar-width: none; }
.pages a { flex: 1 0 auto; min-height: 44px; display: grid; place-items: center; padding: 0 9px; border-radius: 9px; font-weight: 700; color: var(--texte); text-decoration: none; }
.pages a:hover { background: var(--surface); }
.pages a.actif { background: var(--surface); color: var(--campagne); box-shadow: var(--ombre); }
@media (max-width: 480px) {
  .pages { gap: 0; padding: 3px; }
  .pages a { padding: 0 3px; font-size: 0.8rem; }
}
</style>
