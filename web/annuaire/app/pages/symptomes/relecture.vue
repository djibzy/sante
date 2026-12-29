<script setup lang="ts">
import { AGES, CONSEILS_CORPULENCE, CORPULENCES, DANGERS, NIVEAUX, PARTIR_SI, SYMPTOMES, URGENCES, ZONES } from '~/utils/symptomes-contenu'
import type { Condition } from '~/utils/symptomes-contenu'

// Tout le contenu du guide sur une page à imprimer, pour le soignant qui le relit et le signe.
definePageMeta({ middleware: 'guide-symptomes' })
useSeoMeta({ title: 'Guide des symptômes : fiche de relecture', robots: 'noindex' })
const COURT = { urgence: 'Maintenant', jour: 'Aujourd\'hui', semaine: 'Prochains jours' }
const { nomService } = await useReferentiel()
const zones = (codes: string[]) => ZONES.filter(z => codes.includes(z.code)).map(z => z.nom).join(' ; ')
const pour = (c: Condition) => [
  c.ages && AGES.filter(a => c.ages!.includes(a.code)).map(a => a.nom.toLowerCase()).join(', '),
  c.sexe, c.enceinte && 'enceinte ou peut-être',
].filter(Boolean).join(' ; ')
</script>

<template>
  <div class="conteneur relecture">
    <h1>Guide des symptômes : fiche de relecture</h1>
    <p>Pour chaque ligne : la question est-elle claire, et le niveau est-il le bon ? Corrigez à la main, puis signez à la fin.</p>
    <p><strong>Trois niveaux.</strong> <template v-for="(n, code) in NIVEAUX" :key="code">{{ COURT[code] }} : « {{ n.titre }} ». </template></p>
    <p><strong>Règles pour tous.</strong> Avant 5 ans, à partir de 65 ans et pendant une grossesse, même possible : « aujourd'hui » au moins. Fièvre avant 3 mois : « maintenant ». Douleur ou gêne très forte : « aujourd'hui » au moins, ou « maintenant » si la fiche le dit. Avant 12 ans, on cherche un centre pour enfants ; pendant une grossesse, une maternité.</p>
    <p><strong>Corpulence.</strong> La personne choisit le corps le plus proche du sien : {{ CORPULENCES.map(c => c.aide ? `${c.nom} (${c.aide})` : c.nom).join(' ; ') }}. Très maigre : « aujourd'hui » au moins ; avant 3 mois, « maintenant » ; de 3 mois à 11 ans, « maintenant » dès qu'un signe est coché, que la gêne est très forte, ou pour les symptômes marqués « enfant très maigre ». Obésité : « aujourd'hui » pour les symptômes marqués « obésité ». Elle figure aussi dans « À dire au soignant ».</p>
    <div v-for="x in ['femme', 'homme']" :key="x" class="planche">
      <figure v-for="c in CORPULENCES" :key="c.code"><img :src="`/corps/${x}${c.code === 'moyenne' ? '' : `-${c.code}`}.webp`" alt="" width="600" height="1200"><figcaption>{{ c.nom }}</figcaption></figure>
    </div>
    <ul><li v-for="(c, code) in CONSEILS_CORPULENCE" :key="code">☐ {{ CORPULENCES.find(x => x.code === code)?.nom }}, à partir de 12 ans : « {{ c?.adulte }} » Avant 12 ans : « {{ c?.enfant }} »</li></ul>
    <p><strong>Sources sur le poids.</strong> OMS, aide-mémoire « Malnutrition » (maigreur, retard de croissance, carences, surpoids et obésité). Protocole national de prise en charge de la malnutrition aiguë, Mali, 2017 : bande du bras rouge sous 115 mm, jaune de 115 à 125 mm, de 6 à 59 mois. MSF, « Malnutrition aiguë sévère » : pieds gonflés des deux côtés, cheveux et peau. Les niveaux d'urgence ci-dessous sont proposés, pas repris de ces textes.</p>
    <p><strong>Numéros affichés.</strong> {{ URGENCES.map(u => `${u.nom} ${u.numero}`).join(' ; ') }}. À appeler pour vérifier.</p>

    <h2>Signes de danger, demandés en premier</h2>
    <ul><li v-for="d in DANGERS" :key="d.texte">☐ {{ d.texte }}<em v-if="pour(d)"> ({{ pour(d) }})</em></li></ul>
    <h2>« Partez aux urgences si », sous chaque réponse non urgente</h2>
    <ul><li v-for="p in PARTIR_SI" :key="p">☐ {{ p }}</li></ul>

    <h2>Les {{ SYMPTOMES.length }} symptômes</h2>
    <article v-for="s in SYMPTOMES" :key="s.code">
      <h3>☐ {{ s.nom }}</h3>
      <p>
        {{ zones(s.zones) }}.<em v-if="pour(s)"> Seulement : {{ pour(s) }}.</em>
        Au départ : <strong>{{ COURT[s.base] }}</strong>.
        <template v-if="s.fort">Très fort : <strong>{{ COURT[s.fort] }}</strong>. </template>
        <template v-if="s.siEnceinte">Enceinte : <strong>{{ COURT[s.siEnceinte] }}</strong>. </template>
        <template v-if="s.siObese">Obésité : <strong>{{ COURT[s.siObese] }}</strong>. </template>
        <template v-if="s.siEnfantMaigre">Enfant très maigre : <strong>{{ COURT[s.siEnfantMaigre] }}</strong>. </template>
        Soin : {{ nomService(s.service) }}.
      </p>
      <ul v-if="s.signes.length"><li v-for="x in s.signes" :key="x.texte">{{ x.texte }}<em v-if="pour(x)"> ({{ pour(x) }})</em> : <strong>{{ COURT[x.niveau] }}</strong></li></ul>
      <p v-if="s.conseil">Conseil : « {{ s.conseil }} »</p>
    </article>

    <h2>Signature</h2>
    <p class="signature">Nom et métier : ………………………………………………… Date : ……………… Signature :</p>
  </div>
</template>

<style scoped>
.relecture { max-width: 820px; padding-block: 24px 56px; }
h1 { font-size: 1.8rem; }
h2 { margin-top: 28px; font-size: 1.35rem; }
h3 { margin: 0; font-size: 1.08rem; }
article { padding: 12px 0; border-top: 1px solid var(--bordure); break-inside: avoid; }
article p, article ul { margin: 4px 0 0; }
.planche { display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; max-width: 560px; margin-bottom: 12px; break-inside: avoid; }
figure { margin: 0; text-align: center; font-size: .85rem; }
figure img { width: 100%; height: auto; }
.signature { margin-block: 24px 60px; }
</style>
