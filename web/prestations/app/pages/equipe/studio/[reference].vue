<script setup lang="ts">
import type { LienSecret, Offre, ProjetEquipe, Publication } from '~/types/prestations'
import { classeProjet, classePublication } from '~/types/prestations'

// Un projet du studio : l'offre, l'accord daté de la structure, les publications qu'elle valide une
// à une, le bilan du mois.
useSeoMeta({ title: 'Projet du studio', robots: 'noindex' })
const route = useRoute()
const reference = computed(() => String(route.params.reference))
const base = computed(() => `/api/v1/admin/studio/projets/${reference.value}`)
const { appeler } = useApiPrestations()
const { verifie, estGestionnaire } = useEquipe()
const projet = ref<ProjetEquipe | null>(null)
const canaux = ref<Offre['canaux']>([])
const offre = reactive({ offre: '', montant: 0 as number | null })
const lien = ref<LienSecret | null>(null)
const accords = ref<Pick<LienSecret, 'whatsapp' | 'sms_envoye'> | null>(null)
const VIDE = { prevue_le: aujourdHui(), canal: '', texte: '', lien_visuel: '' }
const publication = reactive({ ...VIDE })
const editee = ref<string | null>(null) // identifiant, « nouvelle » ou rien
const aConfirmer = ref('')
const bilan = reactive({ mois: moisCourant(), abonnes: null as number | null, messages_recus: null as number | null, commentaire: '' })
const envoi = ref(false)
const erreur = ref('')
const message = ref('')
const modifiable = computed(() => ['brouillon', 'envoyee', 'refusee'].includes(projet.value?.statut ?? ''))
const enTravail = computed(() => projet.value?.statut === 'acceptee')
const nombre = (valeur: unknown) => (typeof valeur === 'number' ? valeur : null)

function remplir(p: ProjetEquipe) {
  projet.value = p
  offre.offre = p.offre
  offre.montant = p.montant
}

async function charger() {
  if (!estGestionnaire.value) return
  try {
    const [p, o] = await Promise.all([appeler<ProjetEquipe>(base.value), appeler<Offre>('/api/v1/offre')])
    remplir(p)
    canaux.value = o.canaux
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}

async function agir(action: () => Promise<string>) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    message.value = await action()
    aConfirmer.value = ''
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}

const enregistrer = () => agir(async () => {
  remplir(await appeler<ProjetEquipe>(base.value, { method: 'PATCH', body: { ...offre } }))
  lien.value = null
  return 'Offre enregistrée. Envoyez-la pour que la structure puisse l\'accepter.'
})
const envoyer = () => agir(async () => {
  lien.value = await appeler<LienSecret>(`${base.value}/envoi`, { method: 'POST' })
  remplir(await appeler<ProjetEquipe>(base.value))
  return ''
})
const terminer = () => agir(async () => {
  remplir(await appeler<ProjetEquipe>(`${base.value}/fin`, { method: 'POST' }))
  return 'Projet terminé.'
})

function editer(p: Publication | null) {
  editee.value = p?.id ?? 'nouvelle'
  Object.assign(publication, p
    ? { prevue_le: p.prevue_le, canal: p.canal, texte: p.texte, lien_visuel: p.lien_visuel }
    : { ...VIDE, canal: projet.value?.publications.at(-1)?.canal ?? canaux.value[0]?.code ?? '' })
}
const proposer = () => agir(async () => {
  const nouvelle = editee.value === 'nouvelle'
  remplir(await appeler<ProjetEquipe>(`${base.value}/publications${nouvelle ? '' : `/${editee.value}`}`, {
    method: nouvelle ? 'POST' : 'PUT', body: { ...publication },
  }))
  editee.value = null
  accords.value = null
  return nouvelle ? 'Publication ajoutée : elle attend l\'accord de la structure.' : 'Publication retouchée : son accord se redemande.'
})
const publiee = (p: Publication) => agir(async () => {
  remplir(await appeler<ProjetEquipe>(`${base.value}/publications/${p.id}/publiee`, { method: 'POST' }))
  return 'Noté comme publié.'
})
const retirer = (p: Publication) => agir(async () => {
  remplir(await appeler<ProjetEquipe>(`${base.value}/publications/${p.id}`, { method: 'DELETE' }))
  return 'Publication retirée.'
})
const demanderAccords = () => agir(async () => {
  accords.value = await appeler<{ nombre: number; whatsapp: string; sms_envoye: boolean }>(`${base.value}/accords`, { method: 'POST' })
  return accords.value.sms_envoye ? 'SMS envoyé à la structure.' : ''
})
const noterBilan = () => agir(async () => {
  remplir(await appeler<ProjetEquipe>(`${base.value}/bilans/${bilan.mois}`, {
    method: 'PUT',
    body: { abonnes: nombre(bilan.abonnes), messages_recus: nombre(bilan.messages_recus), commentaire: bilan.commentaire },
  }))
  return 'Bilan enregistré : la structure le lit sur son lien.'
})
// Un bilan déjà écrit se reprend.
watch([() => bilan.mois, projet], () => {
  const garde = projet.value?.bilans.find(b => b.mois === bilan.mois)
  Object.assign(bilan, { abonnes: garde?.abonnes ?? null, messages_recus: garde?.messages_recus ?? null, commentaire: garde?.commentaire ?? '' })
})
watch([verifie, reference], charger)
</script>

<template>
  <section class="conteneur">
    <AccesEquipe gestion>
      <div class="entete-page">
        <h1>{{ projet?.structure ?? 'Projet' }} <span class="aide">{{ reference }}</span></h1>
        <NuxtLink :to="{ path: '/equipe/demandes', query: { onglet: 'projets' } }">Tous les projets</NuxtLink>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <template v-if="projet">
        <section class="carte annexe pile" aria-labelledby="titre-offre">
          <div class="entete-page">
            <h2 id="titre-offre">{{ projet.libelle_service }}</h2>
            <span :class="classeProjet(projet.statut)">{{ projet.libelle_statut }}</span>
          </div>
          <p>{{ projet.contact }} · <a :href="`tel:${projet.telephone}`">{{ formaterTelephone(projet.telephone) }}</a></p>
          <p v-if="projet.reponse_le" class="alerte" :class="projet.statut === 'refusee' ? 'alerte-erreur' : 'alerte-succes'">
            {{ projet.statut === 'refusee' ? 'Refusée' : 'Acceptée' }} par {{ projet.reponse_par }} le {{ formaterDateHeure(projet.reponse_le) }}<template v-if="projet.remarque"> : {{ projet.remarque }}</template>
          </p>
          <form v-if="modifiable" @submit.prevent="enregistrer">
            <div class="champ"><label for="offre">Ce que nous proposons</label><textarea id="offre" v-model="offre.offre" rows="8" minlength="10" maxlength="4000" required /></div>
            <div class="champ montant"><label for="montant">Prix (FCFA{{ projet.forme === 'mensuel' ? ' par mois' : '' }})</label><input id="montant" v-model.number="offre.montant" type="number" inputmode="numeric" min="0" step="500" required></div>
            <button v-if="offre.offre !== projet.offre || offre.montant !== projet.montant" type="submit" class="bouton" :disabled="envoi">Enregistrer l'offre</button>
          </form>
          <template v-else>
            <p class="texte">{{ projet.offre }}</p>
            <p><strong>{{ formaterFcfa(projet.montant) }}{{ projet.forme === 'mensuel' ? ' par mois' : '' }}</strong></p>
          </template>
          <div v-if="offre.offre === projet.offre && offre.montant === projet.montant" class="boutons">
            <button type="button" class="bouton" :class="{ 'bouton-secondaire': !modifiable }" :disabled="envoi" @click="envoyer">{{ modifiable ? (projet.envoyee_le ? 'Renvoyer l\'offre' : 'Envoyer l\'offre') : 'Refaire son lien' }}</button>
            <template v-if="enTravail">
              <button v-if="aConfirmer !== 'fin'" type="button" class="bouton bouton-discret" @click="aConfirmer = 'fin'">Projet terminé</button>
              <template v-else>
                <button type="button" class="bouton" :disabled="envoi" @click="terminer">Oui, le terminer</button>
                <button type="button" class="bouton bouton-discret" @click="aConfirmer = ''">Non</button>
              </template>
            </template>
          </div>
          <LienAEnvoyer v-if="lien" :lien="lien" libelle="Lien du projet" />
        </section>

        <section v-if="enTravail || projet.publications.length" class="carte annexe pile" aria-labelledby="titre-publications">
          <h2 id="titre-publications">Publications</h2>
          <p class="aide">{{ projet.aucun_patient }}</p>
          <article v-for="p in projet.publications" :key="p.id" class="publication pile">
            <div class="boutons"><strong>{{ p.libelle_jour }}, {{ p.libelle_canal }}</strong> <span :class="classePublication(p.statut)">{{ p.libelle_statut }}</span></div>
            <p class="texte">{{ p.texte }}</p>
            <p v-if="p.lien_visuel"><a :href="p.lien_visuel" target="_blank" rel="noopener">Voir le visuel</a></p>
            <p v-if="p.statut === 'a_revoir'" class="alerte alerte-erreur">{{ p.decidee_par }} : {{ p.remarque }}</p>
            <p v-else-if="p.decidee_le" class="aide">Accord de {{ p.decidee_par }}, le {{ formaterDateHeure(p.decidee_le) }}</p>
            <div v-if="enTravail && p.statut !== 'publiee' && editee !== p.id" class="boutons">
              <button v-if="p.statut === 'validee'" type="button" class="bouton" :disabled="envoi" @click="publiee(p)">C'est publié</button>
              <button type="button" class="bouton bouton-discret" @click="editer(p)">Retoucher</button>
              <button v-if="aConfirmer !== p.id" type="button" class="bouton bouton-discret" @click="aConfirmer = p.id">Retirer</button>
              <button v-else type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="retirer(p)">Oui, retirer</button>
            </div>
          </article>
          <form v-if="editee" class="formulaire-terrain" @submit.prevent="proposer">
            <h3>{{ editee === 'nouvelle' ? 'Nouvelle publication' : 'Retoucher la publication' }}</h3>
            <div class="grille-champs">
              <div class="champ"><label for="pub-jour">Prévue le</label><input id="pub-jour" v-model="publication.prevue_le" type="date" required></div>
              <div class="champ"><label for="pub-canal">Où</label><select id="pub-canal" v-model="publication.canal" required><option v-for="c in canaux" :key="c.code" :value="c.code">{{ c.libelle }}</option></select></div>
            </div>
            <div class="champ"><label for="pub-texte">Texte exact</label><textarea id="pub-texte" v-model="publication.texte" rows="5" minlength="3" maxlength="3000" required /></div>
            <div class="champ"><label for="pub-visuel">Lien du visuel <span class="aide">(facultatif)</span></label><input id="pub-visuel" v-model="publication.lien_visuel" type="url" maxlength="500" placeholder="https://…"></div>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">Proposer</button>
              <button type="button" class="bouton bouton-discret" @click="editee = null">Fermer</button>
            </div>
          </form>
          <div v-else-if="enTravail" class="boutons">
            <button type="button" class="bouton" @click="editer(null)">Ajouter une publication</button>
            <button v-if="projet.a_valider" type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="demanderAccords">Demander l'accord ({{ projet.a_valider }})</button>
            <a v-if="accords && !accords.sms_envoye" :href="accords.whatsapp" class="bouton" target="_blank" rel="noopener">Prévenir par WhatsApp</a>
          </div>
        </section>

        <section v-if="(enTravail && projet.forme === 'mensuel') || projet.bilans.length" class="carte annexe pile" aria-labelledby="titre-bilans">
          <h2 id="titre-bilans">Bilan du mois</h2>
          <BilansStudio :bilans="projet.bilans" />
          <form v-if="enTravail" @submit.prevent="noterBilan">
            <div class="grille-champs">
              <div class="champ"><label for="bilan-mois">Mois</label><input id="bilan-mois" v-model="bilan.mois" type="month" required></div>
              <div class="champ"><label for="bilan-abonnes">Abonnés</label><input id="bilan-abonnes" v-model.number="bilan.abonnes" type="number" inputmode="numeric" min="0"></div>
              <div class="champ"><label for="bilan-messages">Messages reçus</label><input id="bilan-messages" v-model.number="bilan.messages_recus" type="number" inputmode="numeric" min="0"></div>
            </div>
            <div class="champ"><label for="bilan-texte">Ce qui a marché, ce qu'on prévoit</label><textarea id="bilan-texte" v-model="bilan.commentaire" rows="3" maxlength="2000" /></div>
            <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Enregistrer le bilan</button>
          </form>
        </section>
      </template>
    </AccesEquipe>
  </section>
</template>

<style scoped>
h1 .aide { font-size: 1rem; font-weight: 500; }
.entete-page h2 { margin: 0; }
.texte { white-space: pre-wrap; overflow-wrap: anywhere; }
.montant { max-width: 260px; }
.publication { border-top: 1px solid var(--bordure); padding-top: 10px; }
.alerte { margin: 0; }
</style>
