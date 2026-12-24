<script setup lang="ts">
import type { JourFerie, Membre, Reglages } from '~/types/prestations'

// Ce qui s'imprime sur les factures, les règles de la maison, l'équipe, les jours fériés.
useSeoMeta({ title: 'Réglages', robots: 'noindex' })
const { appeler } = useApiPrestations()
const { verifie, estGestionnaire, utilisateur } = useEquipe()
const reglages = ref<Reglages | null>(null)
const membres = ref<Membre[]>([])
const feries = ref<JourFerie[]>([])
const annee = ref(Number(aujourdHui().slice(0, 4)))
const fiche = reactive({
  coordonnees: '', mentions_legales: '', delai_paiement_jours: 30, cout_passage: null as number | null,
  regle_pieces_perdues: '', delai_piece_perdue_jours: null as number | null,
})
const membre = reactive({ telephone: '', role: 'prestations:terrain' })
const ferie = reactive({ jour: '', nom: '' })
const aRetirer = ref<string | null>(null)
const envoi = ref(false)
const erreur = ref('')
const message = ref('')
const ROLES = { 'prestations:admin': 'Gestion', 'prestations:terrain': 'Terrain' }
const nombre = (valeur: unknown) => (typeof valeur === 'number' ? valeur : null) // champ vidé : rien

function remplir(r: Reglages) {
  reglages.value = r
  Object.assign(fiche, {
    coordonnees: r.coordonnees, mentions_legales: r.mentions_legales, delai_paiement_jours: r.delai_paiement_jours,
    cout_passage: r.cout_passage, regle_pieces_perdues: r.regle_pieces_perdues, delai_piece_perdue_jours: r.delai_piece_perdue_jours,
  })
}

async function chargerFeries() {
  feries.value = await appeler<JourFerie[]>('/api/v1/admin/jours-feries', { query: { annee: annee.value } })
}

async function charger() {
  if (!estGestionnaire.value) return
  try {
    const [r, m] = await Promise.all([
      appeler<Reglages>('/api/v1/admin/reglages'), appeler<Membre[]>('/api/v1/admin/membres'), chargerFeries(),
    ])
    remplir(r)
    membres.value = m
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

async function agir(action: () => Promise<string>) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    message.value = await action()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}

const enregistrer = () => agir(async () => {
  remplir(await appeler<Reglages>('/api/v1/admin/reglages', {
    method: 'PUT',
    body: { ...fiche, cout_passage: nombre(fiche.cout_passage), delai_piece_perdue_jours: nombre(fiche.delai_piece_perdue_jours) },
  }))
  return 'Réglages enregistrés.'
})
const exiger = (exige: boolean) => agir(async () => {
  reglages.value = await appeler<Reglages>('/api/v1/admin/reglages/second-code', { method: 'PUT', body: { exige } })
  return exige ? 'Le second code est maintenant exigé de toute l\'équipe.' : 'Le second code n\'est plus exigé.'
})
const ajouterMembre = () => agir(async () => {
  const ajoute = await appeler<Membre>('/api/v1/admin/membres', { method: 'POST', body: { ...membre } })
  membres.value = await appeler<Membre[]>('/api/v1/admin/membres')
  membre.telephone = ''
  return `${ajoute.nom} fait partie de l'équipe. Son accès s'ouvre à sa prochaine connexion.`
})
const retirerMembre = (m: Membre) => agir(async () => {
  await appeler(`/api/v1/admin/membres/${m.id}`, { method: 'DELETE' })
  membres.value = membres.value.filter(x => x.id !== m.id)
  aRetirer.value = null
  return `${m.nom} n'a plus cet accès.`
})
const ajouterFerie = () => agir(async () => {
  await appeler('/api/v1/admin/jours-feries', { method: 'POST', body: { ...ferie } })
  annee.value = Number(ferie.jour.slice(0, 4))
  ferie.jour = ferie.nom = ''
  await chargerFeries()
  return 'Jour férié ajouté.'
})
const retirerFerie = (f: JourFerie) => agir(async () => {
  await appeler(`/api/v1/admin/jours-feries/${f.jour}`, { method: 'DELETE' })
  await chargerFeries()
  return `${f.nom} retiré.`
})
const changerAnnee = (pas: number) => agir(async () => {
  annee.value += pas
  await chargerFeries()
  return ''
})
watch(verifie, charger)
</script>

<template>
  <section class="conteneur">
    <AccesEquipe gestion>
      <h1>Réglages</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <template v-if="reglages">
        <form class="carte annexe" @submit.prevent="enregistrer">
          <h2>Factures et règles de la maison</h2>
          <div class="champ"><label for="coordonnees">Adresse et téléphone <span class="aide">(imprimés sur les factures et les relevés)</span></label><textarea id="coordonnees" v-model="fiche.coordonnees" rows="2" maxlength="400" /></div>
          <div class="champ"><label for="mentions">RCCM et NIF</label><input id="mentions" v-model="fiche.mentions_legales" maxlength="400" placeholder="RCCM : … · NIF : …"></div>
          <div class="grille-champs">
            <div class="champ"><label for="delai">Payer une facture sous (jours)</label><input id="delai" v-model.number="fiche.delai_paiement_jours" type="number" min="0" max="180" required></div>
            <div class="champ"><label for="passage">Coût d'un passage, essence et temps (FCFA)</label><input id="passage" v-model.number="fiche.cout_passage" type="number" min="0" step="25" placeholder="Pas encore compté"></div>
            <div class="champ"><label for="perdue-jours">Régler une pièce perdue sous (jours)</label><input id="perdue-jours" v-model.number="fiche.delai_piece_perdue_jours" type="number" min="1" max="180" placeholder="À fixer"></div>
          </div>
          <div class="champ"><label for="perdue">Règle des pièces perdues <span class="aide">(la structure la lit sur son lien)</span></label><textarea id="perdue" v-model="fiche.regle_pieces_perdues" rows="2" maxlength="600" placeholder="Une pièce non retrouvée est remplacée, ou remboursée à…" /></div>
          <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
        </form>

        <section class="carte annexe" aria-labelledby="titre-equipe">
          <h2 id="titre-equipe">L'équipe</h2>
          <p v-if="!membres.length" class="aide">Les personnes ajoutées ici s'affichent dans cette liste. Un accès donné auparavant sur le serveur reste valable.</p>
          <ul class="liste-simple">
            <li v-for="m in membres" :key="m.id" class="ligne">
              <span><strong>{{ m.nom }}</strong> <span class="pastille">{{ ROLES[m.role] }}</span> <span class="aide">{{ formaterTelephone(m.telephone) }}</span></span>
              <template v-if="m.telephone !== utilisateur?.telephone">
                <span v-if="aRetirer === m.id" class="boutons">
                  <button type="button" class="bouton" :disabled="envoi" @click="retirerMembre(m)">Oui, retirer</button>
                  <button type="button" class="bouton bouton-discret" @click="aRetirer = null">Non</button>
                </span>
                <button v-else type="button" class="bouton bouton-discret" :aria-label="`Retirer ${m.nom}`" @click="aRetirer = m.id">Retirer</button>
              </template>
            </li>
          </ul>
          <form class="ajout" @submit.prevent="ajouterMembre">
            <div class="grille-champs">
              <div class="champ"><label for="membre-tel">Téléphone de son compte Yasal Santé</label><input id="membre-tel" v-model="membre.telephone" type="tel" required placeholder="76 12 34 56"></div>
              <div class="champ">
                <label for="membre-role">Accès</label>
                <select id="membre-role" v-model="membre.role">
                  <option value="prestations:terrain">Terrain : la tournée, sans les prix</option>
                  <option value="prestations:admin">Gestion : tout, prix et contrats compris</option>
                </select>
              </div>
            </div>
            <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Ajouter à l'équipe</button>
          </form>
        </section>

        <section class="carte annexe" aria-labelledby="titre-code">
          <h2 id="titre-code">Second code de connexion</h2>
          <p>Avec lui, un mot de passe volé ne suffit plus pour entrer.</p>
          <p v-if="reglages.second_code_exige_par_le_serveur">Il est exigé de toute l'équipe par le serveur.</p>
          <template v-else-if="reglages.second_code_exige">
            <p>Il est exigé de toute l'équipe.</p>
            <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="exiger(false)">Ne plus l'exiger</button>
          </template>
          <template v-else>
            <CharteSecondFacteur v-if="utilisateur?.second_facteur_actif === false" class="mon-code" />
            <button type="button" class="bouton" :disabled="envoi || !utilisateur?.second_facteur_actif" @click="exiger(true)">L'exiger de toute l'équipe</button>
            <p v-if="!utilisateur?.second_facteur_actif" class="aide">Activez d'abord le vôtre, juste au-dessus.</p>
          </template>
        </section>

        <section class="carte annexe" aria-labelledby="titre-feries">
          <h2 id="titre-feries">Jours fériés {{ annee }}</h2>
          <p class="aide">Les fêtes musulmanes suivent la lune : ajoutez leur date quand elle est annoncée. Un passage prévu un jour férié n'est jamais compté comme oublié.</p>
          <ul class="liste-simple">
            <li v-for="f in feries" :key="f.jour" class="ligne">
              <span>{{ formaterDate(f.jour) }} : {{ f.nom }}</span>
              <button v-if="f.saisi" type="button" class="bouton bouton-discret" :disabled="envoi" :aria-label="`Retirer ${f.nom}`" @click="retirerFerie(f)">Retirer</button>
            </li>
          </ul>
          <div class="boutons annees">
            <button type="button" class="bouton bouton-discret" @click="changerAnnee(-1)">{{ annee - 1 }}</button>
            <button type="button" class="bouton bouton-discret" @click="changerAnnee(1)">{{ annee + 1 }}</button>
          </div>
          <form class="ajout" @submit.prevent="ajouterFerie">
            <div class="grille-champs">
              <div class="champ"><label for="ferie-jour">Jour</label><input id="ferie-jour" v-model="ferie.jour" type="date" required></div>
              <div class="champ"><label for="ferie-nom">Fête</label><input id="ferie-nom" v-model="ferie.nom" required minlength="2" maxlength="80" placeholder="Korité, Tabaski…"></div>
            </div>
            <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Ajouter ce jour</button>
          </form>
        </section>

        <p class="aide sms">
          SMS : {{ reglages.sms_branches ? 'le compte est branché.' : 'pas encore de compte. En attendant, chaque message se copie dans WhatsApp.' }}
          {{ reglages.telephones_equipe ? '' : 'Aucun numéro n\'est réglé pour prévenir l\'équipe des nouvelles demandes.' }}
        </p>
      </template>
    </AccesEquipe>
  </section>
</template>

<style scoped>
h1 { font-size: 1.6rem; margin: 0; }
.ligne { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px 12px; align-items: center; }
.ajout { border-top: 1px solid var(--bordure); margin-top: 14px; }
.annees { margin-top: 8px; }
.annexe .mon-code { margin-bottom: 14px; }
.sms { margin-top: 16px; }
</style>
