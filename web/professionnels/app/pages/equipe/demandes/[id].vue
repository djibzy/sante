<script setup lang="ts">
import type { Demande, Statut } from '~/types/professionnels'

// Une demande : la fiche, puis la photo du diplôme, ouverte à la demande car chaque ouverture est
// notée au journal ; enfin la décision.
useSeoMeta({ title: 'Vérifier un diplôme', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiProfessionnels()
const { estModerateur } = useEquipe()
const demande = ref<Demande | null>(null)
const images = ref<string[]>([])
const refus = ref(false)
const motif = ref('')
const { erreur, message, envoi, agir, ouvrir } = useActions(async () => {
  demande.value = await appeler<Demande>(`/api/v1/equipe/demandes/${id}`)
})
const fermer = () => images.value.splice(0).forEach(adresse => URL.revokeObjectURL(adresse))
onBeforeUnmount(fermer)

const voir = () => agir(async () => {
  fermer()
  for (const photo of demande.value!.photos) {
    images.value.push(URL.createObjectURL(await appeler<Blob>(`/api/v1/equipe/demandes/${id}/photos/${photo}`, { responseType: 'blob' })))
  }
})
const SUITES: Partial<Record<Statut, string>> = {
  valide: 'Diplôme vérifié : son espace est ouvert.',
  refuse: 'Demande refusée. La personne peut lire le motif et en envoyer une autre.',
  suspendu: 'Accès suspendu.',
}
async function decider(statut: Statut) {
  const reussi = await agir(async () => {
    await appeler(`/api/v1/equipe/demandes/${id}/decision`, { method: 'POST', body: { statut, motif: motif.value } })
    return SUITES[statut]
  })
  if (reussi) {
    refus.value = false
    motif.value = ''
    fermer()
  }
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte equipe @pret="estModerateur && ouvrir()">
      <p><NuxtLink to="/equipe">Toutes les demandes</NuxtLink></p>
      <p v-if="!estModerateur">Cet écran est réservé aux modérateurs.</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <template v-if="demande">
        <div class="entete-page">
          <h1>{{ demande.nom }}</h1>
          <span class="pastille" :class="demande.statut === 'valide' ? 'pastille-succes' : 'pastille-attente'">{{ STATUTS[demande.statut] }}</span>
        </div>
        <dl class="carte bloc">
          <dt>Métier</dt><dd>{{ nomMetier(demande.metier) }}<template v-if="demande.specialite">, {{ demande.specialite }}</template></dd>
          <dt>Lieu de travail</dt><dd>{{ [demande.service, demande.lieu_travail, demande.ville].filter(Boolean).join(', ') }}</dd>
          <dt>Numéro de l'Ordre</dt><dd>{{ demande.numero_ordre || 'Non donné' }}</dd>
          <dt>Demande du</dt><dd>{{ formaterDateHeure(demande.demande_le) }}</dd>
          <template v-if="demande.identifiant"><dt>Identifiant</dt><dd>{{ demande.identifiant }}</dd></template>
          <template v-if="demande.motif"><dt>Motif</dt><dd>{{ demande.motif }}</dd></template>
          <template v-if="demande.antecedents.length">
            <dt>Décisions passées</dt>
            <dd><span v-for="a in demande.antecedents" :key="a.le" class="antecedent">{{ STATUTS[a.statut] }}, {{ formaterDateHeure(a.le) }}</span></dd>
          </template>
        </dl>
        <section class="carte bloc" aria-labelledby="titre-diplome">
          <h2 id="titre-diplome">Diplôme</h2>
          <p v-if="!demande.photos.length">Les photos ont été effacées après la décision.</p>
          <template v-else-if="!images.length">
            <p class="aide">Votre nom et l'heure seront notés au journal. Ne faites pas de copie ni de capture d'écran.</p>
            <button type="button" class="bouton" :disabled="envoi" @click="voir">Voir le diplôme ({{ demande.photos.length }} photo{{ demande.photos.length > 1 ? 's' : '' }})</button>
          </template>
          <a v-for="(adresse, n) in images" v-else :key="adresse" :href="adresse" target="_blank"><img :src="adresse" :alt="`Diplôme, photo ${n + 1} (ouvrir en grand)`"></a>
        </section>
        <section v-if="demande.statut !== 'refuse'" class="carte bloc" aria-labelledby="titre-decision">
          <h2 id="titre-decision">Décision</h2>
          <p v-if="demande.statut === 'en_attente'" class="aide">Vérifiez que le nom est celui du diplôme, que le tampon et la signature sont lisibles, et que le métier correspond. En cas de doute, appelez l'école ou l'Ordre.</p>
          <form v-if="refus" @submit.prevent="decider(demande.statut === 'valide' ? 'suspendu' : 'refuse')">
            <div class="champ"><label for="motif">Pourquoi ? La personne le lira.</label><input id="motif" v-model="motif" required minlength="3" maxlength="300" placeholder="La photo est floue"></div>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">{{ demande.statut === 'valide' ? 'Suspendre l\'accès' : 'Refuser la demande' }}</button>
              <button type="button" class="bouton bouton-discret" @click="refus = false">Annuler</button>
            </div>
          </form>
          <div v-else class="boutons">
            <button v-if="demande.statut !== 'valide'" type="button" class="bouton" :disabled="envoi" @click="decider('valide')">{{ demande.statut === 'suspendu' ? 'Rétablir l\'accès' : 'Valider ce diplôme' }}</button>
            <button v-if="demande.statut !== 'suspendu'" type="button" class="bouton bouton-discret danger" @click="refus = true">{{ demande.statut === 'valide' ? 'Suspendre l\'accès' : 'Refuser' }}</button>
          </div>
        </section>
      </template>
    </AccesCompte>
  </section>
</template>

<style scoped>
dl { display: grid; grid-template-columns: auto 1fr; gap: 6px 16px; margin: 0 0 16px; }
dt { color: var(--texte-doux); }
dd { margin: 0; font-weight: 600; overflow-wrap: anywhere; }
.antecedent { display: block; }
img { width: 100%; border: 1px solid var(--bordure); border-radius: 10px; margin-bottom: 10px; }
</style>
