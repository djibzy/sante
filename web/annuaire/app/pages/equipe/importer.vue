<script setup lang="ts">
import type { LigneImport, ResultatImport } from '~/types/annuaire'

// Une liste de centres d'un coup : on lit le fichier, on montre ce qui sera ajouté, puis on ajoute.
// Rien ne paraît au public : chaque centre passe ensuite par la vérification.
useSeoMeta({ title: 'Importer une liste', robots: 'noindex' })
const { appeler, telecharger } = useApiAnnuaire()
const { nomCommune } = await useReferentiel()
const fichier = shallowRef<File>()
const resultat = ref<ResultatImport>()
const erreur = ref('')
const envoi = ref(false)

async function faire(action: () => Promise<void>) {
  erreur.value = ''
  envoi.value = true
  try {
    await action()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
const envoyer = (enregistrer: boolean) => faire(async () => {
  const corps = new FormData()
  corps.append('fichier', fichier.value!)
  resultat.value = await appeler<ResultatImport>('/api/v1/equipe/import', { method: 'POST', body: corps, query: { enregistrer } })
})
function choisir(evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  fichier.value = champ.files?.[0]
  champ.value = '' // le même fichier, corrigé, peut être repris
  resultat.value = undefined
  if (fichier.value) void envoyer(false)
}
const modele = () => faire(() => telecharger('/api/v1/equipe/import/modele.xlsx', 'centres-yasal-sante.xlsx'))

const nombre = (etat: LigneImport['etat']) => resultat.value?.lignes.filter(l => l.etat === etat).length ?? 0
const pluriel = (n: number, un: string, des: string) => `${n} ${n > 1 ? des : un}`
const detail = (l: LigneImport) => {
  if (l.etat === 'erreur') return l.erreurs.join('. ')
  if (l.etat === 'deja') return 'Déjà dans l\'annuaire, laissé de côté'
  return `${nomCommune(l.commune)}${l.a_completer.length ? `, à compléter : ${l.a_completer.join(' et ')}` : ''}`
}
</script>

<template>
  <section class="conteneur etroit ecran">
    <AccesEquipe>
      <OngletsEquipe />
      <h1>Importer une liste</h1>
      <div class="carte bloc">
        <p>Remplissez le modèle, une ligne par centre, puis choisissez votre fichier. Rien ne paraît au public : chaque centre reste à appeler et à vérifier.</p>
        <div class="boutons">
          <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="modele">Télécharger le modèle Excel</button>
          <label class="bouton choisir">{{ envoi ? 'Lecture…' : 'Choisir mon fichier' }}<input type="file" accept=".xlsx,.csv" class="visuellement-cache" :disabled="envoi" @change="choisir"></label>
        </div>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <template v-if="resultat">
        <div v-if="resultat.enregistre" class="alerte alerte-succes" role="status">
          {{ pluriel(nombre('ajout'), 'centre ajouté', 'centres ajoutés') }}, à vérifier maintenant. <NuxtLink to="/equipe">Ouvrir la file</NuxtLink>
        </div>
        <div v-else class="carte bloc" role="status">
          <h2>{{ pluriel(nombre('ajout'), 'centre à ajouter', 'centres à ajouter') }}</h2>
          <p v-if="nombre('erreur') || nombre('deja')">
            Laissés de côté : {{ [nombre('erreur') && pluriel(nombre('erreur'), 'ligne à corriger', 'lignes à corriger'), nombre('deja') && pluriel(nombre('deja'), 'déjà connu', 'déjà connus')].filter(Boolean).join(', ') }}.
          </p>
          <button v-if="nombre('ajout')" type="button" class="bouton" :disabled="envoi" @click="envoyer(true)">Ajouter {{ pluriel(nombre('ajout'), 'centre', 'centres') }}</button>
        </div>
        <ul class="liste-simple">
          <li v-for="l in resultat.lignes" :key="l.numero" class="carte ligne">
            <strong>{{ l.nom || 'Sans nom' }}</strong>
            <span class="aide">Ligne {{ l.numero }}</span>
            <span :class="{ danger: l.etat === 'erreur' }">{{ detail(l) }}</span>
          </li>
        </ul>
      </template>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.choisir { position: relative; }
.choisir:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
.ligne { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 2px 12px; padding: 12px 16px; overflow-wrap: anywhere; }
.ligne span:last-child { grid-column: 1 / -1; font-size: 0.95rem; }
</style>
