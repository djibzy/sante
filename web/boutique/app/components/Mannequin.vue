<script setup lang="ts">
import type { CouleurFil, Ecriture } from '~/utils/broderie'
import type { PieceHabillee } from '~/utils/formes'
import type { Emplacement } from '~/utils/logos'
import type { Cadrage, Genre } from '~/utils/mannequin'

// Mannequin photographié, femme ou homme, habillé des pièces choisies, chacune teintée dans sa
// couleur (« Composer ma tenue », fiches, idées de tenues). Le logo et le nom se posent sur la
// poitrine, la manche ou le dos du vêtement du dessus. Une pièce peut aussi porter la photo
// d'un vêtement du client : elle est étendue dans la forme du vêtement, plis compris.
const props = defineProps<{
  haut?: PieceHabillee | null
  dessus?: PieceHabillee | null
  bas?: PieceHabillee | null
  chaussures?: PieceHabillee | null
  calot?: PieceHabillee | null
  libelle?: string // sans lui, l'image est décorative
  genre?: Genre // sans lui : le choix gardé par le visiteur
  logo?: string | null
  emplacement?: Emplacement
  nom?: string | null
  fil?: CouleurFil | null // sans lui, le plus lisible sur le tissu
  ecriture?: Ecriture | null
  cadrage?: Cadrage // ce que la photo montre
}>()
const { genre: choisi } = useGenre()
const sexe = computed(() => props.genre ?? choisi.value)
// De dos, le pantalon choisi n'est pas photographié : on s'approche du haut.
const deDos = computed(() => !!props.logo && props.emplacement === 'dos' && !!porteur.value)
const dossier = computed(() => `/mannequin/${sexe.value}${deDos.value ? '-dos' : ''}`)

type Cle = 'bas' | 'chaussures' | 'haut' | 'dessus' | 'calot'
const forme = (p: PieceHabillee) => (p.forme === 'tshirt' ? 'polo' : p.forme)
const pieces = computed(() => (['bas', 'chaussures', 'haut', 'dessus', 'calot'] as Cle[]).flatMap((cle) => {
  const piece = props[cle]
  if (!piece || !estPhotographiee(forme(piece))) return []
  // De dos, seul le vêtement du dessus se voit.
  if (deDos.value && (cle !== porteur.value?.cle)) return []
  const { fond, motif } = tissu(piece.hex, piece.couleur)
  const image = `url("${dossier.value}/${forme(piece)}.webp")`
  const photo = !deDos.value && piece.photo ? { url: `url("${piece.photo}")`, ...placeDeLaPhoto(forme(piece)) } : null
  return [{
    cle,
    forme: forme(piece),
    style: {
      backgroundColor: fond,
      backgroundImage: photo ? `${image}, ${photo.url}` : motif ? `${image}, ${motif}` : image,
      backgroundSize: photo ? `100% 100%, ${photo.taille}` : motif ? '100% 100%, 5.5% auto' : '100% 100%',
      ...(photo && { backgroundPosition: `0 0, ${photo.position}`, backgroundRepeat: 'no-repeat', backgroundBlendMode: 'multiply, normal' }),
      maskImage: image,
      WebkitMaskImage: image,
    },
  }]
}))
// Le vêtement qui porte la broderie : celui du dessus.
const porteur = computed(() => {
  if (props.dessus && estPhotographiee(props.dessus.forme)) return { cle: 'dessus' as Cle, forme: forme(props.dessus), hex: props.dessus.hex }
  if (props.haut && estPhotographiee(forme(props.haut))) return { cle: 'haut' as Cle, forme: forme(props.haut), hex: props.haut.hex }
  return null
})
// Le vêtement du dessus d'abord : ce qui réapparaît autour de lui passe sous les autres.
const fonds = computed(() => [...pieces.value].reverse())
const place = (r: ReturnType<typeof repereLogo>) => (r
  ? { left: `${r.x}%`, top: `${r.y}%`, width: `${r.largeur}%`, height: `${r.hauteur}%`, transform: `translate(-50%, -50%) rotate(${r.angle ?? 0}deg)` }
  : null)
const styleLogo = computed(() => (props.logo && porteur.value ? place(repereLogo(porteur.value.forme, props.emplacement ?? 'poitrine')) : null))
const broderie = computed(() => {
  const texte = props.nom?.trim()
  if (!texte || !porteur.value || deDos.value) return null
  const repere = repereNom(porteur.value.forme, !!props.logo && (props.emplacement ?? 'poitrine') === 'poitrine')
  if (!repere) return null
  // Deux lignes au plus : le nom, puis ce qui suit la virgule (la fonction). Un nom long rapetisse.
  const lignes = lignesBrodees(texte).filter(Boolean)
  const longueur = Math.max(...lignes.map((l, i) => l.length * (i ? 0.82 : 1)))
  return {
    lignes,
    x: repere.x,
    y: repere.y,
    taille: Math.min(1.75, repere.largeur / (0.52 * Math.max(longueur, 1))),
    fil: teinteDuFil(props.fil, porteur.value.hex),
  }
})
</script>

<template>
  <div class="mannequin" :class="[`cadrage-${deDos ? 'buste' : cadrage ?? 'pied'}`, `mur-${sexe}`]" :role="libelle ? 'img' : undefined" :aria-label="libelle" :aria-hidden="libelle ? undefined : 'true'">
    <div class="corps" :class="{ superpose: !!dessus }">
      <img :key="dossier" :src="`${dossier}/base.webp`" alt="" width="600" height="1200">
      <span v-for="p in fonds" :key="`${p.cle}-fond`" class="fond" :style="{ backgroundImage: `url('${dossier}/${p.forme}-fond.webp')` }" />
      <span v-for="p in pieces" :key="p.cle" class="vetement" :class="p.cle" :style="p.style" />
      <img v-if="styleLogo" :src="logo!" alt="" class="logo" :style="styleLogo">
      <svg v-if="broderie" class="nom" :class="`ecriture-${ecriture ?? 'classique'}`" viewBox="0 0 100 200" aria-hidden="true">
        <text
          v-for="(l, i) in broderie.lignes" :key="i" :x="broderie.x" :y="broderie.y * 2 + 0.6 + i * broderie.taille * 1.15"
          text-anchor="middle" :font-size="broderie.taille * (i ? 0.82 : 1)" :fill="broderie.fil"
        >{{ l }}</text>
      </svg>
    </div>
  </div>
</template>

<style scoped>
/* Le corps garde ses proportions (1 × 2) ; le cadre autour choisit ce qu'on en voit. */
.mannequin { position: relative; width: 100%; height: 100%; overflow: hidden; border-radius: inherit; container-type: size; }
.corps { position: absolute; left: 50%; top: 50%; width: min(100cqw, 50cqh); aspect-ratio: 1 / 2; transform: translate(-50%, -50%); }
.corps > * { position: absolute; }
.corps > img:first-child { inset: 0; width: 100%; height: 100%; object-fit: fill; border-radius: inherit; }
.fond, .vetement { inset: 0; background-size: 100% 100%; background-repeat: no-repeat; }
.vetement { background-blend-mode: multiply; background-repeat: no-repeat, repeat; mask-size: 100% 100%; -webkit-mask-size: 100% 100%; }
/* Sous une blouse ou un gilet ouvert, on ne voit du haut que le milieu, et ce qui dépasse en bas. */
.superpose .haut { clip-path: polygon(43.5% 0, 56.5% 0, 58% 19.5%, 63% 25%, 63% 45%, 100% 45%, 100% 100%, 0 100%, 0 45%, 37% 45%, 37% 25%, 42% 19.5%); }
.corps > .logo { object-fit: contain; }
.nom { inset: 0; width: 100%; height: 100%; overflow: visible; }
/* Le mur et le sol de la photo se prolongent quand le cadre est plus large qu'elle. */
.mur-femme { background: linear-gradient(#cecac7, #cfcbc8 25%, #cecac6 50%, #ccc8c5 67%, #cac6c3 79%, #e0dcd9); }
.mur-homme { background: linear-gradient(#cfc7bd, #ded5cd 25%, #e0d6ce 50%, #d8cfc7 67%, #dbd2c9 79%, #e3dbd4); }
/* Plans rapprochés : la largeur du cadre est remplie, centrée sur la partie du corps. */
.cadrage-buste .corps { width: max(165cqw, 82cqh); top: 0; transform: translate(-50%, -9%); }
.cadrage-broderie .corps { width: max(190cqw, 95cqh); top: 0; transform: translate(-54%, -7%); }
.cadrage-jambes .corps { width: max(120cqw, 82cqh); top: 100%; transform: translate(-50%, -99%); }
.cadrage-pieds .corps { width: max(230cqw, 180cqh); top: 100%; transform: translate(-50%, -99%); }
.cadrage-tete .corps { width: max(270cqw, 230cqh); top: 0; transform: translate(-50%, 0); }
</style>
