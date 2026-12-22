<script setup lang="ts">
import type { AnnonceEquipe } from '~/types/professionnels'

// La gestion publie les offres et les formations, et relit celles des professionnels.
useSeoMeta({ title: 'Annonces', robots: 'noindex' })
const { appeler } = useApiProfessionnels()
const { estGestionnaire } = useEquipe()
const annonces = ref<AnnonceEquipe[]>([])
const { saisie, reprendre, corps } = useSaisieAnnonce()
const edition = ref('') // « nouvelle », ou l'identifiant de l'annonce corrigée
const refus = reactive({ annonce: '', motif: '' })
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  annonces.value = await appeler<AnnonceEquipe[]>('/api/v1/equipe/annonces')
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
      <p v-if="charge && !annonces.length && !edition">Aucune annonce. Publiez la première offre d'emploi ou formation.</p>
      <template v-if="!edition">
        <CarteAnnonce v-for="a in annonces" :key="a.id" :annonce="a">
          <template #etat>
            <p>
              <span class="pastille" :class="a.statut === 'publiee' && !estPassee(a) ? 'pastille-succes' : 'pastille-attente'">{{ a.statut === 'publiee' && estPassee(a) ? 'Terminée' : STATUTS_ANNONCE[a.statut] }}</span>
              <span class="aide"> {{ a.type === 'emploi' ? 'Emploi' : 'Formation' }}<template v-if="a.publique"> · catalogue public</template><template v-if="a.auteur"> · proposée par {{ a.auteur }}</template><template v-if="a.motif"> · {{ a.motif }}</template></span>
            </p>
          </template>
          <form v-if="refus.annonce === a.id" @submit.prevent="faire(a, 'refus', 'proposition refusée.')">
            <div class="champ"><label :for="`motif-${a.id}`">Pourquoi ? La personne le lira.</label><input :id="`motif-${a.id}`" v-model="refus.motif" required minlength="3" maxlength="300"></div>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">Refuser l'annonce</button>
              <button type="button" class="bouton bouton-discret" @click="refus.annonce = ''">Annuler</button>
            </div>
          </form>
          <div v-else class="boutons">
            <button v-if="a.statut !== 'publiee'" type="button" class="bouton" :disabled="envoi" @click="faire(a, 'publication', 'en ligne.')">{{ a.statut === 'proposee' ? 'Publier' : 'Remettre en ligne' }}</button>
            <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="editer(a)">Corriger</button>
            <button v-if="a.statut === 'proposee'" type="button" class="bouton bouton-discret danger" @click="refus.annonce = a.id; refus.motif = ''">Refuser</button>
            <button v-if="a.statut === 'publiee'" type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="faire(a, 'pourvue', 'pourvue, elle ne se voit plus.')">Pourvue</button>
            <button v-if="a.statut === 'publiee'" type="button" class="bouton bouton-discret danger" :disabled="envoi" @click="faire(a, 'retrait', 'retirée du site.')">Retirer</button>
          </div>
        </CarteAnnonce>
      </template>
    </AccesCompte>
  </section>
</template>
