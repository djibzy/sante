<script setup lang="ts">
// Réglage du propriétaire : le catalogue d'essai et le mode aperçu. Les produits d'essai ne
// sont visibles que par lui, en mode aperçu, et ne peuvent jamais être commandés.
interface EtatEssai { nombre_produits: number, disponibles: number, rayons_absents: string[] }

const { appeler } = useApiBoutique()
const { demande: apercu, activer, quitter } = useApercu()
const etat = ref<EtatEssai | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const confirmerEffacement = ref(false)

onMounted(async () => {
  try {
    etat.value = await appeler<EtatEssai>('/api/v1/admin/essai')
  } catch (e) {
    erreur.value = messageErreur(e)
  }
})

async function agir(methode: 'POST' | 'DELETE') {
  envoi.value = true
  message.value = ''
  try {
    etat.value = await appeler<EtatEssai>('/api/v1/admin/essai', { method: methode })
    erreur.value = ''
    confirmerEffacement.value = false
    if (methode === 'DELETE') message.value = 'Produits d\'essai effacés. La boutique ne garde que les vrais produits.'
    else if (etat.value.rayons_absents.length) message.value = `Catalogue chargé, sauf les produits des rayons absents de la boutique : ${etat.value.rayons_absents.join(', ')}.`
    else message.value = 'Catalogue d\'essai chargé.'
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}

async function basculer() {
  if (apercu.value) quitter()
  else activer()
  await nextTick() // le cookie est écrit avant de quitter la page
  // Les pages se reconstruisent avec ou sans les produits d'essai.
  window.location.assign(apercu.value ? '/' : '/gestion/reglages#apercu')
}
</script>

<template>
  <section id="apercu" class="carte bloc">
    <h2>Catalogue d'essai et mode aperçu</h2>
    <p class="aide">
      Pour essayer la boutique avant l'arrivée des vrais produits. Les produits d'essai sont
      visibles par vous seul, sur cet appareil, quand le mode aperçu est allumé. Le public voit
      la boutique habituelle. Personne ne peut les commander : une commande d'essai est simulée,
      rien n'est enregistré ni envoyé à l'atelier ou à l'imprimeur.
    </p>
    <p v-if="etat">
      <strong>{{ etat.nombre_produits }}</strong> produit{{ etat.nombre_produits > 1 ? 's' : '' }} d'essai dans la boutique
      (catalogue Yasal : {{ etat.disponibles }} produits).
    </p>
    <p class="etat-apercu">
      Mode aperçu : <strong>{{ apercu ? 'allumé' : 'éteint' }}</strong>
    </p>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <p v-if="message" class="alerte alerte-succes" role="status">{{ message }}</p>
    <div class="actions">
      <button type="button" class="bouton" @click="basculer">
        {{ apercu ? 'Éteindre le mode aperçu' : 'Allumer le mode aperçu et voir la boutique' }}
      </button>
      <button
        v-if="etat && etat.nombre_produits < etat.disponibles" type="button"
        class="bouton bouton-secondaire" :disabled="envoi" @click="agir('POST')"
      >
        Charger le catalogue d'essai
      </button>
      <template v-if="etat?.nombre_produits">
        <button v-if="!confirmerEffacement" type="button" class="bouton bouton-discret" @click="confirmerEffacement = true">
          Effacer les produits d'essai
        </button>
        <span v-else class="confirmation">
          Effacer les {{ etat.nombre_produits }} produits d'essai ?
          <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="agir('DELETE')">Oui, effacer</button>
          <button type="button" class="bouton bouton-discret" @click="confirmerEffacement = false">Non</button>
        </span>
      </template>
    </div>
  </section>
</template>

<style scoped>
.bloc { padding: 18px; display: grid; gap: 10px; max-width: 640px; margin-top: 16px; }
.bloc h2 { margin: 0; font-size: 1.1rem; }
.bloc p { margin: 0; }
.actions { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.confirmation { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
</style>
