<script setup lang="ts">
useSeoMeta({ title: 'Panier', robots: 'noindex' })
const { lignes, changerQuantite, reprise } = usePanier()
onBeforeUnmount(() => { reprise.value = null }) // le message ne vaut que pour cette visite
const { chiffrage, zones, enCours, erreur } = useChiffrage()
const { cadeau } = useCadeau()
const { livraison } = usePanier()
const zone = computed(() => zones.value.find(z => z.id === livraison.value.zone_id) ?? null)
const monte = ref(false)
onMounted(() => { monte.value = true })

// Les remarques du serveur (article retiré, taille à choisir…) suivent l'ordre des lignes.
const aChiffrer = (index: number) => !!chiffrage.value?.lignes[index]?.a_chiffrer
const remarque = (index: number) => chiffrage.value?.lignes[index]?.motif ?? null
const montant = (index: number) => chiffrage.value?.lignes[index]?.montant
const prixLogo = (index: number) => chiffrage.value?.lignes[index]?.prix_logo ?? null
const remiseQuantite = (index: number) => chiffrage.value?.lignes[index]?.remise_quantite ?? 0
// Papeterie numérotée : la plage calculée par le serveur.
const numeros = (index: number) => {
  const l = chiffrage.value?.lignes[index]
  return l?.numero_debut ? [l.numero_debut, l.numero_fin ?? l.numero_debut] as const : null
}
const estGrave = (l: { rayon_slug: string, slug: string }) => seGrave(l.rayon_slug, l.slug)
const aLaDemande = (index: number) => !!chiffrage.value?.acompte && !!chiffrage.value.lignes[index]?.a_la_demande
</script>

<template>
  <section class="conteneur panier">
    <h1>Panier</h1>
    <div v-if="reprise" class="alerte alerte-info reprise" role="status">
      <p v-if="reprise.ajoutes">Articles de la commande {{ reprise.reference }} ajoutés : vérifiez tailles et quantités.</p>
      <p v-else>Aucun article de la commande {{ reprise.reference }} n'est encore proposé.</p>
      <template v-if="reprise.ecartes.length">
        <p>Non repris :</p>
        <ul><li v-for="e in reprise.ecartes" :key="e">{{ e }}</li></ul>
      </template>
    </div>
    <p v-if="!monte" class="aide">Chargement du panier…</p>
    <div v-else-if="!lignes.length" class="carte vide">
      <p>Votre panier est vide.</p>
      <NuxtLink to="/" class="bouton">Voir les produits</NuxtLink>
    </div>
    <VusRecemment v-if="monte && !lignes.length" />
    <div v-else class="colonnes">
      <ul class="lignes" aria-label="Articles du panier">
        <li v-for="(ligne, index) in lignes" :key="`${ligne.produit_id}-${ligne.variante_id}-${ligne.personnalisation}-${ligne.fil}-${ligne.ecriture}-${ligne.logo}-${ligne.emplacement_logo}-${ligne.en_tete?.structure}-${ligne.en_tete?.numero_ordre}-${ligne.numero_debut}-${index}`" class="carte ligne">
          <VisuelLigne :ligne="ligne" :chiffree="chiffrage?.lignes[index]" />
          <div class="infos">
            <NuxtLink :to="`/produits/${ligne.slug}`" class="nom">{{ ligne.nom }}</NuxtLink>
            <span v-if="ligne.variante" class="aide">{{ ligne.variante }}</span>
            <template v-if="ligne.personnalisation">
              <span v-if="ligne.creation && !ligne.fil">Votre texte : {{ ligne.personnalisation }}</span>
              <EtiquetteBrodee
                v-else :texte="ligne.personnalisation" :tissu="chiffrage?.lignes[index]?.couleur_hex ?? ligne.couleur_hex"
                :fil="ligne.fil" :ecriture="ligne.ecriture" :grave="estGrave(ligne)" class="nom-au-panier"
              />
              <span v-if="finition(ligne.fil, ligne.ecriture)" class="aide">{{ finition(ligne.fil, ligne.ecriture) }}</span>
            </template>
            <EnTeteImprime :en-tete="ligne.en_tete" :debut="numeros(index)?.[0]" :fin="numeros(index)?.[1]" />
            <span v-if="ligne.logo" class="aide avec-logo">
              <img v-if="ligne.logo_vignette" :src="ligne.logo_vignette" alt="" width="28" height="28">
              Votre logo : {{ ligne.creation ? 'comme sur votre dessin' : libelleEmplacement(ligne.emplacement_logo) }}
              <template v-if="!aChiffrer(index)">({{ prixLogo(index) !== null ? `+ ${formaterFcfa(prixLogo(index)!)} par pièce` : 'prix confirmé à l\'appel' }})</template>
            </span>
            <ResumeCreation :creation="ligne.creation" />
            <span v-if="remiseQuantite(index)" class="aide">Prix dégressif : −{{ remiseQuantite(index) }} % sur la quantité</span>
            <span v-if="aLaDemande(index)" class="aide">Fait à la demande : compte dans l'acompte</span>
            <span v-if="remarque(index)" class="alerte alerte-erreur remarque">{{ remarque(index) }}</span>
          </div>
          <div class="quantite" role="group" :aria-label="`Quantité de ${ligne.nom}`">
            <button type="button" class="bouton bouton-secondaire" :aria-label="ligne.quantite > 1 ? 'Enlever un' : 'Retirer du panier'" @click="changerQuantite(index, ligne.quantite - 1)">−</button>
            <span aria-live="polite">{{ ligne.quantite }}</span>
            <button type="button" class="bouton bouton-secondaire" aria-label="Ajouter un" @click="changerQuantite(index, ligne.quantite + 1)">+</button>
          </div>
          <strong class="montant">{{ aChiffrer(index) ? 'À donner' : montant(index) !== undefined ? formaterFcfa(montant(index)!) : '…' }}</strong>
          <button type="button" class="bouton bouton-discret retirer" @click="changerQuantite(index, 0)">Retirer</button>
        </li>
      </ul>

      <aside class="carte resume">
        <label class="est-cadeau">
          <input v-model="cadeau.actif" type="checkbox">
          <span><strong>C'est un cadeau</strong><small>{{ cadeau.actif ? 'À l\'étape suivante : le nom de la personne et votre carte.' : 'Avec votre carte, sans prix dans le colis. C\'est offert.' }}</small></span>
        </label>
        <ChoixLivraison :zones="zones" />
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <RecapitulatifPrix :chiffrage="chiffrage" :en-cours="enCours" :zone="zone" />
        <CodePromo :chiffrage="chiffrage" />
        <CarteAUtiliser :chiffrage="chiffrage" />
        <template v-if="chiffrage?.a_chiffrer">
          <p class="alerte alerte-info">Le prix de vos articles personnalisés vous est donné avant de commencer. Demandez-le : vous acceptez ensuite, ou non.</p>
          <NuxtLink v-if="chiffrage.devis_possible" to="/devis" class="bouton bouton-large">Demander le prix</NuxtLink>
        </template>
        <NuxtLink
          v-else to="/commande" class="bouton bouton-large"
          :class="{ desactive: !chiffrage?.commandable }"
          :aria-disabled="!chiffrage?.commandable"
          @click="(e: MouseEvent) => { if (!chiffrage?.commandable) e.preventDefault() }"
        >
          Commander
        </NuxtLink>
        <p v-if="chiffrage && !(chiffrage.devis_possible ?? chiffrage.commandable)" class="aide">Retirez ou corrigez les articles signalés pour commander.</p>
        <p v-if="chiffrage?.essai" class="alerte alerte-info">
          Panier d'essai (mode aperçu) : vous pouvez aller jusqu'au bout de la commande, elle sera
          simulée. Rien n'est enregistré ni envoyé.
        </p>
        <NuxtLink v-if="!chiffrage?.a_chiffrer" to="/devis" class="bouton bouton-secondaire bouton-large">Devis pour une structure</NuxtLink>
      </aside>
    </div>
  </section>
</template>

<style scoped>
.reprise { display: grid; gap: 4px; margin-bottom: 16px; }
.reprise p, .reprise ul { margin: 0; }
.reprise ul { padding-left: 1.2em; }
.panier { padding-top: 24px; }
.vide { padding: 24px; display: grid; justify-items: start; gap: 8px; }
.colonnes { display: grid; gap: 20px; }
@media (min-width: 900px) { .colonnes { grid-template-columns: minmax(0, 1fr) 360px; align-items: start; } }
.lignes { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.ligne {
  display: grid; gap: 10px 14px; padding: 14px; align-items: center;
  grid-template-columns: auto minmax(0, 1fr) auto; grid-template-areas: 'picto infos infos' 'quantite quantite montant' 'retirer retirer retirer';
}
@media (min-width: 640px) {
  .ligne { grid-template-columns: auto minmax(0, 1fr) auto auto; grid-template-areas: 'picto infos quantite montant' 'picto infos retirer retirer'; }
}
.ligne > :first-child { grid-area: picto; }
.infos { grid-area: infos; display: grid; gap: 2px; }
.nom { color: var(--texte); font-weight: 700; text-decoration: none; }
.infos .nom-au-panier { justify-self: start; margin: 4px 0 2px; }
.remarque { margin: 6px 0 0; padding: 0.4em 0.7em; font-size: 0.9rem; }
.quantite { grid-area: quantite; display: flex; align-items: center; gap: 10px; }
.quantite .bouton { min-height: 40px; width: 40px; padding: 0; font-size: 1.2rem; }
.quantite span { min-width: 2ch; text-align: center; font-weight: 700; }
.montant { grid-area: montant; text-align: right; white-space: nowrap; }
.retirer { grid-area: retirer; justify-self: end; min-height: 36px; font-size: 0.9rem; }
.resume { padding: 18px; display: grid; gap: 12px; position: sticky; top: 84px; }
.est-cadeau { display: flex; gap: 12px; align-items: flex-start; padding: 12px 14px; border-radius: 14px; background: var(--rose-pastel); cursor: pointer; }
.est-cadeau input { flex: none; width: 22px; height: 22px; margin-top: 2px; accent-color: var(--primaire); }
.est-cadeau strong, .est-cadeau small { display: block; }
.desactive { opacity: 0.5; pointer-events: auto; cursor: not-allowed; }
.avec-logo { display: flex; align-items: center; gap: 6px; }
.avec-logo img { width: 28px; height: 28px; object-fit: contain; border-radius: 6px; background: var(--fond-doux); }
</style>
