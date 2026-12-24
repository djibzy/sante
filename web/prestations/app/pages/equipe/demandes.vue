<script setup lang="ts">
import type { Demande, Offre, PageDemandes, ProjetEquipe, ProjetResume, StatutDemande } from '~/types/prestations'
import { classeProjet } from '~/types/prestations'

// Demandes reçues de la page publique : rappeler, noter, signer un contrat, écrire
// l'offre du studio, ou classer. Les projets du studio en cours sont le dernier onglet.
useSeoMeta({ title: 'Demandes', robots: 'noindex' })
const ONGLETS: { cle: string; titre: string; statuts: StatutDemande[] }[] = [
  { cle: 'nouvelles', titre: 'Nouvelles', statuts: ['nouvelle'] },
  { cle: 'discussion', titre: 'En discussion', statuts: ['en_discussion'] },
  { cle: 'signees', titre: 'Signées', statuts: ['signee'] },
  { cle: 'sans-suite', titre: 'Sans suite', statuts: ['sans_suite'] },
  { cle: 'toutes', titre: 'Toutes', statuts: [] },
  { cle: 'projets', titre: 'Projets du studio', statuts: [] },
]
const route = useRoute()
const { appeler } = useApiPrestations()
const { verifie, estGestionnaire } = useEquipe()
const onglet = computed(() => ONGLETS.find(o => o.cle === route.query.onglet) ?? ONGLETS[0]!)
const surProjets = computed(() => onglet.value.cle === 'projets')
const projets = ref<ProjetResume[] | null>(null)
const page = ref<PageDemandes | null>(null)
const offreDe = ref<string | null>(null) // demande dont l'offre s'écrit
const nouvelleOffre = reactive({ offre: '', montant: null as number | null })
const offre = ref<Offre | null>(null)
const notes = ref<Record<string, string>>({})
const erreur = ref('')
const message = ref('')

const pluriel = (code: string) => offre.value?.articles.find(a => a.code === code)?.pluriel ?? code
const canal = (code: string) => offre.value?.canaux.find(c => c.code === code)?.libelle ?? code
// Linge ou studio : les deux métiers ne se rappellent pas de la même façon.
const FAMILLES = [
  { cle: '', titre: 'Tous les services', services: [] as string[] },
  { cle: 'linge', titre: 'Linge', services: ['entretien_linge'] },
  { cle: 'studio', titre: 'Studio', services: ['gestion_pages', 'creation_contenus', 'site_web', 'identite_visuelle'] },
]
const famille = computed(() => FAMILLES.find(f => f.cle === route.query.service) ?? FAMILLES[0]!)

async function charger() {
  if (!estGestionnaire.value) return
  try {
    if (surProjets.value) {
      projets.value = await appeler<ProjetResume[]>('/api/v1/admin/studio/projets')
      return
    }
    ;[page.value, offre.value] = await Promise.all([
      appeler<PageDemandes>('/api/v1/admin/demandes', { query: { statut: onglet.value.statuts, service: famille.value.services } }),
      offre.value ?? appeler<Offre>('/api/v1/offre'),
    ])
    notes.value = Object.fromEntries(page.value.elements.map(d => [d.id, d.notes_equipe]))
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

function ecrireOffre(d: Demande) {
  offreDe.value = d.id
  const service = offre.value?.studio.find(s => s.code === d.service)
  nouvelleOffre.offre = service ? `${service.libelle}\n\n${service.inclus.map(i => `- ${i}`).join('\n')}\n` : ''
  nouvelleOffre.montant = null
}

async function creerOffre(d: Demande) {
  try {
    const projet = await appeler<ProjetEquipe>('/api/v1/admin/studio/projets', {
      method: 'POST', body: { demande_reference: d.reference, ...nouvelleOffre },
    })
    await navigateTo(`/equipe/studio/${projet.reference}`)
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

async function modifier(demande: Demande, changements: { statut?: StatutDemande; notes_equipe?: string }) {
  try {
    const modifiee = await appeler<Demande>(`/api/v1/admin/demandes/${demande.reference}`, {
      method: 'PATCH', body: changements,
    })
    message.value = `${modifiee.reference} : ${modifiee.libelle_statut.toLowerCase()}, notes enregistrées.`
    erreur.value = ''
    await charger()
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
watch([verifie, () => route.query.onglet, () => route.query.service], charger)
</script>

<template>
  <section class="conteneur">
    <AccesEquipe gestion>
      <div class="entete-page">
        <h1>Demandes</h1>
        <span v-if="page" class="aide">{{ page.nouvelles }} nouvelle(s) à rappeler</span>
      </div>
      <nav class="onglets" aria-label="Filtrer les demandes">
        <NuxtLink v-for="o in ONGLETS" :key="o.cle" :to="{ query: { ...route.query, onglet: o.cle } }" :class="{ actif: o.cle === onglet.cle }">{{ o.titre }}</NuxtLink>
      </nav>
      <nav v-if="!surProjets" class="onglets" aria-label="Filtrer par service">
        <NuxtLink v-for="f in FAMILLES" :key="f.cle" :to="{ query: { ...route.query, service: f.cle || undefined } }" :class="{ actif: f.cle === famille.cle }">{{ f.titre }}</NuxtLink>
      </nav>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <template v-if="surProjets">
        <p v-if="projets && !projets.length" class="aide">Aucun projet : écrivez une offre depuis une demande du studio.</p>
        <div class="liste-cartes">
          <NuxtLink v-for="x in projets ?? []" :key="x.reference" :to="`/equipe/studio/${x.reference}`" class="carte projet">
            <span><strong>{{ x.structure }}</strong><span class="aide">{{ x.reference }} · {{ x.libelle_service }} · {{ formaterFcfa(x.montant) }}{{ x.forme === 'mensuel' ? ' par mois' : '' }}</span></span>
            <span class="boutons">
              <span v-if="x.a_revoir" class="pastille pastille-danger">{{ x.a_revoir }} à revoir</span>
              <span :class="classeProjet(x.statut)">{{ x.libelle_statut }}</span>
            </span>
          </NuxtLink>
        </div>
      </template>
      <p v-if="!surProjets && page && !page.elements.length" class="aide">Aucune demande ici.</p>
      <div v-if="!surProjets" class="liste-cartes">
        <article v-for="d in page?.elements ?? []" :key="d.id" class="carte demande">
          <header>
            <div>
              <h2>{{ d.structure }}</h2>
              <p class="aide">{{ d.reference }} · {{ d.libelle_type }} · {{ d.quartier }} · reçue le {{ formaterDateHeure(d.cree_le) }}</p>
            </div>
            <span class="pastille" :class="{ 'pastille-accent': d.statut === 'nouvelle', 'pastille-succes': d.statut === 'signee', 'pastille-attente': d.statut === 'sans_suite' }">{{ d.libelle_statut }}</span>
          </header>
          <p class="service">{{ d.libelle_service }}</p>
          <p>{{ d.contact }} · <a :href="`tel:${d.telephone}`">{{ formaterTelephone(d.telephone) }}</a></p>
          <p v-if="d.pieces_par_semaine" class="aide">
            {{ d.pieces_par_semaine }} pièces par semaine :
            <template v-for="(n, code, i) in d.volumes" :key="code">{{ i ? ', ' : '' }}{{ n }} {{ pluriel(String(code)) }}</template>
            <template v-if="d.collectes_par_semaine"> · {{ d.collectes_par_semaine }} collecte(s) par semaine souhaitée(s)</template>
          </p>
          <p v-if="d.besoins && (d.besoins.canaux.length || d.besoins.publications_par_mois || d.besoins.echeance)" class="aide">
            <template v-if="d.besoins.canaux.length">Déjà sur : {{ d.besoins.canaux.map(canal).join(', ') }}</template>
            <template v-if="d.besoins.publications_par_mois"> · environ {{ d.besoins.publications_par_mois }} publications par mois</template>
            <template v-if="d.besoins.echeance"> · échéance : {{ d.besoins.echeance }}</template>
          </p>
          <blockquote v-if="d.message">{{ d.message }}</blockquote>
          <div class="champ">
            <label :for="`notes-${d.id}`">Notes de l'équipe</label>
            <textarea :id="`notes-${d.id}`" v-model="notes[d.id]" rows="2" maxlength="2000" placeholder="Appel, visite prévue, besoins…" />
          </div>
          <form v-if="offreDe === d.id" class="formulaire-terrain" @submit.prevent="creerOffre(d)">
            <div class="champ"><label :for="`offre-${d.id}`">Ce que nous proposons</label><textarea :id="`offre-${d.id}`" v-model="nouvelleOffre.offre" rows="8" minlength="10" maxlength="4000" required /></div>
            <div class="champ montant"><label :for="`montant-${d.id}`">Prix (FCFA{{ offre?.studio.find(x => x.code === d.service)?.forme === 'mensuel' ? ' par mois' : '' }})</label><input :id="`montant-${d.id}`" v-model.number="nouvelleOffre.montant" type="number" inputmode="numeric" min="0" step="500" required></div>
            <div class="boutons">
              <button type="submit" class="bouton">Enregistrer l'offre</button>
              <button type="button" class="bouton bouton-discret" @click="offreDe = null">Fermer</button>
            </div>
          </form>
          <div class="boutons">
            <NuxtLink v-if="d.projet_reference" :to="`/equipe/studio/${d.projet_reference}`" class="bouton">Projet {{ d.projet_reference }}</NuxtLink>
            <button v-else-if="d.du_studio && offreDe !== d.id" type="button" class="bouton" @click="ecrireOffre(d)">Écrire l'offre</button>
            <button type="button" class="bouton bouton-secondaire" @click="modifier(d, { notes_equipe: notes[d.id] ?? '' })">Enregistrer les notes</button>
            <template v-if="d.statut !== 'signee'">
              <button v-if="d.statut !== 'en_discussion'" type="button" class="bouton bouton-secondaire" @click="modifier(d, { statut: 'en_discussion', notes_equipe: notes[d.id] ?? '' })">En discussion</button>
              <NuxtLink v-if="!d.du_studio" :to="{ path: '/equipe/contrats/nouveau', query: { demande: d.reference } }" class="bouton">Signer le contrat</NuxtLink>
              <button v-if="d.statut !== 'sans_suite'" type="button" class="bouton bouton-discret" @click="modifier(d, { statut: 'sans_suite', notes_equipe: notes[d.id] ?? '' })">Sans suite</button>
            </template>
            <NuxtLink v-else-if="d.contrat_reference" :to="`/equipe/contrats/${d.contrat_reference}`">Contrat {{ d.contrat_reference }}</NuxtLink>
          </div>
        </article>
      </div>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.projet { padding: 14px 16px; display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; align-items: center; text-decoration: none; color: var(--texte); }
.projet:hover { border-color: var(--primaire); }
.projet .aide { display: block; }
.montant { max-width: 260px; }
.demande { padding: 16px; display: grid; gap: 6px; }
.demande header { display: flex; justify-content: space-between; gap: 10px; align-items: start; }
.demande h2 { margin: 0; font-size: 1.15rem; }
.demande p { margin: 0; }
.demande .service { font-weight: 650; color: var(--primaire-fonce); }
blockquote { margin: 4px 0; padding: 8px 12px; border-left: 3px solid var(--primaire); background: var(--fond-doux); border-radius: 0 8px 8px 0; }
</style>
