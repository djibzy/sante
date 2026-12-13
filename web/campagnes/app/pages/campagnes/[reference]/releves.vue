<script setup lang="ts">
import type { PageReleves, Releve } from '~/types/campagnes'

// Relecture des relevés : la direction confirme une déclaration ou ne la retient pas, avec un
// motif choisi dans une liste. Seul ce qui est relu entre dans les totaux « relus ».
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Relevés à relire', robots: 'noindex' })
const route = useRoute()
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const { referentiel, chargerReferentiel } = useReferentiel()
const ONGLETS = [
  { cle: 'soumis', titre: 'À relire' }, { cle: 'relu', titre: 'Relus' },
  { cle: 'rejete', titre: 'Non retenus' },
]
const onglet = computed(() => ONGLETS.find(o => o.cle === route.query.statut) ?? ONGLETS[0]!)
const releves = ref<Releve[]>([])
const suivant = ref<string | null>(null)
const charge = ref(false)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const ecarte = ref<string | null>(null)
const motif = ref('incomplet')
const REFUS = [
  { cle: 'incomplet', libelle: 'Relevé incomplet' }, { cle: 'doublon', libelle: 'Doublon' },
  { cle: 'incoherent', libelle: 'Chiffres incohérents' },
]
const libelleMesure = (cle: string) => referentiel.value?.mesures[cle] ?? cle
// Les captures ouvertes, en adresses « blob: » locales : jamais une adresse publique.
const captures = reactive<Record<string, string>>({})
async function voirCapture(r: Releve) {
  try {
    const image = await appeler<Blob>(`/api/v1/releves-digitaux/${r.id}/capture`, { responseType: 'blob' })
    captures[r.id] = URL.createObjectURL(image)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
onBeforeUnmount(() => Object.values(captures).forEach(URL.revokeObjectURL))

async function lister(suite = false) {
  try {
    const page = await appeler<PageReleves>(`/api/v1/campagnes/${reference.value}/digital/releves`, {
      query: { statut: onglet.value.cle, ...(suite && suivant.value ? { apres: suivant.value } : {}) },
    })
    releves.value = suite ? [...releves.value, ...page.releves] : page.releves
    suivant.value = page.suivant
    charge.value = true
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function relire(r: Releve, decision: 'relu' | 'rejete') {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/releves-digitaux/${r.id}/revue`, {
      method: 'POST',
      body: {
        decision, motif: decision === 'relu' ? 'declaration_confirmee' : motif.value,
        revision_attendue: r.revision,
      },
    })
    message.value = decision === 'relu'
      ? `Relevé de ${r.benevole} : relu, il entre dans les totaux relus.`
      : `Relevé de ${r.benevole} : non retenu.`
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
    ecarte.value = null
    await lister()
  }
}

quandPret(async () => {
  await Promise.all([chargerCampagne(), lister()])
  try {
    await chargerReferentiel()
  } catch (e) {
    erreur.value = messageApi(e)
  }
}, PILOTAGE)
watch(() => route.query.statut, () => lister())
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="PILOTAGE">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <h2>Relevés des bénévoles</h2>
      <p class="rappel">Un relevé est une déclaration : ouvrez le lien public, comparez, puis confirmez ou écartez. Le bénévole peut joindre une capture d'écran : elle n'est visible que par vous et lui, et s'efface avec le relevé.</p>
      <nav class="onglets" aria-label="Filtrer les relevés">
        <NuxtLink v-for="o in ONGLETS" :key="o.cle" :to="{ query: { statut: o.cle } }" :class="{ actif: o.cle === onglet.cle }">{{ o.titre }}</NuxtLink>
      </nav>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <p v-if="charge && !releves.length" class="aide">Aucun relevé ici.</p>
      <div class="liste-cartes">
        <article v-for="r in releves" :key="r.id" class="carte ligne">
          <header>
            <h3>{{ r.benevole }}</h3>
            <span class="pastille" :class="{ 'pastille-attente': r.statut === 'soumis', 'pastille-succes': r.statut === 'relu', 'pastille-danger': r.statut === 'rejete' }">{{ r.libelle_statut }}</span>
          </header>
          <p>{{ r.nom_reseau }} · {{ r.nom_format }} – {{ r.titre }}<template v-if="r.mission_annulee"> · mission annulée (hors totaux)</template></p>
          <p class="aide">
            Publié le {{ formaterDateHeure(r.publie_le) }}, compteurs observés le {{ formaterDateHeure(r.observe_le) }}
            <template v-if="r.statut === 'rejete'"> · motif : {{ r.libelle_motif }}</template>
          </p>
          <dl class="definitions">
            <div v-for="(valeur, cle) in r.mesures" :key="cle"><dt>{{ libelleMesure(String(cle)) }}</dt><dd>{{ lireComptage(valeur) }}</dd></div>
          </dl>
          <p v-if="r.compte_rendu" class="compte-rendu"><strong>Compte rendu du bénévole :</strong> {{ r.compte_rendu }}</p>
          <p v-if="r.capture">
            <button v-if="!captures[r.id]" type="button" class="bouton bouton-discret" @click="voirCapture(r)">Voir la capture d'écran</button>
            <img v-else :src="captures[r.id]" :alt="`Capture d'écran de la publication de ${r.benevole}`" class="capture">
          </p>
          <p v-if="r.lien_publication"><a :href="r.lien_publication" target="_blank" rel="noopener noreferrer">Ouvrir la publication</a></p>
          <p v-else class="aide">Pas de lien pour ce format : la mesure reste une déclaration.</p>
          <p v-if="r.statut !== 'relu' && r.approuve" class="aide">
            Dernière version relue, toujours comptée :
            <template v-for="(valeur, cle, i) in r.approuve.mesures" :key="cle">{{ i ? ', ' : '' }}{{ libelleMesure(String(cle)).toLowerCase() }} {{ lireComptage(valeur) }}</template>.
          </p>
          <template v-if="r.statut === 'soumis' && campagne?.ouverte">
            <div v-if="ecarte === r.id" class="boutons">
              <div class="champ motif">
                <label :for="`motif-${r.id}`">Motif</label>
                <select :id="`motif-${r.id}`" v-model="motif"><option v-for="m in REFUS" :key="m.cle" :value="m.cle">{{ m.libelle }}</option></select>
              </div>
              <button type="button" class="bouton bouton-danger bouton-petit" :disabled="envoi" @click="relire(r, 'rejete')">Ne pas retenir</button>
              <button type="button" class="bouton bouton-discret" @click="ecarte = null">Annuler</button>
            </div>
            <div v-else class="boutons">
              <button type="button" class="bouton bouton-petit" :disabled="envoi" @click="relire(r, 'relu')">Confirmer ce relevé</button>
              <button type="button" class="bouton bouton-discret" @click="ecarte = r.id">Ne pas retenir…</button>
            </div>
          </template>
        </article>
      </div>
      <div v-if="suivant" class="boutons suite"><button type="button" class="bouton bouton-secondaire" @click="lister(true)">Afficher la suite</button></div>
    </AccesRole>
  </section>
</template>

<style scoped>
h2 { margin-top: 0; }
.motif { margin: 0; min-width: 200px; }
.compte-rendu { overflow-wrap: anywhere; }
.capture { display: block; max-width: min(100%, 360px); max-height: 640px; border-radius: 8px; border: 1px solid var(--bordure, #ddd); }
.suite { justify-content: center; margin-top: 14px; }
.definitions { grid-template-columns: repeat(auto-fit, minmax(min(100%, 150px), 1fr)); margin: 4px 0; }
</style>
