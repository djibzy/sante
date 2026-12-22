<script setup lang="ts">
import type { InscriptionEquipe, PromotionEquipe, SerieEquipe } from '~/types/formation'

// Une promotion : son code à partager, les demandes à vérifier, puis ses exercices et ses quiz,
// du brouillon à la publication.
useSeoMeta({ title: 'Promotion', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const { estGestionnaire, estRelecteur } = useEquipe()
const promotion = ref<PromotionEquipe | null>(null)
const autres = ref<PromotionEquipe[]>([]) // où une série peut être copiée
const inscriptions = ref<InscriptionEquipe[]>([])
const series = ref<SerieEquipe[]>([])
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const lien = ref('')
const packs = usePacksConnus()
const communautes = useCommunautesConnues()
const estCommunaute = computed(() => promotion.value?.genre === 'communaute')
const estPack = computed(() => promotion.value?.genre === 'pack')
// La série ouverte dans l'éditeur ; « nouvelle » : une page blanche.
const editee = ref<SerieEquipe | 'nouvelle' | null>(null)
const lue = ref<string | null>(null)
const aConfirmer = ref('') // « publier:… », « supprimer:… » ou « copier:… »
const cible = ref('')

const attente = computed(() => inscriptions.value.filter(i => i.statut === 'en_attente'))
const decidees = computed(() => inscriptions.value.filter(i => i.statut !== 'en_attente'))

async function charger() {
  const [toutes, desSeries, desInscriptions] = await Promise.all([
    appeler<PromotionEquipe[]>('/api/v1/equipe/promotions'),
    appeler<SerieEquipe[]>(`/api/v1/equipe/promotions/${id}/series`),
    estGestionnaire.value ? appeler<InscriptionEquipe[]>(`/api/v1/equipe/promotions/${id}/inscriptions`) : [],
  ])
  promotion.value = toutes.find(p => p.id === id) ?? null
  if (estPack.value && !packs.value.includes(id)) packs.value = [...packs.value, id]
  if (estCommunaute.value && !communautes.value.includes(id)) communautes.value = [...communautes.value, id]
  autres.value = toutes.filter(p => p.id !== id)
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

const copier = (s: SerieEquipe) => agir(async () => {
  await appeler(`/api/v1/equipe/series/${s.id}/copie`, { method: 'POST', body: { promotion_id: cible.value } })
  const vers = autres.value.find(p => p.id === cible.value)
  return `« ${s.titre} » est copiée en brouillon${vers ? ` : ${nomPromotion(vers)}` : ''}. Vérifiez ses dates, puis faites-la relire.`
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
      <OngletsPromotion :id="id" />
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <template v-if="promotion">
        <h1>{{ nomPromotion(promotion) }}</h1>
        <p>{{ estPack ? promotion.filiere : promotion.ecole }}</p>

        <EditeurSerie
          v-if="editee" :key="editee === 'nouvelle' ? 'nouvelle' : editee.id" :promotion="id" :pack="estPack"
          :serie="editee === 'nouvelle' ? null : editee" @enregistree="enregistree" @fermer="editee = null"
        />

        <template v-else>
          <GestionPack v-if="estPack && estGestionnaire" :key="promotion.id" :pack="promotion" :inscriptions="inscriptions" :envoi="envoi" @agir="agir" />
          <section v-else-if="estGestionnaire" class="carte bloc" aria-labelledby="titre-code">
            <h2 id="titre-code">Inscriptions {{ promotion.est_ouverte ? 'ouvertes' : 'fermées' }}</h2>
            <p v-if="estCommunaute">Les étudiants de toutes les écoles s'inscrivent sur <NuxtLink to="/staffs">la page des staffs</NuxtLink>.</p>
            <p v-else>Code à donner aux étudiants : <strong class="code">{{ promotion.code }}</strong></p>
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

          <section v-if="attente.length && !estPack" class="carte bloc" aria-labelledby="titre-attente">
            <h2 id="titre-attente">Demandes à vérifier ({{ attente.length }})</h2>
            <p class="aide">{{ estCommunaute ? 'Acceptez les étudiants en santé de cette année. Au moindre doute, appelez avant.' : 'Comparez les noms avec la liste de la classe avant d\'accepter.' }}</p>
            <ul class="lignes">
              <li v-for="i in attente" :key="i.id">
                <span><strong>{{ i.nom }}</strong><br><span class="aide"><template v-if="i.ecole">{{ i.ecole }}, {{ i.filiere }}<br></template>{{ i.pseudonyme }} · {{ formaterDateHeure(i.cree_le) }}</span></span>
                <span class="boutons">
                  <button type="button" class="bouton" :disabled="envoi" :aria-label="`Accepter ${i.nom}`" @click="decider(i, 'acceptee')">Accepter</button>
                  <button type="button" class="bouton bouton-discret danger" :disabled="envoi" :aria-label="`Refuser ${i.nom}`" @click="decider(i, 'refusee')">Refuser</button>
                </span>
              </li>
            </ul>
          </section>

          <div class="entete-page">
            <h2 class="titre-series">Exercices, quiz et examens blancs</h2>
            <button v-if="estGestionnaire" type="button" class="bouton" @click="editee = 'nouvelle'; message = ''">Écrire une série</button>
          </div>
          <p v-if="!series.length">Aucune série pour le moment.</p>
          <div class="liste-cartes">
            <article v-for="s in series" :key="s.id" class="carte bloc serie">
              <header>
                <div>
                  <span class="aide">{{ nomSerie(s) }} · {{ s.questions.length }} question{{ s.questions.length > 1 ? 's' : '' }}</span>
                  <h3>{{ s.titre }}</h3>
                </div>
                <span class="pastille" :class="{ 'pastille-attente': s.statut !== 'publiee' }">{{ ETATS[s.statut] }}</span>
              </header>
              <p class="aide">
                Ouvre le {{ formaterDateHeure(s.ouvre_le) }}<template v-if="s.ferme_le">, ferme le {{ formaterDateHeure(s.ferme_le) }}</template><template v-if="s.secondes_par_question"> · {{ s.secondes_par_question }} s par question</template><template v-if="s.duree_minutes"> · {{ s.duree_minutes }} minutes</template><template v-if="s.est_libre"> · extrait gratuit</template><template v-if="s.relue_par"> · relue par {{ s.relue_par }}</template>
              </p>
              <ol v-if="lue === s.id" class="questions">
                <li v-for="q in s.questions" :key="q.id">
                  <LectureQuestion :question="q" />
                </li>
              </ol>
              <form v-if="aConfirmer === `copier:${s.id}`" @submit.prevent="copier(s)">
                <div class="champ">
                  <label :for="`copie-${s.id}`">Copier vers</label>
                  <select :id="`copie-${s.id}`" v-model="cible" required><option v-for="p in autres" :key="p.id" :value="p.id">{{ nomPromotion(p) }}, {{ p.ecole }}</option></select>
                </div>
                <div class="boutons">
                  <button type="submit" class="bouton" :disabled="envoi || !cible">Copier la série</button>
                  <button type="button" class="bouton bouton-discret" @click="aConfirmer = ''">Annuler</button>
                </div>
              </form>
              <div v-else-if="aConfirmer.endsWith(s.id)" role="alert">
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
                <button v-if="estGestionnaire && autres.length" type="button" class="bouton bouton-discret" :aria-label="`Copier « ${s.titre} » vers une autre promotion`" @click="cible = autres[0]!.id; aConfirmer = `copier:${s.id}`">Copier</button>
                <template v-if="estGestionnaire && s.statut !== 'publiee'">
                  <button type="button" class="bouton bouton-discret" @click="editee = s; message = ''">Modifier</button>
                  <button type="button" class="bouton bouton-discret danger" @click="aConfirmer = `supprimer:${s.id}`">Supprimer</button>
                </template>
              </div>
            </article>
          </div>

          <template v-if="estGestionnaire && decidees.length && !estPack">
            <h2>Étudiants</h2>
            <div class="carte tableau-defilant etudiants" tabindex="0" role="region" aria-label="Étudiants de la promotion">
              <table class="tableau">
                <thead><tr><th scope="col">Matricule</th><th scope="col">Nom</th><th scope="col">Pseudonyme</th><th scope="col">Accès</th></tr></thead>
                <tbody>
                  <tr v-for="i in decidees" :key="i.id">
                    <td class="matricule">{{ i.matricule ?? '–' }}</td><td>{{ i.nom }}<template v-if="i.ecole"><br><span class="aide">{{ i.ecole }}, {{ i.filiere }}</span></template></td><td>{{ i.pseudonyme }}</td>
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
.etudiants { padding: 4px 12px; }
.matricule { white-space: nowrap; }
.tableau td { vertical-align: middle; }
</style>
