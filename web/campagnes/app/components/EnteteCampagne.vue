<script setup lang="ts">
import type { Campagne } from '~/types/campagnes'

// En haut d'une campagne : sa marque sur la vue d'ensemble ; dans un espace, une ligne de retour et
// le nom de l'espace, pour que le contenu commence tout de suite sur un téléphone.
const props = defineProps<{ campagne: Campagne | null; reference: string; erreur?: string; page: PageEquipe; rubrique: Rubrique | null }>()
const { espaces, ouvre, ouvreRubrique } = useMoi()
const couleur = computed(() => ({
  'pastille-attente': props.campagne?.cycle === 'brouillon' || props.campagne?.cycle === 'archivee',
  'pastille-accent': props.campagne?.cycle === 'pret' || props.campagne?.cycle === 'en_pause',
  'pastille-succes': props.campagne?.cycle === 'en_cours',
}))

/** D'où l'on vient : la rubrique revient à son espace, l'espace à la vue d'ensemble. */
const retour = computed(() => {
  if (props.rubrique && props.page && ouvre(props.page)) return { nom: ESPACES[props.page].nom, lien: adressePage(props.reference, props.page) }
  if (espaces.value.length > 1) return { nom: 'Tous les espaces', lien: adressePage(props.reference) }
  const seul = espaces.value[0]
  if (props.rubrique && seul) return { nom: ESPACES[seul].nom, lien: adressePage(props.reference, seul) }
  return { nom: 'Mes campagnes', lien: '/campagnes' }
})
const titre = computed(() => props.rubrique ? RUBRIQUES[props.rubrique].nom : props.page ? ESPACES[props.page].nom : '')
// Sur un grand écran, les rubriques de l'espace restent sous la main.
const soeurs = computed(() => props.page && ouvre(props.page)
  ? CLES_RUBRIQUES.filter(r => RUBRIQUES[r].page === props.page && ouvreRubrique(r) && !(ficheRubrique(r).digital && props.campagne?.mode === 'physique'))
  : [])
</script>

<template>
  <div class="entete-campagne" :style="campagne?.identite?.couleur ? { '--campagne': campagne.identite.couleur } : undefined">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <template v-if="!page">
      <p class="retour"><NuxtLink to="/campagnes">← Campagnes</NuxtLink><span>{{ reference }}</span></p>
      <ImageScene v-if="campagne" :scene="sceneDeCampagne(campagne.mode)" class="banniere" />
      <div class="identite">
        <LogoCampagne v-if="campagne" :reference="reference" :nom="campagne.nom" :identite="campagne.identite" :version="campagne.revision" :taille="48" />
        <div class="titres">
          <h1>{{ campagne?.nom ?? 'Campagne' }}</h1>
          <p v-if="campagne?.identite?.slogan" class="slogan">{{ campagne.identite.slogan }}</p>
        </div>
      </div>
      <p v-if="campagne" class="rappel">
        <span class="pastille" :class="couleur">{{ campagne.libelle_cycle }}</span>
        {{ periode(campagne.debut_le, campagne.fin_le) }}<template v-if="campagne.commune"> · {{ campagne.commune }}</template>
        <template v-if="!campagne.ouverte"> · clôturée : plus de modification</template>
      </p>
    </template>
    <template v-else>
      <p class="retour"><NuxtLink :to="retour.lien">← {{ retour.nom }}</NuxtLink><span>{{ campagne?.nom ?? reference }}</span></p>
      <h1 class="titre-espace">{{ titre }}</h1>
      <p v-if="campagne && !campagne.ouverte" class="rappel">Campagne clôturée : plus de modification.</p>
      <nav v-if="soeurs.length > 1" class="soeurs" :aria-label="`Rubriques : ${ESPACES[page].nom}`">
        <NuxtLink :to="adressePage(reference, page)" :class="{ actif: !rubrique }">L'essentiel</NuxtLink>
        <NuxtLink v-for="r in soeurs" :key="r" :to="adresseRubrique(reference, r)" :class="{ actif: r === rubrique }" :aria-current="r === rubrique ? 'page' : undefined">{{ RUBRIQUES[r].nom }}</NuxtLink>
      </nav>
    </template>
    <p v-if="campagne?.nominatif_efface_le" class="alerte alerte-info" role="note">
      Fin de conservation : les missions, les relevés et les accès des bénévoles de cette campagne
      ont été effacés le {{ formaterDate(campagne.nominatif_efface_le) }}. Le bilan reste, figé à cette date.
    </p>
  </div>
</template>

<style scoped>
.entete-campagne { --campagne: var(--primaire); margin-bottom: 14px; }
.retour { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin: -8px 0 0; font-weight: 650; }
.retour a { flex: none; display: inline-flex; align-items: center; min-height: 44px; text-decoration: none; }
.retour a:hover { text-decoration: underline; }
.retour span { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--texte-doux); font-size: 0.9rem; }
.banniere { height: 132px; aspect-ratio: auto; margin-bottom: 12px; border-radius: var(--rayon); }
.identite { display: flex; align-items: center; gap: 12px; padding-bottom: 10px; border-bottom: 4px solid var(--campagne); }
.titres { flex: 1; min-width: 0; }
.titres h1 { margin: 0; font-size: clamp(1.35rem, 5vw, 1.8rem); line-height: 1.15; overflow-wrap: anywhere; }
.slogan { margin: 2px 0 0; color: var(--campagne); font-weight: 700; }
.rappel { margin: 8px 0 0; }
.titre-espace { margin: 0; padding-bottom: 8px; border-bottom: 4px solid var(--campagne); font-size: clamp(1.35rem, 5vw, 1.8rem); line-height: 1.15; }
.soeurs { display: none; }
@media (min-width: 720px) {
  .banniere { height: 220px; }
  .soeurs { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
  .soeurs a { display: inline-flex; align-items: center; min-height: 40px; padding: 0 14px; border-radius: 999px; font-weight: 650; color: var(--texte); text-decoration: none; }
  .soeurs a:hover { background: var(--fond-doux); }
  .soeurs a.actif { background: var(--fond-doux); color: var(--campagne); }
}
</style>
