<script setup lang="ts">
import type { Emplacement, LogoChoisi } from '~/utils/logos'

// Logo du client à broder ou imprimer sur l'article (impression à la demande) : il est envoyé
// tout de suite, réduit sur l'appareil, et le serveur rend un jeton que le panier garde. L'image
// reste privée : seule l'équipe la revoit. L'aperçu sur la tenue vient de la mémoire du
// téléphone, jamais du serveur.
const props = defineProps<{ modelValue: LogoChoisi | null, dessin: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [LogoChoisi | null] }>()
const { appeler } = useApiBoutique()
const champ = ref<HTMLInputElement | null>(null)
const envoi = ref(false)
const erreur = ref('')
const emplacement = ref<Emplacement>(props.modelValue?.emplacement ?? 'poitrine')
// Prix réglés par la boutique, par pièce ; vide : confirmé au téléphone.
const { data: prix } = useBoutiqueFetch<Record<Emplacement, number | null>>('/api/v1/logos/prix', { server: false })
const prixDe = (code: Emplacement) => prix.value?.[code] ?? null
const aucunPrix = computed(() => !prix.value || Object.values(prix.value).every(p => p === null))

watch(emplacement, (choisi) => {
  if (props.modelValue) emit('update:modelValue', { ...props.modelValue, emplacement: choisi })
})

async function vignetteDe(fichier: File): Promise<string | null> {
  try {
    const image = await createImageBitmap(fichier)
    const echelle = Math.min(1, 96 / Math.max(image.width, image.height))
    const toile = document.createElement('canvas')
    toile.width = Math.max(1, Math.round(image.width * echelle))
    toile.height = Math.max(1, Math.round(image.height * echelle))
    toile.getContext('2d')?.drawImage(image, 0, 0, toile.width, toile.height)
    image.close()
    return toile.toDataURL('image/png')
  } catch {
    return null
  }
}

async function choisir(evenement: Event) {
  const fichier = (evenement.target as HTMLInputElement).files?.[0]
  if (!fichier) return
  erreur.value = ''
  if (!fichier.type.startsWith('image/')) {
    erreur.value = 'Choisissez une image : photo, PNG ou JPEG du logo.'
    return
  }
  envoi.value = true
  try {
    const corps = new FormData()
    corps.append('fichier', await reduireImage(fichier), 'logo.jpg')
    const recu = await appeler<{ logo: string }>('/api/v1/logos', { method: 'POST', body: corps })
    retirer(false)
    emit('update:modelValue', {
      jeton: recu.logo,
      emplacement: emplacement.value,
      apercu: URL.createObjectURL(fichier),
      vignette: await vignetteDe(fichier),
      nom: fichier.name,
    })
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
    if (champ.value) champ.value.value = ''
  }
}

function retirer(prevenir = true) {
  if (props.modelValue) URL.revokeObjectURL(props.modelValue.apercu)
  if (prevenir) emit('update:modelValue', null)
}
onBeforeUnmount(() => {
  if (props.modelValue) URL.revokeObjectURL(props.modelValue.apercu)
})
</script>

<template>
  <fieldset class="choix-logo">
    <legend>Votre logo (facultatif)</legend>
    <p class="aide">
      Clinique, association, équipe : envoyez votre logo, nous le brodons ou l'imprimons à Bamako.
      <template v-if="aucunPrix">
        Son prix dépend de sa taille et du nombre de pièces : nous vous le confirmons quand nous
        vous appelons, avant toute fabrication.
      </template>
      <template v-else>Le prix du logo s'ajoute à celui de chaque pièce, selon l'emplacement.</template>
    </p>

    <div v-if="modelValue" class="logo-choisi">
      <img :src="modelValue.apercu" alt="Votre logo" class="miniature">
      <span class="nom-fichier">{{ modelValue.nom }}</span>
      <button type="button" class="bouton bouton-discret" @click="retirer()">Retirer</button>
    </div>
    <label v-else class="bouton bouton-discret envoyer" :class="{ occupe: envoi }">
      <input ref="champ" type="file" accept="image/*" class="visuellement-cache" :disabled="envoi" @change="choisir">
      {{ envoi ? 'Envoi du logo…' : 'Choisir mon logo' }}
    </label>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>

    <div v-if="modelValue" class="emplacements" role="radiogroup" aria-label="Emplacement du logo">
      <label v-for="(libelle, code) in LIBELLES_EMPLACEMENT" :key="code" class="emplacement" :class="{ actif: emplacement === code }">
        <input v-model="emplacement" type="radio" name="emplacement-logo" :value="code" class="visuellement-cache">
        <span>{{ libelle }}</span>
        <small v-if="!aucunPrix">{{ prixDe(code) !== null ? `+ ${formaterFcfa(prixDe(code)!)}` : 'prix à l\'appel' }}</small>
      </label>
    </div>
    <p v-if="modelValue && !dessin" class="aide">
      L'aperçu se voit sur la tenue dessinée ; sur une photo, nous vous montrons le rendu avant de
      lancer la fabrication.
    </p>
  </fieldset>
</template>

<style scoped>
.choix-logo { border: 0; padding: 0; margin: 18px 0; }
.choix-logo legend { font-weight: 650; margin-bottom: 4px; }
.choix-logo .aide { margin: 0 0 10px; }
.envoyer { position: relative; cursor: pointer; }
.envoyer.occupe { opacity: 0.7; cursor: progress; }
.envoyer:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
.logo-choisi { display: flex; align-items: center; gap: 12px; }
.miniature {
  width: 56px; height: 56px; object-fit: contain; border-radius: 10px; padding: 4px;
  background: var(--fond-doux); box-shadow: inset 0 0 0 1px var(--bordure);
}
.nom-fichier { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--texte-doux); }
.emplacements { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.emplacement {
  min-height: 44px; padding: 4px 14px; display: inline-grid; place-items: center; font-weight: 650; line-height: 1.2;
  border: 1.5px solid var(--bordure); border-radius: 10px; background: var(--surface); cursor: pointer;
}
.emplacement small { font-weight: 500; color: var(--texte-doux); }
.emplacement.actif { border-color: var(--primaire); background: var(--primaire-clair); color: var(--primaire-fonce); }
.emplacement:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
</style>
