<script setup lang="ts">
import type { ProduitDetail, ProduitResume } from '~/types/catalogue'
import type { Coffret } from '~/utils/cadeaux'

// Un coffret prêt à offrir : ses articles vont ensemble au panier, et la commande devient un
// cadeau. Un seul nom à écrire, pour la broderie du calot et la gravure du badge.
const props = defineProps<{ coffret: Coffret, produits: ProduitResume[] }>()
const { appeler } = useApiBoutique()
const { requete } = useApercu()
const { ajouter } = usePanier()
const { cadeau } = useCadeau()
const { ouvrir } = useTiroirPanier()

const prix = computed(() => props.produits.reduce((total, p) => total + (p.prix_public ?? 0), 0))
const aNommer = computed(() => props.produits.some(p => p.personnalisable))
const aColorer = computed(() => props.produits.filter(p => p.couleurs.length > 1))
const ouvert = ref(false)
const nom = ref('')
const couleurs = reactive<Record<string, string>>({})
const couleurDe = (p: ProduitResume) => couleurs[p.slug] ?? p.couleurs[0]?.nom ?? null
const objets = computed(() => props.produits.map((p) => {
  const c = p.couleurs.find(x => x.nom === couleurDe(p))
  return { forme: formeDe(p)!, hex: c?.hex ?? teinteDe(p), couleur: c?.nom }
}))
const envoi = ref(false)
const erreur = ref('')
const champ = ref<HTMLInputElement | null>(null)

async function preparer() {
  if (!ouvert.value && (aNommer.value || aColorer.value.length)) {
    ouvert.value = true
    nom.value ||= cadeau.value.destinataire
    await nextTick()
    champ.value?.focus()
    return
  }
  envoi.value = true
  erreur.value = ''
  try {
    // Les fiches donnent les variantes : tout est lu avant le premier ajout, jamais un demi-coffret.
    const fiches = await Promise.all(props.produits.map(p => appeler<ProduitDetail>(`/api/v1/produits/${p.slug}`, { query: requete.value })))
    const lignes = fiches.map((f, i) => {
      const voulue = couleurDe(props.produits[i]!)
      const variante = f.variantes.find(v => v.couleur === voulue) ?? f.variantes[0] ?? null
      return {
        produit_id: f.id, variante_id: variante?.id ?? null, quantite: 1,
        personnalisation: f.personnalisable ? imprimable(nom.value).trim() || null : null,
        couleur: variante?.couleur ?? null, couleur_hex: variante?.couleur_hex ?? null,
        slug: f.slug, nom: f.nom, variante: variante?.libelle ?? null, rayon_slug: f.rayon_slug,
        prix_indicatif: variante?.prix ?? f.prix_public,
      }
    })
    lignes.forEach(ajouter)
    cadeau.value.actif = true
    cadeau.value.destinataire ||= nom.value.trim()
    ouvert.value = false
    ouvrir({ slug: lignes[0]!.slug, nom: props.coffret.nom, variante: lignes.map(l => l.nom).join(', '), quantite: 1 })
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <article class="coffret" :class="`teinte-${coffret.teinte}`">
    <BoiteCadeau :objets="objets" class="dessin" />
    <div class="corps">
      <h3>{{ coffret.nom }}</h3>
      <p>{{ coffret.texte }}</p>
      <p class="prix-coffret">{{ formaterFcfa(prix) }}</p>
      <form @submit.prevent="preparer">
        <div v-if="ouvert" class="reglages">
          <div v-if="aNommer" class="champ">
            <label :for="`nom-${coffret.cle}`">Le nom à broder ou à graver (facultatif)</label>
            <input :id="`nom-${coffret.cle}`" ref="champ" v-model="nom" :maxlength="SIGNES_PAR_LIGNE" autocomplete="off" placeholder="Awa Sidibé">
          </div>
          <div v-for="p in aColorer" :key="p.slug" class="champ">
            <label :for="`couleur-${coffret.cle}-${p.slug}`">{{ p.nom }}</label>
            <select :id="`couleur-${coffret.cle}-${p.slug}`" :value="couleurDe(p)" @change="couleurs[p.slug] = ($event.target as HTMLSelectElement).value">
              <option v-for="c in p.couleurs" :key="c.nom">{{ c.nom }}</option>
            </select>
          </div>
        </div>
        <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
        <button type="submit" class="bouton bouton-large" :disabled="envoi" :aria-label="`${ouvert ? 'Mettre au panier' : 'Offrir'} : ${coffret.nom}`">
          {{ envoi ? 'Préparation…' : ouvert ? 'Mettre au panier' : 'Offrir ce coffret' }}
        </button>
      </form>
    </div>
  </article>
</template>

<style scoped>
.coffret { display: flex; flex-direction: column; border-radius: 26px; overflow: hidden; background: var(--fond-teinte); }
.coffret .dessin { padding: 22px 18px 0; }
.corps { flex: 1; display: flex; flex-direction: column; gap: 6px; padding: 16px 18px 18px; }
.corps h3 { margin: 0; font-size: 1.3rem; }
.corps p { margin: 0; }
.corps .prix-coffret { margin: 4px 0 8px; font-size: 1.15rem; font-weight: 800; }
form { margin-top: auto; display: grid; gap: 10px; }
.reglages { display: grid; gap: 8px; }
.reglages .champ { margin: 0; }
</style>
