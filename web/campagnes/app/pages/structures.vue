<script setup lang="ts">
import type { Structure } from '~/types/campagnes'

// Les structures qui portent une campagne (lycée, association, centre de santé) ou la
// soutiennent (partenaire). Un contact de travail, pas un annuaire de personnes.
useSeoMeta({ title: 'Structures', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret, a } = useMoi()
const structures = ref<Structure[] | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const edite = ref<string | null>(null) // id, « nouvelle » ou rien
const VIDE = { nom: '', type: '', region: '', commune: '', contact_nom: '', contact_canal: '' }
const fiche = reactive({ ...VIDE })
const courante = computed(() => structures.value?.find(s => s.id === edite.value) ?? null)

async function charger() {
  try {
    structures.value = await appeler<Structure[]>('/api/v1/structures')
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

function editer(s: Structure | null) {
  erreur.value = message.value = ''
  edite.value = s?.id ?? 'nouvelle'
  Object.assign(fiche, s
    ? { nom: s.nom, type: s.type, region: s.region, commune: s.commune, contact_nom: s.contact_nom, contact_canal: s.contact_canal }
    : VIDE)
}

/** Une structure saisie en double : possible tant qu'aucune campagne ni aucun accès ne la cite. */
async function supprimer() {
  if (!courante.value) return
  const nom = courante.value.nom
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/structures/${courante.value.id}`, { method: 'DELETE' })
    message.value = `${nom} supprimée.`
    edite.value = null
    await charger()
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

/** La règle de publication de la direction des campagnes que porte cette organisation. */
async function regler(s: Structure, validation: boolean) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/structures/${s.id}/regle-de-publication`, { method: 'PUT', body: { validation_proprietaire: validation } })
    message.value = validation
      ? `${s.nom} : les missions de la direction attendront votre accord.`
      : `${s.nom} : la direction publie ses missions seule.`
    await charger()
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

async function enregistrer() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const enregistree = courante.value
      ? await appeler<Structure>(`/api/v1/structures/${courante.value.id}`, { method: 'PATCH', body: { ...fiche, revision_attendue: courante.value.revision } })
      : await appeler<Structure>('/api/v1/structures', { method: 'POST', body: { ...fiche } })
    message.value = `${enregistree.nom} enregistrée.`
    edite.value = null
    await charger()
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) {
      edite.value = null
      await charger()
    }
  } finally {
    envoi.value = false
  }
}

quandPret(charger, PILOTAGE, ['cadrage', 'budget'])
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="PILOTAGE" :espaces="['cadrage', 'budget']">
      <RetourCampagne espace="budget" />
      <div class="entete-page">
        <h1>Structures</h1>
        <button v-if="edite !== 'nouvelle'" type="button" class="bouton" @click="editer(null)">Ajouter une structure</button>
      </div>
      <p class="rappel">Une structure porte une campagne (son accord est alors demandé avant le lancement) ou la soutient comme partenaire.</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <form v-if="edite" class="carte fiche" @submit.prevent="enregistrer">
        <h2>{{ courante ? courante.nom : 'Nouvelle structure' }}</h2>
        <div class="grille-champs">
          <div class="champ large"><label for="nom">Nom</label><input id="nom" v-model="fiche.nom" required minlength="2" maxlength="200"></div>
          <div class="champ"><label for="type">Type</label><input id="type" v-model="fiche.type" maxlength="80" placeholder="Association, lycée, centre de santé, entreprise"></div>
          <div class="champ"><label for="region">Région</label><input id="region" v-model="fiche.region" maxlength="100"></div>
          <div class="champ"><label for="commune">Commune</label><input id="commune" v-model="fiche.commune" maxlength="100"></div>
          <div class="champ"><label for="contact">Personne à joindre</label><input id="contact" v-model="fiche.contact_nom" maxlength="120"></div>
          <div class="champ"><label for="canal">Comment la joindre</label><input id="canal" v-model="fiche.contact_canal" maxlength="200" placeholder="Téléphone du secrétariat, courriel"></div>
        </div>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
          <button type="button" class="bouton bouton-discret" @click="edite = null">Fermer</button>
          <BoutonSupprimer v-if="courante" :envoi="envoi" question="Supprimer cette structure ?" @confirmer="supprimer" />
        </div>
      </form>

      <p v-if="structures && !structures.length" class="aide">Aucune structure pour le moment.</p>
      <div class="liste-cartes">
        <article v-for="s in structures ?? []" :key="s.id" class="carte ligne">
          <header><h2>{{ s.nom }}</h2><span v-if="s.type" class="pastille">{{ s.type }}</span></header>
          <p class="aide">
            <template v-for="(info, i) in [s.commune, s.region, s.contact_nom, s.contact_canal].filter(Boolean)" :key="i">{{ i ? ' · ' : '' }}{{ info }}</template>
          </p>
          <label v-if="a('proprietaire')" class="case">
            <input type="checkbox" :checked="s.validation_proprietaire" :disabled="envoi" @change="regler(s, ($event.target as HTMLInputElement).checked)">
            <span>Les missions publiées par la direction de ses campagnes attendent mon accord</span>
          </label>
          <p v-else-if="s.validation_proprietaire" class="aide">Les missions de la direction attendent l'accord du propriétaire.</p>
          <div class="boutons"><button type="button" class="bouton bouton-discret" @click="editer(s)">Modifier</button></div>
        </article>
      </div>
    </AccesRole>
  </section>
</template>
