<script setup lang="ts">
import type { Abonnement, Paiement, PromotionEquipe, SaisiePaiement } from '~/types/formation'

// Les écoles abonnées : places, prix et date de fin, classes rattachées, versements, et le code à
// remettre à la personne désignée par l'école.
useSeoMeta({ title: 'Écoles abonnées', robots: 'noindex' })
const { appeler, telecharger } = useApiFormation()
const { estGestionnaire } = useEquipe()
const abonnements = ref<Abonnement[]>([])
const classes = ref<PromotionEquipe[]>([])
const edite = ref('') // « nouveau », ou l'abonnement ouvert
const paye = ref('')
const choisie = reactive<Record<string, string>>({})
const VIDE = { ecole: '', places: 100, prix_par_etudiant_fcfa: 2000, fin: '', note: '' }
const fiche = reactive({ ...VIDE })

const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  const [liste, promotions] = await Promise.all([
    appeler<Abonnement[]>('/api/v1/equipe/abonnements'), appeler<PromotionEquipe[]>('/api/v1/equipe/promotions'),
  ])
  abonnements.value = liste
  classes.value = promotions.filter(p => p.genre === 'classe')
})
const libres = computed(() => classes.value.filter(p => !p.abonnement_id))
const attendu = computed(() => (fiche.places || 0) * (fiche.prix_par_etudiant_fcfa || 0))

function editer(a: Abonnement | null) {
  Object.assign(fiche, a ? { ecole: a.ecole, places: a.places, prix_par_etudiant_fcfa: a.prix_par_etudiant_fcfa, fin: a.fin, note: a.note } : VIDE)
  edite.value = a?.id ?? 'nouveau'
  message.value = erreur.value = ''
}
const enregistrer = () => agir(async () => {
  const nouveau = edite.value === 'nouveau'
  await appeler(`/api/v1/equipe/abonnements${nouveau ? '' : `/${edite.value}`}`, { method: nouveau ? 'POST' : 'PUT', body: { ...fiche } })
  edite.value = ''
  return nouveau ? `${fiche.ecole} est abonnée. Rattachez ses classes.` : 'Abonnement mis à jour.'
})
const rattacher = (promotion: string, abonnement: string | null) => agir(async () => {
  await appeler(`/api/v1/equipe/promotions/${promotion}/abonnement`, { method: 'PUT', body: { abonnement_id: abonnement } })
  return abonnement ? 'Classe rattachée.' : 'Classe détachée : elle redevient ouverte sans abonnement.'
})
const nouveauCode = (a: Abonnement) => agir(async () => {
  await appeler(`/api/v1/equipe/abonnements/${a.id}/code`, { method: 'POST' })
})
const retirer = (id: string, nom: string) => agir(async () => {
  await appeler(`/api/v1/equipe/responsables/${id}`, { method: 'DELETE' })
  return `${nom} ne suit plus cette école.`
})
const payer = (a: Abonnement, body: SaisiePaiement) => agir(async () => {
  await appeler(`/api/v1/equipe/abonnements/${a.id}/paiements`, { method: 'POST', body: { ...body } })
  paye.value = ''
  return 'Versement noté.'
})
const aFacturer = ref('')
const devis = (a: Abonnement) => agir(() => telecharger(`/api/v1/equipe/abonnements/${a.id}/devis.pdf`, `devis ${a.ecole}.pdf`))
const facturer = (a: Abonnement) => agir(async () => {
  aFacturer.value = ''
  await appeler(`/api/v1/equipe/abonnements/${a.id}/factures`, { method: 'POST' })
  return 'Facture émise. Téléchargez-la pour l\'envoyer à l\'école.'
})
const facture = (id: string, numero: string) => agir(() => telecharger(`/api/v1/equipe/factures/${id}/facture.pdf`, `facture ${numero}.pdf`))
const annuler = (p: Paiement) => agir(async () => {
  await appeler(`/api/v1/equipe/paiements/${p.id}/annulation`, { method: 'POST' })
  return 'Versement annulé.'
})
</script>

<template>
  <section class="conteneur">
    <AccesCompte equipe @pret="ouvrir">
      <p><NuxtLink to="/equipe">Promotions et packs</NuxtLink></p>
      <div class="entete-page">
        <h1>Écoles abonnées</h1>
        <button v-if="estGestionnaire && !edite" type="button" class="bouton" @click="editer(null)">Abonner une école</button>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <form v-if="edite" class="carte bloc" @submit.prevent="enregistrer">
        <h2>{{ edite === 'nouveau' ? 'Nouvelle école' : 'Modifier l\'abonnement' }}</h2>
        <div class="grille-champs">
          <div class="champ"><label for="ecole">École</label><input id="ecole" v-model="fiche.ecole" required minlength="2" maxlength="160"></div>
          <div class="champ"><label for="places">Nombre d'étudiants</label><input id="places" v-model.number="fiche.places" type="number" min="1" max="20000" required></div>
          <div class="champ"><label for="prix">Prix par étudiant (FCFA)</label><input id="prix" v-model.number="fiche.prix_par_etudiant_fcfa" type="number" min="0" max="100000000" required></div>
          <div class="champ"><label for="fin">Dernier jour</label><input id="fin" v-model="fiche.fin" type="date" required></div>
        </div>
        <p>Total : <strong>{{ formaterFcfa(attendu) }}</strong></p>
        <div class="champ"><label for="note">Note pour l'équipe (facultatif)</label><textarea id="note" v-model="fiche.note" rows="2" maxlength="1000" /></div>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
          <button type="button" class="bouton bouton-discret" @click="edite = ''">Annuler</button>
        </div>
      </form>

      <p v-if="charge && !abonnements.length && !edite">Aucune école abonnée. Les classes sans abonnement restent ouvertes, comme pendant l'essai.</p>
      <article v-for="a in abonnements" v-show="!edite" :key="a.id" class="carte bloc">
        <div class="entete-page">
          <h2>{{ a.ecole }}</h2>
          <span class="pastille" :class="a.en_cours ? 'pastille-succes' : 'pastille-attente'">{{ a.en_cours ? 'En cours' : 'Terminé' }}</span>
        </div>
        <p>{{ a.places_prises }} places prises sur {{ a.places }} · {{ a.en_cours ? 'jusqu\'au' : 'terminé le' }} {{ formaterDate(a.fin) }}<br>
          <strong>{{ formaterFcfa(a.recu_fcfa) }}</strong> reçus sur {{ formaterFcfa(a.attendu_fcfa) }}</p>
        <p v-if="a.note" class="aide note">{{ a.note }}</p>

        <h3>Classes</h3>
        <ul class="lignes">
          <li v-for="p in a.promotions" :key="p.id">
            <NuxtLink :to="`/equipe/promotions/${p.id}`">{{ nomPromotion(p) }}</NuxtLink>
            <button type="button" class="bouton bouton-discret" :disabled="envoi" :aria-label="`Détacher ${nomPromotion(p)}`" @click="rattacher(p.id, null)">Détacher</button>
          </li>
        </ul>
        <form v-if="libres.length" class="ajout" @submit.prevent="rattacher(choisie[a.id]!, a.id)">
          <div class="champ"><label :for="`classe-${a.id}`">Rattacher une classe</label>
            <select :id="`classe-${a.id}`" v-model="choisie[a.id]" required><option v-for="p in libres" :key="p.id" :value="p.id">{{ nomPromotion(p) }}, {{ p.ecole }}</option></select></div>
          <button type="submit" class="bouton bouton-secondaire" :disabled="envoi || !choisie[a.id]">Rattacher</button>
        </form>

        <h3>Personnes de l'école</h3>
        <ul class="lignes">
          <li v-for="r in a.responsables" :key="r.id">
            <span>{{ r.nom }}</span>
            <button type="button" class="bouton bouton-discret danger" :disabled="envoi" :aria-label="`Retirer ${r.nom}`" @click="retirer(r.id, r.nom)">Retirer</button>
          </li>
        </ul>
        <p v-if="a.code_responsable">Code à remettre, pour une seule personne : <strong class="code">{{ a.code_responsable }}</strong><br><span class="aide">Elle l'entre sur la page « Suivi de mon école », dont le lien est sous « Rejoindre ma promotion ». Elle verra le nom et les notes des étudiants de ces classes.</span></p>
        <button v-else type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="nouveauCode(a)">Créer un code d'accès</button>

        <h3>Devis et factures</h3>
        <ul v-if="a.factures.length" class="lignes">
          <li v-for="f in a.factures" :key="f.id">
            <span>{{ f.numero }}<br><span class="aide">{{ formaterDate(f.emise_le) }} · {{ formaterFcfa(f.places * f.prix_par_etudiant_fcfa) }}</span></span>
            <button type="button" class="bouton bouton-discret" :disabled="envoi" :aria-label="`Télécharger la facture ${f.numero}`" @click="facture(f.id, f.numero)">Télécharger</button>
          </li>
        </ul>
        <div v-if="aFacturer === a.id" role="alert">
          <p>Une facture de {{ formaterFcfa(a.attendu_fcfa) }} pour {{ a.places }} étudiants. Elle prend un numéro et ne se supprime pas. L'émettre ?</p>
          <div class="boutons">
            <button type="button" class="bouton" :disabled="envoi" @click="facturer(a)">Oui, émettre la facture</button>
            <button type="button" class="bouton bouton-discret" @click="aFacturer = ''">Annuler</button>
          </div>
        </div>
        <div v-else class="boutons">
          <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="devis(a)">Télécharger un devis</button>
          <button type="button" class="bouton bouton-discret" @click="aFacturer = a.id">Émettre une facture</button>
        </div>

        <h3>Versements</h3>
        <ListePaiements v-if="a.paiements.length" :paiements="a.paiements" :envoi="envoi" @annuler="annuler" />
        <FormulairePaiement v-if="paye === a.id" :montant="Math.max(a.attendu_fcfa - a.recu_fcfa, 1)" :envoi="envoi" :nom="a.ecole" bouton="Noter le versement" @enregistrer="payer(a, $event)" @annuler="paye = ''" />
        <div v-else class="boutons">
          <button type="button" class="bouton bouton-secondaire" @click="paye = a.id">Noter un versement</button>
          <button type="button" class="bouton bouton-discret" @click="editer(a)">Modifier l'abonnement</button>
        </div>
      </article>
    </AccesCompte>
  </section>
</template>

<style scoped>
.entete-page h2 { margin: 0; }
h3 { margin: 18px 0 4px; }
.note { white-space: pre-line; }
.lignes { list-style: none; margin: 0 0 10px; padding: 0; }
.lignes li { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; padding: 6px 0; border-top: 1px solid var(--bordure); }
.ajout { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: end; }
.ajout .champ { flex: 1 1 260px; margin: 0; }
.code { font-size: 1.2rem; letter-spacing: 0.12em; user-select: all; }
</style>
