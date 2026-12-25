<script setup lang="ts">
// Carte cadeau du montant de votre choix : demandée sur WhatsApp, payée à la boutique ou par
// transfert, puis l'équipe la crée et donne son code. Le solde se vérifie ici.
const { appeler } = useApiBoutique()
const { numero } = await useWhatsapp()
const MONTANTS = [5000, 10_000, 25_000]
const montant = ref<number | null>(10_000)
const pour = ref('')
const valable = computed(() => !!montant.value && montant.value >= 1000 && montant.value <= 1_000_000)
const lien = computed(() => {
  const nom = pour.value.trim()
  const texte = `Bonjour Bibou, je voudrais offrir une carte cadeau de ${formaterFcfa(montant.value ?? 0)}${nom ? ` à ${nom}` : ''}.`
  return `https://wa.me/${numero.value}?text=${encodeURIComponent(texte)}`
})

const code = ref('')
const solde = ref('')
const erreur = ref('')
const envoi = ref(false)
async function verifier() {
  solde.value = ''
  erreur.value = ''
  envoi.value = true
  try {
    const carte = await appeler<{ solde: number, expire_le: string | null }>('/api/v1/cartes-cadeaux/solde', { method: 'POST', body: { code: code.value } })
    solde.value = `Il reste ${formaterFcfa(carte.solde)}${carte.expire_le ? `, à utiliser avant le ${formaterDate(carte.expire_le)} inclus` : ''}.`
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section id="carte-montant" class="conteneur offrir-une-carte" aria-labelledby="titre-carte-montant">
    <div class="bon" aria-hidden="true">
      <span>Carte cadeau Bibou</span>
      <strong>{{ valable ? formaterFcfa(montant!) : '…' }}</strong>
      <span>{{ pour.trim() ? `Pour ${pour.trim()}` : 'Une tenue, un nom brodé, au choix' }}</span>
    </div>
    <div class="demande">
      <h2 id="titre-carte-montant">Vous ne savez pas quoi choisir ?</h2>
      <p>Offrez une carte cadeau du montant que vous voulez. La personne choisit elle-même sa tenue, sa taille et sa broderie, en une ou plusieurs fois.</p>
      <template v-if="numero">
        <div class="montants" role="group" aria-label="Montants proposés">
          <button v-for="m in MONTANTS" :key="m" type="button" :aria-pressed="montant === m" @click="montant = m">{{ formaterFcfa(m) }}</button>
        </div>
        <div class="champs">
          <div class="champ">
            <label for="montant-carte">Montant (FCFA)</label>
            <input id="montant-carte" v-model.number="montant" type="number" inputmode="numeric" min="1000" max="1000000" step="500">
          </div>
          <div class="champ">
            <label for="pour-carte">Pour qui (facultatif)</label>
            <input id="pour-carte" v-model="pour" maxlength="60" autocomplete="off" placeholder="Awa Sidibé">
          </div>
        </div>
        <a v-if="valable" :href="lien" target="_blank" rel="noopener" class="bouton">Demander cette carte sur WhatsApp</a>
        <p v-else class="aide" role="status">Une carte va de 1 000 à 1 000 000 FCFA.</p>
        <p class="aide">Vous la payez à la boutique ou par transfert, puis nous vous envoyons son code. Il se saisit au panier.</p>
      </template>
      <details>
        <summary>Voir ce qui reste sur ma carte</summary>
        <form class="solde" @submit.prevent="verifier">
          <div class="champ">
            <label for="code-solde">Code de la carte</label>
            <input id="code-solde" v-model="code" required minlength="4" maxlength="30" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="BIBOU-XXXX-XXXX">
          </div>
          <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Voir le solde</button>
        </form>
        <p v-if="solde" class="alerte alerte-succes" role="status">{{ solde }}</p>
        <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
      </details>
    </div>
  </section>
</template>

<style scoped>
.offrir-une-carte { display: grid; gap: 22px; padding-top: 34px; padding-bottom: 34px; align-items: center; }
.bon {
  display: grid; align-content: space-between; justify-items: start; gap: 14px; aspect-ratio: 8 / 5; width: 100%; max-width: 420px; padding: 24px;
  border-radius: 20px; background: var(--primaire); color: #fff; font-weight: 650;
}
.bon strong { font-family: var(--police-titres); font-size: clamp(1.9rem, 7vw, 2.7rem); line-height: 1; }
.demande { display: grid; gap: 12px; }
.demande > * { margin: 0; }
.demande > .bouton { justify-self: start; }
.montants { display: flex; flex-wrap: wrap; gap: 8px; }
.montants button { min-height: 44px; padding: 0 16px; border: 1.5px solid var(--bordure); border-radius: 999px; background: var(--surface); color: var(--texte); font: inherit; font-weight: 650; cursor: pointer; }
.montants button[aria-pressed='true'] { border-color: var(--primaire); background: var(--primaire-clair); color: var(--primaire-fonce); }
.champs { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 180px), 1fr)); }
.champ { margin: 0; }
.demande summary { cursor: pointer; font-weight: 650; padding: 6px 0; }
.solde { display: flex; flex-wrap: wrap; align-items: end; gap: 10px; margin: 6px 0 10px; }
.solde .champ { flex: 1 1 200px; }
@media (min-width: 820px) { .offrir-une-carte { grid-template-columns: minmax(0, 420px) minmax(0, 1fr); gap: 40px; } }
</style>
