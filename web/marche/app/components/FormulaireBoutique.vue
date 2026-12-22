<script setup lang="ts">
import type { BoutiqueVendeur } from '~/types/marche'

// La fiche d'une boutique : une demande (sans « boutique ») ou une modification.
const props = defineProps<{ boutique?: BoutiqueVendeur }>()
const emit = defineEmits<{ enregistree: [boutique: BoutiqueVendeur] }>()
const { appeler } = useApiMarche()
const { utilisateur } = useSession()
const b = props.boutique
const fiche = reactive({
  nom: b?.nom ?? '', type: b?.type ?? '', description: b?.description ?? '', quartier: b?.quartier ?? '',
  adresse: b?.adresse ?? '', telephone: b?.telephone ?? utilisateur.value?.telephone ?? '', horaires: b?.horaires ?? '',
  latitude: b?.latitude ?? null, longitude: b?.longitude ?? null,
  livre: b?.livre ?? true, retrait: b?.retrait ?? true,
  frais_livraison: b?.frais_livraison ?? 500, delai_livraison: b?.delai_livraison ?? '',
  en_pause: b?.en_pause ?? false,
})
const accepte = ref(false)
const localisation = ref('')
const { erreur, message, envoi, agir } = useActions(async () => {})

function localiser() {
  localisation.value = 'Recherche…'
  if (!navigator.geolocation) {
    localisation.value = 'Ce téléphone ne donne pas sa position.'
    return
  }
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => {
      fiche.latitude = Number(coords.latitude.toFixed(6))
      fiche.longitude = Number(coords.longitude.toFixed(6))
      localisation.value = 'Position notée. Enregistrez la fiche.'
    },
    () => { localisation.value = 'Position introuvable. Autorisez-la dans votre téléphone.' },
    { enableHighAccuracy: true, timeout: 20_000 },
  )
}
const enregistrer = () => agir(async () => {
  if (!fiche.livre && !fiche.retrait) throw refus('Choisissez la livraison, le retrait, ou les deux.')
  const { en_pause, ...commune } = fiche
  const corps = { ...commune, frais_livraison: fiche.livre ? Number(fiche.frais_livraison) || 0 : 0 }
  const recue = b
    ? await appeler<BoutiqueVendeur>(`/api/v1/vendeur/boutiques/${b.id}`, { method: 'PUT', body: { ...corps, en_pause } })
    : await appeler<BoutiqueVendeur>('/api/v1/vendeur/boutiques', { method: 'POST', body: { ...corps, accepte_regles: accepte.value } })
  emit('enregistree', recue)
  return 'Fiche enregistrée.'
})
const envoyerPhoto = (fichier: File) => agir(async () => {
  const donnees = new FormData()
  donnees.append('fichier', await reduireImage(fichier), 'photo.jpg')
  emit('enregistree', await appeler<BoutiqueVendeur>(`/api/v1/vendeur/boutiques/${b!.id}/photo`, { method: 'POST', body: donnees }))
  return 'Photo enregistrée.'
})
</script>

<template>
  <div class="carte bloc">
    <div v-if="b" class="photo-boutique">
      <PhotoProduit :photo="boutique?.photo ?? ''" class="facade" />
      <BoutonPhoto :envoi="envoi" @choisie="envoyerPhoto">{{ boutique?.photo ? 'Changer la photo' : 'Photo de la boutique' }}</BoutonPhoto>
    </div>
    <form @submit.prevent="enregistrer">
      <div class="grille-champs">
        <div class="champ">
          <label for="b-nom">Nom de la boutique</label>
          <input id="b-nom" v-model="fiche.nom" required minlength="2" maxlength="80" :readonly="b?.est_verifiee">
        </div>
        <div class="champ">
          <label for="b-type">Type</label>
          <select id="b-type" v-model="fiche.type" required :disabled="b?.est_verifiee">
            <option value="" disabled>Choisir…</option>
            <option v-for="(nom, cle) in TYPES_BOUTIQUE" :key="cle" :value="cle">{{ nom }}</option>
          </select>
        </div>
        <div class="champ">
          <label for="b-telephone">Téléphone de la boutique</label>
          <input id="b-telephone" v-model="fiche.telephone" type="tel" inputmode="tel" required placeholder="76 12 34 56">
        </div>
        <div class="champ">
          <label for="b-quartier">Quartier, ville</label>
          <input id="b-quartier" v-model="fiche.quartier" required minlength="2" maxlength="80" placeholder="Kalaban Coura, Bamako">
        </div>
      </div>
      <p v-if="b?.est_verifiee" class="aide">Boutique vérifiée : le nom et le type changent avec l'équipe.</p>
      <div class="champ">
        <label for="b-adresse">Adresse ou repère</label>
        <input id="b-adresse" v-model="fiche.adresse" maxlength="200" placeholder="En face de la mosquée">
      </div>
      <div class="champ">
        <label for="b-horaires">Heures d'ouverture</label>
        <input id="b-horaires" v-model="fiche.horaires" maxlength="120" placeholder="8 h à 21 h, tous les jours">
      </div>
      <div class="champ">
        <label for="b-description">Présentation (facultatif)</label>
        <textarea id="b-description" v-model="fiche.description" maxlength="1000" />
      </div>
      <p class="boutons">
        <button type="button" class="bouton bouton-secondaire" @click="localiser"><Picto nom="lieu" /> Je suis dans ma boutique : noter sa position</button>
        <span class="aide" role="status">{{ localisation || (fiche.latitude !== null ? 'Position déjà notée.' : 'Facultatif : montre la distance aux clients.') }}</span>
      </p>
      <label class="case"><input v-model="fiche.retrait" type="checkbox"><span>Les clients peuvent venir retirer</span></label>
      <label class="case"><input v-model="fiche.livre" type="checkbox"><span>Je livre</span></label>
      <div v-if="fiche.livre" class="grille-champs">
        <div class="champ">
          <label for="b-frais">Prix de la livraison (F)</label>
          <input id="b-frais" v-model.number="fiche.frais_livraison" type="number" inputmode="numeric" min="0" max="50000" required>
        </div>
        <div class="champ">
          <label for="b-delai">Livré en</label>
          <input id="b-delai" v-model="fiche.delai_livraison" maxlength="40" placeholder="45 min">
        </div>
      </div>
      <label v-if="b" class="case"><input v-model="fiche.en_pause" type="checkbox"><span>Mettre en pause (congés, stock vide) : les clients ne voient plus la boutique</span></label>
      <label v-else class="case">
        <input v-model="accepte" type="checkbox" required>
        <span>J'accepte les <NuxtLink to="/regles" target="_blank">règles de vente</NuxtLink> : aucun médicament, aucune promesse de guérison, des prix et un stock à jour.</span>
      </label>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <button type="submit" class="bouton bouton-large" :disabled="envoi">{{ b ? 'Enregistrer' : 'Envoyer ma demande' }}</button>
    </form>
  </div>
</template>

<style scoped>
.photo-boutique { display: grid; gap: 10px; margin-bottom: 20px; }
.facade { aspect-ratio: 16 / 7; border-radius: 10px; }
</style>
