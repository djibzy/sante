<script setup lang="ts">
import type { AnnonceEquipe } from '~/types/professionnels'

// La gestion publie les offres et les formations, et relit celles des professionnels.
useSeoMeta({ title: 'Annonces', robots: 'noindex' })
const { appeler } = useApiProfessionnels()
const { estGestionnaire } = useEquipe()
const annonces = ref<AnnonceEquipe[]>([])
const { saisie, reprendre, corps } = useSaisieAnnonce()
const filtres = reactive({ q: '', type: '', statut: '' })
const filtre = computed(() => Object.values(filtres).some(Boolean))
const { relire } = useAttente()
const avant = reactive({ annonce: '', jusqu_au: '' })
const edition = ref('') // « nouvelle », ou l'identifiant de l'annonce corrigée
const refus = reactive({ annonce: '', motif: '' })
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  annonces.value = await appeler<AnnonceEquipe[]>('/api/v1/equipe/annonces', { query: Object.fromEntries(Object.entries(filtres).filter(([, v]) => v)) })
  void relire()
})

function editer(a?: AnnonceEquipe) {
  reprendre(a)
  edition.value = a?.id ?? 'nouvelle'
  message.value = ''
  void nextTick(() => document.getElementById('titre')?.focus())
}
async function enregistrer() {
  const nouvelle = edition.value === 'nouvelle'
  const reussi = await agir(async () => {
    await appeler(`/api/v1/equipe/annonces${nouvelle ? '' : `/${edition.value}`}`, { method: nouvelle ? 'POST' : 'PUT', body: corps() })
    return nouvelle ? 'Annonce publiée. Les professionnels concernés sont prévenus.' : 'Annonce corrigée.'
  })
  if (reussi) edition.value = ''
}
const faire = (a: AnnonceEquipe, action: 'publication' | 'retrait' | 'refus' | 'pourvue', suite: string) => agir(async () => {
  await appeler(`/api/v1/equipe/annonces/${a.id}/${action}`, { method: 'POST', body: action === 'refus' ? { motif: refus.motif } : undefined })
  refus.annonce = refus.motif = ''
  return `« ${a.titre} » : ${suite}`
})
const placer = (a: AnnonceEquipe, jusqu_au: string | null) => agir(async () => {
  await appeler(`/api/v1/equipe/annonces/${a.id}/mise-en-avant`, { method: 'POST', body: { jusqu_au } })
  avant.annonce = ''
  return jusqu_au ? `« ${a.titre} » est en tête du catalogue, avec la mention « Annonce payée ».` : `« ${a.titre} » a repris sa place.`
})
const enAvant = (a: AnnonceEquipe) => !!a.mise_en_avant_jusqu_au && a.mise_en_avant_jusqu_au >= aujourdhui()
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte equipe @pret="estGestionnaire && ouvrir()">
      <OngletsEquipe />
      <div class="entete-page">
        <h1>Annonces</h1>
        <button v-if="estGestionnaire && !edition" type="button" class="bouton" @click="editer()">Nouvelle annonce</button>
      </div>
      <p v-if="!estGestionnaire">Cet écran est réservé à la gestion.</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <form v-if="edition" class="carte bloc" @submit.prevent="enregistrer">
        <h2>{{ edition === 'nouvelle' ? 'Nouvelle annonce' : 'Corriger l\'annonce' }}</h2>
        <ChampsAnnonce v-model="saisie" />
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">{{ edition === 'nouvelle' ? 'Publier l\'annonce' : 'Enregistrer' }}</button>
          <button type="button" class="bouton bouton-discret" @click="edition = ''">Annuler</button>
        </div>
      </form>
      <form v-if="estGestionnaire && !edition" class="grille-champs" role="search" @submit.prevent="ouvrir">
        <div class="champ"><label for="cherche">Chercher</label><input id="cherche" v-model="filtres.q" type="search" maxlength="80" placeholder="Titre, structure ou ville" @search="ouvrir"></div>
        <div class="champ"><label for="filtre-type">Type</label><select id="filtre-type" v-model="filtres.type" @change="ouvrir"><option value="">Tous</option><option value="emploi">Emplois</option><option value="formation">Formations</option></select></div>
        <div class="champ"><label for="filtre-etat">État</label><select id="filtre-etat" v-model="filtres.statut" @change="ouvrir"><option value="">Tous</option><option v-for="(nom, cle) in STATUTS_ANNONCE" :key="cle" :value="cle">{{ nom }}</option></select></div>
      </form>
      <p v-if="charge && !annonces.length && filtre && !edition" role="status">Aucune annonce avec ces choix.</p>
      <p v-else-if="charge && !annonces.length && !edition">Aucune annonce. Publiez la première offre d'emploi ou formation.</p>
      <template v-if="!edition">
        <CarteAnnonce v-for="a in annonces" :key="a.id" :annonce="a">
          <template #etat>
            <p>
              <span class="pastille" :class="a.statut === 'publiee' && !estPassee(a) ? 'pastille-succes' : 'pastille-attente'">{{ a.statut === 'publiee' && estPassee(a) ? 'Terminée' : STATUTS_ANNONCE[a.statut] }}</span>
              <span class="aide"> {{ a.type === 'emploi' ? 'Emploi' : 'Formation' }}<template v-if="a.publique"> · catalogue public</template><template v-if="a.auteur"> · proposée par {{ a.auteur }}<template v-if="a.employeur"> (employeur, sans diplôme vérifié)</template></template><template v-if="enAvant(a)"> · mise en avant jusqu'au {{ formaterDate(a.mise_en_avant_jusqu_au!) }}</template><template v-if="a.motif"> · {{ a.motif }}</template></span>
            </p>
          </template>
          <form v-if="refus.annonce === a.id" @submit.prevent="faire(a, 'refus', 'proposition refusée.')">
            <div class="champ"><label :for="`motif-${a.id}`">Pourquoi ? La personne le lira.</label><input :id="`motif-${a.id}`" v-model="refus.motif" required minlength="3" maxlength="300"></div>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">Refuser l'annonce</button>
              <button type="button" class="bouton bouton-discret" @click="refus.annonce = ''">Annuler</button>
            </div>
          </form>
          <form v-else-if="avant.annonce === a.id" @submit.prevent="placer(a, avant.jusqu_au)">
            <div class="champ"><label :for="`avant-${a.id}`">En tête du catalogue jusqu'au</label><input :id="`avant-${a.id}`" v-model="avant.jusqu_au" type="date" required :min="aujourdhui()"><span class="aide">L'organisateur vous paie directement. Tout le monde verra « Annonce payée ».</span></div>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">Mettre en avant</button>
              <button type="button" class="bouton bouton-discret" @click="avant.annonce = ''">Annuler</button>
            </div>
          </form>
          <div v-else class="boutons">
            <button v-if="a.statut !== 'publiee'" type="button" class="bouton" :disabled="envoi" @click="faire(a, 'publication', 'en ligne.')">{{ a.statut === 'proposee' ? 'Publier' : 'Remettre en ligne' }}</button>
            <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="editer(a)">Corriger</button>
            <button v-if="a.statut === 'proposee'" type="button" class="bouton bouton-discret danger" @click="refus.annonce = a.id; refus.motif = ''">Refuser</button>
            <button v-if="a.statut === 'publiee'" type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="faire(a, 'pourvue', 'pourvue, elle ne se voit plus.')">Pourvue</button>
            <template v-if="a.statut === 'publiee' && a.publique">
              <button v-if="enAvant(a)" type="button" class="bouton bouton-discret" :disabled="envoi" @click="placer(a, null)">Ne plus mettre en avant</button>
              <button v-else type="button" class="bouton bouton-discret" @click="avant.annonce = a.id; avant.jusqu_au = ''">Mettre en avant</button>
            </template>
            <button v-if="a.statut === 'publiee'" type="button" class="bouton bouton-discret danger" :disabled="envoi" @click="faire(a, 'retrait', 'retirée du site.')">Retirer</button>
          </div>
          <ListeInscrits v-if="a.inscrits" :chemin="`/api/v1/equipe/annonces/${a.id}/inscrits`" :nombre="a.inscrits" />
        </CarteAnnonce>
      </template>
    </AccesCompte>
  </section>
</template>
