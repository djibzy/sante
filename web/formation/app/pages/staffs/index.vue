<script setup lang="ts">
import type { Inscription, OuvertureStaffs } from '~/types/formation'

// L'entrée des staffs, pour les étudiants de toutes les écoles : ce que c'est, ce qui vient, et
// l'inscription dans le groupe de son année.
useSeoMeta({ title: 'Les staffs', description: 'Exposés, exercices et corrections entre étudiants en santé, dans Telegram.' })
const { appeler } = useApiFormation()
const { utilisateur, attendre } = useSession()
const groupes = ref<OuvertureStaffs[] | null>(null)
const inscriptions = ref<Inscription[]>([])
const erreur = ref('')
const envoi = ref(false)
const fiche = reactive({ promotion: '', ecole: '', filiere: '', pseudonyme: '', accepte_notice: false })
const mienne = computed(() => inscriptions.value.find(i => i.promotion.genre === 'communaute' && i.statut !== 'refusee'))
const retour = encodeURIComponent('/staffs')

async function charger() {
  erreur.value = ''
  try {
    await attendre()
    const [ouverts, miennes] = await Promise.all([
      appeler<OuvertureStaffs[]>('/api/v1/staffs'),
      utilisateur.value ? appeler<Inscription[]>('/api/v1/inscriptions') : [],
    ])
    groupes.value = ouverts
    inscriptions.value = miennes
    if (ouverts.length === 1) fiche.promotion = ouverts[0]!.promotion.id
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
onMounted(charger)

async function envoyer() {
  erreur.value = ''
  envoi.value = true
  const { promotion, ...body } = fiche
  try {
    await appeler(`/api/v1/staffs/groupes/${promotion}/inscriptions`, { method: 'POST', body })
    await charger()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
const prochains = computed(() => groupes.value?.flatMap(g => g.prochains.map(s => ({ ...s, groupe: g.promotion.titre }))) ?? [])
</script>

<template>
  <section class="conteneur etroit">
    <h1>Les staffs</h1>
    <p class="accroche">Un étudiant présente un sujet, les autres posent leurs questions, puis on fait l'exercice et on corrige ensemble. Toutes les écoles de santé sont les bienvenues.</p>
    <ol class="etapes">
      <li><strong>5 min</strong><span>L'exposé</span></li>
      <li><strong>5 min</strong><span>Vos questions</span></li>
      <li><strong>15 min</strong><span>L'exercice</span></li>
      <li><strong>10 min</strong><span>La correction</span></li>
    </ol>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!groupes && !erreur" class="aide" role="status">Chargement…</p>
    <template v-if="groupes">
      <div v-if="mienne" class="carte bloc">
        <h2>{{ mienne.promotion.titre }}</h2>
        <template v-if="mienne.statut === 'en_attente'">
          <p role="status">Votre demande est envoyée. L'équipe la vérifie.</p>
          <p class="aide">Reliez Telegram dans <NuxtLink to="/compte">votre compte</NuxtLink> : le bot vous préviendra et vous ouvrira le groupe.</p>
        </template>
        <NuxtLink v-else :to="`/staffs/${mienne.promotion.id}`" class="bouton">Ouvrir mes staffs</NuxtLink>
      </div>
      <p v-else-if="!groupes.length" class="carte bloc">Les inscriptions ne sont pas encore ouvertes. Revenez bientôt.</p>
      <div v-else-if="!utilisateur" class="carte bloc">
        <h2>Rejoindre les staffs</h2>
        <p>Créez votre compte, puis choisissez votre année.</p>
        <div class="boutons">
          <NuxtLink :to="`/inscription?retour=${retour}`" class="bouton">Créer mon compte</NuxtLink>
          <NuxtLink :to="`/connexion?retour=${retour}`" class="bouton bouton-secondaire">J'ai déjà un compte</NuxtLink>
        </div>
      </div>
      <form v-else class="carte bloc" @submit.prevent="envoyer">
        <h2>Rejoindre les staffs</h2>
        <div class="grille-champs">
          <div class="champ">
            <label for="groupe">Votre année</label>
            <select id="groupe" v-model="fiche.promotion" required>
              <option value="" disabled>Choisir</option>
              <option v-for="g in groupes" :key="g.promotion.id" :value="g.promotion.id">{{ ANNEES[g.promotion.annee] }}</option>
            </select>
          </div>
          <div class="champ"><label for="ecole">Votre école</label><input id="ecole" v-model="fiche.ecole" required minlength="2" maxlength="160"></div>
          <div class="champ"><label for="filiere">Votre filière</label><input id="filiere" v-model="fiche.filiere" required minlength="2" maxlength="120" placeholder="Sage-femme"></div>
          <div class="champ">
            <label for="pseudonyme">Pseudonyme</label>
            <input id="pseudonyme" v-model="fiche.pseudonyme" autocomplete="nickname" required minlength="2" maxlength="40">
            <span class="aide">Le nom que le groupe voit dans les résultats.</span>
          </div>
        </div>
        <label class="case">
          <input v-model="fiche.accepte_notice" type="checkbox" required>
          <span>J'ai lu <NuxtLink to="/confidentialite" target="_blank">ce que Formation garde sur moi</NuxtLink> et je l'accepte.</span>
        </label>
        <button type="submit" class="bouton bouton-large" :disabled="envoi">Envoyer ma demande</button>
      </form>
      <ChartePartager v-if="groupes.length" titre="Les staffs de Yasal Santé" detail="Exposés, exercices et corrections entre étudiants en santé, dans Telegram." libelle="Inviter un camarade" />
      <template v-if="prochains.length">
        <h2>Bientôt</h2>
        <ul class="prochains">
          <li v-for="s in prochains" :key="s.id" class="carte"><span class="aide">{{ s.groupe }} · {{ formaterDateHeure(s.prevu_le!) }}</span><strong>{{ s.sujet }}</strong></li>
        </ul>
      </template>
    </template>
  </section>
</template>

<style scoped>
.accroche { font-size: 1.15rem; }
.etapes { list-style: none; margin: 0 0 20px; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 10px; }
.etapes li { display: grid; padding-top: 10px; border-top: 4px solid var(--or-du-mali); }
.etapes strong { font-family: var(--police-titres); font-size: 1.3rem; }
.prochains { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.prochains li { display: grid; padding: 14px 16px; }
</style>
