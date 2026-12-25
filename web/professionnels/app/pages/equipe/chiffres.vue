<script setup lang="ts">
import type { Chiffres, Disponible } from '~/types/professionnels'

// Combien de membres, où et de quels métiers ; puis ceux qui cherchent un poste.
useSeoMeta({ title: 'Membres', robots: 'noindex' })
const { appeler } = useApiProfessionnels()
const { estGestionnaire } = useEquipe()
const chiffres = ref<Chiffres | null>(null)
const disponibles = ref<Disponible[]>([])
const cherche = ref('')
const metier = ref('')
const { erreur, ouvrir } = useActions(async () => {
  const query = { ...(cherche.value.trim() && { q: cherche.value.trim() }), ...(metier.value && { metier: metier.value }) }
  const [nombres, personnes] = await Promise.all([
    appeler<Chiffres>('/api/v1/equipe/chiffres'),
    appeler<Disponible[]>('/api/v1/equipe/disponibles', { query }),
  ])
  chiffres.value = nombres
  disponibles.value = personnes
})
const tableaux = computed(() => chiffres.value && [
  { titre: 'Par métier', lignes: chiffres.value.par_metier.map(l => ({ nom: nomMetier(l.cle), nombre: l.nombre })) },
  { titre: 'Par ville', lignes: chiffres.value.par_ville.map(l => ({ nom: l.cle, nombre: l.nombre })) },
])
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte equipe @pret="estGestionnaire && ouvrir()">
      <OngletsEquipe />
      <h1>Membres</h1>
      <p v-if="!estGestionnaire">Cet écran est réservé à la gestion.</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <template v-if="chiffres">
        <dl class="grands">
          <div class="carte"><dt>Membres vérifiés</dt><dd class="chiffre">{{ chiffres.membres }}</dd><dd class="aide">dont {{ chiffres.nouveaux_30_jours }} en 30 jours</dd></div>
          <div class="carte"><dt>Diplômes à vérifier</dt><dd class="chiffre">{{ chiffres.en_attente }}</dd></div>
          <div class="carte"><dt>Emplois pourvus</dt><dd class="chiffre">{{ chiffres.emplois.pourvues }}</dd><dd class="aide">sur {{ chiffres.emplois.publiees }} publiés, {{ chiffres.emplois.en_ligne }} en ligne</dd></div>
          <div class="carte"><dt>Formations complètes</dt><dd class="chiffre">{{ chiffres.formations.pourvues }}</dd><dd class="aide">sur {{ chiffres.formations.publiees }} publiées, {{ chiffres.formations.en_ligne }} en ligne</dd></div>
        </dl>
        <div v-if="chiffres.membres" class="deux">
          <table v-for="t in tableaux" :key="t.titre" class="tableau carte">
            <caption>{{ t.titre }}</caption>
            <tbody><tr v-for="l in t.lignes" :key="l.nom"><th scope="row">{{ l.nom }}</th><td class="nombre">{{ l.nombre }}</td></tr></tbody>
          </table>
        </div>
        <h2>Ils cherchent un poste ({{ chiffres.disponibles }})</h2>
        <p class="aide">Appelez la personne d'abord. Ne donnez son nom à un employeur qu'avec son accord, et ne demandez jamais d'argent à celui qui cherche.</p>
        <form class="grille-champs" role="search" @submit.prevent="ouvrir">
          <div class="champ"><label for="cherche">Chercher</label><input id="cherche" v-model="cherche" type="search" maxlength="80" placeholder="Ville, spécialité ou nom" @search="ouvrir"></div>
          <div class="champ"><label for="metier">Métier</label><select id="metier" v-model="metier" @change="ouvrir"><option value="">Tous</option><option v-for="(nom, cle) in METIERS" :key="cle" :value="cle">{{ nom }}</option></select></div>
        </form>
        <p v-if="!disponibles.length">Personne pour le moment.</p>
        <ul class="liste-simple">
          <li v-for="d in disponibles" :key="d.identifiant ?? d.nom" class="carte bloc personne">
            <strong>{{ d.nom }}</strong><br>
            {{ nomMetier(d.metier) }}<template v-if="d.specialite">, {{ d.specialite }}</template> · {{ d.ville }}<br>
            <a :href="`tel:${d.disponible_contact}`">{{ formaterTelephone(d.disponible_contact) }}</a>
            <span class="aide"> · depuis le {{ formaterDate(d.disponible_le) }}</span>
          </li>
        </ul>
      </template>
    </AccesCompte>
  </section>
</template>

<style scoped>
.grands { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin: 0 0 16px; }
.grands .carte { padding: 14px 16px; }
.grands dt { font-weight: 650; }
.grands dd { margin: 0; }
.grands .chiffre { font-size: 2.2rem; line-height: 1.15; color: var(--primaire-fonce); }
.deux { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr)); gap: 12px; align-items: start; margin-bottom: 20px; }
.deux .tableau { border-collapse: separate; border-spacing: 0; padding: 8px 14px; }
.deux caption { padding: 4px 0; font-weight: 650; text-align: left; }
.deux th { font-weight: 400; }
.deux tr:last-child > * { border-bottom: 0; }
.personne { margin: 0; }
</style>
