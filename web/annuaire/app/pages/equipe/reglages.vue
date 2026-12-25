<script setup lang="ts">
import type { Ferie } from '~/types/annuaire'

// Les fêtes dont la date change chaque année, et le nom de chaque besoin dit en bambara.
useSeoMeta({ title: 'Fêtes et voix', robots: 'noindex' })
const { appeler } = useApiAnnuaire()
const { referentiel, relire } = await useReferentiel()
const feries = ref<Ferie[]>([])
const jour = ref('')
const nom = ref('')
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  feries.value = await appeler<Ferie[]>('/api/v1/equipe/feries')
})
const nomJour = (iso: string) => new Date(`${iso}T00:00:00Z`).toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' })

async function ajouter() {
  const reussi = await agir(async () => {
    await appeler('/api/v1/equipe/feries', { method: 'POST', body: { jour: jour.value, nom: nom.value } })
    return 'Fête ajoutée. Ce jour-là, les centres concernés s\'affichent fermés.'
  })
  if (reussi) jour.value = nom.value = ''
}
const retirer = (f: Ferie) => agir(async () => {
  await appeler(`/api/v1/equipe/feries/${f.id}`, { method: 'DELETE' })
  return `${f.nom} : retirée.`
})
function enregistrer(code: string, evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  const fichier = champ.files?.[0]
  champ.value = ''
  if (!fichier) return
  void agir(async () => {
    const corps = new FormData()
    corps.append('fichier', fichier)
    await appeler(`/api/v1/equipe/voix/${code}`, { method: 'PUT', body: corps })
    versions.value[code] = (versions.value[code] ?? 0) + 1
    await relire()
    return 'Enregistrement gardé. Écoutez-le : il est déjà sur le site.'
  })
}
const versions = ref<Record<string, number>>({}) // un nouvel enregistrement remplace l'ancien au lecteur
const retirerVoix = (code: string) => agir(async () => {
  await appeler(`/api/v1/equipe/voix/${code}`, { method: 'DELETE' })
  await relire()
  return 'Enregistrement retiré.'
})
</script>

<template>
  <section class="conteneur etroit ecran">
    <AccesEquipe gestion @pret="ouvrir">
      <OngletsEquipe />
      <h1>Fêtes et voix</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <section class="carte bloc">
        <h2>Jours fériés</h2>
        <p>Les fêtes à date fixe sont déjà là. Ajoutez celles dont la date change (Ramadan, Tabaski, Maouloud, baptême du Prophète) quand elle est annoncée.</p>
        <form class="grille-champs" @submit.prevent="ajouter">
          <div class="champ"><label for="jour">Jour</label><input id="jour" v-model="jour" type="date" required></div>
          <div class="champ"><label for="nom-fete">Nom de la fête</label><input id="nom-fete" v-model="nom" minlength="3" maxlength="80" placeholder="Tabaski" required></div>
          <div><button type="submit" class="bouton" :disabled="envoi">Ajouter</button></div>
        </form>
        <ul v-if="charge" class="lignes">
          <li v-for="f in feries" :key="f.jour">
            <span><strong>{{ f.nom }}</strong><br><span class="aide">{{ nomJour(f.jour) }}</span></span>
            <button v-if="f.id" type="button" class="bouton bouton-discret danger" :disabled="envoi" :aria-label="`Retirer ${f.nom}`" @click="retirer(f)">Retirer</button>
          </li>
        </ul>
      </section>
      <section class="carte bloc">
        <h2>Les besoins, dits en bambara</h2>
        <p>Dites le nom du besoin et ce qu'on y trouve, en quelques secondes, avec le dictaphone du téléphone ou un message vocal WhatsApp. Un bouton pour écouter paraît alors sur le site. MP3, M4A ou OGG, 1 Mo au plus.</p>
        <ul class="lignes">
          <li v-for="s in referentiel?.services" :key="s.code">
            <strong>{{ s.nom }}</strong>
            <span class="boutons">
              <span v-if="s.voix" class="ecoute"><EcouterBesoin :key="versions[s.code] ?? 0" :code="s.code" :nom="s.nom" /></span>
              <label class="bouton bouton-secondaire">{{ s.voix ? 'Remplacer' : 'Ajouter' }}<span class="visuellement-cache"> la voix : {{ s.nom }}</span><input type="file" accept="audio/*,.mp3,.m4a,.ogg,.opus" class="visuellement-cache" :disabled="envoi" @change="enregistrer(s.code, $event)"></label>
              <button v-if="s.voix" type="button" class="bouton bouton-discret danger" :disabled="envoi" :aria-label="`Retirer la voix : ${s.nom}`" @click="retirerVoix(s.code)">Retirer</button>
            </span>
          </li>
        </ul>
      </section>
    </AccesEquipe>
  </section>
</template>

<style scoped>
h2 { margin: 0 0 12px; }
.lignes { margin: 8px 0 0; padding: 0; list-style: none; }
.lignes li { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; min-height: 60px; padding: 8px 0; border-top: 1px solid var(--bordure); }
.ecoute { position: relative; width: 56px; height: 56px; }
label.bouton { position: relative; }
label.bouton:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
</style>
