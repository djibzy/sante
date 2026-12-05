<script setup lang="ts">
import type { BenevoleDuJour, PublicationsDuJour } from '~/types/campagnes'

// L'écran du jour de l'équipe : combien ont publié, et qui relancer. Le responsable des
// bénévoles y voit son travail du jour ; la direction y trouve aussi ce qui attend sa main.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Aujourd\'hui', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret, pilote } = useMoi()
const jour = ref<PublicationsDuJour | null>(null)
const erreur = ref('')
const voirPublies = ref(false)

async function charger() {
  try {
    jour.value = await appeler<PublicationsDuJour>(`/api/v1/campagnes/${reference.value}/publications-du-jour`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

const aRelancer = computed(() => (jour.value?.benevoles ?? []).filter(b => b.etat !== 'publie'))
const publies = computed(() => (jour.value?.benevoles ?? []).filter(b => b.etat === 'publie'))
const total = computed(() => jour.value?.benevoles.length ?? 0)
const part = computed(() => total.value ? Math.round(100 * (jour.value?.publie ?? 0) / total.value) : 0)

/** Un message prêt à envoyer sur WhatsApp, avec le lien de l'écran du bénévole. */
function relance(b: BenevoleDuJour): string {
  const prenom = b.nom.split(' ')[0]
  const site = import.meta.client ? window.location.origin : ''
  const texte = b.etat === 'choisi'
    ? `Bonjour ${prenom}, merci d'avoir choisi votre publication du jour. Quand c'est publié, touchez « J'ai publié » : ${site}/benevole/aujourdhui`
    : `Bonjour ${prenom}, la publication du jour est prête. Il suffit de copier le texte et de publier : ${site}/benevole/aujourdhui`
  const numero = b.telephone.replace(/\D/g, '')
  return `https://wa.me/${numero}?text=${encodeURIComponent(texte)}`
}

const heure = (iso: string | null) => iso ? new Date(iso).toISOString().slice(11, 16).replace(':', ' h ') : ''

quandPret(() => Promise.all([chargerCampagne(), charger()]), COORDINATION)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="!jour && !erreur" class="aide" role="status">Chargement…</p>

      <template v-if="jour">
        <h2>Publications du {{ jourLong(jour.jour) }}</h2>
        <p v-if="!jour.plan_publie" class="alerte alerte-info" role="note">
          Aucune publication n'est proposée aujourd'hui : les bénévoles n'ont rien à faire.
          <NuxtLink v-if="pilote" :to="`/campagnes/${reference}/digital`">Préparer le plan du jour</NuxtLink>
        </p>

        <div class="chiffres">
          <div class="chiffre succes"><strong>{{ jour.publie }}</strong><span>ont publié</span></div>
          <div class="chiffre accent"><strong>{{ jour.choisi }}</strong><span>ont choisi, pas encore publié</span></div>
          <div class="chiffre"><strong>{{ jour.rien }}</strong><span>n'ont rien pris</span></div>
        </div>
        <div v-if="total" class="barre" role="img" :aria-label="`${part} % des bénévoles ont publié`">
          <span :style="{ width: `${part}%` }" />
        </div>

        <template v-if="jour.plan_publie && aRelancer.length">
          <h3>À relancer ({{ aRelancer.length }})</h3>
          <ul class="liste">
            <li v-for="b in aRelancer" :key="b.id" class="carte ligne">
              <div>
                <strong>{{ b.nom }}</strong>
                <span class="aide">
                  {{ b.etat === 'choisi' ? `a choisi « ${b.titre} »` : 'n\'a rien pris' }}<template v-if="b.equipe"> · {{ b.equipe }}</template><template v-if="b.zone"> · {{ b.zone }}</template>
                </span>
              </div>
              <a v-if="b.telephone" :href="relance(b)" target="_blank" rel="noopener noreferrer" class="bouton bouton-secondaire bouton-petit">Relancer sur WhatsApp</a>
            </li>
          </ul>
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

        <p v-if="pilote" class="suite">
          <NuxtLink :to="`/campagnes/${reference}`">Ce qui attend votre validation</NuxtLink>
          · <NuxtLink :to="`/campagnes/${reference}/releves`">Relevés à relire</NuxtLink>
        </p>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
h2 { font-size: 1.25rem; margin: 0.4rem 0 0.8rem; }
h3 { font-size: 1.05rem; margin: 1.4rem 0 0.5rem; }
.chiffres { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 150px), 1fr)); gap: 10px; }
.chiffre { display: grid; gap: 2px; padding: 12px 14px; border-radius: var(--rayon); border: 1px solid var(--bordure); background: var(--surface); }
.chiffre strong { font-size: 1.8rem; line-height: 1.1; }
.chiffre.succes strong { color: var(--succes); }
.chiffre.accent strong { color: var(--primaire-fonce); }
.barre { height: 10px; border-radius: 999px; background: var(--fond-doux); margin: 12px 0 4px; overflow: hidden; }
.barre span { display: block; height: 100%; background: var(--succes); }
.liste { list-style: none; padding: 0; margin: 0 0 8px; display: grid; gap: 8px; }
.liste .ligne { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 12px; }
.liste .ligne > div { display: grid; gap: 2px; }
.suite { margin-top: 20px; }
</style>
