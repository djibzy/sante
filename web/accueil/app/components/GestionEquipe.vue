<script setup lang="ts">
// Personne par personne : ce qu'elle met en ligne seule. Tout le reste attend l'accord.
import type { Personne } from '../composables/useGestion'

const { espace, equipe, autoriser } = useGestion()
const { attente, erreur, agir } = useAction()

// Les rôles qui mettent en ligne, outil par outil : une relectrice, par exemple, ne publie rien.
const PUBLIENT = ['annuaire:admin', 'annuaire:verificateur', 'professionnels:admin', 'formation:admin', 'campagnes:direction']
/** Les droits qui ont un sens pour elle, ou déjà donnés. */
const genresDe = (p: Personne) => (espace.value?.genres ?? []).filter(g =>
  p.publications.includes(g.code) || p.roles.some(r => PUBLIENT.includes(r) && r.split(':')[0] === g.code.split(':')[0]))
const reglables = computed(() => equipe.value.filter(p => !p.direction && genresDe(p).length))
const dirigeants = computed(() => equipe.value.filter(p => p.direction))
const autres = computed(() => equipe.value.filter(p => !p.direction && !genresDe(p).length))
const basculer = (p: Personne, code: string, donne: boolean) =>
  agir(() => autoriser(p.compte_id, donne ? [...p.publications, code] : p.publications.filter(c => c !== code)))
</script>

<template>
  <section class="equipe" aria-labelledby="titre-equipe">
    <h2 id="titre-equipe">Mon équipe</h2>
    <p>Case cochée : la personne met en ligne sans vous. Case vide : son travail attend votre accord. Un changement s'applique en un quart d'heure au plus.</p>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <fieldset v-for="p in reglables" :key="p.compte_id" class="carte personne" :disabled="attente">
      <legend class="visuellement-cache">{{ p.nom }}</legend>
      <div class="qui" aria-hidden="true"><strong>{{ p.nom }}</strong><span v-if="p.telephone" class="aide">{{ formaterTelephone(p.telephone) }}</span></div>
      <div class="droits">
        <label v-for="g in genresDe(p)" :key="g.code">
          <input type="checkbox" :checked="p.publications.includes(g.code)" @change="basculer(p, g.code, ($event.target as HTMLInputElement).checked)">
          <span>{{ g.nom }} <small>{{ p.publications.includes(g.code) ? 'publie seul' : 'attend mon accord' }}</small></span>
        </label>
      </div>
    </fieldset>
    <p v-if="dirigeants.length"><strong>Direction</strong>, approuve et met tout en ligne : {{ dirigeants.map(p => p.nom).join(', ') }}.</p>
    <p v-if="autres.length"><strong>Sans réglage ici</strong>, leur travail ne passe pas encore par votre accord : {{ autres.map(p => p.nom).join(', ') }}.</p>
  </section>
</template>

<style scoped>
.equipe { display: grid; gap: 14px; }
.personne { display: grid; gap: 8px 24px; margin: 0; padding: 14px 20px; background: #fff; }
@media (min-width: 700px) { .personne { grid-template-columns: 240px 1fr; align-items: center; } }
.qui strong, .qui span { display: block; }
.droits { display: grid; }
.droits label { display: flex; align-items: center; gap: 12px; min-height: 48px; cursor: pointer; }
.droits input { flex: none; width: 24px; height: 24px; accent-color: var(--primaire); }
.droits small { display: block; color: var(--texte-doux); }
.alerte { margin: 0; }
</style>
