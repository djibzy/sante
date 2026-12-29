import type { LignePanier } from '~/composables/usePanier'
import type { EnTete } from '~/types/catalogue'
import type { CouleurFil, Ecriture } from './broderie'
import type { Emplacement } from './logos'

/**
 * Les outils de création (public/outils/) : des pages statiques, hors de l'application, ouvertes
 * par un lien ordinaire en page entière. Ils gardent la création dans le navigateur, puis ouvrent
 * /reprise-outil, qui la met au panier. Voir docs/outils-bibou.md.
 */
export const OUTIL_PAPETERIE = '/outils/papeterie/index.html'
export const OUTIL_MOCKUPS = '/outils/mockups/index.html'
export const PRIX_A_DONNER = 'Prix donné avant de commencer'

/** Rayons dont les articles se voient dans l'outil des blouses. */
export const RAYONS_MOCKUPS = ['blouses-medicales', 'tuniques']

/** Dessin gardé avec la ligne du panier (comme le service : boutique.creations), sans image. */
export interface Creation {
  outil: 'papeterie' | 'mockups'
  modele: string // « papeterie:visite », « mockups:photo:4 » : ce que l'article vend
  resume: string[]
  etat: Record<string, unknown>
}

/** Type proposé d'abord quand l'article couvre tout le document : jamais celui d'un autre article. */
const TYPE_DU_DOCUMENT: Record<string, string> = { etiquette: 'adresse', registre: 'cpn' }

/** L'outil ouvert sur ce que vend l'article, ou null s'il n'est lié à aucun modèle. */
export function outilDuProduit(modeles: string[] | undefined): string | null {
  const [outil, nom, variante] = (modeles?.[0] ?? '').split(':')
  if (outil === 'papeterie') {
    const type = variante ?? TYPE_DU_DOCUMENT[nom ?? '']
    return `${OUTIL_PAPETERIE}?doc=${nom}${type ? `&type=${type}` : ''}`
  }
  if (outil === 'mockups') return `${OUTIL_MOCKUPS}?produit=${nom}${variante ? `&modele=${variante}` : ''}`
  return null
}

/** Modèles qu'un article peut vendre, au choix dans la gestion. */
const BLOUSES = Array.from({ length: 20 }, (_, i) => i + 1) // les numéros de public/outils/mockups/modeles.js
export const MODELES_OUTIL: { nom: string, modeles: { cle: string, nom: string }[] }[] = [
  { nom: 'Blouses', modeles: [{ cle: 'mockups:photo', nom: 'Blouse, tous les modèles sans article' }, ...BLOUSES.map(n => ({ cle: `mockups:photo:${n}`, nom: `Blouse n° ${n}` }))] },
  { nom: 'Objets et tenues', modeles: [
    ['blouse', 'Blouse en 3D'], ['tunique', 'Tunique'], ['tshirt', 'T-shirt'], ['sac', 'Sac en toile'], ['tasse', 'Tasse'], ['gourde', 'Gourde'],
    ['carnet', 'Carnet et stylo'], ['pot', 'Pot à crayons'], ['plaque', 'Plaque de bureau'],
  ].map(([cle, nom]) => ({ cle: `mockups:${cle}`, nom: nom! })) },
  { nom: 'Papeterie', modeles: [
    ['visite', 'Cartes de visite'], ['entete', 'Papier à en-tête'], ['enveloppe', 'Enveloppe'], ['recu', 'Carnet de reçus'], ['commande', 'Bon de commande'],
    ['facture', 'Facture'], ['ordonnance:generale', 'Ordonnancier général A5'], ['registre:caisse', 'Registre de caisse'], ['badge', 'Badge'], ['cachet', 'Cachet'],
  ].map(([cle, nom]) => ({ cle: `papeterie:${cle}`, nom: nom! })) },
]

/** Une création à reprendre, telle que l'outil l'a laissée dans le navigateur. */
export interface CreationAReprendre {
  nom: string
  quantite: number
  creation: Creation
  logo_src: string | null // image du client, à envoyer à part
  logo_exemple: boolean // le logo d'exemple de l'outil est resté
  personnalisation: string | null
  brode: boolean
  fil: CouleurFil | null
  ecriture: Ecriture | null
  emplacement_logo: Emplacement | null
  en_tete: EnTete | null
  numero_debut: number | null
  taille: string | null
  couleur_hex: string | null
  trop_long: boolean
  sur_devis: string | null // pourquoi le prix du catalogue ne suffit pas
  image_perdue: boolean
}

type Objet = Record<string, unknown>
const objet = (v: unknown): Objet => (v && typeof v === 'object' && !Array.isArray(v) ? v as Objet : {})
const texte = (v: unknown, max = 200): string | null =>
  (typeof v === 'string' || typeof v === 'number' ? String(v) : '').replace(/\s+/g, ' ').trim().slice(0, max) || null

/** Le dessin sans ses images (elles s'envoient à part) ; dit si une autre que le logo est retirée. */
function sansImages(valeur: unknown, perdu: { image: boolean }): unknown {
  if (typeof valeur === 'string') {
    if (!valeur.includes('data:')) return valeur
    perdu.image = true
    return ''
  }
  if (Array.isArray(valeur)) return valeur.map(v => sansImages(v, perdu))
  if (valeur && typeof valeur === 'object') {
    return Object.fromEntries(Object.entries(valeur).map(([cle, v]) => [cle, sansImages(v, perdu)]))
  }
  return valeur
}

// --- Papeterie ------------------------------------------------------------------------------------

/** Documents dont l'article dépend du type choisi ; pour les autres, le document suffit. */
const PAR_TYPE = ['registre', 'ordonnance', 'affiche', 'etiquette']
/** Documents signés d'un prescripteur : les seuls qui gardent un numéro d'Ordre. */
const PRESCRIPTEUR = ['ordonnance', 'examens', 'certificat', 'reference', 'cachet']
/** Choix d'impression que l'atelier doit lire sans rouvrir le dessin. */
const REGLAGES_PAPIER = [['papier', 'Papier'], ['finition', 'Finition'], ['coins', 'Coins'], ['encre', 'Encre'], ['monture', 'Monture'], ['sens', 'Sens']] as const
const CLE_COMMANDES = 'papeterie-bibou-commandes-1'

export function creationsPapeterie(ref: string): CreationAReprendre[] {
  const garde = objet(JSON.parse(localStorage.getItem(CLE_COMMANDES) ?? '{}'))
  const liste = Array.isArray(garde.liste) ? garde.liste.map(objet) : []
  const logos = objet(garde.logos)
  return liste.filter(c => c.id === ref && c.nature === 'commande').map((c) => {
    const doc = texte(c.doc, 20) ?? ''
    const S = { ...objet(c.S), verifie: false } as Objet
    const D = objet(c.D)
    if (!PRESCRIPTEUR.includes(doc)) S.numeroOrdre = ''
    const type = PAR_TYPE.includes(doc) ? texte(D.type, 20) : null
    const perdu = { image: false }
    const etat = sansImages({ S, D }, perdu) as Objet
    const logo_src = texte(objet(logos[String(S.logo)]).src, 20_000_000)
    const titre = texte(D.titre, 80)
    const horsFormat = doc === 'ordonnance' && !!D.format && D.format !== 'a5'
    return {
      nom: titre ?? doc,
      quantite: Math.max(1, Math.round(Number(c.qte)) || 1),
      creation: {
        outil: 'papeterie',
        modele: type ? `papeterie:${doc}:${type}` : `papeterie:${doc}`,
        resume: [
          titre && `Titre : ${titre}`,
          texte(D.format) && `Format : ${texte(D.format)!.toUpperCase()}`,
          ...REGLAGES_PAPIER.map(([cle, libelle]) => texte(D[cle]) && `${libelle} : ${texte(D[cle])}`),
          texte(S.structure) && `Structure : ${texte(S.structure)}`,
          texte(S.sousTitre) && `Sous-titre : ${texte(S.sousTitre)}`,
          texte(S.prescripteur) && `Nom : ${[texte(S.prescripteur), texte(S.qualification)].filter(Boolean).join(', ')}`,
          [S.adresse, S.telephone, S.email].map(v => texte(v)).filter(Boolean).join(', '),
          `Modèle : ${texte(S.modele) ?? 'standard'}, couleurs ${[texte(S.c1), texte(S.c2)].filter(Boolean).join(' et ')}`,
          logo_src ? 'Logo : celui du client' : texte(S.logo) && `Logo : « ${texte(S.logo)} », fourni par l'outil`,
          perdu.image && 'Une image du dessin reste à demander au client',
        ].filter((l): l is string => !!l),
        etat,
      },
      logo_src,
      logo_exemple: !logo_src && S.logo === 'yasal',
      personnalisation: null,
      brode: false,
      fil: null,
      ecriture: null,
      emplacement_logo: null,
      en_tete: {
        structure: texte(S.structure, 160) ?? '',
        adresse: texte(S.adresse, 200),
        telephone: texte(S.telephone, 40),
        email: texte(S.email, 200),
        prescripteur: texte(S.prescripteur, 120),
        qualification: texte(S.qualification, 120),
        numero_ordre: texte(S.numeroOrdre, 40),
      },
      numero_debut: Number(c.debut) || null,
      taille: null,
      couleur_hex: null,
      trop_long: false,
      sur_devis: horsFormat ? 'Ce format n\'est pas celui du catalogue.' : null,
      image_perdue: perdu.image,
    }
  })
}

// --- Blouses et objets ----------------------------------------------------------------------------

export const CLE_TENUE = 'bibou-pont-tenue'
const OBJETS: Record<string, string> = {
  photo: 'Blouse', blouse: 'Blouse', tunique: 'Tunique', tshirt: 'T-shirt', sac: 'Sac en toile', tasse: 'Tasse',
  gourde: 'Gourde', carnet: 'Carnet et stylo', pot: 'Pot à crayons', plaque: 'Plaque de bureau',
}
const VETEMENTS = ['photo', 'blouse', 'tunique', 'tshirt']
const PLACES: Record<number, string> = { 1: 'devant', 2: 'dos', 3: 'manche' }

const rvb = (h: string) => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)) as [number, number, number]

/** Le fil du site le plus proche de la couleur dessinée : montré au client, qui peut le changer. */
export function filProche(hex: unknown): CouleurFil | null {
  if (typeof hex !== 'string' || !/^#[0-9a-f]{6}$/i.test(hex)) return null
  const vise = rvb(hex)
  const ecart = (h: string) => rvb(h).reduce((total, v, i) => total + (v - vise[i]!) ** 2, 0)
  return FILS.reduce((a, f) => (ecart(f.hex) < ecart(a.hex) ? f : a)).code
}
const BATONS = 'Archivo Narrow,Barlow,Bebas Neue,Comfortaa,Dosis,Exo 2,Fjalla One,Josefin Sans,Jost,Lato,Montserrat,Nunito,Open Sans,Oswald,Philosopher,Poppins,Questrial,Quicksand,Raleway,Roboto Condensed,Rubik,Ubuntu,Varela Round,Work Sans'.split(',')
const CLASSIQUES = 'Arvo,Bodoni Moda,Cinzel,Cormorant Garamond,Crimson Text,EB Garamond,Forum,Fraunces,Libre Baskerville,Lora,Marcellus,Merriweather,Playfair Display,Prata,Roboto Slab,Rokkitt,Zilla Slab'.split(',')
/** L'outil a 89 polices, l'atelier 3 écritures : la plus proche, que le client peut changer. */
export const ecritureProche = (police: string | null): Ecriture | null =>
  !police ? null : BATONS.includes(police) ? 'baton' : CLASSIQUES.includes(police) ? 'classique' : 'cursive'

const cm = (v: unknown) => (Number(v) > 0 ? (Math.round(Number(v) * 1000) / 10).toLocaleString('fr-FR') : null)

export function creationMockups(): CreationAReprendre | null {
  const brut = localStorage.getItem(CLE_TENUE)
  if (!brut) return null
  const t = objet(JSON.parse(brut))
  const etat = objet(t.etat)
  const produit = texte(etat.produit, 20) ?? ''
  const dessin = objet(objet(etat.P)[produit])
  const ecrit = (e: Objet) => texte(e.lien ? etat[String(e.lien)] : e.txt)
  // L'outil garde des textes vides, prêts à remplir : ils ne se fabriquent pas.
  const elements = (Array.isArray(dessin.el) ? dessin.el : []).map(objet).filter(e => e.type === 'logo' || ecrit(e))
  const vetement = VETEMENTS.includes(produit)
  const logo = objet(etat.logo)
  const lie = (nom: string) => elements.find(e => e.type === 'texte' && e.lien === nom)
  const nom = lie('nom'), metier = lie('metier')
  const n = nom ? texte((texte(etat.nom) ?? '').replace(/,/g, ' ')) ?? '' : ''
  const f = metier ? texte(etat.metier) ?? '' : ''
  const logos = elements.filter(e => e.type === 'logo')
  const ajoutes = elements.filter(e => e.type !== 'logo' && !e.lien) // le nom répété au dos n'est pas un texte de plus
  const numero = Number(etat.mod) || null
  const importees = (Array.isArray(etat.polices) ? etat.polices : []).map(p => texte(objet(p).nom))
  const couleurs = (Array.isArray(dessin.c) ? dessin.c : []).map(c => texte(c, 7)).filter((c): c is string => !!c)
  const guide = nom ?? metier
  const brode = produit !== 'tshirt' && vetement && (guide?.fin ?? 'broderie') === 'broderie'
  const police = texte(guide?.police)
  const decrire = (e: Objet) => {
    const quoi = e.type === 'logo' ? 'Logo' : `« ${ecrit(e)} »`
    const taille = cm(e._cw) && cm(e._ch) ? `${cm(e._cw)} × ${cm(e._ch)} cm` : null
    return [
      quoi, vetement && PLACES[Number(e.p)], texte(e.fin), e.type !== 'logo' && texte(e.police) && `écriture ${texte(e.police)}`,
      e.type !== 'logo' && texte(e.coul, 7), taille,
    ].filter(Boolean).join(', ')
  }
  const perdu = { image: false }
  const etatPropre = sansImages({
    ...etat,
    logo: { cle: texte(logo.cle, 40), propre: !!logo.src, net: !!logo.net },
    polices: importees.map(p => ({ nom: p })),
  }, perdu) as Objet
  return {
    nom: OBJETS[produit] ?? 'Votre création',
    quantite: Math.max(1, Math.round(Number(t.quantite)) || 1),
    creation: {
      outil: 'mockups',
      modele: produit === 'photo' && numero ? `mockups:photo:${numero}` : `mockups:${produit}`,
      resume: [
        `${OBJETS[produit] ?? produit}${produit === 'photo' ? numero ? `, modèle n° ${numero}` : ', modèle classique' : ''}`,
        produit === 'photo' && texte(etat.taille) && `Taille : ${texte(etat.taille)}`,
        couleurs.length > 0 && `Couleur${couleurs.length > 1 ? 's' : ''} : ${couleurs.join(', ')}`,
        ...elements.map(decrire),
        importees.length > 0 && `Écriture importée par le client : ${importees.join(', ')}`,
      ].filter((l): l is string => !!l),
      etat: etatPropre,
    },
    logo_src: logos.length ? texte((logo.net && logo.srcNet) || logo.src, 20_000_000) : null,
    logo_exemple: logos.length > 0 && !logo.src,
    personnalisation: n && f ? `${n}, ${f}` : n || f || null,
    brode,
    fil: brode ? filProche(guide?.coul) : null,
    ecriture: brode && !importees.includes(police) ? ecritureProche(police) : null,
    emplacement_logo: logos.length ? (Number(logos[0]!.p) === 2 ? 'dos' : Number(logos[0]!.p) === 3 ? 'manche' : 'poitrine') : null,
    en_tete: null,
    numero_debut: null,
    taille: produit === 'photo' ? texte(etat.taille, 20) : null,
    couleur_hex: couleurs[0]?.toLowerCase() ?? null,
    trop_long: brode && (n.length > SIGNES_PAR_LIGNE || f.length > SIGNES_PAR_LIGNE),
    sur_devis: logos.length > 1
      ? 'Votre dessin a plusieurs logos.'
      : ajoutes.length ? 'Votre dessin a un texte en plus du nom et de la fonction.' : null,
    image_perdue: perdu.image,
  }
}

/** La ligne du panier, une fois l'article trouvé et le logo envoyé. */
export type LigneDeCreation = LignePanier & { creation: Creation }
