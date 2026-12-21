<script setup lang="ts">
import type { InscriptionEquipe, PromotionEquipe, SerieEquipe } from '~/types/formation'

// Une promotion : son code à partager, les demandes à vérifier, puis ses exercices et ses quiz,
// du brouillon à la publication.
useSeoMeta({ title: 'Promotion', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const { estGestionnaire, estRelecteur } = useEquipe()
const promotion = ref<PromotionEquipe | null>(null)
const inscriptions = ref<InscriptionEquipe[]>([])
const series = ref<SerieEquipe[]>([])
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const lien = ref('')
// La série ouverte dans l'éditeur ; « nouvelle » : une page blanche.
const editee = ref<SerieEquipe | 'nouvelle' | null>(null)
const lue = ref<string | null>(null)
const aConfirmer = ref('') // « publier:… » ou « supprimer:… »

const attente = computed(() => inscriptions.value.filter(i => i.statut === 'en_attente'))
const decidees = computed(() => inscriptions.value.filter(i => i.statut !== 'en_attente'))

async function charger() {
  const [toutes, desSeries, desInscriptions] = await Promise.all([
    appeler<PromotionEquipe[]>('/api/v1/equipe/promotions'),
    appeler<SerieEquipe[]>(`/api/v1/equipe/promotions/${id}/series`),
    estGestionnaire.value ? appeler<InscriptionEquipe[]>(`/api/v1/equipe/promotions/${id}/inscriptions`) : [],
  ])
  promotion.value = toutes.find(p => p.id === id) ?? null
  lien.value = promotion.value?.lien_telegram ?? ''
  series.value = desSeries
  inscriptions.value = desInscriptions
}

async function agir(action: () => Promise<string | undefined>) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const suite = await action()
    await charger()
    message.value = suite ?? ''
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
    aConfirmer.value = ''
  }
}

const ouvrir = () => agir(async () => undefined)
const decider = (i: InscriptionEquipe, statut: 'acceptee' | 'refusee') => agir(async () => {
  await appeler(`/api/v1/equipe/inscriptions/${i.id}/decision`, { method: 'POST', body: { statut } })
  return statut === 'acceptee' ? `${i.nom} entre dans la promotion.` : `Demande de ${i.nom} refusée.`
})
const regler = (body: { lien_telegram?: string, est_ouverte?: boolean }) => agir(async () => {
  await appeler(`/api/v1/equipe/promotions/${id}`, { method: 'PATCH', body })
  return 'Promotion mise à jour.'
})
const relire = (s: SerieEquipe) => agir(async () => {
  await appeler(`/api/v1/equipe/series/${s.id}/relecture`, { method: 'POST' })
  return `« ${s.titre} » est relue. L'équipe peut la publier.`
})
const publier = (s: SerieEquipe) => agir(async () => {
  const { prevenus_par_telegram: n } = await appeler<{ prevenus_par_telegram: number }>(`/api/v1/equipe/series/${s.id}/publication`, { method: 'POST' })
  return `« ${s.titre} » est publiée. ${n ? `${n} étudiant${n > 1 ? 's' : ''} prévenu${n > 1 ? 's' : ''} par Telegram.` : 'Personne n\'a été prévenu par Telegram : annoncez-la dans le groupe.'}`
})
const supprimer = (s: SerieEquipe) => agir(async () => {
  await appeler(`/api/v1/equipe/series/${s.id}`, { method: 'DELETE' })
  return `« ${s.titre} » est supprimée.`
})

async function enregistree() {
  editee.value = null
  await agir(async () => 'Brouillon enregistré. Il reste à le faire relire.')
}

const ETATS = { brouillon: 'À relire', relue: 'Relue, à publier', publiee: 'Publiée' }
</script>

<template>
  <section class="conteneur">
    <AccesCompte equipe @pret="ouvrir">
      <p><NuxtLink to="/equipe">Toutes les promotions</NuxtLink></p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <template v-if="promotion">
        <h1>{{ nomPromotion(promotion) }}</h1>
        <p>{{ promotion.ecole }}</p>

        <EditeurSerie
          v-if="editee" :key="editee === 'nouvelle' ? 'nouvelle' : editee.id" :promotion="id"
          :serie="editee === 'nouvelle' ? null : editee" @enregistree="enregistree" @fermer="editee = null"
        />

        <template v-else>
          <section v-if="estGestionnaire" class="carte bloc" aria-labelledby="titre-code">
            <h2 id="titre-code">Inscriptions {{ promotion.est_ouverte ? 'ouvertes' : 'fermées' }}</h2>
            <p>Code à donner aux étudiants : <strong class="code">{{ promotion.code }}</strong></p>
            <form class="lien" @submit.prevent="regler({ lien_telegram: lien })">
              <div class="champ">
                <label for="lien">Lien du groupe Telegram</label>
                <input id="lien" v-model="lien" type="url" placeholder="https://t.me/+…" pattern="https://t\.me/.+">
              </div>
              <button type="submit" class="bouton bouton-secondaire" :disabled="envoi || lien === promotion.lien_telegram">Enregistrer le lien</button>
            </form>
            <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="regler({ est_ouverte: !promotion.est_ouverte })">
              {{ promotion.est_ouverte ? 'Fermer les inscriptions' : 'Rouvrir les inscriptions' }}
            </button>
          </section>

          <section v-if="attente.length" class="carte bloc" aria-labelledby="titre-attente">
            <h2 id="titre-attente">Demandes à vérifier ({{ attente.length }})</h2>
            <p class="aide">Comparez les noms avec la liste de la classe avant d'accepter.</p>
            <ul class="lignes">
              <li v-for="i in attente" :key="i.id">
                <span><strong>{{ i.nom }}</strong><br><span class="aide">{{ i.pseudonyme }} · {{ formaterDateHeure(i.cree_le) }}</span></span>
                <span class="boutons">
                  <button type="button" class="bouton" :disabled="envoi" :aria-label="`Accepter ${i.nom}`" @click="decider(i, 'acceptee')">Accepter</button>
                  <button type="button" class="bouton bouton-discret danger" :disabled="envoi" :aria-label="`Refuser ${i.nom}`" @click="decider(i, 'refusee')">Refuser</button>
                </span>
              </li>
            </ul>
          </section>

          <div class="entete-page">
            <h2 class="titre-series">Exercices et quiz</h2>
            <button v-if="estGestionnaire" type="button" class="bouton" @click="editee = 'nouvelle'; message = ''">Écrire une série</button>
          </div>
          <p v-if="!series.length">Aucune série pour le moment.</p>
          <div class="liste-cartes">
            <article v-for="s in series" :key="s.id" class="carte bloc serie">
              <header>
                <div>
                  <span class="aide">{{ s.type === 'quiz' ? 'Quiz' : 'Exercice' }} · {{ s.questions.length }} question{{ s.questions.length > 1 ? 's' : '' }}</span>
                  <h3>{{ s.titre }}</h3>
                </div>
                <span class="pastille" :class="{ 'pastille-attente': s.statut !== 'publiee' }">{{ ETATS[s.statut] }}</span>
              </header>
              <p class="aide">
                Ouvre le {{ formaterDateHeure(s.ouvre_le) }}<template v-if="s.ferme_le">, ferme le {{ formaterDateHeure(s.ferme_le) }}</template><template v-if="s.secondes_par_question"> · {{ s.secondes_par_question }} s par question</template><template v-if="s.relue_par"> · relue par {{ s.relue_par }}</template>
              </p>
              <ol v-if="lue === s.id" class="questions">
                <li v-for="q in s.questions" :key="q.id">
                  <strong>{{ q.enonce }}</strong>
                  <ul><li v-for="(c, n) in q.choix" :key="n">{{ c }} <strong v-if="q.bonnes.includes(n)" class="juste">Bonne réponse</strong></li></ul>
                  <p v-if="q.explication" class="aide">{{ q.explication }}</p>
                </li>
              </ol>
              <div v-if="aConfirmer.endsWith(s.id)" role="alert">
                <p v-if="aConfirmer.startsWith('publier')">Une fois publiée, la série ne se modifie plus et les étudiants sont prévenus. Publier ?</p>
                <p v-else>Ce brouillon sera supprimé pour toujours. Supprimer ?</p>
                <div class="boutons">
                  <button type="button" class="bouton" :disabled="envoi" @click="aConfirmer.startsWith('publier') ? publier(s) : supprimer(s)">
                    {{ aConfirmer.startsWith('publier') ? 'Oui, publier' : 'Oui, supprimer' }}
                  </button>
                  <button type="button" class="bouton bouton-discret" @click="aConfirmer = ''">Annuler</button>
                </div>
              </div>
              <div v-else class="boutons">
                <button type="button" class="bouton bouton-secondaire" :aria-expanded="lue === s.id" @click="lue = lue === s.id ? null : s.id">
                  {{ lue === s.id ? 'Masquer les questions' : 'Lire les questions' }}
                </button>
                <button v-if="estRelecteur && s.statut === 'brouillon' && lue === s.id" type="button" class="bouton" :disabled="envoi" @click="relire(s)">Valider ces questions et leurs réponses</button>
                <button v-if="estGestionnaire && s.statut === 'relue'" type="button" class="bouton" @click="aConfirmer = `publier:${s.id}`">Publier</button>
                <template v-if="estGestionnaire && s.statut !== 'publiee'">
                  <button type="button" class="bouton bouton-discret" @click="editee = s; message = ''">Modifier</button>
                  <button type="button" class="bouton bouton-discret danger" @click="aConfirmer = `supprimer:${s.id}`">Supprimer</button>
                </template>
              </div>
            </article>
          </div>

          <template v-if="estGestionnaire && decidees.length">
            <h2>Étudiants</h2>
            <div class="carte tableau-defilant etudiants" tabindex="0" role="region" aria-label="Étudiants de la promotion">
              <table class="tableau">
                <thead><tr><th scope="col">Matricule</th><th scope="col">Nom</th><th scope="col">Pseudonyme</th><th scope="col">Accès</th></tr></thead>
                <tbody>
                  <tr v-for="i in decidees" :key="i.id">
                    <td class="matricule">{{ i.matricule ?? '–' }}</td><td>{{ i.nom }}</td><td>{{ i.pseudonyme }}</td>
                    <td>
                      <button v-if="i.statut === 'acceptee'" type="button" class="bouton bouton-discret danger" :disabled="envoi" :aria-label="`Retirer l'accès de ${i.nom}`" @click="decider(i, 'refusee')">Retirer</button>
                      <button v-else type="button" class="bouton bouton-discret" :disabled="envoi" :aria-label="`Accepter ${i.nom}`" @click="decider(i, 'acceptee')">Accepter</button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </template>
        </template>
      </template>
      <p v-else-if="!erreur" class="aide" role="status">{{ envoi ? 'Chargement…' : 'Promotion introuvable.' }}</p>
    </AccesCompte>
  </section>
</template>

<style scoped>
.code { font-size: 1.3rem; letter-spacing: 0.12em; user-select: all; }
.lien { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: end; }
.lien .champ { flex: 1 1 260px; margin: 0; }
.lignes { list-style: none; margin: 0; padding: 0; }
.lignes li { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; padding: 10px 0; border-top: 1px solid var(--bordure); }
.titre-series { margin: 0; }
.serie { margin: 0; }
.serie header { display: flex; flex-wrap: wrap; gap: 8px; justify-content: space-between; align-items: start; }
.serie h3 { margin: 0; }
.questions { display: grid; gap: 14px; padding-left: 1.4em; }
.questions ul { margin: 4px 0; padding-left: 1.1em; }
.juste { color: var(--succes); font-size: 0.85rem; }
.etudiants { padding: 4px 12px; }
.matricule { white-space: nowrap; }
.tableau td { vertical-align: middle; }
</style>
