<script setup lang="ts">
import type { BoutiqueEquipe, ProduitEquipe } from '~/types/marche'

// L'équipe du marché : ouvrir et vérifier les boutiques, relire les produits, suivre l'activité, Bibou.
useSeoMeta({ title: 'Équipe', robots: 'noindex' })
const { appeler } = useApiMarche()
const boutiques = ref<BoutiqueEquipe[]>([])
const produits = ref<ProduitEquipe[]>([])
const verifiees = reactive<Record<string, boolean>>({})
const motifs = reactive<Record<string, string>>({})
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  [boutiques.value, produits.value] = await Promise.all([
    appeler<BoutiqueEquipe[]>('/api/v1/equipe/boutiques'),
    appeler<ProduitEquipe[]>('/api/v1/equipe/produits'),
  ])
  for (const b of boutiques.value) verifiees[b.id] = b.est_verifiee
})
const decider = (b: BoutiqueEquipe, statut: 'ouverte' | 'suspendue' | 'refusee') => agir(async () => {
  await appeler(`/api/v1/equipe/boutiques/${b.id}/decision`, {
    method: 'POST', body: { statut, est_verifiee: verifiees[b.id] ?? false, motif: motifs[b.id] ?? '' },
  })
  motifs[b.id] = ''
  return `${b.nom} : ${ETATS[statut]!.toLowerCase()}.`
})
const onglet = ref<'boutiques' | 'produits' | 'activite'>('boutiques')
const aRelire = (p: ProduitEquipe) => !p.est_relu && !p.motif_retrait && !!p.photo
const signalements = (p: ProduitEquipe) => Object.entries(p.signalements)
const aVoir = computed(() => produits.value.filter(p => aRelire(p) || signalements(p).length).length)
const aVerifier = computed(() => boutiques.value.filter(b => b.statut === 'en_attente').length)
const accepter = (p: ProduitEquipe) => agir(async () => {
  await appeler(`/api/v1/equipe/produits/${p.id}/relecture`, { method: 'POST' })
  return p.est_relu ? `${p.nom} : signalement traité, il reste en vente.` : `${p.nom} peut se vendre.`
})
const retirer = (p: ProduitEquipe) => agir(async () => {
  const motif = p.motif_retrait ? '' : (motifs[p.id] ?? '').trim()
  if (!p.motif_retrait && !motif) throw refus('Dites au vendeur pourquoi vous retirez ce produit.')
  await appeler(`/api/v1/equipe/produits/${p.id}/retrait`, { method: 'POST', body: { motif } })
  motifs[p.id] = ''
  return motif ? `${p.nom} est retiré.` : `${p.nom} est remis en vente.`
})
const relireBibou = () => agir(async () => {
  const bilan = await appeler<{ en_vente: number, ecartes: number }>('/api/v1/equipe/bibou', { method: 'POST' })
  return `Bibou : ${bilan.en_vente} articles repris, ${bilan.ecartes} laissés de côté (faits à la commande).`
})
const ETATS: Record<string, string> = { en_attente: 'À vérifier', ouverte: 'Ouverte', suspendue: 'Suspendue', refusee: 'Refusée', fermee: 'Fermée' }
</script>

<template>
  <AccesCompte titre="Équipe" equipe @pret="ouvrir">
    <div class="titre-section">
      <h1>Équipe</h1>
      <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="relireBibou">Relire le catalogue de Bibou</button>
    </div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <p v-if="!charge && !erreur" class="aide" role="status">Chargement…</p>
    <div class="choix onglets" role="group" aria-label="Rubriques">
      <button type="button" :aria-pressed="onglet === 'boutiques'" @click="onglet = 'boutiques'">Boutiques<template v-if="aVerifier"> ({{ aVerifier }})</template></button>
      <button type="button" :aria-pressed="onglet === 'produits'" @click="onglet = 'produits'">Produits<template v-if="aVoir"> ({{ aVoir }})</template></button>
      <button type="button" :aria-pressed="onglet === 'activite'" @click="onglet = 'activite'">Commandes et activité</button>
    </div>
    <ActiviteMarche v-if="onglet === 'activite'" />
    <template v-else-if="charge && onglet === 'boutiques'">
      <h2>Boutiques</h2>
      <p v-if="!boutiques.length" class="aide">Aucune demande pour le moment.</p>
      <ul class="liste-nue cartes">
        <li v-for="b in boutiques" :key="b.id" class="carte bloc">
          <h3>{{ b.nom }} <span class="pastille" :class="b.statut === 'ouverte' ? 'pastille-succes' : b.statut === 'en_attente' ? 'pastille-accent' : 'pastille-attente'">{{ ETATS[b.statut] }}</span></h3>
          <p>
            {{ TYPES_BOUTIQUE[b.type] }}, {{ b.quartier }}<br>
            {{ b.telephone ? formaterTelephone(b.telephone) : 'Pas encore de numéro' }}, {{ pluriel(b.nombre_produits, 'produit') }}
            <template v-if="b.livre"><br>Livraison {{ fraisLivraison(b) }}{{ b.delai_livraison ? `, en ${b.delai_livraison}` : '' }}</template>
            <template v-if="b.motif"><br>Motif : {{ b.motif }}</template>
          </p>
          <template v-if="b.statut !== 'fermee'">
            <p><NuxtLink :to="`/vendeur?boutique=${b.id}`">Ouvrir son espace vendeur</NuxtLink></p>
            <ControleBoutique :boutique="b" @enregistre="ouvrir" />
            <label class="case"><input v-model="verifiees[b.id]" type="checkbox"><span>Boutique vérifiée : papiers et adresse contrôlés</span></label>
            <div class="champ">
              <label :for="`m-${b.id}`">Motif, pour suspendre ou refuser</label>
              <input :id="`m-${b.id}`" v-model="motifs[b.id]" maxlength="300">
            </div>
            <div class="boutons">
              <button type="button" class="bouton" :disabled="envoi" @click="decider(b, 'ouverte')">{{ b.statut === 'ouverte' ? 'Enregistrer' : 'Ouvrir' }}</button>
              <button v-if="b.statut === 'ouverte'" type="button" class="bouton bouton-discret danger" :disabled="envoi" @click="decider(b, 'suspendue')">Suspendre</button>
              <button v-if="b.statut === 'en_attente'" type="button" class="bouton bouton-discret danger" :disabled="envoi" @click="decider(b, 'refusee')">Refuser</button>
            </div>
          </template>
        </li>
      </ul>
    </template>
    <template v-else-if="charge">
      <h2>Produits des vendeurs</h2>
      <p class="aide">D'abord ceux qu'un client a signalés, puis ceux qui attendent votre relecture. Retirez tout médicament et toute promesse de guérison.</p>
      <p v-if="!produits.length" class="aide">Aucun produit pour le moment.</p>
      <ul class="liste-nue cartes">
        <li v-for="p in produits" :key="p.id" class="carte bloc">
          <div class="produit">
            <PhotoProduit :photo="p.photo" :rayon="p.categorie" :taille-picto="30" class="mini" />
            <div><strong>{{ p.nom }}</strong><p>{{ prixF(p.prix) }}<br><span class="aide">{{ p.boutique_nom }}</span></p></div>
          </div>
          <p v-if="p.description" class="description">{{ p.description }}</p>
          <p v-if="signalements(p).length" class="alerte alerte-erreur">Signalé : {{ signalements(p).map(([motif, n]) => `${SIGNALEMENTS[motif]} (${n})`).join(', ') }}</p>
          <p v-if="p.douteux && !p.motif_retrait" class="alerte alerte-info">À regarder de près : le texte parle d'un médicament, d'un dosage, d'une forme (gélule, comprimé) ou d'une guérison.</p>
          <p v-if="!p.est_relu && !p.photo" class="aide">Sans photo : pas encore en vente.</p>
          <p v-if="p.motif_retrait" class="alerte alerte-erreur">Retiré : {{ p.motif_retrait }}</p>
          <div v-else class="champ">
            <label :for="`m-${p.id}`">Motif du retrait</label>
            <input :id="`m-${p.id}`" v-model="motifs[p.id]" maxlength="300">
          </div>
          <div class="boutons">
            <button v-if="aRelire(p) || (signalements(p).length && !p.motif_retrait)" type="button" class="bouton" :disabled="envoi" @click="accepter(p)">{{ p.est_relu ? 'Rien à reprocher' : 'Accepter' }}</button>
            <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="retirer(p)">{{ p.motif_retrait ? 'Remettre en vente' : 'Retirer' }}</button>
          </div>
        </li>
      </ul>
    </template>
  </AccesCompte>
</template>

<style scoped>
.titre-section { flex-wrap: wrap; align-items: center; }
h1 { margin: 0; }
.onglets { margin-bottom: 20px; }
.cartes { display: grid; gap: 14px; margin-top: 14px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr)); align-items: start; }
.cartes li { overflow-wrap: anywhere; }
.produit { display: grid; grid-template-columns: 64px 1fr; gap: 12px; }
.produit p { margin: 0 0 10px; }
.mini { width: 64px; height: 64px; border-radius: 8px; }
.description { white-space: pre-line; max-height: 8em; overflow: auto; font-size: 0.92rem; }
</style>
