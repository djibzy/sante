<script setup lang="ts">
import type { FicheEquipe } from '~/types/formation'

// Les fiches de cours : courtes, relues comme les questions, puis montrées aux étudiants.
useSeoMeta({ title: 'Fiches de cours', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const { estGestionnaire, estRelecteur } = useEquipe()
const fiches = ref<FicheEquipe[]>([])
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  fiches.value = await appeler<FicheEquipe[]>(`/api/v1/equipe/promotions/${id}/fiches`)
})
const editee = ref('') // « nouvelle », ou la fiche ouverte
const saisie = reactive({ titre: '', contenu: '' })
const remarque = reactive({ fiche: '', texte: '' })
const aSupprimer = ref('')
const ETATS = { brouillon: 'À relire', relue: 'Relue, à publier', publiee: 'Publiée' }

function editer(f: FicheEquipe | null) {
  Object.assign(saisie, { titre: f?.titre ?? '', contenu: f?.contenu ?? '' })
  editee.value = f?.id ?? 'nouvelle'
  message.value = erreur.value = ''
}
const enregistrer = () => agir(async () => {
  const nouvelle = editee.value === 'nouvelle'
  await appeler(nouvelle ? `/api/v1/equipe/promotions/${id}/fiches` : `/api/v1/equipe/fiches/${editee.value}`, { method: nouvelle ? 'POST' : 'PUT', body: { ...saisie } })
  editee.value = ''
  return 'Fiche enregistrée. Il reste à la faire relire.'
})
const poster = (f: FicheEquipe, chemin: string, suite: string, body?: Record<string, unknown>) => agir(async () => {
  await appeler(`/api/v1/equipe/fiches/${f.id}/${chemin}`, { method: 'POST', body })
  remarque.fiche = remarque.texte = ''
  return suite
})
const supprimer = (f: FicheEquipe) => agir(async () => {
  await appeler(`/api/v1/equipe/fiches/${f.id}`, { method: 'DELETE' })
  return `« ${f.titre} » est supprimée.`
})
</script>

<template>
  <section class="conteneur">
    <AccesCompte equipe @pret="ouvrir">
      <OngletsPromotion :id="id" />
      <div class="entete-page">
        <h1>Fiches de cours</h1>
        <button v-if="estGestionnaire && !editee" type="button" class="bouton" @click="editer(null)">Écrire une fiche</button>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <form v-if="editee" class="carte bloc" @submit.prevent="enregistrer">
        <div class="champ"><label for="titre">Titre</label><input id="titre" v-model="saisie.titre" required minlength="3" maxlength="160"></div>
        <div class="champ"><label for="contenu">Contenu</label><textarea id="contenu" v-model="saisie.contenu" rows="14" required minlength="20" maxlength="6000" /><span class="aide">Une page au plus, avec des lignes vides entre les idées. Jamais le cas d'un vrai patient.</span></div>
        <p v-if="editee !== 'nouvelle'" class="aide">Une fiche publiée se cache aux étudiants jusqu'à sa nouvelle relecture.</p>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Enregistrer la fiche</button>
          <button type="button" class="bouton bouton-discret" @click="editee = ''">Annuler</button>
        </div>
      </form>

      <template v-else>
        <p v-if="charge && !fiches.length">Aucune fiche pour le moment. Une fiche courte aide à comprendre une question ratée : on l'ouvre depuis la correction.</p>
        <article v-for="f in fiches" :key="f.id" class="carte bloc">
          <div class="entete-page">
            <h2>{{ f.titre }}</h2>
            <span class="pastille" :class="{ 'pastille-attente': f.statut !== 'publiee' }">{{ ETATS[f.statut] }}</span>
          </div>
          <p v-if="f.relue_par" class="aide">Relue par {{ f.relue_par }}</p>
          <p v-if="f.remarque" class="alerte alerte-erreur">À corriger : {{ f.remarque }}</p>
          <details :open="estRelecteur && f.statut === 'brouillon'"><summary>Lire la fiche</summary><p class="contenu">{{ f.contenu }}</p></details>
          <form v-if="remarque.fiche === f.id" @submit.prevent="poster(f, 'remarque', 'Votre remarque est envoyée à l\'équipe.', { texte: remarque.texte })">
            <div class="champ"><label :for="`remarque-${f.id}`">Que faut-il corriger ?</label><textarea :id="`remarque-${f.id}`" v-model="remarque.texte" rows="2" required minlength="3" maxlength="500" /></div>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">Envoyer ma remarque</button>
              <button type="button" class="bouton bouton-discret" @click="remarque.fiche = ''">Annuler</button>
            </div>
          </form>
          <div v-else-if="aSupprimer === f.id" class="boutons" role="alert">
            <button type="button" class="bouton" :disabled="envoi" @click="aSupprimer = ''; supprimer(f)">Oui, supprimer la fiche</button>
            <button type="button" class="bouton bouton-discret" @click="aSupprimer = ''">La garder</button>
          </div>
          <div v-else class="boutons">
            <template v-if="estRelecteur">
              <button v-if="f.statut === 'brouillon'" type="button" class="bouton" :disabled="envoi" @click="poster(f, 'relecture', `« ${f.titre} » est relue. L'équipe peut la publier.`)">Valider la fiche</button>
              <button type="button" class="bouton bouton-secondaire" @click="Object.assign(remarque, { fiche: f.id, texte: '' })">Signaler une erreur</button>
            </template>
            <template v-if="estGestionnaire">
              <button v-if="f.statut === 'relue'" type="button" class="bouton" :disabled="envoi" @click="poster(f, 'publication', `« ${f.titre} » est publiée.`)">Publier la fiche</button>
              <button type="button" class="bouton bouton-discret" :aria-label="`Modifier « ${f.titre} »`" @click="editer(f)">Modifier</button>
              <button type="button" class="bouton bouton-discret danger" :aria-label="`Supprimer « ${f.titre} »`" @click="aSupprimer = f.id">Supprimer</button>
            </template>
          </div>
        </article>
      </template>
    </AccesCompte>
  </section>
</template>

<style scoped>
.entete-page h2 { margin: 0; }
details { margin-bottom: 12px; }
summary { cursor: pointer; font-weight: 650; }
.contenu { white-space: pre-line; overflow-wrap: anywhere; }
</style>
