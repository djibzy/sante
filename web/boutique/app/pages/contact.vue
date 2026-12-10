<script setup lang="ts">
// Nous contacter : WhatsApp d'abord (la réponse la plus rapide), puis un formulaire pour qui
// préfère être rappelé. L'équipe retrouve les messages dans la gestion (« Messages du site »).
// Le formulaire demande de n'écrire aucune information de santé.
useSeoMeta({
  title: 'Nous contacter',
  description: 'Écrivez à Bibou sur WhatsApp ou laissez-nous un message : nous vous rappelons. Tenues médicales, broderie, kits et commandes des structures de santé, à Bamako.',
})
const { appeler } = useApiBoutique()
const { utilisateur } = useSession()
const { numero: numeroWhatsapp } = await useWhatsapp()
const { reseaux, coordonnees } = await useReglagesBoutique()
const route = useRoute()

const OBJETS = [
  { valeur: 'question', libelle: 'Une question sur un article' },
  { valeur: 'commande', libelle: 'Ma commande' },
  { valeur: 'structure', libelle: 'Équiper une structure de santé' },
  { valeur: 'partenariat', libelle: 'Partenariat' },
  { valeur: 'autre', libelle: 'Autre chose' },
] as const
type Objet = typeof OBJETS[number]['valeur']
const objetDemande = OBJETS.find(o => o.valeur === route.query.objet)?.valeur ?? 'question'
const formulaire = reactive({
  nom: '',
  telephone: '',
  objet: objetDemande as Objet,
  reference: typeof route.query.reference === 'string' ? route.query.reference : '',
  message: '',
})
const envoi = ref(false)
const envoye = ref(false)
const erreur = ref('')

onMounted(() => {
  formulaire.nom ||= utilisateur.value?.nom ?? ''
  formulaire.telephone ||= utilisateur.value?.telephone ?? ''
})

async function envoyer() {
  erreur.value = ''
  envoi.value = true
  try {
    await appeler('/api/v1/contact', {
      method: 'POST',
      body: {
        nom: formulaire.nom,
        telephone: formulaire.telephone,
        objet: formulaire.objet,
        reference: formulaire.objet === 'commande' ? formulaire.reference.trim() || null : null,
        message: formulaire.message,
      },
    })
    envoye.value = true
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="conteneur contact">
    <EnteteListe titre="Nous contacter" description="Une question, une commande, l'équipement d'une structure : nous répondons vite." />

    <div class="colonnes">
      <div class="carte bloc">
        <h2>Le plus rapide</h2>
        <a v-if="numeroWhatsapp" :href="`https://wa.me/${numeroWhatsapp}?text=${encodeURIComponent('Bonjour Bibou, ')}`" target="_blank" rel="noopener" class="bouton bouton-sourire">
          Écrire sur WhatsApp
        </a>
        <p v-if="numeroWhatsapp" class="aide">
          Ou appelez le {{ formaterTelephone(`+${numeroWhatsapp}`) }}.
        </p>
        <h2>Venir à la boutique</h2>
        <p>{{ coordonnees.adresse }}</p>
        <p v-if="coordonnees.horaires">{{ coordonnees.horaires }}</p>
        <a v-if="coordonnees.itineraire" :href="coordonnees.itineraire" target="_blank" rel="noopener" class="bouton bouton-secondaire">Itinéraire</a>
        <p class="aide">Retrait gratuit de vos commandes à la boutique.</p>
        <template v-if="reseaux.length">
          <h2>Nous suivre</h2>
          <LiensReseaux />
        </template>
        <p class="aide">
          Peut-être déjà répondu dans les <NuxtLink to="/questions-frequentes">questions fréquentes</NuxtLink>.
        </p>
      </div>

      <div v-if="envoye" class="carte bloc" role="status">
        <h2>Message bien reçu</h2>
        <p>Merci {{ formulaire.nom.split(' ')[0] }}. Nous vous rappelons ou vous écrivons sur WhatsApp au plus vite, aux heures d'ouverture.</p>
        <NuxtLink to="/" class="bouton bouton-secondaire">Retour à la boutique</NuxtLink>
      </div>
      <form v-else class="carte bloc" @submit.prevent="envoyer">
        <h2>Laisser un message</h2>
        <div class="champ">
          <label for="contact-nom">Nom</label>
          <input id="contact-nom" v-model="formulaire.nom" autocomplete="name" minlength="2" maxlength="120" required>
        </div>
        <div class="champ">
          <label for="contact-telephone">Téléphone (pour vous répondre)</label>
          <input id="contact-telephone" v-model="formulaire.telephone" type="tel" inputmode="tel" autocomplete="tel" placeholder="76 00 00 00" required>
        </div>
        <div class="champ">
          <label for="contact-objet">C'est à propos de</label>
          <select id="contact-objet" v-model="formulaire.objet">
            <option v-for="o in OBJETS" :key="o.valeur" :value="o.valeur">{{ o.libelle }}</option>
          </select>
        </div>
        <div v-if="formulaire.objet === 'commande'" class="champ">
          <label for="contact-reference">Numéro de commande (si vous l'avez)</label>
          <input id="contact-reference" v-model="formulaire.reference" maxlength="20" autocomplete="off" placeholder="BB-2026-0001">
        </div>
        <div class="champ">
          <label for="contact-message">Votre message</label>
          <textarea id="contact-message" v-model="formulaire.message" rows="5" minlength="5" maxlength="1000" required aria-describedby="contact-consigne" />
        </div>
        <p id="contact-consigne" class="aide">
          N'écrivez aucune information de santé (maladie, traitement, ordonnance) : pour un article
          du domaine pharmaceutique, notre pharmacien partenaire vous répond.
        </p>
        <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
        <button type="submit" class="bouton" :disabled="envoi">Envoyer le message</button>
      </form>
    </div>
  </section>
</template>

<style scoped>
.colonnes { display: grid; gap: 20px; margin-top: 20px; }
@media (min-width: 900px) { .colonnes { grid-template-columns: 340px minmax(0, 1fr); align-items: start; } }
.bloc { padding: 20px; display: grid; gap: 8px; justify-items: start; }
.bloc h2 { margin: 8px 0 0; font-size: 1.1rem; }
.bloc h2:first-child { margin-top: 0; }
.bloc p { margin: 0; }
.bloc .champ { width: 100%; }
.bloc .champ select, .bloc .champ textarea { width: 100%; }
</style>
