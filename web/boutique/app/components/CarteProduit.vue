<script setup lang="ts">
import type { ProduitResume } from '~/types/catalogue'

const props = defineProps<{ produit: ProduitResume }>()
const adresse = useAdresseImage()
const { ouvrir: ouvrirAjout } = useAjoutRapide()
const photoAbsente = ref(false) // hors ligne, photo pas encore vue : le pictogramme la remplace
const remise = computed(() => {
  const { prix_public: prix, prix_avant_promo: avant } = props.produit
  return prix && avant ? Math.round((1 - prix / avant) * 100) : null
})
const forme = computed(() => formeArticle(props.produit.rayon_slug, props.produit.slug))
const teinte = computed(() => props.produit.couleurs.find(c => c.hex)?.hex ?? TEINTES_OBJETS[forme.value ?? ''] ?? null)
const delai = computed(() => {
  const p = props.produit
  if (!p.vendable_en_ligne) return 'Par notre pharmacien partenaire'
  if (p.prix_sur_demande) return `Personnalisé pour vous en ${p.delai_jours} jours environ`
  if (p.fabrique_sur_commande) return p.personnalisable ? `${seGrave(p.rayon_slug, p.slug) ? 'Gravé' : 'Brodé'} pour vous en ${p.delai_jours} jours` : `Fabriqué en ${p.delai_jours} jours`
  return `En stock, ou sous ${p.delai_jours} jours`
})
</script>

<template>
  <article class="carte-produit">
  <NuxtLink :to="`/produits/${produit.slug}`" class="lien">
    <div class="visuel">
      <img v-if="produit.image && !photoAbsente" :src="adresse(produit.image.url)" :alt="produit.image.texte_alternatif" loading="lazy" @error="photoAbsente = true">
      <VisuelArticle
        v-else-if="forme && teinte" :forme="forme" :hex="teinte"
        :couleur="produit.couleurs.find(c => c.hex === teinte)?.nom" :genre="produit.genre" :brode="produit.personnalisable" fond
      />
      <ChartePictogramme v-else :type="produit.rayon_slug" :taille="96" :teinte="produit.couleurs[0]?.hex" />
      <span class="badges">
        <span v-if="produit.est_essai" class="badge badge-essai" title="Visible par vous seul, en mode aperçu">Essai</span>
        <span v-if="produit.a_publier" class="badge badge-essai" title="Visible par vous seul, en mode aperçu">À publier</span>
        <span v-if="produit.est_nouveau" class="badge">Nouveau</span>
        <span v-if="remise" class="badge badge-promo">−{{ remise }} %</span>
      </span>
    </div>
    <div class="texte">
      <PastillesCouleurs :couleurs="produit.couleurs" />
      <h3>{{ produit.nom }}</h3>
      <p v-if="produit.nombre_avis && produit.note_moyenne" class="note">
        <NoteEtoiles :note="produit.note_moyenne" :taille="14" />
        <span>({{ produit.nombre_avis }}<span class="visuellement-cache"> avis</span>)</span>
      </p>
      <p class="prix">
        <ChartePrix :montant="produit.prix_public" :sur-demande="produit.prix_sur_demande ? PRIX_A_DONNER : undefined" />
        <s v-if="produit.prix_avant_promo" class="barre">{{ formaterFcfa(produit.prix_avant_promo) }}</s>
      </p>
      <p class="delai">{{ delai }}</p>
    </div>
  </NuxtLink>
  <BoutonFavori :slug="produit.slug" :nom="produit.nom" class="bouton-favori" />
  <button
    v-if="produit.vendable_en_ligne && produit.prix_public !== null" type="button" class="ajout-rapide"
    :aria-label="`Ajout rapide : ${produit.nom}`" @click="ouvrirAjout(produit)"
  >
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 8h14l-1.2 12H6.2zM9 8V6a3 3 0 0 1 6 0v2M12 11v6M9 14h6" /></svg>
    Ajouter
  </button>
  </article>
</template>

<style scoped>
.carte-produit { position: relative; display: flex; flex-direction: column; }
.lien { flex: 1; display: flex; flex-direction: column; color: inherit; text-decoration: none; }
.bouton-favori { position: absolute; top: 10px; right: 10px; }
/* Ajout rapide : sous le prix, à portée de pouce, sans ouvrir la fiche. */
.ajout-rapide {
  margin-top: 8px; width: 100%; min-height: 40px; display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  border: 1.5px solid var(--primaire); border-radius: 999px; background: var(--surface); color: var(--primaire);
  font: inherit; font-weight: 700; font-size: 0.92rem; cursor: pointer;
}
.ajout-rapide:hover { background: var(--primaire); color: #fff; }
.ajout-rapide svg { fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.visuel {
  position: relative; display: grid; place-items: center; aspect-ratio: 4 / 5; border-radius: var(--rayon);
  background: var(--fond-doux); overflow: hidden;
}
.carte-produit:hover .visuel { box-shadow: inset 0 0 0 2px var(--primaire); }
.visuel img { width: 100%; height: 100%; object-fit: cover; }
.badges { position: absolute; top: 10px; left: 10px; display: flex; gap: 6px; }
.badge { padding: 3px 9px; border-radius: 999px; background: var(--primaire); color: #fff; font-size: 0.76rem; font-weight: 750; }
.badge-promo { background: var(--accent); color: var(--texte); }
.badge-essai { background: #5b2a86; color: #fff; }
.texte { padding: 10px 2px 0; display: grid; gap: 4px; }
h3 { font-size: 1rem; font-weight: 650; margin: 0; line-height: 1.3; }
@media (max-width: 560px) { h3 { font-size: 0.93rem; } }
.prix { margin: 0; display: flex; align-items: baseline; gap: 8px; font-weight: 750; }
/* Plus précis que la règle propre au composant enfant : ne dépend pas de l'ordre des styles. */
.prix .prix { font-weight: inherit; }
/* Une phrase à la place du prix : elle passe à la ligne. */
.prix :deep(.prix) { white-space: normal; }
.barre { color: var(--texte-doux); font-weight: 400; font-size: 0.9rem; }
.delai { margin: 0; color: var(--texte-doux); font-size: 0.85rem; }
.note { margin: 0; display: flex; align-items: center; gap: 6px; color: var(--texte-doux); font-size: 0.85rem; }
</style>
