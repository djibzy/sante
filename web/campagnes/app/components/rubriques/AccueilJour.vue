<script setup lang="ts">
import type { Espace } from '~/types/campagnes'

// La vue d'ensemble, pour qui a plusieurs espaces : ce qui attend sa décision, puis une porte par
// espace, avec ce qui y marche et ce qui y attend. Le détail est dans l'espace, jamais ici.
const { reference, campagne, chargerCampagne } = useCampagne()
useSeoMeta({ title: () => campagne.value?.nom ?? 'Campagne' })
const { quandPret, pilote, ouvre, espaces } = useMoi()
const { tableau, jour, point, moyens, charge, erreur, de, charger, pluriel } = useATraiter()
const digital = computed(() => campagne.value?.mode !== 'physique')
const enPreparation = computed(() => ['brouillon', 'pret'].includes(campagne.value?.cycle ?? ''))
const visibles = computed(() => espaces.value.filter(e => e !== 'publications' || digital.value))
// « À valider » lit les textes, les missions et les chiffres : il faut l'espace des publications.
const decide = computed(() => pilote.value && ouvre('publications'))

/** Ce qui va bien ou ce qui est en cours, en une ligne. */
function etat(espace: Espace): string {
  const t = tableau.value
  if (espace === 'cadrage') {
    const manque = campagne.value?.prerequis?.manquants.length ?? 0
    if (enPreparation.value && manque) return `${pluriel(manque, 'étape')} avant de pouvoir lancer`
    const a = point.value?.actions
    return a?.nombre ? `Plan : ${a.faites} sur ${pluriel(a.nombre, 'action')} ${a.faites > 1 ? 'faites' : 'faite'}` : ESPACES.cadrage.aide
  }
  if (espace === 'publications') {
    const p = t?.digital.plan_du_jour
    const suite = t?.digital.programmes.length ? ` · ${pluriel(t.digital.programmes.length, 'programmée')}` : ''
    return `${p ? `Aujourd'hui : ${p.libelle_etat.toLowerCase()}` : 'Rien de prévu aujourd\'hui'}${suite}`
  }
  if (espace === 'benevoles') {
    const j = jour.value
    if (j?.plan_publie && j.benevoles.length) return `${j.publie} sur ${pluriel(j.benevoles.length, 'bénévole')} ${j.publie > 1 ? 'ont' : 'a'} publié aujourd'hui`
    return t ? pluriel(t.benevoles.habilites, 'bénévole') : ESPACES.benevoles.aide
  }
  if (espace === 'budget') {
    const b = moyens.value?.budget
    return b?.lignes.length ? `${fcfa(b.totaux.paye)} payés sur ${fcfa(b.totaux.prevu)} prévus` : 'Aucune dépense notée'
  }
  return ESPACES.resultats.aide
}
const portes = computed(() => visibles.value.map((cle) => {
  const taches = de(cle)
  return { cle, ...ESPACES[cle], etat: etat(cle), attend: taches.length, premieres: taches.slice(0, 2).map(t => t.texte) }
}))

const aVenir = computed(() => [
  ...(tableau.value?.digital.programmes ?? []).map(p => ({ cle: p.id, jour: p.jour, texte: `${jourLong(p.jour)} · publication programmée` })),
  ...(tableau.value?.terrain.activites ?? []).map(a => ({
    cle: a.id, jour: a.jour, texte: `${jourLong(a.jour)}${a.heure_debut ? ` à ${a.heure_debut.slice(0, 5)}` : ''} · ${a.titre}${a.lieu ? `, ${a.lieu}` : ''} · ${pluriel(a.benevoles, 'bénévole')}`,
  })),
].sort((a, b) => a.jour.localeCompare(b.jour)))

quandPret(async () => {
  await chargerCampagne()
  await charger(true)
}, COORDINATION)
</script>

<template>
  <div class="rubrique">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!charge && !erreur" class="aide" role="status">Chargement…</p>

    <template v-if="charge && campagne">
      <p v-if="campagne.cycle === 'en_pause'" class="alerte alerte-info" role="note">
        La campagne est en pause : aucun bénévole ne prend de nouvelle mission et aucun rappel ne part.
      </p>
      <p v-else-if="enPreparation && ouvre('cadrage')" class="alerte alerte-info" role="note">
        Rien n'est encore proposé aux bénévoles.
        <NuxtLink :to="adressePage(reference, 'cadrage')">Terminer la préparation et lancer la campagne</NuxtLink>
      </p>
      <NuxtLink v-if="decide && digital && campagne.ouverte && !enPreparation" :to="`${adressePage(reference, 'publications')}#publier`" class="bouton principal">Nouvelle publication</NuxtLink>

      <ListeAValider v-if="decide" :campagne="campagne" :reference="reference" @change="charger(true)" />

      <section aria-labelledby="titre-espaces">
        <h2 id="titre-espaces">Les espaces</h2>
        <ul class="portes">
          <li v-for="p in portes" :key="p.cle">
            <NuxtLink :to="adressePage(reference, p.cle)" class="carte porte">
              <span class="icone"><svg width="26" height="26" viewBox="0 0 24 24" aria-hidden="true"><path :d="p.trace" /></svg></span>
              <span class="quoi">
                <strong>{{ p.nom }}</strong>
                <span class="aide">{{ p.etat }}</span>
                <span v-for="x in p.premieres" :key="x" class="attente">{{ x }}</span>
              </span>
              <span v-if="p.attend" class="nombre-attente" :aria-label="`${pluriel(p.attend, 'point')} à traiter`">{{ p.attend }}</span>
              <span v-else-if="p.cle !== 'resultats'" class="ok" aria-label="Rien n'attend">✓</span>
            </NuxtLink>
          </li>
        </ul>
      </section>

      <details v-if="aVenir.length" class="carte venir">
        <summary>À venir ({{ aVenir.length }})</summary>
        <ul><li v-for="a in aVenir" :key="a.cle">{{ a.texte }}</li></ul>
      </details>
      <div v-if="pilote && (ouvre('cadrage') || ouvre('publications') || ouvre('benevoles'))" class="boutons">
        <NuxtLink :to="`/benevole/aujourdhui?apercu=${reference}`" class="bouton bouton-discret">Voir comme un bénévole</NuxtLink>
        <NuxtLink v-if="ouvre('cadrage') || ouvre('budget')" :to="`/partenaire?apercu=${reference}`" class="bouton bouton-discret">Voir comme un partenaire</NuxtLink>
      </div>
    </template>
  </div>
</template>

<style scoped>
.rubrique { display: grid; gap: 16px; align-content: start; }
.rubrique > * { margin: 0; min-width: 0; }
h2 { margin: 0 0 8px; font-size: 1.25rem; }
.principal { min-height: 52px; font-size: 1.05rem; }
.portes { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.porte { display: flex; align-items: flex-start; gap: 12px; height: 100%; padding: 14px; color: inherit; text-decoration: none; }
.porte:hover { border-color: var(--primaire); }
.icone { flex: none; display: grid; place-items: center; width: 44px; height: 44px; border-radius: 12px; background: var(--primaire-clair); color: var(--primaire-fonce); }
.icone svg { fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.quoi { flex: 1; min-width: 0; display: grid; gap: 2px; overflow-wrap: anywhere; }
.quoi strong { font-size: 1.1rem; }
.attente { font-weight: 600; font-size: 0.95rem; }
.attente::before { content: '• '; color: var(--danger); }
.nombre-attente { flex: none; min-width: 28px; height: 28px; padding: 0 8px; border-radius: 14px; background: var(--accent); color: #fff; font-weight: 700; line-height: 28px; text-align: center; }
.ok { flex: none; width: 28px; height: 28px; border-radius: 14px; background: var(--primaire-clair); color: var(--succes); font-weight: 800; line-height: 28px; text-align: center; }
.venir summary { cursor: pointer; font-weight: 700; min-height: 28px; }
.venir ul { margin: 8px 0 0; padding-left: 1.2em; display: grid; gap: 6px; }
@media (min-width: 720px) {
  .principal { justify-self: start; }
  .portes { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
