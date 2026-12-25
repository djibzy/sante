<script setup lang="ts">
// L'ouverture de la page : trois portes pendues au fil à linge, chacune mène à sa partie de la page.
// « Bientôt » : le magazine n'existe pas encore ; l'annuaire ouvre sa porte de lui-même, quand il a
// assez de centres dans chaque commune.
const { annuaire, formation, inscrireCentre } = useEspaces()
const annuaireOuvert = useAnnuaireOuvert()
const portes = computed(() => [
  { cle: 'soin', nom: 'Trouver un soin', texte: 'Un centre de santé près de chez vous, vérifié par notre équipe.', bientot: !annuaireOuvert.value, action: annuaireOuvert.value ? 'Chercher un centre' : 'Inscrire mon centre', lien: annuaireOuvert.value ? annuaire() : inscrireCentre, porte: annuaireOuvert.value ? 'soin' : 'inscrire-centre' },
  { cle: 'former', nom: 'Se former', texte: 'Exercices corrigés, quiz et examens blancs pour les étudiants en santé.', bientot: false, action: 'Commencer à réviser', lien: formation(), porte: 'former' },
  { cle: 'informer', nom: 'S\'informer', texte: 'Reportages et vidéos sur la santé, au Mali.', bientot: true, action: 'Voir nos affiches', lien: '#informer', porte: 'informer' },
])
const BORDS = [{ cote: 'gauche', hex: '#e58fa5' }, { cote: 'droite', hex: '#1f4fa8' }]
</script>

<template>
  <div class="scene">
    <svg class="corde" viewBox="0 0 1280 120" preserveAspectRatio="none" aria-hidden="true">
      <path d="M0 14Q640 88 1280 14" stroke="#e8b95a" />
      <path d="M0 14Q640 88 1280 14" stroke="#8a5c0c" stroke-dasharray="3 9" />
    </svg>
    <svg v-for="b in BORDS" :key="b.cote" :class="['bord', b.cote]" viewBox="8 4 88 118" aria-hidden="true">
      <path :d="CONTOURS.tunique" transform="translate(7 8)" fill="#0e5633" />
      <TenueDessinee forme="tunique" :hex="b.hex" />
      <path d="M35 7h5v17h-4ZM60 7h5l-1 17h-4Z" fill="#e9cf9c" />
    </svg>
    <ul class="portes">
      <li v-for="p in portes" :key="p.cle" :class="['porte', p.cle]">
        <span class="pince" /><span class="pince" />
        <div class="image">
          <CentreDessine v-if="p.cle === 'soin'" />
          <svg v-else-if="p.cle === 'former'" viewBox="0 0 200 130" aria-hidden="true">
            <g transform="translate(-6 -10) scale(1.22)"><TenueDessinee forme="blouse" hex="#ffffff" prenom="Aminata" /></g>
            <g transform="rotate(5 140 74)" fill="none" stroke-linecap="round" stroke-linejoin="round">
              <path d="M109 24H185V120H109Z" fill="#b86f00" />
              <path d="M104 18H180V114H104Z" fill="#fff" />
              <text x="142" y="35" text-anchor="middle" font-size="12" class="titre-quiz">Quiz</text>
              <path d="M128 52H170M128 73H164M128 94H170" stroke="#a89c8c" stroke-width="2.6" />
              <path d="M112 47H122V57H112ZM112 68H122V78H112ZM112 89H122V99H112Z" stroke="#1d1a17" stroke-width="1.4" />
              <path d="M113 72L117 76L125 65M113 51L117 55L125 44" stroke="#177a4a" stroke-width="2.6" />
            </g>
          </svg>
          <svg v-else viewBox="0 0 200 130" aria-hidden="true">
            <image href="/campagnes/virus.webp" x="18" y="8" width="93" height="116" transform="rotate(-6 64 66)" />
            <rect x="107" y="3" width="66" height="124" rx="11" fill="#1d1a17" />
            <rect x="112" y="11" width="56" height="108" rx="5" fill="#e8b95a" />
            <path d="M112 86L131 67L146 84L156 73L168 88V114Q168 119 163 119H117Q112 119 112 114Z" fill="#8f5424" />
            <circle cx="140" cy="62" r="15" fill="#fff" /><path d="M135.5 54L148 62L135.5 70Z" fill="#c21b33" />
          </svg>
        </div>
        <h2>{{ p.nom }}</h2>
        <p>{{ p.texte }}</p>
        <p class="suite"><strong v-if="p.bientot">Bientôt</strong> <a :href="p.lien" :data-porte="p.porte">{{ p.action }}</a></p>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.scene { position: relative; }
.corde { position: absolute; left: 0; top: 0; width: 100%; height: 70px; }
.corde path { fill: none; stroke-width: 4; vector-effect: non-scaling-stroke; }
.bord { display: none; position: absolute; top: 0; width: 218px; overflow: visible; }
.gauche { left: -104px; }
.droite { right: -104px; }
.portes { position: relative; display: grid; gap: 20px; margin: 0; padding: 44px 18px 40px; list-style: none; }
.porte {
  position: relative; display: grid; grid-template-columns: minmax(0, 1fr) 104px; column-gap: 12px;
  padding: 22px 20px 16px; box-shadow: 8px 9px 0 var(--vert-nuit); color: var(--banco);
}
.porte::after { content: ''; position: absolute; inset: 9px; border: 2px dashed currentColor; opacity: 0.32; pointer-events: none; }
.porte > :not(.image, .pince) { grid-column: 1; }
.image { grid-column: 2; grid-row: 1 / span 3; align-self: center; height: 112px; }
.image svg { display: block; width: 100%; height: 100%; }
.titre-quiz { font-family: var(--police-titres); font-weight: 600; fill: var(--banco); }
.soin { background: var(--coton); }
.former { background: var(--orange-bibou); }
.informer { background: #c21b33; color: #fff; }
.pince { position: absolute; z-index: 1; top: -25px; left: 16%; width: 13px; height: 36px; border-radius: 2px; background: linear-gradient(#6b4a14, #6b4a14) 0 17px / 100% 2px no-repeat, linear-gradient(90deg, #e9cf9c 62%, #c49a52 62%); }
.pince + .pince { left: auto; right: 16%; }
h2 { font-size: clamp(1.5rem, 2.3vw, 1.85rem); line-height: 1.1; }
p { margin: 8px 0 4px; line-height: 1.45; }
.suite { display: flex; flex-wrap: wrap; align-items: center; gap: 0 12px; margin: 0; font-weight: 700; }
.suite a { display: inline-flex; align-items: center; min-height: 44px; color: inherit; text-underline-offset: 4px; }
.sur-fonce .porte a:focus-visible { outline-color: currentColor; }

@media (min-width: 821px) {
  .corde { height: 120px; }
  .portes { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 20px; align-items: start; max-width: 1440px; margin: 0 auto; padding: 64px 40px; }
  .porte { display: flex; flex-direction: column; min-height: 392px; padding: 26px 24px 20px; box-shadow: 16px 18px 0 var(--vert-nuit); }
  .soin, .informer { margin-top: -16px; }
  .soin { transform: rotate(-1deg); }
  .informer { transform: rotate(1deg); }
  .image { align-self: stretch; height: 168px; margin-bottom: 16px; }
  .suite { margin-top: auto; }
  .pince { top: -26px; height: 42px; }
}
@media (min-width: 1100px) {
  .portes { gap: 30px; padding-inline: 118px; }
  .bord { display: block; }
}
</style>
