<script setup lang="ts">
import type { Parcours, ProgressionParcours } from '~/types/campagnes'

// Mon parcours, dans « Mon compte » : mon niveau et mes points dans chaque campagne, puis
// l'historique de mes missions avec ce que chacune m'a rapporté. Tout est recalculé par le
// serveur à chaque lecture ; rien des autres bénévoles.
const { appeler } = useApiCampagnes()
const parcours = ref<Parcours | null>(null)
const erreur = ref('')
const tout = ref(false)
const COURT = 10

// La barre va du seuil du niveau atteint au seuil du suivant : elle se remplit à chaque mission.
function avancement(c: ProgressionParcours): number {
  if (!parcours.value || !c.prochain_niveau) return 100
  const seuils = [0, ...parcours.value.niveaux.map(n => n.seuil)]
  const cible = c.points + c.prochain_niveau.points_manquants
  const depart = Math.max(...seuils.filter(s => s < cible && s <= c.points))
  return Math.round((100 * (c.points - depart)) / Math.max(1, cible - depart))
}

const historique = computed(() => {
  const lignes = parcours.value?.historique ?? []
  return tout.value ? lignes : lignes.slice(0, COURT)
})
const signe = (n: number) => (n > 0 ? `+${n}` : n < 0 ? `−${-n}` : '0')
const pluriel = (n: number, mot: string) => `${n} ${mot}${n > 1 ? 's' : ''}`
const ton = (resultat: string) =>
  ({ present: 'succes', relue: 'succes', a_relire: 'accent', absent: 'danger', sans_preuve: 'danger' } as Record<string, string>)[resultat] ?? 'attente'

onMounted(async () => {
  try {
    parcours.value = await appeler<Parcours>('/api/v1/espace-benevole/parcours')
  } catch (e) {
    erreur.value = messageApi(e)
  }
})
</script>

<template>
  <div class="parcours">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-else-if="!parcours" class="aide" role="status">Chargement de votre parcours…</p>
    <template v-else>
      <p class="total">
        <strong>{{ pluriel(parcours.points_cumules, 'point') }}</strong> gagnés en tout,
        {{ parcours.campagnes.length > 1 ? `dans ${parcours.campagnes.length} campagnes` : 'dans votre campagne' }}.
      </p>

      <article v-for="c in parcours.campagnes" :key="c.reference" class="campagne">
        <header class="entete-campagne">
          <MarqueCampagne :reference="c.reference" :nom="c.nom" :identite="c.identite" niveau="h3" :taille="36" />
          <span class="pastille niveau" :class="`niveau-${c.niveau}`">{{ c.libelle_niveau }}</span>
        </header>
        <p class="points-campagne">
          <strong>{{ pluriel(c.points, 'point') }}</strong>
          <template v-if="c.prochain_niveau"> · encore {{ pluriel(c.prochain_niveau.points_manquants, 'point') }} pour « {{ c.prochain_niveau.libelle }} »</template>
          <template v-else> · vous êtes au plus haut niveau. Merci !</template>
        </p>
        <div
          class="barre" role="progressbar" :aria-valuenow="avancement(c)" aria-valuemin="0" aria-valuemax="100"
          :aria-label="c.prochain_niveau ? `Vers le niveau ${c.prochain_niveau.libelle}` : 'Niveau le plus haut atteint'"
        >
          <span class="rempli" :style="{ width: `${avancement(c)}%` }" />
        </div>
        <dl class="chiffres">
          <div><dt>Terrain</dt><dd>{{ c.presences }} présence{{ c.presences > 1 ? 's' : '' }}<template v-if="c.absences"> · {{ c.absences }} absence{{ c.absences > 1 ? 's' : '' }}</template></dd></div>
          <div><dt>Publications</dt><dd>{{ c.preuves }} sur {{ c.publications }} déclarée{{ c.preuves > 1 ? 's' : '' }}<template v-if="c.preuves_relues"> · {{ c.preuves_relues }} relue{{ c.preuves_relues > 1 ? 's' : '' }}</template></dd></div>
          <div><dt>Missions tenues</dt><dd>{{ c.fiabilite === null ? '—' : `${c.fiabilite} %` }}</dd></div>
          <div><dt>Dernière activité</dt><dd>{{ c.derniere_activite ? jourLong(c.derniere_activite) : '—' }}</dd></div>
        </dl>
        <p v-if="c.preuves_manquantes" class="aide rappel-preuve">
          {{ pluriel(c.preuves_manquantes, 'publication') }} sans preuve.
          <NuxtLink to="/benevole/digital">Envoyer mes preuves</NuxtLink>
        </p>
      </article>

      <h3 class="titre-historique">Mon historique</h3>
      <p v-if="!parcours.historique.length" class="aide">
        Pas encore de mission. Votre référent vous en confiera ; vous pouvez aussi prendre une
        publication dans <NuxtLink to="/benevole/digital">les missions digitales</NuxtLink>.
      </p>
      <ol v-else class="historique">
        <li v-for="h in historique" :key="h.id" class="ligne-historique">
          <div class="quoi">
            <strong>{{ h.titre }}</strong>
            <span class="aide">{{ jourLong(h.jour) }} · {{ h.libelle_genre }}<template v-if="parcours.campagnes.length > 1"> · {{ h.nom_campagne }}</template></span>
          </div>
          <span class="pastille" :class="`pastille-${ton(h.resultat)}`">{{ h.libelle_resultat }}</span>
          <span class="gain" :class="{ negatif: h.points < 0 }" :aria-label="`${h.points} points`">{{ signe(h.points) }}</span>
        </li>
      </ol>
      <button v-if="parcours.historique.length > COURT" type="button" class="bouton bouton-discret" @click="tout = !tout">
        {{ tout ? 'Voir moins' : `Voir tout l'historique (${parcours.historique.length})` }}
      </button>
      <p v-if="tout && parcours.historique_tronque" class="aide">Seules les 100 missions les plus récentes sont montrées.</p>
      <p class="aide regle">{{ parcours.regle }} Niveaux : {{ parcours.niveaux.map(n => `${n.libelle} dès ${n.seuil} point${n.seuil > 1 ? 's' : ''}`).join(', ') }}. Les missions annulées ne comptent pas ; tout est effacé avec les missions à la fin de la conservation.</p>
      <NuxtLink to="/benevole" class="bouton bouton-secondaire">Mes missions à venir et mon attestation</NuxtLink>
    </template>
  </div>
</template>

<style scoped>
.parcours { display: grid; gap: 12px; width: 100%; }
.parcours p { margin: 0; }
.campagne { display: grid; gap: 8px; padding: 12px; border-radius: 10px; background: var(--fond-doux); }
.entete-campagne { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.niveau { font-weight: 700; }
.niveau-pilier { background: var(--primaire); color: #fff; }
.niveau-actif { background: var(--primaire-clair); color: var(--primaire-fonce); }
.barre { height: 10px; border-radius: 5px; background: var(--bordure); overflow: hidden; }
.rempli { display: block; height: 100%; border-radius: 5px; background: var(--primaire); transition: width .3s; }
.chiffres { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 8px; margin: 0; }
.chiffres div { display: grid; gap: 2px; }
.chiffres dt { font-size: 0.82rem; color: var(--texte-doux); }
.chiffres dd { margin: 0; font-weight: 600; }
.titre-historique { margin: 8px 0 0; font-size: 1.05rem; }
.historique { list-style: none; margin: 0; padding: 0; display: grid; }
.ligne-historique { display: grid; grid-template-columns: 1fr auto auto; align-items: center; gap: 8px; padding: 8px 0; border-bottom: 1px solid var(--bordure); }
.quoi { display: grid; gap: 2px; min-width: 0; }
.quoi strong { overflow-wrap: anywhere; }
.gain { min-width: 3ch; text-align: right; font-weight: 700; color: var(--primaire-fonce); }
.gain.negatif { color: var(--danger); }
.regle { font-size: 0.85rem; }
@media (max-width: 420px) {
  .ligne-historique { grid-template-columns: 1fr auto; }
  .ligne-historique .pastille { grid-column: 1; justify-self: start; }
  .ligne-historique .gain { grid-row: 1 / span 2; grid-column: 2; }
}
</style>
