<script setup lang="ts">
// « Voir comme » : choisir un outil et un personnage inventé, puis l'ouvrir dans un autre onglet.
// Le service Comptes dit seul qui en a le droit, et pour quels outils (docs/simulation.md).
import type { OutilSimule } from '../../../charte/app/composables/useSimulation'

const { jeton, attendre } = useSession()
const { outils: demander, adresse } = useSimulation()
const { domaine } = useRuntimeConfig().public
const outils = ref<OutilSimule[]>()
const refus = ref('')

// Sans domaine commun (en local), chaque site a son port.
const PORTS: Record<string, number> = { boutique: 3000, prestations: 3001, campagnes: 3002, formation: 3003, professionnels: 3004, marche: 3005, annuaire: 3007 }
function lien(outil: OutilSimule, chemin: string, personnage: string) {
  if (!outil.sous_domaine) return adresse(chemin, personnage)
  const site = domaine ? `https://${outil.sous_domaine}.${domaine}` : `http://localhost:${PORTS[outil.sous_domaine]}`
  return `${site}${adresse(chemin, personnage)}`
}

onMounted(async () => {
  await attendre()
  try {
    outils.value = await demander(jeton.value ?? '')
  } catch (e) {
    refus.value = (e as Error).message
  }
})
</script>

<template>
  <section aria-labelledby="titre-voir-comme">
    <h2 id="titre-voir-comme">Voir comme un autre utilisateur</h2>
    <p>Choisissez un personnage : son site s'ouvre dans un nouvel onglet, avec un bandeau « Simulation ». Vous pouvez tout essayer, les personnes et les chiffres sont inventés et rien n'est envoyé.</p>
    <p v-if="refus" class="alerte alerte-erreur" role="alert">{{ refus }}</p>
    <p v-else-if="!outils" role="status">Chargement…</p>
    <template v-else>
      <section v-for="o in outils" :key="o.cle" class="outil" :aria-labelledby="`outil-${o.cle}`">
        <h3 :id="`outil-${o.cle}`">{{ o.libelle }}</h3>
        <ul>
          <li v-for="p in o.personnages" :key="p.cle">
            <a :href="lien(o, p.chemin, p.cle)" target="_blank" rel="noopener"><strong>{{ p.libelle }}</strong> <span>{{ p.description }}</span></a>
          </li>
        </ul>
      </section>
    </template>
  </section>
</template>

<style scoped>
h2 { font-size: 1.6rem; }
h3 { margin: 0 0 8px; font-size: 1.15rem; }
.outil { margin-top: 24px; }
ul { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 250px), 1fr)); gap: 10px; margin: 0; padding: 0; list-style: none; }
li a {
  display: grid; align-content: start; gap: 2px; height: 100%; min-height: 48px; padding: 12px 14px;
  border: 1px solid var(--bordure); border-radius: var(--rayon); background: #fff; color: inherit; text-decoration: none;
}
li a:hover strong { text-decoration: underline; }
li span { font-size: 0.92rem; }
</style>
