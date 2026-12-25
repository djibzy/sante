<script setup lang="ts">
import type { BenevoleDuJour, PublicationsDuJour } from '~/types/campagnes'

// L'espace Bénévoles : ce qui attend, chaque bénévole, où il en est aujourd'hui, et un message WhatsApp prêt à partir ;
// puis le terrain (activités, missions, présences) et le lien pour recruter.
const { reference, campagne, chargerCampagne } = useCampagne()
useSeoMeta({ title: 'Bénévoles' })
const { appeler } = useApiCampagnes()
const { quandPret, pilote, moi } = useMoi()
const jour = ref<PublicationsDuJour | null>(null)
const erreur = ref('')
const voirPublies = ref(false)

async function charger() {
  if (campagne.value?.mode === 'physique') return
  try {
    jour.value = await appeler<PublicationsDuJour>(`/api/v1/campagnes/${reference.value}/publications-du-jour`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

const aRelancer = computed(() => (jour.value?.benevoles ?? []).filter(b => b.etat !== 'publie'))
// Une équipe de cent personnes ne se déroule pas d'un coup sur un téléphone.
const AU_PLUS = 5
const toutesLesRelances = ref(false)
const relancesVues = computed(() => toutesLesRelances.value ? aRelancer.value : aRelancer.value.slice(0, AU_PLUS))
const publies = computed(() => (jour.value?.benevoles ?? []).filter(b => b.etat === 'publie'))
const total = computed(() => jour.value?.benevoles.length ?? 0)
const part = computed(() => total.value ? Math.round(100 * (jour.value?.publie ?? 0) / total.value) : 0)

/** Un message prêt à envoyer sur WhatsApp, avec le lien de l'écran du bénévole. */
function relance(b: BenevoleDuJour): string {
  const prenom = b.nom.split(' ')[0]
  const site = import.meta.client ? window.location.origin : ''
  const texte = b.etat === 'choisi'
    ? `Bonjour ${prenom}, merci d'avoir choisi votre publication du jour. Quand c'est publié, touchez « Oui, c'est publié » : ${site}/benevole/aujourdhui`
    : `Bonjour ${prenom}, la publication du jour est prête. Il suffit de copier le texte et de publier : ${site}/benevole/aujourdhui`
  const numero = b.telephone.replace(/\D/g, '')
  return `https://wa.me/${numero}?text=${encodeURIComponent(texte)}`
}

const heure = (iso: string | null) => iso ? new Date(iso).toISOString().slice(11, 16).replace(':', ' h ') : ''

quandPret(async () => {
  await chargerCampagne()
  await charger()
}, COORDINATION)
</script>

<template>
  <div class="rubrique">
    <AccesRole :roles="COORDINATION">
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="!jour && !erreur && campagne?.mode !== 'physique'" class="aide" role="status">Chargement…</p>

      <ATraiter espace="benevoles" />

      <template v-if="jour">
        <h2>Aujourd'hui, {{ jourLong(jour.jour) }}</h2>
        <p v-if="!jour.plan_publie" class="alerte alerte-info" role="note">
          Aucune publication n'est proposée aujourd'hui : les bénévoles n'ont rien à faire.
        </p>

        <div v-if="jour.plan_publie && total" class="chiffres">
          <div class="chiffre succes"><strong>{{ jour.publie }}</strong><span>ont publié</span></div>
          <div class="chiffre accent"><strong>{{ jour.choisi }}</strong><span>ont choisi, pas encore publié</span></div>
          <div class="chiffre"><strong>{{ jour.rien }}</strong><span>n'ont rien pris</span></div>
        </div>
        <div v-if="jour.plan_publie && total" class="barre" role="img" :aria-label="`${part} % des bénévoles ont publié`">
          <span :style="{ width: `${part}%` }" />
        </div>

        <template v-if="jour.plan_publie && aRelancer.length">
          <h3>À relancer ({{ aRelancer.length }})</h3>
          <ul class="liste">
            <li v-for="b in relancesVues" :key="b.id" class="carte ligne">
              <div>
                <strong>{{ b.nom }}</strong>
                <span class="aide">
                  {{ b.etat === 'choisi' ? `a choisi « ${b.titre} »` : 'n\'a rien pris' }}<template v-if="b.equipe"> · {{ b.equipe }}</template><template v-if="b.zone"> · {{ b.zone }}</template>
                </span>
              </div>
              <a v-if="b.telephone" :href="relance(b)" target="_blank" rel="noopener noreferrer" class="bouton bouton-secondaire bouton-petit">Relancer sur WhatsApp</a>
            </li>
          </ul>
          <button v-if="aRelancer.length > AU_PLUS" type="button" class="bouton bouton-discret" :aria-expanded="toutesLesRelances" @click="toutesLesRelances = !toutesLesRelances">{{ toutesLesRelances ? 'Montrer moins' : `Voir les ${aRelancer.length - AU_PLUS} autres` }}</button>
        </template>
        <p v-else-if="jour.plan_publie && total" class="alerte alerte-succes" role="status">Tout le monde a publié aujourd'hui. Bravo à l'équipe !</p>
        <p v-if="!total" class="aide">Aucun bénévole n'a encore accès à cette campagne.</p>

        <template v-if="publies.length">
          <button type="button" class="bouton bouton-discret" :aria-expanded="voirPublies" @click="voirPublies = !voirPublies">
            {{ voirPublies ? 'Masquer' : 'Voir' }} ceux qui ont publié ({{ publies.length }})
          </button>
          <ul v-if="voirPublies" class="liste">
            <li v-for="b in publies" :key="b.id" class="carte ligne">
              <div><strong>{{ b.nom }}</strong><span class="aide">« {{ b.titre }} »<template v-if="b.publie_le">, à {{ heure(b.publie_le) }}</template></span></div>
            </li>
          </ul>
        </template>

      </template>

      <h2 class="autres">Tout pour les bénévoles</h2>
      <RubriquesEspace espace="benevoles">
        <li v-if="moi?.gere_les_acces"><NuxtLink :to="{ path: '/acces', query: { onglet: 'demandes', campagne: reference } }" class="carte"><strong>Demandes</strong><span class="aide">Accepter ceux qui veulent rejoindre la campagne.</span></NuxtLink></li>
        <li><NuxtLink :to="{ path: '/annuaire', query: { campagne: reference } }" class="carte"><strong>Annuaire</strong><span class="aide">Les fiches de coordination, à jour.</span></NuxtLink></li>
      </RubriquesEspace>
      <details v-if="campagne && !pilote" class="carte volet">
        <summary>Le cadrage en bref</summary>
        <CadrageEnBref :campagne="campagne" />
      </details>
      <RecrutementCampagne v-if="pilote && campagne?.ouverte && campagne.prerequis" />
    </AccesRole>
  </div>
</template>

<style scoped>
h2 { font-size: 1.25rem; margin: 0.4rem 0 0.8rem; }
h3 { font-size: 1.05rem; margin: 1.4rem 0 0.5rem; }
.chiffres { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(30%, 150px), 1fr)); gap: 10px; }
.chiffre { display: grid; gap: 2px; padding: 12px 14px; border-radius: var(--rayon); border: 1px solid var(--bordure); background: var(--surface); }
.chiffre strong { font-size: 1.8rem; line-height: 1.1; }
.chiffre span { font-family: var(--police, system-ui, sans-serif); font-size: 0.9rem; line-height: 1.3; font-weight: 400; color: var(--texte-doux); }
.chiffre.succes strong { color: var(--succes); }
.chiffre.accent strong { color: var(--primaire-fonce); }
.barre { height: 10px; border-radius: 999px; background: var(--fond-doux); margin: 12px 0 4px; overflow: hidden; }
.barre span { display: block; height: 100%; background: var(--succes); }
.liste { list-style: none; padding: 0; margin: 0 0 8px; display: grid; gap: 8px; }
.liste .ligne { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 12px; }
.liste .ligne > div { display: grid; gap: 2px; }
.autres { margin-top: 1.8rem; }
</style>
