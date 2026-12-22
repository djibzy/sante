<script setup lang="ts">
import type { BoutiqueVendeur, ProduitVendeur } from '~/types/marche'

// « Mes produits » : ajouter avec une photo, modifier, importer un tableau. Le catalogue de Bibou
// se tient dans Bibou : ici, on peut seulement masquer un article.
const props = defineProps<{ boutique: BoutiqueVendeur }>()
const { appeler } = useApiMarche()
const produits = ref<ProduitVendeur[]>([])
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  produits.value = await appeler<ProduitVendeur[]>(`/api/v1/vendeur/boutiques/${props.boutique.id}/produits`)
})
onMounted(ouvrir)
const deBibou = computed(() => props.boutique.source === 'bibou')

const vierge = () => ({ id: '', nom: '', description: '', categorie: '', prix: '' as number | '', stock: '' as number | '', est_visible: true })
const saisie = ref<ReturnType<typeof vierge> | null>(null)
const photo = ref<File | null>(null)
const apercu = ref('')
const aSupprimer = ref(false)
const erreursImport = ref<string[]>([])
const titre = ref<HTMLElement | null>(null)

function poserPhoto(fichier: File | null) {
  if (apercu.value) URL.revokeObjectURL(apercu.value)
  photo.value = fichier
  apercu.value = fichier ? URL.createObjectURL(fichier) : ''
}
onBeforeUnmount(() => poserPhoto(null))
async function editer(p?: ProduitVendeur) {
  poserPhoto(null)
  aSupprimer.value = false
  message.value = erreur.value = ''
  saisie.value = p
    ? { id: p.id, nom: p.nom, description: p.description, categorie: p.categorie, prix: p.prix, stock: p.stock ?? '', est_visible: p.est_visible }
    : vierge()
  await nextTick()
  titre.value?.scrollIntoView({ block: 'start', behavior: 'smooth' })
  titre.value?.focus({ preventScroll: true })
}
const corps = (p: { nom: string, description: string, categorie: string, prix: number | '', stock: number | '' | null, est_visible: boolean }) => ({
  nom: p.nom, description: p.description, categorie: p.categorie, prix: Number(p.prix), est_visible: p.est_visible,
  stock: p.stock === '' || p.stock === null ? null : Number(p.stock),
})

const enregistrer = () => agir(async () => {
  const s = saisie.value!
  const recu = s.id
    ? await appeler<ProduitVendeur>(`/api/v1/vendeur/produits/${s.id}`, { method: 'PUT', body: corps(s) })
    : await appeler<ProduitVendeur>(`/api/v1/vendeur/boutiques/${props.boutique.id}/produits`, { method: 'POST', body: corps(s) })
  s.id = recu.id // si la photo échoue, un nouvel essai ne crée pas un second produit
  if (photo.value) {
    const donnees = new FormData()
    donnees.append('fichier', await reduireImage(photo.value), 'photo.jpg')
    await appeler(`/api/v1/vendeur/produits/${recu.id}/photo`, { method: 'POST', body: donnees })
  }
  poserPhoto(null)
  saisie.value = null
  return `${recu.nom} : enregistré.`
})
const supprimer = () => agir(async () => {
  await appeler(`/api/v1/vendeur/produits/${saisie.value!.id}`, { method: 'DELETE' })
  saisie.value = null
  return 'Produit supprimé.'
})
const montrer = (p: ProduitVendeur) => agir(async () => {
  await appeler(`/api/v1/vendeur/produits/${p.id}`, { method: 'PUT', body: corps({ ...p, est_visible: !p.est_visible }) })
  return p.est_visible ? `${p.nom} est masqué.` : `${p.nom} est de nouveau en vente.`
})

const champCsv = ref<HTMLInputElement | null>(null)
async function importer() {
  const fichier = champCsv.value?.files?.[0]
  if (!fichier) return
  erreursImport.value = []
  await agir(async () => {
    const donnees = new FormData()
    donnees.append('fichier', fichier)
    const bilan = await appeler<{ crees: number, modifies: number, erreurs: string[] }>(
      `/api/v1/vendeur/boutiques/${props.boutique.id}/import`, { method: 'POST', body: donnees })
    erreursImport.value = bilan.erreurs
    const suite = bilan.crees ? ' Ajoutez une photo à chacun pour le mettre en vente.' : ''
    return `${pluriel(bilan.crees, 'produit')} en plus, ${bilan.modifies} mis à jour.${suite}`
  })
  if (champCsv.value) champCsv.value.value = ''
}
function modele() {
  const contenu = '\uFEFFnom;prix;stock;rayon;description\r\nPansements (boîte de 20);1500;12;Premiers soins;\r\nSavon doux;700;;Hygiène;Laisser le stock vide : pas de limite\r\n'
  const lien = document.createElement('a')
  lien.href = URL.createObjectURL(new Blob([contenu], { type: 'text/csv' }))
  lien.download = 'modele-produits.csv'
  lien.click()
  setTimeout(() => URL.revokeObjectURL(lien.href), 60_000)
}
const etat = (p: ProduitVendeur) => {
  if (p.motif_retrait) return `Retiré par l'équipe : ${p.motif_retrait}`
  if (!p.est_disponible) return 'Plus vendu sur Bibou'
  if (!p.est_visible) return 'Masqué'
  if (!p.photo && !deBibou.value) return 'Ajoutez une photo pour le vendre'
  return p.stock === 0 ? 'Épuisé' : 'En vente'
}
</script>

<template>
  <div>
    <div v-if="erreur && !saisie" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

    <p v-if="deBibou" class="alerte alerte-info">Ces articles viennent de Bibou : prix, photos et tailles se changent dans Bibou et arrivent ici en 30 minutes au plus.</p>
    <div v-else-if="!saisie" class="boutons actions">
      <button type="button" class="bouton bouton-jaune" @click="editer()"><Picto nom="plus" /> Ajouter un produit</button>
      <label class="bouton bouton-secondaire importer">
        Importer un CSV
        <input ref="champCsv" type="file" accept=".csv,text/csv" class="visuellement-cache" :disabled="envoi" @change="importer">
      </label>
      <button type="button" class="bouton bouton-discret" @click="modele">Modèle de tableau</button>
    </div>
    <div v-if="erreursImport.length" class="alerte alerte-erreur" role="alert">
      Lignes non reprises :
      <ul><li v-for="e in erreursImport.slice(0, 20)" :key="e">{{ e }}</li></ul>
    </div>

    <form v-if="saisie" class="carte bloc saisie" @submit.prevent="enregistrer">
      <h2 ref="titre" tabindex="-1">{{ saisie.id ? 'Modifier le produit' : 'Ajouter un produit' }}</h2>
      <div class="avec-photo">
        <PhotoProduit :photo="apercu || (produits.find(p => p.id === saisie!.id)?.photo ?? '')" :rayon="saisie.categorie || 'maison'" class="carte apercu" />
        <BoutonPhoto :envoi="envoi" @choisie="poserPhoto">Photo du produit</BoutonPhoto>
      </div>
      <p class="aide">Sans photo, le produit est gardé dans votre liste mais les clients ne le voient pas.</p>
      <div class="champ">
        <label for="p-nom">Nom du produit</label>
        <input id="p-nom" v-model="saisie.nom" required minlength="2" maxlength="200" placeholder="Pansements, boîte de 20">
      </div>
      <div class="grille-champs">
        <div class="champ">
          <label for="p-rayon">Rayon</label>
          <select id="p-rayon" v-model="saisie.categorie" required>
            <option value="" disabled>Choisir…</option>
            <option v-for="(nom, cle) in CATEGORIES" :key="cle" :value="cle">{{ nom }}</option>
          </select>
        </div>
        <div class="champ">
          <label for="p-prix">Prix (F)</label>
          <input id="p-prix" v-model="saisie.prix" type="number" inputmode="numeric" min="1" max="50000000" required>
        </div>
        <div class="champ">
          <label for="p-stock">Stock</label>
          <input id="p-stock" v-model="saisie.stock" type="number" inputmode="numeric" min="0" max="1000000" placeholder="Vide : pas de limite">
        </div>
      </div>
      <div class="champ">
        <label for="p-description">Description (facultatif)</label>
        <textarea id="p-description" v-model="saisie.description" maxlength="2000" />
      </div>
      <label class="case"><input v-model="saisie.est_visible" type="checkbox"><span>En vente</span></label>
      <p class="aide">Les médicaments ne se vendent pas ici, même par une pharmacie : la loi les réserve au comptoir.</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div class="boutons">
        <button type="submit" class="bouton" :disabled="envoi">{{ envoi ? 'Envoi…' : 'Enregistrer' }}</button>
        <button type="button" class="bouton bouton-discret" @click="saisie = null">Fermer</button>
        <template v-if="saisie.id">
          <button v-if="!aSupprimer" type="button" class="bouton bouton-discret danger" @click="aSupprimer = true">Supprimer</button>
          <button v-else type="button" class="bouton bouton-discret danger" :disabled="envoi" @click="supprimer">Oui, supprimer</button>
        </template>
      </div>
    </form>

    <div class="titre-section">
      <h2>Mes produits</h2>
      <span v-if="charge" class="aide">{{ pluriel(produits.length, 'produit') }}</span>
    </div>
    <p v-if="!charge && !erreur" class="aide" role="status">Chargement…</p>
    <p v-else-if="charge && !produits.length" class="carte vide">Pas encore de produit.</p>
    <ul v-else class="liste-nue produits">
      <li v-for="p in produits" :key="p.id" class="carte">
        <PhotoProduit :photo="p.photo" :rayon="p.categorie" :taille-picto="30" class="mini" />
        <div>
          <strong>{{ p.nom }}</strong>
          <p>{{ prixF(p.prix) }}<span class="aide"> · {{ p.stock === null ? 'sans limite de stock' : `stock ${p.stock}` }}</span></p>
          <span class="pastille" :class="etat(p) === 'En vente' ? 'pastille-succes' : p.motif_retrait ? 'pastille-danger' : 'pastille-attente'">{{ etat(p) }}</span>
        </div>
        <button v-if="deBibou" type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="montrer(p)">{{ p.est_visible ? 'Masquer' : 'Montrer' }}</button>
        <button v-else type="button" class="bouton bouton-secondaire" :aria-label="`Modifier ${p.nom}`" @click="editer(p)">Modifier</button>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.actions { margin-bottom: 20px; }
.importer { position: relative; }
.importer:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
.saisie { margin-bottom: 26px; }
.saisie h2 { margin-bottom: 14px; scroll-margin-top: 140px; outline: none; }
.avec-photo { display: flex; align-items: center; gap: 14px; margin-bottom: 16px; }
.apercu { width: 110px; height: 110px; flex: none; }
.produits { display: grid; gap: 10px; }
.produits li { display: grid; grid-template-columns: 64px 1fr; gap: 6px 12px; align-items: center; padding: 12px; }
.produits li > div { min-width: 0; overflow-wrap: anywhere; }
.produits p { margin: 0 0 4px; }
.produits .bouton { grid-column: 2; justify-self: start; min-height: 44px; }
.mini { width: 64px; height: 64px; border-radius: 8px; }
@media (min-width: 600px) { .produits li { grid-template-columns: 64px 1fr auto; } .produits .bouton { grid-column: 3; } }
</style>
