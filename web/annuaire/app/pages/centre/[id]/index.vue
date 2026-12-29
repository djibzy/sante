<script setup lang="ts">
import type { Centre } from '~/types/annuaire'

const route = useRoute()
const { appeler } = useApiAnnuaire()
const { referentiel, nomType, nomCommune, nomService } = await useReferentiel()
const { data, error } = await useAsyncData(`centre-${route.params.id}`, () => appeler<Centre>(`/api/v1/centres/${route.params.id}`))
if (error.value || !data.value) {
  const absent = [404, 422].includes(error.value?.status ?? 404)
  throw createError({ status: absent ? 404 : 503, message: absent ? 'Ce centre n\'est pas dans l\'annuaire' : 'L\'annuaire ne répond pas', fatal: true })
}
const centre = data.value
const lieu = `${centre.quartier}, ${nomCommune(centre.commune)}, Bamako`
useSeoMeta({
  title: centre.nom,
  description: `${nomType(centre.type)}, ${lieu}. Téléphone ${numeroCourt(centre.telephone)}. ${centre.services.map(nomService).join(', ')}.`,
})
const jour = rangDuJour()
const itineraire = lienItineraire(centre)
const partager = computed(() => `https://wa.me/?text=${encodeURIComponent(`${centre.nom}, ${lieu}. Tél. ${numeroCourt(centre.telephone)}. ${useRequestURL().href}`)}`)

const { compterPassage } = usePassages()
onMounted(() => compterPassage('page', 'fiche'))

const signale = ref(false)
const motif = ref('')
const erreur = ref('')
const envoi = ref(false)
async function signaler() {
  erreur.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/centres/${centre.id}/signalements`, { method: 'POST', body: { motif: motif.value } })
    signale.value = true
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <article :class="`type-${centre.type}`">
    <header class="tete">
      <div class="conteneur">
        <h1>{{ centre.nom }}</h1>
        <p>{{ nomType(centre.type) }}, {{ lieu }}</p>
        <p><strong>{{ centre.toujours_ouvert ? 'Ouvert 24 h/24' : centre.ouvert_maintenant ? 'Ouvert maintenant' : 'Fermé maintenant' }}</strong></p>
        <p v-if="referentiel?.ferie && !centre.toujours_ouvert">Aujourd'hui, {{ referentiel.ferie }} : {{ centre.ferme_les_feries ? 'ce centre ferme les jours fériés.' : 'appelez avant de vous déplacer.' }}</p>
        <div class="boutons">
          <a :href="`tel:${centre.telephone}`" class="bouton plein">Appeler {{ numeroCourt(centre.telephone) }}</a>
          <a v-if="centre.telephone_2" :href="`tel:${centre.telephone_2}`" class="bouton trait">{{ numeroCourt(centre.telephone_2) }}</a>
          <a v-if="itineraire" :href="itineraire" class="bouton trait" target="_blank" rel="noopener">Itinéraire</a>
          <a :href="partager" class="bouton trait" target="_blank" rel="noopener">Partager par WhatsApp</a>
        </div>
      </div>
    </header>
    <div class="conteneur corps">
      <div>
        <h2>Services</h2>
        <ul class="services"><li v-for="s in centre.services" :key="s">{{ nomService(s) }}</li></ul>
        <h2>Comment y aller</h2>
        <p>{{ centre.repere ? `${centre.repere}. ` : '' }}{{ lieu }}.</p>
        <div v-if="itineraire" class="plan">
          <LazyCarteBamako :centres="[centre]" petite />
          <a :href="itineraire" class="bouton" target="_blank" rel="noopener">Y aller avec Maps</a>
        </div>
        <section class="verif">
          <h2>Vérifié le {{ formaterDate(centre.verifie_le) }}</h2>
          <p>{{ centre.verifie_mode === 'sur_place' ? 'L\'équipe est allée sur place.' : 'L\'équipe a appelé le centre.' }}
            <template v-if="centre.a_confirmer"> C'était il y a plus de trois mois : appelez avant de vous déplacer.</template>
          </p>
          <p v-if="signale" role="status"><strong>Merci. L'équipe va vérifier.</strong></p>
          <details v-else>
            <summary>Une information est fausse ?</summary>
            <form @submit.prevent="signaler">
              <div class="champ">
                <label for="motif">Qu'est-ce qui est faux ?</label>
                <select id="motif" v-model="motif" required>
                  <option value="" disabled>Choisissez</option>
                  <option v-for="(nom, code) in MOTIFS" :key="code" :value="code">{{ nom }}</option>
                </select>
              </div>
              <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
              <button type="submit" class="bouton" :disabled="envoi">Prévenir l'équipe</button>
            </form>
          </details>
        </section>
      </div>
      <div>
        <h2>Horaires</h2>
        <p v-if="centre.toujours_ouvert">Ouvert 24 h/24, 7 jours sur 7.</p>
        <dl v-else>
          <div v-for="(nom, i) in JOURS" :key="nom" :class="{ jour: i === jour }"><dt>{{ nom }}</dt><dd>{{ nomHoraire(centre.horaires[i]) }}</dd></div>
        </dl>
        <p v-if="centre.ferme_les_feries && !centre.toujours_ouvert" class="feries">Fermé les jours fériés.</p>
        <p class="retour"><NuxtLink :to="`/centre/${centre.id}/affichette`">Affichette à imprimer pour ce centre</NuxtLink></p>
        <p><NuxtLink to="/">Chercher un autre centre</NuxtLink></p>
      </div>
    </div>
  </article>
</template>

<style scoped>
.tete { background: var(--enseigne); color: #fff; }
.tete .conteneur { padding-block: clamp(26px, 4vw, 48px); }
.tete :focus-visible { outline-color: var(--orange); }
h1 { margin: 0; font-size: clamp(2rem, 4.6vw, 3.1rem); font-weight: 600; line-height: 1.06; overflow-wrap: anywhere; }
.tete p { margin: 8px 0 0; font-size: 1.08rem; }
.tete .boutons { gap: 10px; margin-top: 22px; }
.tete .plein { background: #fff; color: var(--banco); }
.tete .trait { background: transparent; color: #fff; border: 1.5px solid #fff; }
.tete .trait:hover { background: rgb(255 255 255 / 0.14); }
.corps { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 20px clamp(28px, 5vw, 72px); padding-block: clamp(28px, 4vw, 52px); }
@media (max-width: 820px) { .corps { grid-template-columns: minmax(0, 1fr); } }
h2 { margin: 0 0 12px; font-size: 1.55rem; }
.services { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 30px; padding: 0; list-style: none; }
.services li { padding: 6px 14px; border-radius: 999px; background: var(--primaire-clair); color: var(--vert-nuit); font-weight: 600; }
.plan { display: grid; justify-items: start; gap: 12px; }
.plan > :first-child { width: 100%; }
.verif { margin-top: 26px; padding: 18px; border-radius: 16px; background: var(--primaire-clair); }
.verif h2 { font-size: 1.15rem; margin-bottom: 4px; }
.verif p { margin: 0 0 6px; }
summary { padding: 8px 0; color: var(--vert-nuit); font-weight: 650; text-decoration: underline; cursor: pointer; }
dl { margin: 0; }
dl div { display: grid; grid-template-columns: 7.5em 1fr; padding: 9px 0; border-top: 1px solid var(--bordure); }
dd { margin: 0; }
.jour { font-weight: 750; }
.feries { margin: 12px 0 0; }
.retour { margin-top: 26px; }
</style>
