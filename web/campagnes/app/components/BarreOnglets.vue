<script setup lang="ts">
// Barre d'onglets du téléphone, à portée de pouce, pour qui a un rôle dans Campagnes. Absente sur
// un grand écran, où l'en-tête suffit. Le reste (accès, journal, déconnexion) est dans « Mon compte ».
const route = useRoute()
const { moi, coordonne, ouvre } = useMoi()
const { nonLus } = useMessagerie()

const TRACES = {
  campagnes: 'M3 11v3l12 5V6L3 11zM15 9a4 4 0 0 1 0 7M6 15v4h3v-3',
  benevoles: 'M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21v-2a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v2M16 3.5a4 4 0 0 1 0 7.5M22 21v-2a5 5 0 0 0-3.5-4.8',
  jour: 'M5 5h14a1 1 0 0 1 1 1v14H4V6a1 1 0 0 1 1-1zM4 10h16M8 3v4M16 3v4M9 15l2 2 4-4',
  decouvrir: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM15.5 8.5l-2 5-5 2 2-5z',
  messages: 'M4 5h16v11H9l-5 4z',
  compte: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0',
}
const onglets = computed(() => {
  const role = moi.value?.role
  if (!role) return []
  const premiers = coordonne.value
    ? [
        { nom: 'Campagnes', lien: '/campagnes', trace: TRACES.campagnes },
        ...(ouvre('benevoles') ? [{ nom: 'Bénévoles', lien: '/annuaire', trace: TRACES.benevoles }] : []),
        // L'équipe prend aussi des missions, si elle le veut.
        ...(moi.value?.casquette_benevole ? [{ nom: 'Missions', lien: '/benevole/aujourdhui', trace: TRACES.jour }] : []),
      ]
    : role === 'benevole'
      ? [{ nom: 'Mes missions', lien: '/benevole/aujourdhui', trace: TRACES.jour }, { nom: 'Découvrir', lien: '/decouvrir', trace: TRACES.decouvrir }]
      : role === 'partenaire'
        ? [{ nom: 'Mon espace', lien: '/partenaire', trace: TRACES.campagnes }, { nom: 'Découvrir', lien: '/decouvrir', trace: TRACES.decouvrir }]
        : []
  return [
    ...premiers,
    { nom: 'Messages', lien: '/messages', trace: TRACES.messages },
    // Le bénévole a trois pages ; son compte s'ouvre depuis « Moi ».
    role === 'benevole'
      ? { nom: 'Moi', lien: '/benevole', trace: TRACES.compte }
      : { nom: 'Mon compte', lien: '/compte', trace: TRACES.compte },
  ]
})
const MOI = ['/benevole', '/compte', '/bibliotheque', '/kit']
const actif = (lien: string) => lien === '/benevole'
  ? MOI.some(c => route.path === c || (c === '/kit' && route.path.startsWith('/kit/')))
  : (lien === '/decouvrir' && /^\/(missions|evenements|rapports)(\/|$)/.test(route.path)) || route.path === lien || route.path.startsWith(`${lien}/`)
</script>

<template>
  <div v-if="onglets.length" class="espace-onglets">
    <nav class="onglets-bas" aria-label="Accès rapide">
      <NuxtLink v-for="o in onglets" :key="o.lien" :to="o.lien" class="onglet" :class="{ actif: actif(o.lien) }" :aria-current="actif(o.lien) ? 'page' : undefined">
        <span class="icone">
          <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path :d="o.trace" /></svg>
          <span v-if="o.lien === '/messages' && nonLus" class="bulle">{{ nonLus > 99 ? '99+' : nonLus }}<span class="visuellement-cache"> à lire</span></span>
        </span>
        {{ o.nom }}
      </NuxtLink>
    </nav>
  </div>
</template>

<style scoped>
/* La place de la barre en bas de page, pour que le pied de page reste lisible au-dessus. */
.espace-onglets { height: calc(62px + env(safe-area-inset-bottom)); background: var(--banco); }
.onglets-bas {
  position: fixed; left: 0; right: 0; bottom: 0; z-index: 25; display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr);
  background: var(--surface); border-top: 1px solid var(--bordure); box-shadow: 0 -4px 16px rgba(21, 36, 29, 0.08);
  padding: 2px 4px calc(4px + env(safe-area-inset-bottom));
}
.onglet {
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; min-height: 54px;
  font-size: 0.75rem; font-weight: 650; color: var(--texte-doux); text-decoration: none;
}
.onglet.actif { color: var(--primaire-fonce); }
.icone { position: relative; }
.icone svg { fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.onglet.actif .icone svg { stroke-width: 2.6; }
.bulle {
  position: absolute; top: -5px; left: 15px; min-width: 18px; height: 18px; padding: 0 4px; border-radius: 9px;
  background: var(--accent); color: #fff; font-size: 0.7rem; font-weight: 800; line-height: 18px; text-align: center;
}
@media (min-width: 720px) { .espace-onglets { display: none; } }
@media print { .espace-onglets { display: none; } }
</style>
