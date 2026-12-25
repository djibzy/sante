<script setup lang="ts">
import type { Forme } from '~/utils/vetements'

const { boutique, parlerCampagne, prestations } = useEspaces()
const METIERS: { nom: string, slug: string, forme: Forme, hex: string }[] = [
  { nom: 'Infirmier', slug: 'infirmier', forme: 'tunique', hex: '#1f4fa8' },
  { nom: 'Sage-femme', slug: 'sage-femme', forme: 'tunique', hex: '#e58fa5' },
  { nom: 'Médecin', slug: 'medecin', forme: 'blouse', hex: '#ffffff' },
  { nom: 'Pharmacie', slug: 'pharmacie', forme: 'blouse', hex: '#9fd8c8' },
  { nom: 'Laboratoire', slug: 'laboratoire', forme: 'blouse', hex: '#9fc9ea' },
  { nom: 'Aide-soignant', slug: 'aide-soignant', forme: 'tunique', hex: '#2e8b6e' },
]
const fondMetier = (hex: string) => (hex === '#ffffff' ? '#dcd9fa' : meler(hex, '#ffffff', 0.76))
</script>

<template>
  <section id="services" class="bande" aria-labelledby="titre-services">
    <div class="conteneur">
      <h2 id="titre-services">Les services de Yasal Santé</h2>
      <p class="intro">Leurs ventes font vivre l'annuaire et le magazine, qui restent gratuits pour vous.</p>

      <div class="bibou sur-fonce">
        <div class="deux">
          <div>
            <img src="/marque/bibou-blanc.png" alt="Bibou" width="150" height="58">
            <h3>Votre tenue médicale, brodée à votre nom</h3>
          </div>
          <div>
            <p>Choisissez votre métier, Bibou vous montre les tenues faites pour vous.</p>
            <a :href="boutique()" class="bouton bouton-orange" data-porte="bibou">Entrer dans la boutique</a>
          </div>
        </div>
        <ul>
          <li v-for="m in METIERS" :key="m.slug">
            <a :href="boutique(`/metiers/${m.slug}`)" data-porte="bibou">
              <span class="tuile" :style="{ background: fondMetier(m.hex) }"><svg viewBox="8 8 84 112" aria-hidden="true"><TenueDessinee :forme="m.forme" :hex="m.hex" /></svg></span>
              {{ m.nom }}
            </a>
          </li>
        </ul>
      </div>

      <div class="autres">
        <div class="service campagnes">
          <svg viewBox="0 0 300 150" aria-hidden="true">
            <g transform="translate(30 -20) scale(1.42)"><TenueDessinee forme="tunique" hex="#c21b33" /></g>
            <image href="/campagnes/virus.webp" x="172" y="14" width="102" height="127" transform="rotate(5 223 77)" />
          </svg>
          <h3>Campagnes de sensibilisation</h3>
          <p>Pour les ONG et les associations : les messages, les bénévoles et le bilan, au même endroit.</p>
          <a :href="parlerCampagne" class="bouton bouton-rouge" data-porte="campagnes">Parler de ma campagne</a>
        </div>
        <div class="service linge">
          <svg viewBox="0 0 300 150" aria-hidden="true">
            <path d="M40 118H260V132H40Z" fill="#8f5424" /><path d="M62 96H238V118H62Z" fill="#fff" /><path d="M70 74H230V96H70Z" fill="#1aa6a6" />
            <path d="M66 52H234V74H66Z" fill="#e58fa5" /><path d="M74 30H226V52H74Z" fill="#1f4fa8" />
            <path d="M62 107H238M70 85H230M66 63H234M74 41H226" stroke="#0b0a1f" stroke-opacity=".25" stroke-width="1.5" />
            <path d="M200 22H222V46H200Z" fill="#f89800" /><path d="M205 30H217M205 37H214" stroke="#1d1a17" stroke-width="1.8" />
          </svg>
          <h3>Linge et studio</h3>
          <p>Pour les cliniques et les cabinets : le linge collecté et rendu compté, le logo et les affiches.</p>
          <a :href="prestations()" class="bouton" data-porte="prestations">Voir les prestations</a>
        </div>
      </div>
      <!-- Le marché attend ses vendeurs, Professionnels l'avis du juriste (D63). -->
      <p class="bientot"><strong>Bientôt aussi :</strong> le marché des boutiques santé, et l'espace des professionnels au diplôme vérifié.</p>
    </div>
  </section>
</template>

<style scoped>
.intro { max-width: 60ch; margin: 12px 0 32px; color: var(--texte-doux); font-size: 1.12rem; }
h3 { margin: 0; line-height: 1.12; }
.bibou { padding: clamp(24px, 3.5vw, 48px); background: var(--bleu-bibou); color: #fff; }
.bibou .deux { align-items: end; margin-bottom: 28px; }
.bibou img { width: 150px; height: auto; margin-bottom: 18px; }
.bibou h3 { font-size: clamp(1.7rem, 3vw, 2.4rem); }
.bibou p { margin-bottom: 18px; font-size: 1.12rem; }
ul { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px; margin: 0; padding: 0; list-style: none; }
li a { display: block; color: inherit; font-weight: 700; text-align: center; text-decoration: none; }
li a:hover { text-decoration: underline; }
.tuile { display: block; height: clamp(120px, 13vw, 166px); margin-bottom: 10px; padding: 12px 8px; border-radius: 4px; }
.tuile svg { width: 100%; height: 100%; }
.autres { display: grid; gap: 28px; margin: 28px 0; }
.service { display: flex; flex-direction: column; align-items: flex-start; padding: clamp(24px, 3vw, 40px); }
.service svg { width: 100%; height: 190px; margin-bottom: 22px; }
.service h3 { font-size: 1.75rem; }
.service p { margin: 10px 0 20px; color: var(--texte-doux); }
.service .bouton { margin-top: auto; }
.campagnes { background: var(--sable); }
.linge { background: #e4f2ea; }
.bientot { color: var(--texte-doux); }
.bientot strong { color: var(--texte); }
@media (min-width: 821px) {
  ul { grid-template-columns: repeat(6, minmax(0, 1fr)); }
  .autres { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 380px) { ul { gap: 12px; } li a { font-size: 0.9rem; } }
</style>
