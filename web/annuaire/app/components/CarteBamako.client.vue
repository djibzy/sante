<script setup lang="ts">
import 'leaflet/dist/leaflet.css'
import * as L from 'leaflet'
import type { Centre } from '~/types/annuaire'

// La carte de Bamako. Le fond vient de notre site (public/carte) : aucun autre serveur ne sait quel
// endroit est regardé, et la position de la personne n'est que dessinée ici.
// Avec « placer », l'équipe touche la carte pour poser le centre.
const props = defineProps<{ centres?: Centre[], ici?: Lieu | null, placer?: boolean, petite?: boolean, nomType?: (code: string) => string }>()
const lieu = defineModel<Lieu | null>('lieu', { default: null })

const cadre = ref<HTMLElement>()
const panne = ref(false)
/** Plusieurs si les centres sont au même endroit, trop près pour se séparer. */
const choisis = ref<Centre[]>([])
const ZOOM_MAX = 18
const ECART = 40 // en pixels : deux repères plus proches se regroupent

let carte: L.Map | undefined
const reperes = L.layerGroup()
const moi = L.layerGroup()
const pose = L.layerGroup()
const point = (l: Lieu) => L.latLng(l.latitude, l.longitude)
const emprise = L.latLngBounds([EMPRISE.sud, EMPRISE.ouest], [EMPRISE.nord, EMPRISE.est])

async function dessinerFond(c: L.Map) {
  // protomaps-leaflet cherche Leaflet dans la fenêtre.
  ;(window as unknown as { L: typeof L }).L = L
  const { leafletLayer, LineSymbolizer, PolygonSymbolizer, LineLabelSymbolizer, CenteredTextSymbolizer } = await import('protomaps-leaflet')
  const rang = (n: number) => (_: number, f?: { props: Record<string, unknown> }) => f?.props.rang === n
  const large = (z: number, n: number) => Math.max(0.7, [0, 3.6, 2.8, 2.2, 1.3][n]! * 1.42 ** (z - 13))
  const trait = (n: number, color: string, marge = 0) => ({
    dataLayer: 'rues', filter: rang(n), symbolizer: new LineSymbolizer({ color, width: (z: number) => large(z, n) + marge, lineCap: 'round', lineJoin: 'round' }),
  })
  const police = 'system-ui, sans-serif'
  const couche = leafletLayer({
    url: '/carte/{z}/{x}/{y}.pbf', maxDataZoom: 14, backgroundColor: '#f6f1e7', bounds: emprise, noWrap: true,
    attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    paintRules: [
      { dataLayer: 'eau', filter: (_, f) => f?.geomType === 3, symbolizer: new PolygonSymbolizer({ fill: '#a9d3e4' }) },
      { dataLayer: 'eau', filter: (_, f) => f?.geomType === 2, symbolizer: new LineSymbolizer({ color: '#a9d3e4', width: 1.5 }) },
      { ...trait(4, '#ddd2be', 1), minzoom: 15 }, trait(4, '#ffffff'),
      trait(3, '#ddd2be', 1.5), trait(2, '#d9c9a8', 1.5), trait(1, '#d3ae6a', 1.5),
      trait(3, '#ffffff'), trait(2, '#fff6df'), trait(1, '#ffdf9e'),
    ],
    labelRules: [
      { dataLayer: 'lieux', symbolizer: new CenteredTextSymbolizer({ labelProps: ['nom'], fill: '#4a3b2a', stroke: '#f6f1e7', width: 3, font: `600 13px ${police}` }) },
      { dataLayer: 'rues', minzoom: 15, symbolizer: new LineLabelSymbolizer({ labelProps: ['nom'], fill: '#5c5040', stroke: '#ffffff', width: 3, font: `500 11px ${police}` }) },
    ],
  }) as unknown as L.Layer
  couche.addTo(c)
}

function repere(ou: L.LatLng, classe: string, nom: string, texte = ''): L.Marker {
  const icone = document.createElement('span')
  icone.textContent = texte
  const m = L.marker(ou, {
    icon: L.divIcon({ className: `repere ${classe}`, html: icone, iconSize: [44, 44], iconAnchor: texte ? [22, 22] : [22, 40] }),
    title: nom, alt: nom,
  })
  m.on('add', () => m.getElement()?.setAttribute('aria-label', nom))
  return m
}

/** Regroupe les repères qui se toucheraient à ce zoom, puis les pose. */
function poserCentres() {
  if (!carte) return
  const c = carte
  reperes.clearLayers()
  const groupes: { ou: L.Point, centres: Centre[] }[] = []
  for (const centre of props.centres ?? []) {
    const l = lieuDe(centre)
    if (!l) continue
    const ou = c.project(point(l))
    const proche = groupes.find(g => g.ou.distanceTo(ou) < ECART)
    if (proche) proche.centres.push(centre)
    else groupes.push({ ou, centres: [centre] })
  }
  for (const { centres } of groupes) {
    const un = centres.length === 1
    const bornes = L.latLngBounds(centres.map(x => point(lieuDe(x)!)))
    const m = un
      ? repere(bornes.getCenter(), `type-${centres[0]!.type}`, centres[0]!.nom)
      : repere(bornes.getCenter(), 'groupe', `${centres.length} centres`, String(centres.length))
    m.on('click', () => {
      if (props.petite) return
      if (un || c.getZoom() >= ZOOM_MAX) choisis.value = centres
      else c.fitBounds(bornes, { padding: [50, 50], maxZoom: Math.min(ZOOM_MAX, Math.max(c.getZoom() + 2, c.getBoundsZoom(bornes))) })
    })
    reperes.addLayer(m)
  }
}

function poserMoi() {
  moi.clearLayers()
  if (props.ici && dansBamako(props.ici)) {
    moi.addLayer(L.circleMarker(point(props.ici), { radius: 9, color: '#fff', weight: 3, fillColor: '#1a66d6', fillOpacity: 1, interactive: false }))
  }
}

/** Tous les centres ; ou la personne et les cinq plus proches, si elle a donné sa position. */
function cadrer() {
  if (!carte) return
  const places = (props.centres ?? []).map(lieuDe).filter(l => l !== null)
  const pres = props.ici && dansBamako(props.ici) ? props.ici : null
  const vus = pres ? [pres, ...places.slice(0, 5)] : lieu.value ? [lieu.value] : places
  if (vus.length) carte.fitBounds(L.latLngBounds(vus.map(point)), { padding: [45, 45], maxZoom: 16, animate: false })
  else carte.setView([12.635, -7.995], 12, { animate: false })
}

function poserLieu() {
  pose.clearLayers()
  if (!lieu.value) return
  const m = repere(point(lieu.value), 'pose', 'Place du centre')
  m.options.draggable = true
  m.on('dragend', () => choisirLieu(m.getLatLng()))
  pose.addLayer(m)
}
function choisirLieu(ou: L.LatLng) {
  lieu.value = { latitude: arrondir(ou.lat), longitude: arrondir(ou.lng) }
}

async function ouvrir(ou: HTMLElement) {
  const c = L.map(ou, {
    minZoom: 11, maxZoom: ZOOM_MAX, maxBounds: emprise, maxBoundsViscosity: 1, zoomControl: false,
    // La molette et, sur la petite carte, le doigt font défiler la page, pas la carte.
    scrollWheelZoom: false, dragging: !(props.petite && L.Browser.mobile),
  })
  carte = c
  c.attributionControl.setPrefix(false)
  L.control.zoom({ zoomInTitle: 'Agrandir', zoomOutTitle: 'Réduire' }).addTo(c)
  for (const couche of [reperes, moi, pose]) couche.addTo(c)
  cadrer()
  poserCentres()
  poserMoi()
  c.on('zoomend', poserCentres)
  c.on('click', (e) => { if (props.placer) choisirLieu(e.latlng); else choisis.value = [] })
  if (props.placer) poserLieu()
  try {
    await dessinerFond(c)
  } catch {
    panne.value = true // les repères restent là, sur un fond uni
  }
}
// Le cadre plutôt que onMounted : à l'ouverture directe de la page, il n'arrive qu'un temps après.
watch(cadre, (ou) => { if (ou && !carte) ouvrir(ou) }, { flush: 'post' })
onBeforeUnmount(() => { carte?.remove(); carte = undefined })
watch(() => props.centres, () => { choisis.value = []; cadrer(); poserCentres() })
watch(() => props.ici, () => { poserMoi(); cadrer() })
watch(lieu, (l) => {
  if (!props.placer) return
  poserLieu()
  if (l && carte && !carte.getBounds().contains(point(l))) carte.setView(point(l), 16)
})
</script>

<template>
  <div class="carte-bamako" :class="{ petite }">
    <div ref="cadre" class="cadre" role="region" :aria-label="placer ? 'Carte : touchez la place du centre' : 'Carte des centres'" />
    <p v-if="panne" class="alerte alerte-info">Le dessin des rues n'a pas pu se charger.</p>
    <div v-if="choisis.length" class="choisis" role="status">
      <button type="button" class="fermer" aria-label="Fermer" @click="choisis = []">×</button>
      <div v-for="c in choisis" :key="c.id" class="choisi">
        <h3><NuxtLink :to="`/centre/${c.id}`">{{ c.nom }}</NuxtLink></h3>
        <p>{{ nomType?.(c.type) }}, {{ c.quartier }}. <strong :class="c.toujours_ouvert || c.ouvert_maintenant ? 'ouvert' : 'ferme'">{{ c.toujours_ouvert ? 'Ouvert 24 h/24' : c.ouvert_maintenant ? 'Ouvert maintenant' : 'Fermé maintenant' }}</strong></p>
        <div class="gestes">
          <a :href="lienItineraire(c)" class="bouton" target="_blank" rel="noopener">Itinéraire</a>
          <a :href="`tel:${c.telephone}`" class="bouton bouton-secondaire">Appeler</a>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* isolation : les couches de Leaflet (z-index 400 et plus) restent sous l'en-tête et les alertes. */
.carte-bamako { position: relative; isolation: isolate; }
.cadre { height: min(66vh, 540px); border: 1px solid var(--bordure); border-radius: 16px; overflow: hidden; background: #f6f1e7; font: inherit; }
.petite .cadre { height: 260px; }
.choisis { position: absolute; z-index: 1000; left: 10px; right: 10px; bottom: 26px; max-width: 420px; max-height: 70%; overflow: auto; padding: 14px 16px; background: #fff; border-radius: 14px; box-shadow: 0 4px 18px rgb(21 36 29 / 0.25); }
.choisi + .choisi { margin-top: 14px; padding-top: 14px; border-top: 1px solid var(--bordure); }
.fermer { float: right; width: 44px; height: 44px; margin: -8px -10px 0 6px; border: 0; background: none; color: var(--texte); font-size: 1.7rem; line-height: 1; cursor: pointer; }
h3 { margin: 0; font-size: 1.12rem; }
.choisi p { margin: 4px 0 12px; font-size: 0.95rem; }
.ouvert { color: var(--primaire); }
.ferme { color: var(--accent-texte); }
.gestes { display: flex; flex-wrap: wrap; gap: 8px; }
.cadre :deep(.leaflet-control-zoom a) { width: 44px; height: 44px; line-height: 42px; }
.cadre :deep(.repere) { display: grid; place-items: center; background: none; border: 0; }
.cadre :deep(.repere span) { display: grid; place-items: center; width: 26px; height: 26px; background: var(--enseigne, var(--primaire)); border: 3px solid #fff; border-radius: 50% 50% 50% 0; box-shadow: 0 1px 5px rgb(0 0 0 / 0.45); transform: rotate(-45deg); }
.cadre :deep(.repere span:empty::after) { content: ''; width: 8px; height: 8px; border-radius: 50%; background: #fff; }
.cadre :deep(.groupe span) { width: 40px; height: 40px; border-radius: 50%; background: var(--banco); color: #fff; font-weight: 750; font-size: 1rem; transform: none; }
.cadre :deep(.pose span) { width: 32px; height: 32px; background: var(--accent); }
.cadre :deep(.repere:focus-visible) { outline: 3px solid #1a66d6; outline-offset: 0; border-radius: 10px; }
</style>
