<script setup lang="ts">
import type { Offre } from '~/types/prestations'

// Studio de communication santé : pages et réseaux, contenus, site web, identité visuelle.
// Même parcours que l'entretien du linge : la structure demande, l'équipe rappelle et propose.
useSeoMeta({
  title: 'Studio de communication des structures de santé',
  description: 'Gestion de vos pages et réseaux, affiches et vidéos de prévention, site web et identité visuelle pour cliniques, CSCom, cabinets et laboratoires au Mali.',
})
const config = useRuntimeConfig()
const route = useRoute()
const { data: offre } = await usePrestationsFetch<Offre>('/api/v1/offre')
const { appeler } = useApiPrestations()
const whatsapp = computed(() => config.public.whatsapp
  ? `https://wa.me/${config.public.whatsapp}?text=${encodeURIComponent('Bonjour, je voudrais des informations sur le studio pour notre structure.')}`
  : null)

const ETAPES = [
  { titre: 'Vous nous dites votre besoin', texte: 'Une page à faire vivre, une affiche pour une journée de dépistage, un site : quelques lignes suffisent.' },
  { titre: 'Nous vous rappelons', texte: 'Nous voyons avec vous ce qui existe déjà, vos objectifs et votre budget, puis nous envoyons une offre claire.' },
  { titre: 'Vous validez avant publication', texte: 'Chaque calendrier, visuel ou maquette vous est soumis. Rien ne paraît en votre nom sans votre accord.' },
  { titre: 'Un bilan chaque mois', texte: 'Pour les forfaits mensuels : ce qui a été publié, les messages reçus, et ce qu\'on prévoit ensuite.' },
]

// Demande
const studio = computed(() => offre.value?.studio ?? [])
const demande = typeof route.query.service === 'string' ? route.query.service : ''
const formulaire = reactive({
  service: studio.value.some(s => s.code === demande) ? demande : '',
  structure: '', type_structure: '', contact: '', telephone: '', quartier: '', message: '',
})
const besoins = reactive({ canaux: [] as string[], publications_par_mois: '' as '' | number, echeance: '' })
const choisi = computed(() => studio.value.find(s => s.code === formulaire.service) ?? null)
const envoi = ref(false)
const erreur = ref('')
const recue = ref<{ reference: string; message: string; sms: boolean } | null>(null)

function choisir(code: string) {
  formulaire.service = code
  document.getElementById('demande')?.scrollIntoView({ behavior: 'smooth' })
}

async function envoyer() {
  erreur.value = ''
  envoi.value = true
  try {
    recue.value = await appeler<{ reference: string; message: string; sms: boolean }>('/api/v1/demandes', {
      method: 'POST',
      body: {
        ...formulaire,
        besoins: { ...besoins, publications_par_mois: besoins.publications_par_mois || null },
      },
    })
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <div class="conteneur studio">
    <section class="ouverture">
      <p class="surtitre">Studio de communication santé</p>
      <h1>Faites connaître votre structure, sans y passer vos journées</h1>
      <p class="chapeau">Vos pages tenues à jour, des affiches et vidéos de prévention, un site lisible sur téléphone et une identité à vous : faits par une équipe qui connaît la santé au Mali.</p>
      <div class="actions">
        <a href="#demande" class="bouton">Parler de votre projet</a>
        <a v-if="whatsapp" :href="whatsapp" class="bouton bouton-secondaire" target="_blank" rel="noopener">Écrire sur WhatsApp</a>
      </div>
    </section>

    <section class="offres" aria-label="Les services du studio">
      <article v-for="s in studio" :key="s.code" class="carte offre">
        <span class="pastille">{{ s.libelle_forme }}</span>
        <h2>{{ s.libelle }}</h2>
        <p class="accroche">{{ s.accroche }}</p>
        <ul>
          <li v-for="ligne in s.inclus" :key="ligne">{{ ligne }}</li>
        </ul>
        <button type="button" class="bouton bouton-secondaire" @click="choisir(s.code)">Demander ce service</button>
      </article>
    </section>

    <section aria-labelledby="titre-etapes">
      <h2 id="titre-etapes">Comment ça marche</h2>
      <ol class="etapes">
        <li v-for="(etape, i) in ETAPES" :key="etape.titre" class="carte etape">
          <span class="numero" aria-hidden="true">{{ i + 1 }}</span>
          <h3>{{ etape.titre }}</h3>
          <p>{{ etape.texte }}</p>
        </li>
      </ol>
    </section>

    <section class="carte regle" aria-labelledby="titre-regle">
      <h2 id="titre-regle">Le secret médical d'abord</h2>
      <p>{{ offre?.aucun_patient }}</p>
      <p class="aide">Un conseil de santé publié en votre nom reste exact et prudent : il ne remplace jamais une consultation.</p>
    </section>

    <section id="demande" class="carte demande" aria-labelledby="titre-demande">
      <template v-if="recue">
        <h2 id="titre-demande">Demande envoyée</h2>
        <div class="alerte alerte-succes" role="status">
          <strong>{{ recue.reference }}</strong> – {{ recue.message }}
        </div>
        <p>{{ recue.sms ? 'Un SMS de confirmation part vers votre numéro. ' : '' }}Gardez la référence pour en parler avec nous.</p>
      </template>
      <template v-else>
        <h2 id="titre-demande">Parler de votre projet</h2>
        <p class="aide">Quelques lignes suffisent : nous vous rappelons pour préciser et vous envoyer une offre.</p>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <form @submit.prevent="envoyer">
          <div class="grille-formulaire">
            <div class="champ">
              <label for="service">Service</label>
              <select id="service" v-model="formulaire.service" required>
                <option value="" disabled>Choisir…</option>
                <option v-for="s in studio" :key="s.code" :value="s.code">{{ s.libelle }} ({{ s.libelle_forme.toLowerCase() }})</option>
              </select>
            </div>
            <div class="champ">
              <label for="structure">Nom de la structure</label>
              <input id="structure" v-model="formulaire.structure" required minlength="2" maxlength="160" autocomplete="organization">
            </div>
            <div class="champ">
              <label for="type">Type de structure</label>
              <select id="type" v-model="formulaire.type_structure" required>
                <option value="" disabled>Choisir…</option>
                <option v-for="t in offre?.types_structure ?? []" :key="t.code" :value="t.code">{{ t.libelle }}</option>
              </select>
            </div>
            <div class="champ">
              <label for="contact">Votre nom et votre fonction</label>
              <input id="contact" v-model="formulaire.contact" required minlength="2" maxlength="120" placeholder="Awa Traoré, directrice" autocomplete="name">
            </div>
            <div class="champ">
              <label for="telephone">Téléphone</label>
              <input id="telephone" v-model="formulaire.telephone" type="tel" inputmode="tel" required autocomplete="tel" placeholder="76 12 34 56">
            </div>
            <div class="champ">
              <label for="quartier">Quartier et ville</label>
              <input id="quartier" v-model="formulaire.quartier" required minlength="2" maxlength="160" placeholder="Badalabougou, Bamako">
            </div>
          </div>
          <fieldset class="canaux">
            <legend>Où êtes-vous déjà présents ? <span class="aide">(facultatif)</span></legend>
            <label v-for="c in offre?.canaux ?? []" :key="c.code" class="case">
              <input v-model="besoins.canaux" type="checkbox" :value="c.code"> {{ c.libelle }}
            </label>
          </fieldset>
          <div class="grille-formulaire">
            <div v-if="choisi?.forme === 'mensuel'" class="champ">
              <label for="rythme">Publications par mois</label>
              <select id="rythme" v-model="besoins.publications_par_mois">
                <option value="">À voir ensemble</option>
                <option :value="4">Environ 4 (une par semaine)</option>
                <option :value="8">Environ 8</option>
                <option :value="12">Environ 12</option>
                <option :value="20">Environ 20</option>
              </select>
            </div>
            <div class="champ">
              <label for="echeance">Une date à tenir ? <span class="aide">(facultatif)</span></label>
              <input id="echeance" v-model="besoins.echeance" maxlength="120" placeholder="Avant la journée de dépistage du 15 janvier">
            </div>
          </div>
          <div class="champ">
            <label for="message">Votre besoin <span class="aide">(facultatif)</span></label>
            <textarea id="message" v-model="formulaire.message" maxlength="1000" placeholder="Ce que vous avez déjà, ce que vous voulez faire connaître, vos questions…" />
            <p class="aide">Ne mentionnez aucune information sur vos patients.</p>
          </div>
          <button type="submit" class="bouton" :disabled="envoi">Envoyer la demande</button>
        </form>
      </template>
    </section>

    <p class="aide autres">
      Une nouvelle identité ? Bibou la reprend sur
      <a :href="`${config.public.siteBoutique}/commande-equipe`">les tenues brodées de votre équipe</a>
      et sur vos ordonnanciers à en-tête.
    </p>
  </div>
</template>

<style scoped>
.studio { display: grid; gap: 28px; }
.ouverture { max-width: 780px; padding-top: 12px; }
.surtitre { color: var(--primaire); font-weight: 700; margin-bottom: 0.4em; }
.chapeau { font-size: 1.15rem; color: var(--texte-doux); }
.actions { display: flex; gap: 10px; flex-wrap: wrap; }
h2 { margin-top: 0; }
.offres { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 250px), 1fr)); }
.offre { padding: 20px; display: grid; gap: 8px; align-content: start; justify-items: start; }
.offre h2 { margin: 0; font-size: 1.2rem; }
.offre .accroche { margin: 0; }
.offre ul { margin: 0 0 6px; padding-left: 1.1em; display: grid; gap: 4px; color: var(--texte-doux); font-size: 0.95rem; }
.etapes { list-style: none; margin: 0; padding: 0; display: grid; gap: 14px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 230px), 1fr)); }
.etape { padding: 18px; }
.etape h3 { margin: 8px 0 6px; font-size: 1.08rem; }
.etape p { margin: 0; color: var(--texte-doux); }
.numero { display: inline-grid; place-items: center; width: 32px; height: 32px; border-radius: 50%; background: var(--primaire); color: #fff; font-weight: 800; }
.regle { padding: 20px; background: var(--primaire-clair); border-color: transparent; }
.regle p { margin: 0 0 8px; }
.demande { padding: 20px; }
.grille-formulaire { display: grid; gap: 0 14px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr)); }
.canaux { border: 0; padding: 0; margin: 4px 0 12px; display: flex; flex-wrap: wrap; gap: 6px 16px; }
.canaux legend { font-weight: 650; padding: 0; margin-bottom: 6px; }
.case { display: inline-flex; gap: 6px; align-items: center; }
.autres { margin: 0; }
</style>
