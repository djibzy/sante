<script setup lang="ts">
import type { ApercuPartenaire, EspacePartenaire, Role } from '~/types/campagnes'

// L'espace du partenaire : seulement ce que la direction partage avec sa structure. Sa propre
// ligne de partenariat, les documents qui lui sont remis, des activités sans le nom du
// responsable, des totaux relus, jamais un bénévole ni un lien.
useSeoMeta({ title: 'Espace partenaire', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const espace = ref<EspacePartenaire | null>(null)
const erreur = ref('')
const note = ref('')
// « ?apercu=CA-101&structure=… » : la coordination voit l'espace d'un partenaire de cette
// campagne, en lecture seule.
const route = useRoute()
const apercu = computed(() => typeof route.query.apercu === 'string' ? route.query.apercu : '')
const structure = computed(() => typeof route.query.structure === 'string' ? route.query.structure : '')
const roles = computed<Role[]>(() => apercu.value ? ['proprietaire', 'direction'] : ['partenaire'])
const apercuDe = ref<ApercuPartenaire | null>(null)

async function charger() {
  erreur.value = ''
  note.value = ''
  try {
    if (apercu.value) {
      const parametre = structure.value ? `?structure=${encodeURIComponent(structure.value)}` : ''
      apercuDe.value = await appeler<ApercuPartenaire>(`/api/v1/campagnes/${encodeURIComponent(apercu.value)}/apercu/partenaire${parametre}`)
      espace.value = apercuDe.value
      return
    }
    espace.value = await appeler<EspacePartenaire>('/api/v1/espace-partenaire')
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

function sansEffet() {
  note.value = 'Aperçu : ce bouton est réservé au partenaire. Ici, il ne fait rien.'
}

const envoi = ref(false)
async function repondre(p: EspacePartenaire['campagnes'][number]['partenariats'][number], reponse: 'accepter' | 'decliner') {
  if (apercu.value) return sansEffet()
  envoi.value = true
  let rate = ''
  try {
    await appeler(`/api/v1/espace-partenaire/partenariats/${p.id}/reponse`, {
      method: 'POST', body: { reponse, revision_attendue: p.revision },
    })
  } catch (e) {
    rate = messageApi(e)
  }
  await charger()
  envoi.value = false
  if (rate) erreur.value = rate
  else note.value = reponse === 'accepter' ? 'Merci ! Votre accord est noté, la direction vous recontacte.' : 'C\'est noté : pas cette fois. Merci d\'avoir répondu.'
}

quandPret(charger, roles.value)
watch(() => route.query.structure, () => { if (apercu.value) charger() })
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="roles">
      <BandeauApercu
        v-if="apercu" vue="partenaire" :reference="apercuDe?.campagnes[0]?.reference ?? apercu"
        :nom="apercuDe?.campagnes[0]?.nom ?? apercu" :structures="apercuDe?.structures" :structure="apercuDe?.structure_id"
        :avertissement="apercuDe && !apercuDe.portail_ouvert ? 'L\'espace partenaire de cette campagne est fermé : un partenaire ne la voit pas encore. Ouvrez-le dans le cadrage.' : ''"
      />
      <h1>Espace partenaire</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="note" class="alerte alerte-info" role="status">{{ note }}</p>
      <template v-if="espace">
        <p class="rappel">{{ espace.structure }} · {{ espace.note }}</p>
        <div v-if="!apercu" class="boutons actions">
          <NuxtLink to="/missions" class="bouton bouton-petit">Prendre part à une mission</NuxtLink>
          <NuxtLink to="/partenaire/proposer" class="bouton bouton-secondaire bouton-petit">Proposer une campagne</NuxtLink>
        </div>
        <MesPropositions v-if="!apercu" />
        <p v-if="!espace.campagnes.length" class="aide">Aucune campagne n'est partagée avec votre structure pour le moment.</p>
        <article v-for="c in espace.campagnes" :key="c.reference" class="carte fiche">
          <ImageScene scene="partenaire" :couleur="c.identite?.couleur" class="banniere" />
          <div class="entete-page">
            <MarqueCampagne :reference="c.reference" :nom="c.nom" :identite="c.identite" niveau="h2" :taille="44" />
            <span class="pastille">{{ c.libelle_cycle }}</span>
          </div>
          <p>{{ c.theme }}<template v-if="c.theme"> · </template>{{ periode(c.debut_le, c.fin_le) }}<template v-if="c.commune"> · {{ c.commune }}</template></p>
          <p v-if="c.objectif_partenaire"><strong>Ce qui est attendu de vous :</strong> {{ c.objectif_partenaire }}</p>
          <div class="boutons">
            <template v-if="apercu">
              <button v-if="c.ouverte" type="button" class="bouton bouton-petit" @click="sansEffet">Publier une mission sur ma chaîne</button>
              <NuxtLink :to="`/bibliotheque?campagne=${c.reference}`" class="bouton bouton-secondaire bouton-petit">Bibliothèque</NuxtLink>
              <button type="button" class="bouton bouton-secondaire bouton-petit" @click="sansEffet">Statistiques de ma chaîne</button>
            </template>
            <template v-else>
              <NuxtLink v-if="c.ouverte" :to="`/partenaire/publier?campagne=${c.reference}`" class="bouton bouton-petit">Publier une mission sur ma chaîne</NuxtLink>
              <NuxtLink :to="`/bibliotheque?campagne=${c.reference}`" class="bouton bouton-secondaire bouton-petit">Bibliothèque</NuxtLink>
              <NuxtLink :to="`/partenaire/statistiques?campagne=${c.reference}`" class="bouton bouton-secondaire bouton-petit">Statistiques de ma chaîne</NuxtLink>
            </template>
          </div>
          <p><NuxtLink :to="`/kit/${c.reference}`">Kit de la campagne : cadres et bandeaux pour vos photos et vidéos</NuxtLink></p>

          <h3>Activités partagées</h3>
          <p v-if="!c.activites.length" class="aide">Aucune activité partagée pour le moment.</p>
          <ul v-else class="activites">
            <li v-for="(a, i) in c.activites" :key="i">
              <p><strong>{{ a.titre }}</strong> · {{ a.libelle_statut.toLowerCase() }}</p>
              <p>{{ jourLong(a.jour) }} {{ creneau(a.heure_debut, a.heure_fin) }}<template v-if="a.lieu"> · {{ a.lieu }}</template></p>
              <p class="aide">Participation prévue : {{ a.prevu === null ? '–' : nombre(a.prevu) }} · observée : {{ lireComptage(a.observe) }}</p>
            </li>
          </ul>

          <template v-if="c.partenariats.length">
            <h3>Votre soutien</h3>
            <ul class="activites">
              <li v-for="(p, i) in c.partenariats" :key="i">
                <p><strong>{{ p.libelle_nature }}</strong> · {{ p.objet }} · {{ p.libelle_statut.toLowerCase() }}</p>
                <p v-if="p.montant_promis !== null || p.montant_recu !== null" class="aide">Promis : {{ fcfa(p.montant_promis) }} · reçu : {{ fcfa(p.montant_recu) }}</p>
                <p v-if="p.montant_demande !== null">Demandé : {{ fcfa(p.montant_demande) }}</p>
                <div v-if="p.reponse_attendue && c.ouverte" class="boutons reponse">
                  <button type="button" class="bouton bouton-petit" :disabled="envoi" @click="repondre(p, 'accepter')">Nous prenons</button>
                  <button type="button" class="bouton bouton-discret bouton-petit" :disabled="envoi" @click="repondre(p, 'decliner')">Pas cette fois</button>
                </div>
                <p v-if="p.contrepartie" class="aide">Ce qui vous est dû : {{ p.contrepartie }} · {{ p.contrepartie_rendue ? 'rendu' : 'à venir' }}</p>
              </li>
            </ul>
          </template>

          <template v-if="c.fichiers.length">
            <h3>Documents remis</h3>
            <ListeFichiers :fichiers="c.fichiers" />
          </template>

          <template v-if="c.indicateurs.length">
            <h3>Indicateurs partagés</h3>
            <ul class="activites">
              <li v-for="i in c.indicateurs" :key="i.code">
                <p><strong>{{ i.libelle }}</strong> · {{ i.total }}<template v-if="i.cible !== null"> sur une cible de {{ nombre(i.cible) }}<template v-if="i.atteint !== null"> ({{ i.atteint }} %)</template></template></p>
                <p v-if="i.definition" class="aide">{{ i.definition }}</p>
              </li>
            </ul>
          </template>

          <h3>Diffusion digitale, relue par la direction</h3>
          <p v-if="!c.digital.length" class="aide">Aucun total relu pour le moment.</p>
          <div v-else class="tableau-defilant" tabindex="0" role="region" :aria-label="`Totaux relus de ${c.nom}`">
            <table class="tableau">
              <caption class="visuellement-cache">Totaux relus de {{ c.nom }}</caption>
              <thead><tr><th scope="col">Réseau et format</th><th scope="col">Compteur</th><th scope="col" class="nombre">Relu</th></tr></thead>
              <tbody>
                <tr v-for="(d, i) in c.digital.filter(x => x.relu.parts > x.relu.non_mesures)" :key="i">
                  <th scope="row">{{ d.nom_reseau }} · {{ d.nom_format }}</th>
                  <td>{{ d.libelle }}</td>
                  <td class="nombre">{{ lireCumul(d.relu) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p class="aide">Chiffres déclarés puis relus. Une vue n'est pas une personne.</p>
        </article>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
.banniere { width: calc(100% + 36px); height: 150px; aspect-ratio: auto; margin: -18px -18px 12px; border-radius: calc(var(--rayon) - 1px) calc(var(--rayon) - 1px) 0 0; }
.fiche .entete-page { margin: 0; }
h3 { font-size: 1.05rem; margin: 1rem 0 0.3rem; }
th[scope=row] { font-weight: 600; }
.activites { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.activites li { padding: 10px 12px; border: 1px solid var(--bordure); border-radius: 10px; }
.activites p { margin: 0; }
.actions { margin-bottom: 14px; }
.reponse { margin: 8px 0; }
</style>
