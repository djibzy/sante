<script setup lang="ts">
import type { Projet, Publication } from '~/types/prestations'
import { classeProjet, classePublication } from '~/types/prestations'

// Le projet du studio vu par la structure : accepter l'offre, donner son accord sur chaque
// publication, lire le bilan du mois. Rien n'est coché ni signé d'avance.
useSeoMeta({ title: 'Mon projet', robots: 'noindex' })
const route = useRoute()
const reference = computed(() => String(route.params.reference))
const { cle, donnees: projet, erreur, envoi, repondre } = usePageDuLien<Projet>(() => `/api/v1/projet/${reference.value}`)
const nom = ref('')
const remarque = ref('')
const refuse = ref(false)
const aRevoir = ref<string | null>(null)
const aValider = computed(() => (projet.value?.publications ?? []).filter(p => p.statut === 'proposee'))
const autres = computed(() => (projet.value?.publications ?? []).filter(p => p.statut !== 'proposee'))

async function decider(accepte: boolean) {
  if (await repondre('/reponse', { accepte, nom: nom.value, remarque: remarque.value })) remarque.value = ''
}

async function juger(p: Publication, valide: boolean) {
  const suite = `/publications/${p.id}/decision`
  if (await repondre(suite, { valide, nom: nom.value, remarque: valide ? '' : remarque.value, version: p.version })) {
    remarque.value = ''
    aRevoir.value = null
  }
}
</script>

<template>
  <section class="conteneur page-projet">
    <h1>{{ projet?.libelle_service ?? 'Votre projet' }} <span class="aide">{{ projet ? `${projet.structure}, ` : '' }}projet {{ reference }}</span></h1>
    <p v-if="!cle" class="alerte alerte-erreur" role="alert">Ce lien est incomplet. Ouvrez-le depuis le message que nous vous avons envoyé.</p>
    <template v-if="projet">
      <section class="carte bloc pile" aria-labelledby="titre-offre">
        <div class="boutons"><h2 id="titre-offre">Notre offre</h2><span v-if="projet.statut !== 'envoyee'" :class="classeProjet(projet.statut)">{{ projet.libelle_statut }}</span></div>
        <p class="texte">{{ projet.offre }}</p>
        <p class="montant">{{ formaterFcfa(projet.montant) }}{{ projet.forme === 'mensuel' ? ' par mois' : '' }}</p>
        <p v-if="projet.statut === 'brouillon'" class="alerte alerte-info">Nous retouchons cette offre : vous recevrez un nouveau lien.</p>
        <p v-if="projet.reponse_le && projet.statut !== 'envoyee'" class="aide">{{ projet.statut === 'refusee' ? 'Refusée' : 'Acceptée' }} par {{ projet.reponse_par }} le {{ formaterDateHeure(projet.reponse_le) }}.</p>
        <form v-if="projet.statut === 'envoyee'" @submit.prevent="decider(!refuse)">
          <div class="champ"><label for="nom">Votre nom et votre fonction</label><input id="nom" v-model="nom" required minlength="2" maxlength="120" autocomplete="name"></div>
          <div v-if="refuse" class="champ"><label for="remarque">Ce qui ne va pas <span class="aide">(facultatif)</span></label><textarea id="remarque" v-model="remarque" rows="2" maxlength="1000" /></div>
          <p class="aide">Votre nom, la date et le texte de l'offre sont gardés.</p>
          <div v-if="!refuse" class="boutons">
            <button type="submit" class="bouton" :disabled="envoi">J'accepte cette offre</button>
            <button type="button" class="bouton bouton-discret" @click="refuse = true">Refuser</button>
          </div>
          <div v-else class="boutons">
            <button type="submit" class="bouton" :disabled="envoi">Refuser l'offre</button>
            <button type="button" class="bouton bouton-discret" @click="refuse = false">Revenir</button>
          </div>
        </form>
      </section>

      <section v-if="projet.publications.length" class="carte bloc pile" aria-labelledby="titre-publications">
        <h2 id="titre-publications">Publications</h2>
        <template v-if="aValider.length">
          <p>{{ aValider.length > 1 ? `${aValider.length} attendent` : 'Une attend' }} votre accord. Rien ne paraît sans lui.</p>
          <div class="champ"><label for="nom-accord">Votre nom et votre fonction</label><input id="nom-accord" v-model="nom" maxlength="120" autocomplete="name"></div>
        </template>
        <article v-for="p in [...aValider, ...autres]" :key="p.id" class="publication pile">
          <div class="boutons"><strong>{{ p.libelle_jour }}, {{ p.libelle_canal }}</strong> <span :class="classePublication(p.statut)">{{ p.libelle_statut }}</span></div>
          <p class="texte">{{ p.texte }}</p>
          <p v-if="p.lien_visuel"><a :href="p.lien_visuel" target="_blank" rel="noopener noreferrer">Voir le visuel</a></p>
          <p v-if="p.statut === 'a_revoir'" class="aide">Vous avez demandé : {{ p.remarque }}</p>
          <template v-if="p.statut === 'proposee' && projet.statut === 'acceptee'">
            <form v-if="aRevoir === p.id" @submit.prevent="juger(p, false)">
              <div class="champ"><label :for="`revoir-${p.id}`">Ce qu'il faut changer</label><textarea :id="`revoir-${p.id}`" v-model="remarque" rows="2" required minlength="3" maxlength="1000" /></div>
              <div class="boutons">
                <button type="submit" class="bouton" :disabled="envoi || nom.trim().length < 2">Demander ce changement</button>
                <button type="button" class="bouton bouton-discret" @click="aRevoir = null">Revenir</button>
              </div>
            </form>
            <div v-else class="boutons">
              <button type="button" class="bouton" :disabled="envoi || nom.trim().length < 2" @click="juger(p, true)">D'accord pour publier</button>
              <button type="button" class="bouton bouton-secondaire" @click="aRevoir = p.id">À revoir</button>
              <span v-if="nom.trim().length < 2" class="aide">Écrivez d'abord votre nom, plus haut.</span>
            </div>
          </template>
        </article>
        <p class="aide">{{ projet.aucun_patient }}</p>
      </section>

      <section v-if="projet.bilans.length" class="carte bloc pile" aria-labelledby="titre-bilans">
        <h2 id="titre-bilans">Bilans</h2>
        <BilansStudio :bilans="projet.bilans" />
      </section>
    </template>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
  </section>
</template>

<style scoped>
.page-projet { max-width: 720px; display: grid; gap: 16px; }
h1, .page-projet > .alerte { margin: 0; }
h1 .aide { display: block; font-size: 1rem; font-weight: 500; }
.bloc { padding: 16px; }
.bloc h2 { margin: 0; font-size: 1.15rem; }
.texte { white-space: pre-wrap; overflow-wrap: anywhere; }
.montant { font-size: 1.4rem; font-weight: 800; }
.publication { border-top: 1px solid var(--bordure); padding-top: 10px; }
</style>
