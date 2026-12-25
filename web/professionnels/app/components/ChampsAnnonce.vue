<script setup lang="ts">
import type { SaisieAnnonce } from '~/types/professionnels'

// Le formulaire d'une annonce, pour un professionnel qui propose et pour la gestion qui publie.
// `typeFixe` : une annonce déjà envoyée, ou celle d'un employeur, garde son type.
defineProps<{ typeFixe?: boolean }>()
const annonce = defineModel<SaisieAnnonce>({ required: true })
const emploi = computed(() => annonce.value.type === 'emploi')
const limiteRequise = computed(() => emploi.value || annonce.value.inscriptions_ouvertes)
const pasOuvertes = computed({
  get: () => !annonce.value.inscriptions_ouvertes,
  set: (v: boolean) => { annonce.value.inscriptions_ouvertes = !v },
})
</script>

<template>
  <div>
    <div class="grille-champs">
      <div v-if="!typeFixe" class="champ">
        <label for="type">Type d'annonce</label>
        <select id="type" v-model="annonce.type">
          <option value="emploi">Offre d'emploi</option>
          <option value="formation">Formation continue</option>
        </select>
      </div>
      <div class="champ"><label for="titre">Titre</label><input id="titre" v-model="annonce.titre" required minlength="3" maxlength="160" :placeholder="emploi ? 'Infirmière de nuit' : 'Soins des plaies'"></div>
      <div class="champ"><label for="structure">{{ emploi ? 'Employeur' : 'Organisateur' }}</label><input id="structure" v-model="annonce.structure" required minlength="2" maxlength="160"></div>
      <div class="champ"><label for="lieu">Lieu</label><input id="lieu" v-model="annonce.lieu" required minlength="2" maxlength="120" :placeholder="emploi ? 'Bamako' : 'Salle, adresse ou plateforme'"></div>
      <template v-if="!emploi">
        <div class="champ">
          <label for="theme">Thème</label>
          <select id="theme" v-model="annonce.theme" :required="annonce.publique">
            <option value="">Choisir</option>
            <option v-for="(nom, cle) in THEMES" :key="cle" :value="cle">{{ nom }}</option>
          </select>
        </div>
        <div class="champ"><label for="ville">Ville</label><input id="ville" v-model="annonce.ville" maxlength="80" :required="annonce.publique && !annonce.en_ligne" placeholder="Bamako"></div>
      </template>
      <div v-if="emploi" class="champ"><label for="contrat">Contrat (facultatif)</label><input id="contrat" v-model="annonce.contrat" maxlength="60" placeholder="CDD de 6 mois"></div>
      <div v-else class="champ"><label for="cout">Coût en FCFA (facultatif)</label><input id="cout" v-model.number="annonce.cout_fcfa" type="number" min="0" inputmode="numeric"><span class="aide">0 si elle est gratuite.</span></div>
      <div class="champ"><label for="debut">{{ !emploi && annonce.publique && annonce.inscriptions_ouvertes ? 'Début' : 'Début (facultatif)' }}</label><input id="debut" v-model="annonce.debut_le" type="date" :required="!emploi && annonce.publique && annonce.inscriptions_ouvertes"></div>
      <div v-if="!emploi" class="champ"><label for="fin">Fin (facultatif)</label><input id="fin" v-model="annonce.fin_le" type="date" :min="annonce.debut_le ?? undefined"><span class="aide">Vide si elle dure un jour.</span></div>
      <div class="champ"><label for="limite">Dernier jour pour répondre{{ limiteRequise ? '' : ' (facultatif)' }}</label><input id="limite" v-model="annonce.date_limite" type="date" :required="limiteRequise"></div>
      <div v-if="!emploi" class="champ"><label for="lien">Page de la formation (facultatif)</label><input id="lien" v-model="annonce.lien" type="url" pattern="https://.+" maxlength="300" placeholder="https://"></div>
    </div>
    <template v-if="!emploi">
      <label class="case"><input v-model="annonce.en_ligne" type="checkbox"> <span>On peut la suivre en ligne</span></label>
      <label class="case"><input v-model="pasOuvertes" type="checkbox"> <span>Les inscriptions ne sont pas encore ouvertes<br><span class="aide">Elle paraîtra avec la mention « Bientôt ».</span></span></label>
      <label class="case"><input v-model="annonce.publique" type="checkbox"> <span>La montrer à tout le monde, dans le catalogue public<br><span class="aide">Le contact écrit plus bas sera visible de tous. Décochée, seuls les professionnels vérifiés la voient.</span></span></label>
      <label v-if="annonce.publique" class="case"><input v-model="annonce.inscription_ici" type="checkbox"> <span>Recevoir les inscriptions sur ce site<br><span class="aide">Un court formulaire demande le nom et le numéro. Vous lisez la liste ici.</span></span></label>
    </template>
    <div class="champ"><label for="description">Description</label><textarea id="description" v-model="annonce.description" rows="6" required minlength="10" maxlength="4000" /></div>
    <div class="champ"><label for="contact">Comment répondre</label><input id="contact" v-model="annonce.contact" required minlength="4" maxlength="200" placeholder="Téléphone, adresse électronique ou lieu de dépôt"></div>
    <fieldset>
      <legend>Métiers concernés</legend>
      <p class="aide">Ne cochez rien si l'annonce s'adresse à tous.</p>
      <div class="metiers">
        <label v-for="(nom, cle) in METIERS" :key="cle"><input v-model="annonce.metiers" type="checkbox" :value="cle"> {{ nom }}</label>
      </div>
    </fieldset>
  </div>
</template>

<style scoped>
fieldset { border: 0; margin: 0 0 16px; padding: 0; }
legend { font-weight: 600; font-size: 0.95rem; padding: 0; }
fieldset p { margin: 0 0 6px; }
.metiers { display: grid; gap: 4px 16px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 260px), 1fr)); }
.metiers label { display: flex; gap: 8px; align-items: center; min-height: 36px; }
.metiers input { width: 20px; height: 20px; accent-color: var(--primaire); }
</style>
