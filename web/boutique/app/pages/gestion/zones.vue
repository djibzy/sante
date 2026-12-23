<script setup lang="ts">
import type { ZoneGestion } from '~/types/commandes'

// Où la boutique livre, à quel prix, en combien de temps. Hors de Bamako, le colis part par une
// compagnie de transport, une fois la commande payée. Une zone arrêtée reste sur les anciennes
// commandes.
useSeoMeta({ title: 'Zones et frais de livraison', robots: 'noindex' })
const { appeler } = useApiBoutique()
const { verifie, autorise } = useEquipe()
const BASE = '/api/v1/admin/zones-livraison'
const zones = ref<ZoneGestion[]>([])
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
type Saisie = { nom: string, frais: number | null, delai_jours: number, payee_d_avance: boolean, precisions: string }
const vierge = (): Saisie => ({ nom: '', frais: null, delai_jours: 1, payee_d_avance: false, precisions: '' })
const saisie = reactive(vierge())
const corrigee = ref<ZoneGestion | null>(null)
const formulaire = ref<HTMLElement | null>(null)

// Les régions du guide : tout est prérempli sauf les frais, que seule la boutique connaît.
const VILLES = ['Kayes', 'Ségou', 'Sikasso', 'Mopti']
const villes = computed(() => VILLES.filter(v => !zones.value.some(z => z.nom.toLowerCase().includes(v.toLowerCase()))))
const adresse = (nom: string) => nom.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 70)

// Une zone renommée garde son premier nom court : une nouvelle du même nom en prend un autre.
function adresseLibre(nom: string): string {
  const base = adresse(nom)
  let essai = base
  for (let n = 2; zones.value.some(z => z.slug === essai); n++) essai = `${base}-${n}`
  return essai
}

async function charger() {
  try {
    zones.value = await appeler<ZoneGestion[]>(BASE)
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
function abandonner() {
  corrigee.value = null
  Object.assign(saisie, vierge())
}
async function ouvrir(valeurs: Partial<Saisie>, champ: string) {
  message.value = ''
  Object.assign(saisie, vierge(), valeurs)
  await nextTick()
  formulaire.value?.scrollIntoView({ block: 'center' })
  document.getElementById(champ)?.focus()
}
function proposer(ville: string) {
  corrigee.value = null
  void ouvrir({ nom: ville, delai_jours: 3, payee_d_avance: true, precisions: `Colis à retirer à la gare routière de ${ville}, sur présentation de votre numéro.` }, 'frais-zone')
}
function corriger(zone: ZoneGestion) {
  corrigee.value = zone
  const { nom, frais, delai_jours, payee_d_avance, precisions } = zone
  void ouvrir({ nom, frais, delai_jours, payee_d_avance, precisions }, 'nom-zone')
}
async function executer(action: () => Promise<unknown>, fait: string) {
  envoi.value = true
  erreur.value = ''
  message.value = ''
  try {
    await action()
    await charger()
    message.value = fait
    return true
  } catch (e) {
    erreur.value = messageErreur(e)
    return false
  } finally {
    envoi.value = false
  }
}
async function enregistrer() {
  const zone = corrigee.value
  const corps = { ...saisie, nom: saisie.nom.trim(), precisions: saisie.precisions.trim() }
  const ok = zone
    ? await executer(() => appeler(`${BASE}/${zone.id}`, { method: 'PATCH', body: corps }), `${corps.nom} : corrigé.`)
    : await executer(() => appeler(BASE, {
      method: 'POST',
      body: { ...corps, slug: adresseLibre(corps.nom), position: Math.max(0, ...zones.value.map(z => z.position)) + 1 },
    }), `${corps.nom} : proposé au panier.`)
  if (ok) abandonner()
}
const basculer = (zone: ZoneGestion) => executer(
  () => appeler(`${BASE}/${zone.id}`, { method: 'PATCH', body: { est_active: !zone.est_active } }),
  zone.est_active ? `${zone.nom} : n'est plus proposé au panier.` : `${zone.nom} : de nouveau proposé.`,
)
watch(verifie, () => { if (autorise.value) void charger() }, { immediate: true })
</script>

<template>
  <section class="conteneur zones">
    <AccesEquipe>
      <h1>Zones et frais de livraison</h1>
      <p class="aide">Ce que le client choisit au panier. Un nouveau prix vaut pour les prochaines commandes, pas pour celles déjà passées.</p>
      <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
      <p v-if="message" class="alerte alerte-succes" role="status">{{ message }}</p>

      <ul class="liste">
        <li v-for="z in zones" :key="z.id" class="carte zone" :class="{ arretee: !z.est_active }">
          <div class="quoi">
            <strong>{{ z.nom }}</strong>
            <span>{{ formaterFcfa(z.frais) }} · {{ z.delai_jours }} jour{{ z.delai_jours > 1 ? 's' : '' }}</span>
            <span v-if="z.payee_d_avance" class="aide">Payée avant l'envoi</span>
            <span v-if="z.precisions" class="aide">{{ z.precisions }}</span>
            <span v-if="!z.est_active" class="pastille pastille-attente">Arrêtée</span>
          </div>
          <div class="gestes">
            <button type="button" class="bouton bouton-secondaire" :aria-label="`Corriger ${z.nom}`" @click="corriger(z)">Corriger</button>
            <button type="button" class="bouton bouton-discret" :disabled="envoi" :aria-label="`${z.est_active ? 'Arrêter' : 'Reprendre'} ${z.nom}`" @click="basculer(z)">{{ z.est_active ? 'Arrêter' : 'Reprendre' }}</button>
          </div>
        </li>
      </ul>

      <form ref="formulaire" class="carte creation" @submit.prevent="enregistrer">
        <h2>{{ corrigee ? `Corriger ${corrigee.nom}` : 'Ajouter une zone' }}</h2>
        <div v-if="!corrigee && villes.length" class="villes" role="group" aria-label="Régions à ajouter">
          <span>En région :</span>
          <button v-for="v in villes" :key="v" type="button" class="bouton bouton-secondaire" @click="proposer(v)">{{ v }}</button>
        </div>
        <div class="grille">
          <div class="champ">
            <label for="nom-zone">Nom montré au client</label>
            <input id="nom-zone" v-model="saisie.nom" required minlength="2" maxlength="120" placeholder="Kalaban Coura">
          </div>
          <div class="champ">
            <label for="frais-zone">Frais (FCFA)</label>
            <input id="frais-zone" v-model.number="saisie.frais" type="number" inputmode="numeric" min="0" max="1000000" required placeholder="1500">
          </div>
          <div class="champ">
            <label for="delai-zone">Délai (jours)</label>
            <input id="delai-zone" v-model.number="saisie.delai_jours" type="number" inputmode="numeric" min="0" max="60" required>
          </div>
        </div>
        <label class="case"><input v-model="saisie.payee_d_avance" type="checkbox"> Payée avant l'envoi (compagnie de transport)</label>
        <div class="champ">
          <label for="precisions-zone">Où et comment le colis arrive (facultatif)</label>
          <input id="precisions-zone" v-model="saisie.precisions" maxlength="200">
          <span class="aide">Demandez les prix et les horaires à la compagnie avant d'ouvrir une région.</span>
        </div>
        <div class="gestes">
          <button type="submit" class="bouton" :disabled="envoi">{{ corrigee ? 'Enregistrer' : 'Ajouter la zone' }}</button>
          <button v-if="corrigee" type="button" class="bouton bouton-discret" @click="abandonner">Abandonner</button>
        </div>
      </form>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.zones { padding-top: 20px; }
.liste { list-style: none; margin: 16px 0; padding: 0; display: grid; gap: 10px; }
.zone { padding: 12px 16px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px 16px; }
.zone.arretee .quoi > strong { color: var(--texte-doux); }
.quoi { display: grid; gap: 2px; justify-items: start; flex: 1 1 220px; min-width: 0; }
.gestes, .villes { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.creation { padding: 16px; display: grid; gap: 12px; max-width: 760px; }
.creation h2 { margin: 0; font-size: 1.1rem; }
.creation .champ { margin: 0; }
.grille { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 180px), 1fr)); }
.case { display: flex; align-items: center; gap: 8px; }
.case input { width: 20px; height: 20px; accent-color: var(--primaire); }
</style>
