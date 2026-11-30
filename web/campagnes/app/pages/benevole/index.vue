<script setup lang="ts">
import type { EspaceBenevole, Mission } from '~/types/campagnes'

// L'espace du bénévole : ses missions de terrain (lieu, heure, référent), sa réponse, et sa
// fiche telle que la coordination la voit. Rien des autres bénévoles.
useSeoMeta({ title: 'Mes missions', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const espace = ref<EspaceBenevole | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const decline = ref<string | null>(null)

const aVenir = computed(() => (espace.value?.missions ?? []).filter(m => m.statut !== 'annulee' && m.statut !== 'realisee'))
const passees = computed(() => (espace.value?.missions ?? []).filter(m => m.statut === 'annulee' || m.statut === 'realisee'))

async function charger() {
  try {
    espace.value = await appeler<EspaceBenevole>('/api/v1/espace-benevole')
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function repondre(m: Mission, reponse: 'accepter' | 'decliner') {
  if (reponse === 'decliner' && decline.value !== m.id) {
    decline.value = m.id
    return
  }
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/espace-benevole/missions/${m.id}/reponse`, {
      method: 'POST', body: { reponse, revision_attendue: m.revision },
    })
    message.value = reponse === 'accepter'
      ? 'Merci : votre présence est confirmée.'
      : 'C\'est noté : votre référent voit que vous ne pouvez pas.'
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
    decline.value = null
    await charger()
  }
}

quandPret(charger, ['benevole'])
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="['benevole']">
      <h1>Mes missions</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <template v-if="espace">
        <p class="rappel">
          Bonjour {{ espace.profil.prenom }}.
          {{ espace.campagnes.length > 1 ? 'Vos campagnes' : 'Votre campagne' }} : {{ espace.campagnes.map(c => c.nom).join(', ') || 'aucune pour le moment' }}.
          <NuxtLink to="/benevole/digital">Voir les missions digitales</NuxtLink>
        </p>

        <h2>Sur le terrain</h2>
        <p v-if="!aVenir.length" class="aide">Aucune mission de terrain à venir. Votre référent vous en confiera ici.</p>
        <div class="liste-cartes">
          <article v-for="m in aVenir" :key="m.id" class="carte ligne">
            <header>
              <h3>{{ m.titre }}</h3>
              <span class="pastille" :class="{ 'pastille-accent': m.statut === 'proposee', 'pastille-succes': m.statut !== 'proposee' }">{{ m.statut === 'proposee' ? 'À confirmer' : m.libelle_statut }}</span>
            </header>
            <p><strong>{{ jourLong(m.jour) }}</strong> {{ creneau(m.heure_debut, m.heure_fin) }}</p>
            <p>{{ m.lieu || 'Lieu à préciser' }} · référent : {{ m.referent }}</p>
            <p class="aide">{{ m.nom_campagne }}</p>
            <template v-if="m.peut_repondre">
              <p v-if="!m.jour" class="aide">Votre référent doit encore fixer la date : vous confirmerez ensuite.</p>
              <div class="boutons">
                <button v-if="m.reponse !== 'acceptee' && m.jour" type="button" class="bouton" :disabled="envoi" @click="repondre(m, 'accepter')">Je confirme ma présence</button>
                <span v-else-if="m.reponse === 'acceptee'">Vous avez confirmé.</span>
                <button type="button" class="bouton" :class="decline === m.id ? 'bouton-danger bouton-petit' : 'bouton-discret'" :disabled="envoi" @click="repondre(m, 'decliner')">{{ decline === m.id ? 'Oui, je ne peux pas venir' : 'Je ne peux pas' }}</button>
                <button v-if="decline === m.id" type="button" class="bouton bouton-discret" @click="decline = null">Annuler</button>
              </div>
            </template>
          </article>
        </div>

        <template v-if="passees.length">
          <h2>Missions passées ou annulées</h2>
          <div class="liste-cartes">
            <article v-for="m in passees" :key="m.id" class="carte ligne passee">
              <header><h3>{{ m.titre }}</h3><span class="pastille" :class="m.statut === 'realisee' ? 'pastille-succes' : 'pastille-attente'">{{ m.libelle_statut }}</span></header>
              <p class="aide">{{ jourLong(m.jour) }} · {{ m.lieu }} · {{ m.nom_campagne }}</p>
            </article>
          </div>
        </template>

        <h2>Ma fiche</h2>
        <div class="carte fiche">
          <dl class="definitions">
            <div><dt>Nom</dt><dd>{{ espace.profil.prenom }} {{ espace.profil.nom }}</dd></div>
            <div><dt>Téléphone de coordination</dt><dd>{{ espace.profil.telephone ? formaterTelephone(espace.profil.telephone) : 'Non renseigné' }}</dd></div>
            <div><dt>Zone</dt><dd>{{ espace.profil.zone || 'Non renseignée' }}</dd></div>
            <div><dt>Équipe</dt><dd>{{ espace.profil.equipe || 'Non renseignée' }}</dd></div>
            <div><dt>Rôle</dt><dd>{{ espace.profil.role || 'Non renseigné' }}</dd></div>
            <div><dt>Disponibilités</dt><dd>{{ espace.profil.disponibilites.map(d => d.libelle).join(', ') || 'Non renseignées' }}</dd></div>
          </dl>
          <p class="aide">C'est tout ce que la coordination garde sur vous. Pour corriger ou faire supprimer votre fiche, voyez votre responsable. {{ espace.avertissement }}</p>
        </div>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
h1 { font-size: 1.6rem; }
h2 { font-size: 1.2rem; margin: 1.6rem 0 0.6rem; }
.passee { background: var(--fond-doux); box-shadow: none; }
</style>
