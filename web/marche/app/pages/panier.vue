<script setup lang="ts">
import type { Commande, PanierChiffre } from '~/types/marche'

// Le panier et la commande sur un seul écran. Le serveur chiffre tout ; le paiement se fait à la
// réception, à chaque boutique.
useSeoMeta({ title: 'Votre panier', robots: 'noindex' })
const {
  lignes, mode, modes, zones, restaure, restaurer, changer, retirer, vider, retenirSuivi, choisirModeBoutique, choisirZone,
} = usePanier()
const { appeler } = useApiMarche()
const { utilisateur, attendre } = useSession()
const panier = ref<PanierChiffre | null>(null)
const erreur = ref('')
const calcul = ref(false)
const envoi = ref(false)
const coordonnees = reactive({ nom: '', telephone: '', adresse: '' })
const paiement = ref('orange_money')
const alerte = ref<HTMLElement | null>(null)

let tour = 0
async function chiffrer() {
  const mien = ++tour
  if (!lignes.value.length) {
    panier.value = null
    calcul.value = false
    return
  }
  calcul.value = true
  try {
    const recu = await appeler<PanierChiffre>('/api/v1/panier', {
      method: 'POST', body: { lignes: lignes.value, mode: mode.value, modes: modes.value, zones: zones.value },
    })
    if (mien !== tour) return // une quantité a encore changé : seule la dernière réponse compte
    if (recu.disparus.length) {
      retirer(recu.disparus)
      erreur.value = 'Un produit n\'existe plus : il est sorti de votre panier.'
      return
    }
    panier.value = recu
  } catch (e) {
    if (mien === tour) erreur.value = messageErreur(e)
  } finally {
    if (mien === tour) calcul.value = false
  }
}
let attente: ReturnType<typeof setTimeout> | undefined
watch([lignes, mode, modes, zones], () => {
  clearTimeout(attente)
  calcul.value = true
  attente = setTimeout(chiffrer, 250)
}, { deep: true })

onMounted(async () => {
  restaurer()
  Object.assign(coordonnees, lireCoordonnees())
  void chiffrer()
  await attendre()
  if (utilisateur.value) {
    coordonnees.nom ||= utilisateur.value.nom
    coordonnees.telephone ||= utilisateur.value.telephone
  }
})
onBeforeUnmount(() => clearTimeout(attente))

const aLivrer = computed(() => panier.value?.parts.filter(p => p.mode === 'livraison') ?? [])
const quantite = (id: string, choix: string | null) =>
  lignes.value.find(l => l.produit_id === id && l.choix === choix)?.quantite ?? 0

async function commander() {
  if (!panier.value || calcul.value || envoi.value) return
  erreur.value = ''
  envoi.value = true
  const contenu = {
    lignes: lignes.value, mode: mode.value, modes: modes.value, zones: zones.value, paiement: paiement.value,
    nom: coordonnees.nom.trim(), telephone: coordonnees.telephone.trim(),
    adresse: aLivrer.value.length ? coordonnees.adresse.trim() : '',
    total_attendu: panier.value.total,
  }
  try {
    await attendre()
    const cle = cleEnvoi(JSON.stringify(contenu))
    const commande = await appeler<Commande>('/api/v1/commandes', { method: 'POST', body: { ...contenu, cle } })
    retenirSuivi({ reference: commande.reference, cle, cree_le: commande.cree_le })
    garderCoordonnees({ ...coordonnees })
    oublierEnvoi()
    vider()
    await navigateTo({ path: `/suivi/${commande.reference}`, query: { nouvelle: '1' } })
  } catch (e) {
    erreur.value = messageErreur(e)
    void chiffrer()
    await nextTick()
    alerte.value?.scrollIntoView({ block: 'center' })
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <div>
    <NuxtLink to="/" class="retour"><Picto nom="retour" /> Le marché</NuxtLink>
    <h1>Votre panier</h1>
    <div v-if="erreur" ref="alerte" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!restaure || (!panier && calcul)" class="aide" role="status">Calcul du panier…</p>
    <div v-else-if="!lignes.length" class="carte vide">
      <p>Votre panier est vide.</p>
      <NuxtLink to="/recherche" class="bouton">Voir les produits</NuxtLink>
      <p class="bas"><NuxtLink to="/commandes">Suivre une commande déjà passée</NuxtLink></p>
    </div>
    <form v-else-if="panier" class="colonnes" @submit.prevent="commander">
      <div class="pile">
        <section v-for="part in panier.parts" :key="part.boutique.id" class="carte bloc" :aria-label="part.boutique.nom">
          <header>
            <h2><NuxtLink :to="`/boutiques/${part.boutique.slug}`">{{ part.boutique.nom }}</NuxtLink></h2>
            <span class="aide">{{ part.mode === 'retrait' ? part.boutique.quartier : part.boutique.delai_livraison ? `Livré en ${part.boutique.delai_livraison}` : '' }}</span>
          </header>
          <div v-if="panier.parts.length > 1 || part.probleme" class="choix recevoir" role="group" :aria-label="`Recevoir de ${part.boutique.nom}`">
            <button v-if="part.boutique.livre" type="button" :aria-pressed="part.mode === 'livraison'" @click="choisirModeBoutique(part.boutique.id, 'livraison')">Me faire livrer</button>
            <button v-if="part.boutique.retrait" type="button" :aria-pressed="part.mode === 'retrait'" @click="choisirModeBoutique(part.boutique.id, 'retrait')">Aller chercher</button>
          </div>
          <div v-if="part.mode === 'livraison' && part.boutique.zones_livraison.length" class="champ">
            <label :for="`zone-${part.boutique.id}`">Zone de livraison</label>
            <select :id="`zone-${part.boutique.id}`" :value="part.zone" required @change="choisirZone(part.boutique.id, ($event.target as HTMLSelectElement).value)">
              <option value="" disabled>Choisir…</option>
              <option v-for="z in part.boutique.zones_livraison" :key="z.nom" :value="z.nom">{{ z.nom }}, {{ z.prix ? prixF(z.prix) : 'offerte' }}</option>
            </select>
          </div>
          <p v-if="part.probleme" class="alerte alerte-erreur">{{ part.probleme }}</p>
          <div v-for="l in part.lignes" :key="`${l.produit_id}${l.choix}`" class="ligne">
            <PhotoProduit :photo="l.photo" :taille-picto="32" class="mini" />
            <div>
              <strong><NuxtLink :to="`/produits/${l.produit_id}`">{{ l.nom }}</NuxtLink></strong>
              <p v-if="l.libelle_choix" class="aide">{{ l.libelle_choix }}</p>
              <p>{{ prixF(l.prix) }}</p>
              <p v-if="l.probleme" class="danger">{{ l.probleme }}</p>
            </div>
            <Quantite :model-value="quantite(l.produit_id, l.choix)" :nom="l.nom" @update:model-value="changer(l.produit_id, l.choix, $event)" />
          </div>
        </section>
      </div>

      <section class="carte bloc recap" aria-label="Commander">
        <p class="libelle">Recevoir ma commande</p>
        <ChoixMode />
        <p class="libelle">Payer à la réception avec</p>
        <div class="choix" role="group" aria-label="Payer à la réception avec">
          <button v-for="cle in ['orange_money', 'moov_money', 'especes']" :key="cle" type="button" :aria-pressed="paiement === cle" @click="paiement = cle">{{ PAIEMENTS[cle] }}</button>
        </div>
        <p class="aide">Ne payez rien avant d'avoir reçu vos produits.</p>
        <hr>
        <div class="champ">
          <label for="nom">Votre nom</label>
          <input id="nom" v-model="coordonnees.nom" autocomplete="name" required minlength="2" maxlength="120">
        </div>
        <div class="champ">
          <label for="telephone">Votre numéro</label>
          <input id="telephone" v-model="coordonnees.telephone" type="tel" inputmode="tel" autocomplete="tel" placeholder="76 12 34 56" required>
          <span class="aide">Les boutiques vous appellent à ce numéro.</span>
        </div>
        <div v-if="aLivrer.length" class="champ">
          <label for="adresse">Où livrer ?</label>
          <textarea id="adresse" v-model="coordonnees.adresse" placeholder="Quartier, rue, porte, un repère connu" required minlength="5" maxlength="300" />
        </div>
        <hr>
        <dl>
          <div><dt>Produits</dt><dd>{{ prixF(panier.produits) }}</dd></div>
          <div v-if="aLivrer.length"><dt>Livraison, {{ pluriel(aLivrer.length, 'boutique') }}</dt><dd>{{ prixF(panier.livraison) }}</dd></div>
          <div class="total"><dt>Total</dt><dd>{{ prixF(panier.total) }}</dd></div>
        </dl>
        <p v-if="!panier.commandable && !calcul" class="alerte alerte-erreur" role="alert">Corrigez d'abord les points en rouge dans le panier.</p>
        <button type="submit" class="bouton bouton-jaune bouton-large" :disabled="envoi || calcul || !panier.commandable">{{ envoi ? 'Envoi…' : 'Commander' }}</button>
        <p v-if="!utilisateur" class="aide sans-compte">Pas besoin de compte. <NuxtLink to="/connexion?retour=/panier">J'en ai un</NuxtLink></p>
      </section>
    </form>
    <button v-else type="button" class="bouton" @click="erreur = ''; chiffrer()">Réessayer</button>
  </div>
</template>

<style scoped>
.colonnes { display: grid; gap: 18px; align-items: start; }
header { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; padding-bottom: 12px; border-bottom: 1px solid var(--bordure); margin-bottom: 4px; }
header h2 { font-size: 1.15rem; font-family: var(--police); letter-spacing: 0; }
header a, .ligne a { color: inherit; text-decoration: none; }
.recevoir { padding-top: 12px; }
.ligne { display: grid; grid-template-columns: 72px 1fr; gap: 10px 12px; align-items: center; padding: 14px 0; }
.ligne + .ligne { border-top: 1px solid var(--bordure); }
.ligne p { margin: 0; }
.ligne > div { min-width: 0; overflow-wrap: anywhere; }
.ligne > .quantite { grid-column: 1 / -1; }
.mini { width: 72px; height: 72px; border-radius: 8px; }
.libelle { font-weight: 650; margin: 0 0 8px; }
.choix { margin-bottom: 16px; }
.choix + .aide { margin: -6px 0 0; }
hr { border: 0; border-top: 1px solid var(--bordure); margin: 16px 0; }
dl { margin: 0 0 16px; display: grid; gap: 6px; }
dl div { display: flex; justify-content: space-between; gap: 12px; }
dd { margin: 0; font-weight: 600; white-space: nowrap; }
.total { font-size: 1.4rem; font-weight: 800; }
.total dd { font-weight: 800; }
.sans-compte { margin: 12px 0 0; text-align: center; }
@media (min-width: 520px) { .ligne { grid-template-columns: 72px 1fr auto; } .ligne > .quantite { grid-column: auto; } }
@media (min-width: 900px) { .colonnes { grid-template-columns: minmax(0, 1fr) 400px; } .recap { position: sticky; top: 90px; } }
</style>
