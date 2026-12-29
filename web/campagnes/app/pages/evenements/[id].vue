<script setup lang="ts">
// La fiche d'un événement : de quoi l'on parle, avec qui, quand et où, et l'inscription, qui ne
// demande qu'un compte. Après : ce qui s'est dit et où le revoir.
const route = useRoute()
const { appeler } = useApiCampagnes()
const { evenements, erreur, charger, utilisateur } = useEvenements()
const evenement = computed(() => evenements.value?.find(e => e.id === route.params.id) ?? null)
const autres = computed(() => (evenements.value ?? []).filter(e => aVenir(e) && e.id !== evenement.value?.id && e.espace === evenement.value?.espace).slice(0, 3))
useSeoMeta({ title: () => evenement.value?.titre ?? 'Événement', description: () => evenement.value?.description ?? '' })

await useApercu('evenement', String(route.params.id))

const envoi = ref(false)
const refus = ref('')
async function changer(method: 'POST' | 'DELETE') {
  refus.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/moi/evenements/${evenement.value!.id}/inscription`, { method })
  } catch (e) {
    refus.value = messageApi(e)
  } finally {
    await charger()
    envoi.value = false
  }
}
</script>

<template>
  <div class="conteneur">
    <p class="retour"><NuxtLink to="/evenements">← Tous les événements</NuxtLink></p>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!evenements && !erreur" class="aide" role="status">Chargement…</p>
    <div v-else-if="evenements && !evenement" class="carte">
      <h1>Événement introuvable</h1>
      <p>Il est ancien, ou il n'est pas annoncé.</p>
    </div>
    <template v-else-if="evenement">
      <div class="corps">
        <div>
          <div class="visuel">
            <ImageScene :scene="GENRES_EVENEMENT[evenement.genre].scene" :couleur="evenement.couleur" />
            <EtiquetteType :type="evenement.genre" :nom="evenement.libelle_genre" class="etiquette" />
          </div>
          <h1>{{ evenement.titre }}</h1>
          <p>{{ evenement.libelle_espace }}, campagne <NuxtLink :to="`/decouvrir/${evenement.campagne}`">{{ evenement.nom_campagne }}</NuxtLink></p>
        </div>
        <aside class="carte cote" aria-label="Participer">
          <dl>
            <div><dt>Quand</dt><dd>{{ jourLong(evenement.jour) }} {{ creneau(evenement.heure_debut, evenement.heure_fin) || (evenement.heure_debut ? `à ${heureCourte(evenement.heure_debut)}` : '') }}</dd></div>
            <div v-if="evenement.lieu"><dt>{{ GENRES_EVENEMENT[evenement.genre].ou }}</dt><dd>{{ evenement.lieu }}</dd></div>
            <div v-if="evenement.intervenant"><dt>Avec</dt><dd>{{ evenement.intervenant }}</dd></div>
            <div v-if="evenement.partenaires"><dt>Organisé avec</dt><dd>{{ evenement.partenaires }}</dd></div>
          </dl>
          <p v-if="!evenement.inscrit || !aVenir(evenement)" class="etat" :class="evenement.etat">{{ etatEvenement(evenement) }}</p>
          <template v-if="aVenir(evenement)">
            <template v-if="evenement.inscrit">
              <p class="inscrit" role="status">✓ Inscription confirmée</p>
              <a v-if="evenement.lien" :href="evenement.lien" target="_blank" rel="noopener noreferrer" class="bouton bouton-large">Rejoindre</a>
              <p class="aide">Le lien reste ici et dans « Mes événements ».</p>
              <button type="button" class="bouton bouton-discret bouton-large" :disabled="envoi" @click="changer('DELETE')">Je ne viens plus</button>
            </template>
            <template v-else>
              <button v-if="utilisateur && evenement.etat === 'ouvert'" type="button" class="bouton bouton-large" :disabled="envoi" @click="changer('POST')">Je m'inscris</button>
              <template v-else-if="evenement.etat === 'ouvert'">
                <NuxtLink :to="{ path: '/inscription', query: { retour: route.fullPath } }" class="bouton bouton-large">Je m'inscris</NuxtLink>
                <p class="aide">Déjà un compte ? <NuxtLink :to="{ path: '/connexion', query: { retour: route.fullPath } }">Se connecter</NuxtLink></p>
              </template>
              <a v-if="evenement.lien" :href="evenement.lien" target="_blank" rel="noopener noreferrer" class="bouton bouton-secondaire bouton-large suivre">Suivre sans m'inscrire</a>
            </template>
          </template>
          <a v-else-if="evenement.rediffusion" :href="evenement.rediffusion" target="_blank" rel="noopener noreferrer" class="bouton bouton-large">Revoir</a>
          <p v-if="refus" class="alerte alerte-erreur" role="alert">{{ refus }}</p>
          <div v-if="evenement.etat !== 'annule'" class="partager"><ChartePartager :titre="evenement.titre" :detail="`${evenement.libelle_genre}, ${jourLong(evenement.jour)}${evenement.heure_debut ? ` à ${heureCourte(evenement.heure_debut)}` : ''}`" libelle="Partager l'événement" class="bouton-large" /></div>
        </aside>
        <div>
          <template v-if="evenement.compte_rendu">
            <h2>Ce qui s'est dit</h2>
            <p class="lignes">{{ evenement.compte_rendu }}</p>
          </template>
          <template v-if="evenement.description">
            <h2>De quoi l'on parle</h2>
            <p class="lignes">{{ evenement.description }}</p>
          </template>
        </div>
      </div>
      <section v-if="autres.length">
        <h2>Dans le même espace</h2>
        <div class="cartes-images"><CarteEvenement v-for="e in autres" :key="e.id" :evenement="e" niveau="h3" /></div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.retour { margin: 0 0 8px; }
.retour a { display: inline-flex; align-items: center; min-height: 44px; font-size: 0.9rem; }
.corps { display: grid; gap: 16px; }
.visuel { position: relative; margin-bottom: 14px; }
.visuel .image-scene { border-radius: var(--rayon); aspect-ratio: 400 / 190; }
.visuel .etiquette { position: absolute; left: 14px; bottom: 14px; }
h1 { margin-bottom: 4px; font-size: clamp(1.4rem, 3.6vw, 1.9rem); overflow-wrap: anywhere; }
h2 { margin: 0 0 6px; font-size: 1.2rem; }
.corps p { margin: 0 0 12px; }
.lignes { white-space: pre-line; overflow-wrap: anywhere; }
.cote { align-self: start; }
.cote dl { display: grid; gap: 8px; margin: 0 0 12px; }
.cote dt { color: var(--texte-doux); font-size: 0.82rem; }
.cote dd { margin: 0; font-weight: 600; overflow-wrap: anywhere; }
.cote p { margin: 0 0 10px; }
.cote .aide { margin: 10px 0 0; text-align: center; }
.suivre, .partager { margin-top: 10px; }
.etat { font-weight: 650; color: var(--texte-doux); }
.etat.ouvert, .inscrit { color: var(--succes); font-weight: 650; }
@media (min-width: 900px) {
  .corps { grid-template-columns: minmax(0, 1fr) 310px; column-gap: 30px; }
  .cote { grid-column: 2; grid-row: 1 / 3; position: sticky; top: 84px; }
}
</style>
