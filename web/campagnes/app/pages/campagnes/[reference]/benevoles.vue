<script setup lang="ts">
import type { BenevoleClasse, Classement, Prioritaires } from '~/types/campagnes'

// Les bénévoles de la campagne classés par niveau : qui confier d'abord, qui relancer. Le niveau
// se calcule à partir des présences et des preuves ; il n'est jamais écrit sur la fiche.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Bénévoles par niveau', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const classement = ref<Classement | null>(null)
const erreur = ref('')
const activite = ref<'tout' | 'terrain' | 'digital'>('tout')
const tri = ref<'niveau' | 'relancer' | 'nom'>('niveau')
const niveau = ref('')
const q = ref('')

async function charger() {
  try {
    classement.value = await appeler<Classement>(`/api/v1/campagnes/${reference.value}/classement`, {
      query: { activite: activite.value, tri: tri.value, ...(q.value.trim() ? { q: q.value.trim() } : {}) },
    })
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
const visibles = computed(() => (classement.value?.benevoles ?? []).filter(b => !niveau.value || b.niveau === niveau.value))

/** Un message prêt à envoyer sur WhatsApp pour rappeler les preuves en retard. */
function relance(b: BenevoleClasse): string {
  const site = import.meta.client ? window.location.origin : ''
  const texte = b.preuves_manquantes
    ? `Bonjour ${b.prenom}, merci pour vos publications. Il manque la preuve de ${b.preuves_manquantes > 1 ? `${b.preuves_manquantes} publications` : 'une publication'} : touchez « J'ai publié » et envoyez le lien et les chiffres ici : ${site}/benevole/digital`
    : `Bonjour ${b.prenom}, la campagne continue et nous comptons sur vous. Vos missions vous attendent : ${site}/benevole/aujourdhui`
  return `https://wa.me/${b.telephone.replace(/\D/g, '')}?text=${encodeURIComponent(texte)}`
}

// Campagne rémunérée : les bénévoles de l'annuaire classés par points, toutes campagnes réunies.
const prioritaires = ref<Prioritaires | null>(null)
async function chargerPrioritaires() {
  if (!campagne.value?.remuneree) return
  try {
    prioritaires.value = await appeler<Prioritaires>(`/api/v1/campagnes/${reference.value}/prioritaires`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

let attente: ReturnType<typeof setTimeout> | undefined
watch(q, () => { clearTimeout(attente); attente = setTimeout(charger, 300) })
watch([activite, tri], charger)
quandPret(() => Promise.all([chargerCampagne().then(chargerPrioritaires), charger()]), COORDINATION)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <h2>Bénévoles par niveau</h2>
      <p class="rappel">
        Le niveau se calcule à partir de ce que chacun a fait dans cette campagne : présences, publications et preuves.
        Il change tout seul et n'est jamais écrit sur la fiche. {{ classement?.bareme }}
      </p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="classement" class="repartition">
        <button
          v-for="r in classement.repartition" :key="r.niveau" type="button" class="carte chiffre"
          :class="{ actif: niveau === r.niveau }" :aria-pressed="niveau === r.niveau" @click="niveau = niveau === r.niveau ? '' : r.niveau"
        ><strong>{{ r.nombre }}</strong><span>{{ r.libelle }}</span></button>
        <button type="button" class="carte chiffre relancer" :class="{ actif: tri === 'relancer' }" @click="tri = tri === 'relancer' ? 'niveau' : 'relancer'">
          <strong>{{ classement.a_relancer }}</strong><span>À relancer</span>
        </button>
      </div>
      <div class="grille-champs filtres">
        <div class="champ">
          <label for="classement-q">Chercher (nom, zone, équipe)</label>
          <input id="classement-q" v-model="q" type="search" maxlength="80">
        </div>
        <div class="champ">
          <label for="classement-activite">Activité comptée</label>
          <select id="classement-activite" v-model="activite">
            <option value="tout">Terrain et digital</option>
            <option value="terrain">Terrain seulement</option>
            <option value="digital">Digital seulement</option>
          </select>
        </div>
        <div class="champ">
          <label for="classement-tri">Ordre</label>
          <select id="classement-tri" v-model="tri">
            <option value="niveau">Les plus actifs d'abord</option>
            <option value="relancer">À relancer d'abord</option>
            <option value="nom">Par nom</option>
          </select>
        </div>
      </div>
      <p v-if="classement?.tronque" class="aide">Liste limitée aux 2 000 premiers bénévoles : affinez la recherche.</p>
      <p v-if="classement && !visibles.length" class="aide">Aucun bénévole ici.</p>
      <div class="liste-cartes">
        <article v-for="b in visibles" :key="b.id" class="carte ligne">
          <header>
            <h3>{{ b.prenom }} {{ b.nom }}</h3>
            <span class="pastille" :class="{ 'pastille-succes': b.niveau === 'pilier' || b.niveau === 'actif', 'pastille-accent': b.niveau === 'debutant', 'pastille-attente': b.niveau === 'nouveau' || b.niveau === 'a_demarrer' }">{{ b.libelle_niveau }} · {{ b.points }} pt{{ b.points > 1 ? 's' : '' }}</span>
          </header>
          <p class="aide">{{ [b.zone, b.equipe].filter(Boolean).join(' · ') || 'Zone et équipe non renseignées' }}</p>
          <dl class="definitions">
            <div><dt>Terrain</dt><dd>{{ b.presences }} présence{{ b.presences > 1 ? 's' : '' }} sur {{ b.terrain }}<template v-if="b.absences"> · {{ b.absences }} absence{{ b.absences > 1 ? 's' : '' }}</template></dd></div>
            <div><dt>Publications</dt><dd>{{ b.preuves }} preuve{{ b.preuves > 1 ? 's' : '' }} sur {{ b.publications }} · {{ b.preuves_relues }} relue{{ b.preuves_relues > 1 ? 's' : '' }}</dd></div>
            <div><dt>Fiabilité</dt><dd>{{ b.fiabilite === null ? '—' : `${b.fiabilite} %` }}</dd></div>
            <div><dt>Dernière activité</dt><dd>{{ b.derniere_activite ? jourLong(b.derniere_activite) : '—' }}</dd></div>
          </dl>
          <p v-if="b.a_relancer.length" class="alerte alerte-info" role="note">À relancer : {{ b.a_relancer.join(' ; ') }}.</p>
          <div v-if="b.telephone" class="boutons">
            <a :href="relance(b)" target="_blank" rel="noopener noreferrer" class="bouton bouton-secondaire bouton-petit">Relancer sur WhatsApp</a>
            <a :href="`tel:${b.telephone}`" class="bouton bouton-discret">Appeler</a>
          </div>
        </article>
      </div>

      <template v-if="prioritaires">
        <h2 id="prioritaires">Campagne rémunérée : bénévoles prioritaires</h2>
        <p class="aide">Les bénévoles de l'annuaire qui ont le plus de points, toutes campagnes réunies, passent d'abord. {{ prioritaires.regle }}</p>
        <p v-if="!prioritaires.benevoles.length" class="aide">Aucun bénévole n'a encore de points.</p>
        <ol v-else class="prioritaires">
          <li v-for="b in prioritaires.benevoles" :key="b.id">
            <strong>{{ b.prenom }} {{ b.nom }}</strong> · {{ b.points }} point{{ b.points > 1 ? 's' : '' }}
            <span v-if="b.zone" class="aide"> · {{ b.zone }}</span>
            <span v-if="b.dans_la_campagne" class="pastille pastille-succes">Déjà dans la campagne</span>
            <a v-else-if="b.telephone" :href="`tel:${b.telephone}`" class="bouton bouton-discret bouton-petit">Appeler</a>
          </li>
        </ol>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
h2 { margin-top: 0; }
#prioritaires { margin-top: 28px; }
.prioritaires { display: grid; gap: 8px; padding-left: 1.4em; }
.prioritaires li { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.repartition { display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 10px; margin: 12px 0; }
.chiffre { display: flex; flex-direction: column; align-items: flex-start; gap: 2px; cursor: pointer; text-align: left; font: inherit; }
.chiffre strong { font-size: 1.5rem; }
.chiffre.actif { outline: 2px solid var(--campagne, currentColor); }
.relancer strong { color: var(--danger, #b42318); }
.filtres { margin-bottom: 12px; }
.definitions { grid-template-columns: repeat(auto-fit, minmax(min(100%, 150px), 1fr)); margin: 4px 0; }
</style>
