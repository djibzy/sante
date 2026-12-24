<script setup lang="ts">
import type { Collecte, ContratResume, Offre, PartenaireResume, Passage, PassageOublie, Tournee } from '~/types/prestations'
import { classeCollecte } from '~/types/prestations'

// La tournée d'un jour, dans l'ordre du terrain : les structures à visiter, le linge à déposer
// chez les partenaires, le linge propre à rendre. Celle du jour s'ouvre aussi sans réseau : elle est
// gardée sur le téléphone, et les saisies partent quand le réseau revient.
useSeoMeta({ title: 'Tournée', robots: 'noindex' })
const route = useRoute()
const router = useRouter()
const { appeler } = useApiPrestations()
const { verifie, autorise, utilisateur, rouvrir } = useEquipe()
const { saisies, envoyees } = useHorsReseau()
const jour = computed(() => (typeof route.query.jour === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(route.query.jour)
  ? route.query.jour
  : aujourdHui()))
const tournee = ref<Tournee | null>(null)
const offre = ref<Offre | null>(null)
const partenaires = ref<PartenaireResume[]>([])
const contrats = ref<ContratResume[]>([])
const gardeeLe = ref('') // affichée depuis le téléphone : heure de la copie
const ordre = ref(false)
const dernierBon = ref<string | null>(null)
const envoi = ref(false)
const erreur = ref('')
const message = ref('')
const ouvert = ref<string | null>(null) // formulaire ouvert : « enlever-CT-101 », « rendre-BC-1001 »…
const motif = ref('')

async function charger() {
  if (!autorise.value) return
  await rouvrir()
  if (!autorise.value) return
  try {
    const [t, o, p, c] = await Promise.all([
      appeler<Tournee>('/api/v1/tournee', { query: { jour: jour.value } }),
      offre.value ?? appeler<Offre>('/api/v1/offre'),
      appeler<PartenaireResume[]>('/api/v1/partenaires'),
      appeler<ContratResume[]>('/api/v1/tournee/contrats'),
    ])
    tournee.value = t
    offre.value = o
    partenaires.value = p
    contrats.value = c
    erreur.value = gardeeLe.value = ''
    if (t.jour === aujourdHui()) {
      ecrireLocal(TOURNEE_GARDEE, {
        personne: utilisateur.value?.id, quand: new Date().toISOString(), tournee: t, offre: o, partenaires: p, contrats: c,
      })
    }
  } catch (e) {
    const gardee = sansReponse(e) ? lireTournee(utilisateur.value?.id, jour.value) : null
    if (gardee) {
      tournee.value = gardee.tournee
      offre.value = gardee.offre
      partenaires.value = gardee.partenaires
      contrats.value = gardee.contrats
      gardeeLe.value = gardee.quand
      erreur.value = ''
    } else {
      if (tournee.value?.jour !== jour.value) tournee.value = null
      erreur.value = messageErreur(e)
    }
  }
}

function changerJour(nouveau: string) {
  ouvert.value = null
  void router.replace({ query: { ...route.query, jour: nouveau === aujourdHui() ? undefined : nouveau } })
}

async function apres(collecte: Collecte | null, texte: string) {
  ouvert.value = null
  message.value = collecte ? `${collecte.reference} : ${texte}` : ''
  dernierBon.value = collecte && ['enlevee', 'rendue'].includes(collecte.statut) ? collecte.reference : null
  await charger()
}

/** Une action qui a besoin du réseau : elle n'est pas gardée sur le téléphone. */
async function agir(action: () => Promise<string>) {
  erreur.value = message.value = ''
  dernierBon.value = null
  envoi.value = true
  try {
    message.value = await action()
    ouvert.value = null
    await charger()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}

const annuler = (contrat: ContratResume, leJour: string) => agir(async () => {
  await appeler<Collecte>('/api/v1/tournee/annulations', {
    method: 'POST', body: { contrat_id: contrat.id, jour: leJour, motif: motif.value },
  })
  motif.value = ''
  return `${contrat.structure} : passage annulé.`
})

const rattraper = (oubli: PassageOublie) => agir(async () => {
  await appeler<Collecte>('/api/v1/tournee/rattrapage', {
    method: 'POST', body: { contrat_id: oubli.contrat.id, jour: oubli.jour },
  })
  return `${oubli.contrat.structure} : ajoutée aux passages d'aujourd'hui.`
})

const prete = (collecte: Collecte) => agir(async () => {
  await appeler<Collecte>(`/api/v1/collectes/${collecte.reference}/prete`, { method: 'POST' })
  return `${collecte.reference} : prête chez le partenaire.`
})

/** Monte ou descend une structure ; l'ordre reste pour les prochaines tournées. */
async function deplacer(rang: number, pas: number) {
  const passages = [...tournee.value!.passages]
  const [passage] = passages.splice(rang, 1)
  passages.splice(rang + pas, 0, passage!)
  tournee.value!.passages = passages
  try {
    await appeler('/api/v1/tournee/ordre', { method: 'PUT', body: { contrats: passages.map(p => p.contrat.id) } })
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

// Ce qui est déjà fait sur ce téléphone, mais pas encore envoyé.
const enlevement = (p: Passage) => saisies.value.find(s => s.chemin === '/api/v1/collectes' && s.contrat === p.contrat.reference && s.jour === jour.value)
const depose = (cle: string) => saisies.value.some(s => s.apres === cle)
const enAttente = (c: Collecte, geste: 'depot' | 'retour') => saisies.value.some(s => s.chemin === `/api/v1/collectes/${c.reference}/${geste}`)
const aDeposer = computed(() => (tournee.value?.a_deposer ?? []).filter(c => !enAttente(c, 'depot')))
const aRendre = computed(() => (tournee.value?.a_rendre ?? []).filter(c => !enAttente(c, 'retour')))
const aFaire = (p: Passage) => (!p.collecte || p.collecte.statut === 'prevue') && !enlevement(p)
watch([verifie, jour, envoyees], charger)
const auRetourDuReseau = () => { if (gardeeLe.value) void charger() }
onMounted(() => window.addEventListener('online', auRetourDuReseau))
onBeforeUnmount(() => window.removeEventListener('online', auRetourDuReseau))
</script>

<template>
  <section class="conteneur">
    <AccesEquipe>
      <div class="entete-page">
        <h1>Tournée <span v-if="tournee" class="aide">{{ tournee.libelle_jour }}</span></h1>
        <div class="boutons navigation-jour">
          <button type="button" class="bouton bouton-secondaire" aria-label="Jour précédent" @click="changerJour(decaler(jour, -1))">‹</button>
          <label for="jour" class="visuellement-cache">Jour de la tournée</label>
          <input id="jour" type="date" :value="jour" @change="changerJour(($event.target as HTMLInputElement).value || aujourdHui())">
          <button type="button" class="bouton bouton-secondaire" aria-label="Jour suivant" @click="changerJour(decaler(jour, 1))">›</button>
        </div>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <MessageBon v-if="dernierBon" :reference="dernierBon" class="suite-bon" />
      <p v-if="gardeeLe" class="alerte alerte-info" role="status">
        Pas de réseau. Voici la tournée gardée le {{ formaterDateHeure(gardeeLe) }}. Comptez, déposez, rendez : tout partira au retour du réseau.
      </p>
      <p v-if="tournee?.ferie" class="alerte alerte-info">Jour férié : {{ tournee.ferie }}. Appelez avant de passer.</p>

      <template v-if="tournee && offre">
        <!-- Une longue liste reste pliée : la tournée du jour passe d'abord. -->
        <details v-if="tournee.oublies.length" id="oublies" class="carte oublies" :open="tournee.oublies.length <= 2 || route.hash === '#oublies'">
          <summary>{{ tournee.oublies.length }} passage{{ tournee.oublies.length > 1 ? 's' : '' }} non fait{{ tournee.oublies.length > 1 ? 's' : '' }}</summary>
          <ul class="liste-simple">
            <li v-for="o in tournee.oublies" :key="`${o.contrat.id}-${o.jour}`" class="pile">
              <p><strong>{{ o.contrat.structure }}</strong>, {{ o.libelle_jour }}</p>
              <div v-if="ouvert !== `oubli-${o.contrat.reference}-${o.jour}`" class="boutons">
                <button type="button" class="bouton" :disabled="envoi" @click="rattraper(o)">Rattraper aujourd'hui</button>
                <button type="button" class="bouton bouton-secondaire" @click="ouvert = `oubli-${o.contrat.reference}-${o.jour}`">Rien à collecter</button>
              </div>
              <form v-else @submit.prevent="annuler(o.contrat, o.jour)">
                <div class="champ">
                  <label :for="`oubli-${o.contrat.reference}-${o.jour}`">Pourquoi ?</label>
                  <input :id="`oubli-${o.contrat.reference}-${o.jour}`" v-model="motif" required minlength="3" maxlength="200" placeholder="Structure fermée, linge pas prêt…">
                </div>
                <div class="boutons">
                  <button type="submit" class="bouton" :disabled="envoi">Classer ce passage</button>
                  <button type="button" class="bouton bouton-discret" @click="ouvert = null">Fermer</button>
                </div>
              </form>
            </li>
          </ul>
        </details>

        <div class="entete-page titre-passages">
          <h2 id="passages">Passages <span class="aide">({{ tournee.passages.filter(aFaire).length }} à faire)</span></h2>
          <div class="boutons">
            <button v-if="tournee.passages.length > 1" type="button" class="bouton bouton-discret" :aria-pressed="ordre" @click="ordre = !ordre">{{ ordre ? 'Ordre terminé' : 'Changer l\'ordre' }}</button>
            <button v-if="contrats.length && ouvert !== 'prevoir'" type="button" class="bouton bouton-secondaire" @click="ouvert = 'prevoir'">Prévoir une collecte</button>
          </div>
        </div>
        <PrevoirCollecte
          v-if="ouvert === 'prevoir'" :contrats="contrats" :jour="jour" class="carte prevoir"
          @fait="c => apres(c, `prévue chez ${c.contrat.structure} le ${formaterDate(c.prevue_le)}.`)" @fermer="ouvert = null"
        />
        <p v-if="!tournee.passages.length" class="aide">Aucune structure à visiter ce jour-là.</p>
        <div class="liste-cartes">
          <article v-for="(passage, rang) in tournee.passages" :key="passage.contrat.id" class="carte passage">
            <header>
              <div>
                <h3>{{ passage.contrat.structure }}</h3>
                <p class="aide">
                  {{ passage.contrat.adresse }} ·
                  <a :href="lienCarte(passage.contrat.position_carte, passage.contrat.adresse)" target="_blank" rel="noopener">Voir sur la carte</a>
                </p>
              </div>
              <span v-if="ordre" class="fleches">
                <button type="button" class="bouton bouton-secondaire" :disabled="rang === 0" :aria-label="`Monter ${passage.contrat.structure}`" @click="deplacer(rang, -1)">↑</button>
                <button type="button" class="bouton bouton-secondaire" :disabled="rang === tournee.passages.length - 1" :aria-label="`Descendre ${passage.contrat.structure}`" @click="deplacer(rang, 1)">↓</button>
              </span>
              <span v-else-if="enlevement(passage)" class="pastille pastille-accent">À envoyer</span>
              <span v-else-if="passage.collecte" :class="classeCollecte(passage.collecte.statut)">{{ passage.collecte.libelle_statut }}</span>
              <span v-else class="pastille pastille-attente">À enlever</span>
            </header>
            <p class="contact">
              {{ passage.contrat.contact }} ·
              <a :href="`tel:${passage.contrat.telephone}`">{{ formaterTelephone(passage.contrat.telephone) }}</a>
              <span v-if="!passage.au_calendrier" class="pastille pastille-accent">Collecte demandée</span>
            </p>
            <p v-if="passage.collecte?.statut === 'prevue' && passage.collecte.observations" class="aide">{{ passage.collecte.observations }}</p>
            <template v-if="enlevement(passage)">
              <p class="aide">{{ enlevement(passage)!.libelle }}, gardé sur ce téléphone.</p>
              <FormulaireDepot
                v-if="!depose(enlevement(passage)!.cle)" :reference="enlevement(passage)!.cle" :apres="enlevement(passage)!.cle"
                :contrat="passage.contrat" :partenaires="partenaires" @fait="apres(null, '')"
              />
            </template>
            <p v-else-if="passage.collecte?.statut === 'annulee'" class="aide">Annulé : {{ passage.collecte.motif_annulation }}</p>
            <p v-else-if="passage.collecte && !aFaire(passage)" class="aide">
              <NuxtLink :to="`/equipe/collectes/${passage.collecte.reference}`">{{ passage.collecte.reference }}</NuxtLink> :
              {{ passage.collecte.pieces_enlevees }} pièces enlevées, remises par {{ passage.collecte.remis_par }}.
            </p>

            <div v-if="!enlevement(passage) && (aFaire(passage) || ['enlevee', 'annulee'].includes(passage.collecte?.statut ?? ''))" class="boutons">
              <button
                v-if="ouvert !== `enlever-${passage.contrat.reference}`" type="button" class="bouton"
                @click="ouvert = `enlever-${passage.contrat.reference}`"
              >
                {{ passage.collecte?.statut === 'enlevee' ? 'Recompter' : 'Enlever le linge' }}
              </button>
              <button
                v-if="aFaire(passage) && ouvert !== `annuler-${passage.contrat.reference}`" type="button" class="bouton bouton-secondaire"
                @click="ouvert = `annuler-${passage.contrat.reference}`"
              >
                Rien à collecter
              </button>
            </div>
            <FormulaireEnlevement
              v-if="ouvert === `enlever-${passage.contrat.reference}`"
              :contrat="passage.contrat" :jour="jour" :articles="offre.articles"
              :collecte="passage.collecte?.statut === 'enlevee' ? passage.collecte : null"
              @fait="(c, n) => apres(c, `${n} pièces enlevées.`)"
              @fermer="ouvert = null"
            />
            <form v-if="ouvert === `annuler-${passage.contrat.reference}`" class="formulaire-terrain" @submit.prevent="annuler(passage.contrat, jour)">
              <div class="champ">
                <label :for="`motif-${passage.contrat.reference}`">Pourquoi ?</label>
                <input :id="`motif-${passage.contrat.reference}`" v-model="motif" required minlength="3" maxlength="200" placeholder="Structure fermée, linge pas prêt…">
              </div>
              <div class="boutons">
                <button type="submit" class="bouton" :disabled="envoi">Annuler ce passage</button>
                <button type="button" class="bouton bouton-discret" @click="ouvert = null">Fermer</button>
              </div>
            </form>
          </article>
        </div>

        <h2 id="a-deposer">À déposer chez un partenaire</h2>
        <p v-if="!aDeposer.length" class="aide">Rien à déposer.</p>
        <div class="liste-cartes">
          <CarteCollecte v-for="c in aDeposer" :key="c.id" :collecte="c">
            <FormulaireDepot
              :reference="c.reference" :contrat="c.contrat" :partenaire="c.partenaire" :partenaires="partenaires"
              @fait="d => apres(d, `déposée chez ${d?.partenaire?.nom}.`)"
            />
          </CarteCollecte>
        </div>

        <h2 id="a-rendre">À rendre</h2>
        <p v-if="!aRendre.length" class="aide">Rien à rendre.</p>
        <div class="liste-cartes">
          <CarteCollecte v-for="c in aRendre" :key="c.id" :collecte="c">
            <p class="aide">Partenaire : {{ c.partenaire?.nom }}<template v-if="c.partenaire"> · <a :href="`tel:${c.partenaire.telephone}`">{{ formaterTelephone(c.partenaire.telephone) }}</a></template></p>
            <div v-if="ouvert !== `rendre-${c.reference}`" class="boutons">
              <button type="button" class="bouton" @click="ouvert = `rendre-${c.reference}`">Rendre et recompter</button>
              <button v-if="c.statut === 'chez_partenaire'" type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="prete(c)">Prête chez le partenaire</button>
            </div>
            <FormulaireRetour
              v-else :collecte="c"
              @fait="r => apres(r, r?.pieces_manquantes ? `rendue, ${r.pieces_manquantes} pièce(s) manquante(s) signalée(s).` : 'rendue, toutes les pièces sont là.')"
              @fermer="ouvert = null"
            />
          </CarteCollecte>
        </div>
      </template>
    </AccesEquipe>
  </section>
</template>

<style scoped>
h1 .aide { font-size: 1rem; font-weight: 500; }
h2 { font-size: 1.2rem; margin-top: 1.6rem; }
.titre-passages { margin: 1.6rem 0 10px; }
.titre-passages h2 { margin: 0; }
.oublies { padding: 14px 16px; border-color: var(--danger); }
.oublies summary { color: var(--danger); }
.oublies ul { margin-top: 10px; }
.oublies .bouton { padding-inline: 0.9em; }
.prevoir { padding: 14px 16px; margin: 0 0 12px; }
.suite-bon { margin-bottom: 12px; }
.fleches { display: flex; gap: 6px; }
.fleches .bouton { padding: 0 0.8em; }
.navigation-jour input { min-height: 46px; border: 1.5px solid var(--bordure); border-radius: 10px; padding: 0 0.6em; font: inherit; }
.navigation-jour .bouton { padding: 0 1em; font-size: 1.2rem; }
.passage { padding: 14px 16px; display: grid; gap: 6px; }
.passage header { display: flex; justify-content: space-between; gap: 10px; align-items: start; }
.passage h3 { margin: 0; font-size: 1.1rem; }
.passage p { margin: 0; }
.contact { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
</style>
