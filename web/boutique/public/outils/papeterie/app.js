/* Interface : l'état (S : la structure et son style, D : les réglages de chaque document),
   les vues et les sorties. */
(() => {
const $ = i => document.getElementById(i), { esc, FAMILLES } = Moteur, L = Documents.liste, CLE = 'papeterie-bibou-1';
/* À régler au moment de l'intégration : numéro WhatsApp de l'équipe, chiffres seulement. */
/* prix : textes affichés au client, par exemple { creation: '25 000 FCFA' }. Vide : le prix est donné avant de commencer. */
const CONFIG = { whatsapp: '', prix: { texte: '', creation: '', redessin: '', reproduction: '', impression: '', livre: '' }, ...(window.PAPETERIE_CONFIG || {}) };
const vide = { afficherNom: true, filigrane: true, verifie: false, republique: false, tutelle: '', site: '', horaires: '', mentions: '', ville: 'Bamako', forme: 'large', activite: '', couleurs: [], origine: '', styleTexte: '' };
const FORMES = { rond: 'Rond', ovale: 'Ovale', carre: 'Carré', large: 'Large', haut: 'Haut' };
const DEMOS = { rond: ['Logo rond', '#0b6b57', '#e0a526'], ovale: ['Logo ovale', '#8a1c4a', '#e58a3c'], carre: ['Logo carré', '#123c7c', '#2fa7a0'], symbole: ['Y de YASAL', '#3bb273', '#d72638'], yasal: ['Logo large', '#3bb273', '#d72638'] };
const medecin = { prescripteur: 'Dr Prénom Nom', qualification: 'Médecin généraliste', numeroOrdre: '0000' };
const EXEMPLES = {
  yasal: { ...vide, ...medecin, structure: 'YASAL SANTE', sousTitre: 'Santé et bien-être', adresse: 'Bamako, Mali', telephone: '+223 00 00 00 00', email: 'contact@exemple.ml', c1: '#3bb273', c2: '#d72638', police: 'asap', modele: 'cercle', logo: 'yasal' },
  bibou: { ...vide, ...medecin, structure: 'Bibou', sousTitre: 'La boutique des soignants', adresse: 'Bamako, Mali', telephone: '+223 00 00 00 00', email: 'bonjour@exemple.ml', c1: '#1000d0', c2: '#f89800', police: 'playfair', modele: 'vague', afficherNom: false, logo: 'bibou' },
  clinique: { ...vide, ...medecin, structure: 'Clinique du Baobab', sousTitre: 'Médecine générale, maternité, laboratoire', adresse: 'Rue 000, Porte 00, Bamako', telephone: '+223 00 00 00 00', email: 'accueil@exemple.ml', horaires: 'Ouvert 24 h / 24', mentions: 'Autorisation n° 0000', c1: '#0b6b57', c2: '#e0a526', police: 'lato', modele: 'medaillon', logo: 'rond', forme: 'rond', activite: 'clinique' },
  cscom: { ...vide, ...medecin, structure: 'Centre de santé communautaire', sousTitre: 'CSCom, exemple', adresse: 'Commune, Bamako', telephone: '+223 00 00 00 00', email: '', tutelle: 'Ministère de la Santé\nDistrict sanitaire (exemple)', republique: true, c1: '#123c7c', c2: '#2fa7a0', police: 'playfair', modele: 'officiel', logo: 'carre', forme: 'carre', activite: 'cscom' },
};
const NOMS = { yasal: 'YASAL SANTE', bibou: 'BIBOU', clinique: 'Clinique privée', cscom: 'CSCom' };
const PALETTES = [['#3bb273', '#d72638'], ['#1000d0', '#f89800'], ['#0b5a6f', '#e2892b'], ['#1f4e8c', '#b8860b'], ['#7a1f4b', '#e39a9a'], ['#14532d', '#d4a017'], ['#312783', '#d72638'], ['#22262b', '#c8452f']];
const LOGOS_FIXES = { yasal: LOGOS.yasal, bibou: { src: LOGOS.bibou, w: 1564, h: 540 }, symbole: LOGOS.symbole, rond: LOGOS.rond, ovale: LOGOS.ovale, carre: LOGOS.carre };
const logoDe = v => typeof v === 'string' ? LOGOS_FIXES[v] || null : v && /^data:image\/(png|jpeg|webp);base64,[\w+/=]+$/.test(v.src) && v.w > 0 && v.h > 0 ? v : null;

let E = null, dl = null; // E : tout l'état enregistré
const neuf = () => ({ S: structuredClone(EXEMPLES.yasal), D: structuredClone(Documents.defauts), doc: 'ordonnance', vue: 'situation', ecran: 'accueil', nouveau: false, rempli: true, scene: 'ensemble', ex: 'yasal', choix: ['ordonnance'], commun: EXEMPLES.yasal.modele, mods: {}, choisi: true });
/* Reprend un état enregistré ou un fichier de projet, champ par champ et sans rien exécuter. */
function reprendre(x) {
  const n = neuf(); if (!x || typeof x !== 'object') return n; const s = x.S || {};
  for (const k of Object.keys(n.S)) if (k !== 'logo' && k !== 'couleurs' && typeof s[k] === typeof n.S[k]) n.S[k] = typeof s[k] === 'string' ? s[k].slice(0, 300) : s[k];
  for (const k of ['c1', 'c2']) if (!/^#[0-9a-f]{6}$/i.test(n.S[k])) n.S[k] = EXEMPLES.yasal[k];
  n.S.couleurs = Array.isArray(s.couleurs) ? s.couleurs.filter(c => /^#[0-9a-f]{6}$/i.test(c)).slice(0, 5) : []; if (!Sante.METIERS[n.S.activite]) n.S.activite = '';
  if (!FORMES[n.S.forme]) n.S.forme = 'large'; if (!Object.hasOwn(Modeles.liste, n.S.modele)) n.S.modele = 'cercle'; if (!FAMILLES[n.S.police]) n.S.police = 'asap'; n.S.logo = logoDe(s.logo) ? s.logo : null;
  for (const d of L) for (const o of d.opts) { const v = x.D?.[d.id]?.[o.id]; if (o.type === 'photo') { if (logoDe(v) && typeof v === 'object') n.D[d.id][o.id] = { src: v.src, w: +v.w || 1, h: +v.h || 1, pp: +v.pp || 0 }; } else if (typeof v === typeof o.def) n.D[d.id][o.id] = typeof v === 'string' ? v.slice(0, 3000) : v; else if (o.type === 'nombre' && v !== undefined) n.D[d.id][o.id] = +v || o.def; }
  if (Documents.par[x.doc]) n.doc = x.doc; n.choix = Array.isArray(x.choix) ? [...new Set(x.choix)].filter(d => Object.hasOwn(Documents.par, d)) : [n.doc]; n.choisi = x.choisi !== false;
  const lm = m => typeof m === 'string' && Object.hasOwn(Modeles.liste, m), bm = m => Modeles.liste[m].base || m; n.commun = bm(lm(x.commun) ? x.commun : n.S.modele); if (x.mods && typeof x.mods === 'object') for (const d of n.choix) if (Object.hasOwn(x.mods, d) && lm(x.mods[d])) n.mods[d] = d === 'visite' ? x.mods[d] : bm(x.mods[d]); if (!x.commun && Modeles.liste[n.S.modele].carte) n.mods.visite = n.S.modele; if (['situation', 'document', 'modeles', 'tout'].includes(x.vue)) n.vue = x.vue; if (['ensemble', 'seul'].includes(x.scene)) n.scene = x.scene; if (['accueil', 'logo', 'doc', 'modele', 'atelier', 'commandes'].includes(x.ecran)) n.ecran = x.ecran; n.nouveau = !!x.nouveau; if (Modeles.liste[n.S.modele].carte && n.doc !== 'visite') n.S.modele = Modeles.liste[n.S.modele].base; n.rempli = x.rempli !== false; n.ex = EXEMPLES[x.ex] ? x.ex : ''; return n;
}
/* Dans l'aperçu, le logo passe par une adresse blob: courte ; dans les fichiers, il est incorporé. */
let vuLogo = null, vuUrl = '';
const ATTENTE = { structure: 'Votre structure', adresse: 'Votre adresse', telephone: 'Votre téléphone', prescripteur: 'Nom du prescripteur', qualification: 'Qualification', numeroOrdre: '0000' };
function reglages(apercu) {
  const s = { ...E.S }; if (apercu && E.nouveau && E.doc === 'visite') { s.structure ||= Sante.METIERS[E.D.visite.metier]?.chez || ''; s.prescripteur ||= 'Votre nom'; } if (apercu && E.nouveau) for (const k in ATTENTE) if (!s[k]) s[k] = ATTENTE[k];
  const l = logoDe(E.S.logo); if (!l) return { ...s, logo: null }; if (!apercu) return { ...s, logo: l };
  if (vuLogo !== l.src) { if (vuUrl) { const a = vuUrl; setTimeout(() => URL.revokeObjectURL(a), 4000); } const [t, b] = l.src.split(','), o = Uint8Array.from(atob(b), c => c.charCodeAt(0)); vuUrl = URL.createObjectURL(new Blob([o], { type: t.slice(5).split(';')[0] })); vuLogo = l.src; }
  return { ...s, logo: { ...l, src: vuUrl } };
}

/* --- Vues --- */
const figure = (id, s, D, i) => { const ps = Feuilles.pages(s, id, D); return Feuilles.vue(ps[i ?? (Documents.par[id].pli ? 1 : 0)], 'feuille'); };
/* Carte de visite : le métier choisi classe les modèles et remplit les textes. */
const mods = () => Modeles.pour(E.doc, E.S.forme, E.doc === 'visite' ? E.D.visite.metier : E.S.activite), picto = k => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${Sante.PICTOS[k]}"/></svg>`;
/* Documents à plusieurs types : le type choisi remplace les textes proposés, pas ceux du client. */
const DEUX = ['stage', 'agenda', 'registre', 'cartesante', 'cadeau', 'fidelite', 'membre'], nType = d => d.types ? Object.keys(d.types).length : 0;
const types = () => { const d = Documents.par[E.doc]; return `<p class="aide" id="m-aide">${d.opts[0].nom} : ${nType(d)} au choix.</p><div class="puces metiers" role="group" aria-labelledby="m-aide">${Object.entries(d.types).map(([k, t]) => `<button type="button" class="b" data-j="${k}" aria-pressed="${k === E.D[E.doc].type}">${t.nom}</button>`).join('')}</div>`; };
function choisirType(k, avant = E.D[E.doc].type, id = E.doc) {
  const d = Documents.par[id], v = E.D[id], a = d.types[avant]?.set || {}, n = d.types[k]?.set; if (!n) return; if (id === 'registre') { v.colonnes = ''; v.titre = ''; }
  for (const c in n) if (v[c] === a[c] || !String(v[c]).trim()) v[c] = n[c]; v.type = k;
}
const viser = (i, j) => { const b = $(i).querySelector(`[data-j=${j}]`); b.focus({ preventScroll: true }); b.parentNode.scrollLeft = b.offsetLeft - b.parentNode.offsetLeft - 40; };
/* Activité : règle le métier de la carte et le type de chaque document conseillé, sans toucher
   aux types que le client a déjà changés. */
function choisirActivite(k) {
  const avant = E.S.activite; if (k === avant) return; const typ = a => Object.fromEntries(Conseils.docs(a).filter(d => d[1])), v = typ(avant), n = typ(k);
  for (const d of L) if (d.types) { const def = Documents.defauts[d.id].type, la = E.D[d.id].type; if (la === (v[d.id] || def) && (n[d.id] || def) !== la) choisirType(n[d.id] || def, la, d.id); }
  E.S.activite = k; if (k) choisirMetier(k);
}
const combis = () => Couleurs.combinaisons(E.S.couleurs, Sante.METIERS[E.S.activite]?.c);
const choisir = k => E.doc === 'visite' ? (choisirActivite(k), choisirMetier(k)) : choisirType(k);
const metiers = () => E.doc !== 'visite' ? (Documents.par[E.doc].types ? types() : '') : `<p class="aide" id="m-aide">Quel est votre métier ? Les textes se remplissent et les modèles suivent.</p><div class="puces metiers" role="group" aria-labelledby="m-aide">${Object.entries(Sante.METIERS).map(([k, m]) => `<button type="button" class="b" data-j="${k}" aria-pressed="${k === E.D.visite.metier}">${picto(m.ic)}${m.nom}</button>`).join('')}</div>`;
function choisirMetier(k) {
  const v = E.D.visite, avant = Sante.METIERS[v.metier], m = Sante.METIERS[k], libre = [...Object.values(Sante.METIERS).map(x => x.fct), ''];
  if (libre.includes(v.fonction)) v.fonction = m.fct; if (!v.services.trim() || v.services === avant?.services) v.services = m.services;
  if (!logoDe(E.S.logo) && avant && (E.nouveau || E.S.c1 === avant.c[0])) [E.S.c1, E.S.c2] = m.c; v.metier = k;
}
/* Plusieurs documents à la fois : E.commun est le modèle de toute la papeterie, E.mods les exceptions
   { document: modèle }. E.S.modele reste celui du document ouvert. */
const plusieurs = () => E.choix.length > 1, baseDe = m => Modeles.liste[m].carte ? Modeles.liste[m].base : m;
const modeleDe = id => id === 'visite' ? E.mods.visite || E.commun : baseDe(E.mods[id] || E.commun);
function poserModele(m) { const d = E.doc; if (m === E.commun) delete E.mods[d]; else if (plusieurs() || Modeles.liste[m].carte) E.mods[d] = m; else { E.commun = m; delete E.mods[d]; } E.S.modele = m; E.choisi = true; }
function poserPartout(m) { E.commun = baseDe(m); E.mods = Modeles.liste[m].carte ? { visite: m } : {}; E.S.modele = modeleDe(E.doc); E.choisi = true; }
let portee = 'tous'; // écran Modèle : 'tous' ou un document
/* Documents sans modèle général : le cachet a ses cadres, l'étiquette ses types. */
const propre = id => Documents.par[id].styles, commune = d => d !== 'visite' && !propre(d);
const nomModele = (id, m, D) => { const p = propre(id); return !p ? Modeles.liste[m].nom : p[D?.style] || Documents.par[id].types?.[D?.type]?.nom || 'Modèle unique'; };
const galPropre = S => { const id = E.doc, d = Documents.par[id], v = E.D[id], t = (a, k, on, D, n) => `<button type="button" data-${a}="${k}" aria-pressed="${on}"><i class="nature">${figure(id, S, D)}</i><span><b>${n}</b></span></button>`;
  return typeof d.styles === 'object' ? `${metiers()}<div class="galerie">${Object.entries(d.styles).map(([k, n]) => t('s', k, v.style === k, { ...v, style: k }, n)).join('')}</div>` : `<div class="galerie">${d.types ? Object.entries(d.types).map(([k, x]) => t('y', k, v.type === k, { ...v, ...x.set, type: k }, x.nom)).join('') : t('y', '', true, v, 'Modèle unique')}</div>`; };
const partout = () => E.ecran === 'modele' && plusieurs() && portee === 'tous';
const galModeles = S => propre(E.doc) && !partout() ? galPropre(S) : `${partout() ? '' : metiers()}<div class="galerie">${mods().map(({ id, conseille }) => { const m = Modeles.liste[id]; return `<button type="button" data-m="${id}" aria-pressed="${id === (partout() ? E.commun : E.S.modele)}"><i${E.doc === 'visite' || DEUX.includes(E.doc) ? ` class="faces${m.portrait ? ' cote' : ''}"` : ''}>${figure(E.doc, { ...S, modele: id }, E.D[E.doc], Documents.par[E.doc].pli ? 1 : 0)}${E.doc === 'visite' || DEUX.includes(E.doc) ? figure(E.doc, { ...S, modele: id }, E.D[E.doc], 1) : ''}</i><span><b>${m.nom}</b><small>${m.note}</small>${conseille ? `<br><span class="badge">${conseille === 'metier' ? E.doc === 'visite' ? 'Conseillé, votre métier' : 'Conseillé, votre activité' : `Conseillé, logo ${FORMES[E.S.forme].toLowerCase()}`}</span>` : ''}</span></button>`; }).join('')}</div>`;
const vignette = (q, S, dit) => `<button type="button" data-d="${q.id}" aria-pressed="${E.ecran === 'doc' ? E.choix.includes(q.id) : q.id === E.doc}"><i>${figure(q.id, { ...S, modele: modeleDe(q.id) }, E.D[q.id])}</i><span><b>${q.nom}</b><small>${dit || q.detail}${nType(q) ? `<br>${nType(q)} types` : ''}</small></span></button>`;
/* Les documents utiles à cette activité d'abord, chacun déjà réglé sur le bon type. */
const galDocs = S => {
  const c = Conseils.docs(E.S.activite).map(d => Documents.par[d[0]]), r = L.filter(q => !c.includes(q)), g = l => `<div class="galerie">${l}</div>`; const gr = l => [...new Set(l.map(q => q.groupe))].map(n => `<h3>${n}</h3>${g(l.filter(q => q.groupe === n).map(q => vignette(q, S)).join(''))}`).join(''); if (!c.length) return gr(L);
  return `<h3>Conseillés pour vous : ${Sante.METIERS[E.S.activite].nom.toLowerCase().replace('cscom, csréf', 'CSCom, CSRéf')}</h3>${E.ecran === 'doc' ? '<button type="button" class="b" data-tout>Prendre tous les documents conseillés</button>' : ''}${g(c.map(q => vignette(q, S, q.types && q.types[E.D[q.id].type]?.nom)).join(''))}${gr(r)}`;
};
const ECRANS = { accueil: 'accueil', logo: 'e-logo', doc: 'e-doc', modele: 'e-modele', atelier: 'atelier', commandes: 'commandes' };
const ETAPES = [['logo', 'Logo'], ['doc', 'Documents'], ['modele', 'Modèle'], ['atelier', 'Coordonnées et textes'], ['commande', 'Commande']];
function ecran(e, haut = true) {
  if ((e === 'modele' || e === 'atelier') && !E.choix.length) E.choix = [E.doc]; if ((e === 'modele' || e === 'atelier') && !E.choix.includes(E.doc)) poserDoc(E.choix[0]);
  E.ecran = e; for (const [k, i] of Object.entries(ECRANS)) $(i).hidden = k !== e;
  $('etapes').hidden = e === 'accueil' || e === 'commandes'; $('etapes').innerHTML = ETAPES.map(([k, n], i) => `<button type="button" data-e="${k}"${k === e ? ' aria-current="step"' : ''}>${i + 1}. ${n}</button>`).join('');
  if (e === 'atelier') { remplir(); if (E.vue === 'modeles' || E.vue === 'tout') E.vue = 'document'; barre(); } if (haut) scrollTo(0, 0); dessiner(); garder();
}
function dessiner() {
  if (E.ecran !== 'atelier') return dessinerEcran();
  const S = { ...reglages(true), exemple: E.rempli }, v = $('vue'), d = Documents.par[E.doc], nm = mods().length; $('v-modeles').textContent = propre(E.doc) ? 'Choix' : `${nm} modèles`;
  document.querySelectorAll('.vues button').forEach(b => b.setAttribute('aria-pressed', b.dataset.vue === E.vue));
  const gal = E.vue === 'modeles' || E.vue === 'tout', haut = v.scrollTop; v.classList.toggle('libre', gal || E.vue === 'situation');
  let info = `${d.nom}, ${d.detail}. Modèle ${nomModele(E.doc, E.S.modele, E.D[E.doc])}.`;
  if (E.vue === 'situation') { const sc = Scene.scene(E.scene, S, E.doc, E.D); v.innerHTML = `<svg class="mise" viewBox="0 0 ${sc.L} ${sc.H}" preserveAspectRatio="xMidYMid slice" role="img" aria-label="Documents posés sur un bureau">${sc.svg}</svg>`; info = 'Noms, textes manuscrits et cachets inventés pour l’exemple. Changez une couleur ou un modèle : la scène suit.'; }
  else if (E.vue === 'document') {
    const ps = Feuilles.pages(S, E.doc, E.D[E.doc]), r = v.getBoundingClientRect(), g = 22, petit = innerWidth <= 1000, W = Math.max(260, r.width - 16), H = petit ? 1e4 : Math.max(240, r.height - 40);
    const tl = ps.reduce((s, p) => s + p.L, 0), mh = Math.max(...ps.map(p => p.H)), ml = Math.max(...ps.map(p => p.L)), c = Math.min((W - g * (ps.length - 1)) / tl, H / mh), e = Math.min(W / ml, (H - g * (ps.length - 1)) / ps.reduce((s, p) => s + p.H, 0)), k = Math.min(Math.max(c, e), 6.2);
    v.classList.toggle('libre', petit); v.innerHTML = `<div class="pages">${ps.map(p => Feuilles.vue(p, 'feuille').replace('<svg ', `<svg style="width:${(p.L * k).toFixed(0)}px" `)).join('')}</div>`;
    const ct = Documents.controle(E.doc, E.D[E.doc]); if (ct && !E.S.verifie) info += ` La mention SPÉCIMEN disparaît quand l’équipe a vérifié ${ct === 'ordre' ? 'le numéro d’Ordre' : 'l’établissement'}.`;
  } else if (E.vue === 'modeles') v.innerHTML = galModeles(S);
  else v.innerHTML = galDocs(S);
  v.scrollTop = gal ? haut : 0; $('info').textContent = info;
}
function dessinerEcran() {
  const S = { ...reglages(true), exemple: false, verifie: true };
  if (E.ecran === 'accueil') { const sc = Scene.scene('ensemble', { ...EXEMPLES.yasal, logo: LOGOS.yasal }, 'ordonnance', Documents.defauts); $('accueil-scene').innerHTML = `<svg class="mise" viewBox="0 0 ${sc.L} ${sc.H}" preserveAspectRatio="xMidYMid slice" role="img" aria-label="Papeterie de YASAL SANTE posée sur un bureau">${sc.svg}</svg>`; }
  else if (E.ecran === 'logo') {
    if (document.activeElement !== $('structure2')) $('structure2').value = E.S.structure; $('montre').innerHTML = S.logo ? `<img src="${S.logo.src}" alt="Votre logo">` : 'Votre logo s’affichera ici.';
    $('formes').innerHTML = Object.entries(FORMES).map(([k, n]) => `<button type="button" class="b" data-f="${k}" aria-pressed="${!!S.logo && k === E.S.forme}"${S.logo ? '' : ' disabled'}>${n}</button>`).join('');
    $('teintes').innerHTML = S.logo ? E.S.couleurs.map(c => `<span class="teinte"><i style="background:${c}"></i>${c.toUpperCase()}</span>`).join('') : ''; $('teintes-info').textContent = S.logo && E.S.couleurs.length ? `${E.S.couleurs.length > 1 ? `${E.S.couleurs.length} couleurs trouvées` : 'Une couleur trouvée'} dans le logo.${Couleurs.claire(E.S.c1) ? ' La couleur principale est claire : les textes sont foncés pour rester lisibles.' : ''}` : ''; $('v-doc').textContent = S.logo ? 'Choisir mes documents' : 'Continuer sans logo'; dessinerFond(); dessinerTextes(); dessinerConseils();
  } else if (E.ecran === 'doc') { $('g-doc').innerHTML = galDocs(S); suiteDocs(); }
  else if (E.ecran === 'modele') { dessinerPortee(S); S.modele = E.S.modele; const d = Documents.par[E.doc], n = mods(); $('t-modele').textContent = partout() ? 'Un modèle pour toute votre papeterie' : propre(E.doc) ? `${d.nom} : votre choix` : `${d.nom} : ${n.length} modèles${nType(d) ? `, ${nType(d)} types` : ''}`; $('i-modele').textContent = S.logo ? `Les modèles conseillés pour un logo ${FORMES[E.S.forme].toLowerCase()} sont en premier. Vous pourrez encore changer d’avis.` : 'Sans logo, vos initiales servent de monogramme. Vous pourrez encore changer d’avis.'; $('g-modele').innerHTML = galModeles(S); }
  else if (E.ecran === 'commandes') dessinerCommandes();
}
/* Activité devinée d'après le nom, et combinaisons montrées sur de vrais documents. */
function dessinerConseils() {
  const k = E.S.activite, m = Sante.METIERS[k]; $('metier-info').textContent = m ? (devine ? `D’après le nom : ${m.nom.toLowerCase().replace('cscom, csréf', 'CSCom, CSRéf')}. Corrigez si besoin.` : '') : 'Choisissez-la : l’outil vous conseille les bons documents et les bons modèles.';
  $('g-metier').innerHTML = Object.entries(Sante.METIERS).map(([i, x]) => `<button type="button" class="b" data-j="${i}" aria-pressed="${i === k}">${picto(x.ic)}${x.nom}</button>`).join(''); const on = $('g-metier').querySelector('[aria-pressed=true]'); if (on) $('g-metier').scrollLeft = on.offsetLeft - $('g-metier').offsetLeft - 40;
  const l = logoDe(E.S.logo) ? combis() : []; $('b-combi').hidden = !l.length; if (!l.length) return;
  const S = { ...reglages(true), exemple: false, verifie: true }, d = Conseils.docs(k).map(x => x[0]).find(x => !['visite', 'registre', 'suivi', 'vaccination'].includes(x)) || 'ordonnance', md = Modeles.pour(d, S.forme, k)[0].id, mv = Modeles.pour('visite', S.forme, k)[0].id;
  $('combis').innerHTML = l.map(([n, a, b], i) => { const s = { ...S, c1: a, c2: b }; return `<button type="button" data-c="${i}" aria-pressed="${a === E.S.c1 && b === E.S.c2}"><i>${figure(d, { ...s, modele: md }, E.D[d])}${figure('visite', { ...s, modele: mv }, E.D.visite, 0)}</i><span class="pastilles"><u style="background:${a}"></u><u style="background:${b}"></u></span><b>${n}</b></button>`; }).join('');
}
const enPhrase = l => l.length > 3 ? `${l.slice(0, 3).join(', ')} et ${l.length - 3} autre${l.length > 4 ? 's' : ''}` : l.join(', ');
function suiteDocs() {
  const n = E.choix.length; for (const b of $('g-doc').querySelectorAll('[data-d]')) b.setAttribute('aria-pressed', E.choix.includes(b.dataset.d));
  $('s-doc').firstElementChild.innerHTML = n ? `<b>${n} document${n > 1 ? 's' : ''} choisi${n > 1 ? 's' : ''}</b> ${enPhrase(E.choix.map(d => Documents.par[d].nom))}` : 'Touchez tous les documents qu’il vous faut.'; $('v-modele').disabled = !n; $('v-modele').textContent = n > 1 ? 'Choisir les modèles' : 'Choisir le modèle';
}
/* Toute la papeterie en petit : on règle le modèle commun, ou celui d'un seul document. */
function dessinerPortee(S) {
  const on = plusieurs(); $('portee').hidden = $('s-modele').hidden = !on; if (!on) { portee = 'tous'; return; } if (portee !== 'tous' && !E.choix.includes(portee)) portee = 'tous'; poserDoc(portee === 'tous' ? E.choix.find(commune) || E.choix[0] : portee);
  $('portee').innerHTML = `<button type="button" data-t="tous" aria-pressed="${portee === 'tous'}"><b>Tous</b><small>${E.choix.length} documents assortis</small></button>` + E.choix.map(d => `<button type="button" data-t="${d}" aria-pressed="${portee === d}"><i>${figure(d, { ...S, modele: modeleDe(d) }, E.D[d], Documents.par[d].pli ? 1 : 0)}</i><b>${Documents.par[d].nom}</b><small>${nomModele(d, modeleDe(d), E.D[d])}${E.mods[d] ? ', à part' : ''}</small></button>`).join('');
  $('s-modele').firstElementChild.innerHTML = portee === 'tous' ? 'Le modèle s’applique à tous. Touchez un document plus haut pour lui en donner un autre.' : E.mods[portee] ? '<button type="button" class="lien" data-commun>Reprendre le modèle commun</button>' : `Ce choix ne change que ce document : ${Documents.par[portee].nom.toLowerCase()}.`;
}
function mesDocs() {
  $('mes-docs').hidden = !plusieurs(); $('l-modele').hidden = !!propre(E.doc); $('m-partout').hidden = !plusieurs() || !!propre(E.doc) || !!Modeles.liste[E.S.modele].carte; if (!plusieurs()) return; $('m-partout').disabled = !Object.keys(E.mods).length && E.S.modele === E.commun;
  $('mes-docs').innerHTML = E.choix.map(d => `<button type="button" class="b" data-d="${d}" aria-pressed="${d === E.doc}">${Documents.par[d].nom}</button>`).join('') + '<button type="button" class="b" data-plus>Ajouter ou retirer</button>';
}
function barre() {
  mesDocs();
  const c = `<label class="case"><input type="checkbox" id="rempli"${E.rempli ? ' checked' : ''}> Montrer un exemple rempli</label>`;
  $('barre').innerHTML = E.vue === 'situation' ? `<label class="case"><input type="radio" name="scene" id="sc-ensemble" value="ensemble"${E.scene === 'ensemble' ? ' checked' : ''}> Toute la papeterie</label><label class="case"><input type="radio" name="scene" id="sc-seul" value="seul"${E.scene === 'seul' ? ' checked' : ''}> ${esc(Documents.par[E.doc].nom)}</label><button type="button" class="b" id="b-image">Télécharger l’image</button>` : c;
  if ($('b-image')) $('b-image').hidden = !peutSauver();
}
let att = 0; const bientot = () => { clearTimeout(att); att = setTimeout(() => { dessiner(); garder(); }, 90); };
function garder() { try { localStorage.setItem(CLE, JSON.stringify(E)); } catch { /* espace plein ou refusé : l'outil marche sans */ } }

/* --- Formulaire --- */
const CHAMPS = ['forme', 'c1', 'c2', 'police', 'afficherNom', 'filigrane', 'structure', 'sousTitre', 'adresse', 'telephone', 'email', 'site', 'horaires', 'mentions', 'tutelle', 'republique', 'prescripteur', 'qualification', 'numeroOrdre', 'verifie', 'modele'];
const palettes = () => [...combis().map(c => c.slice(1)), ...PALETTES];
function remplir() {
  const nc = combis().length; $('palettes').innerHTML = (nc ? '<span class="aide large">Tirées de votre logo</span>' : '') + palettes().map(([a, b], i) => `${nc && i === nc ? '<span class="aide large">Autres</span>' : ''}<button type="button" class="pal" data-p="${i}" title="${i < nc ? combis()[i][0] : `Palette ${i - nc + 1}`}" aria-label="${i < nc ? combis()[i][0] : `Palette ${i - nc + 1}`}" style="background:linear-gradient(120deg,${a} 60%,${b} 60%)"></button>`).join('');
  for (const k of CHAMPS) { const e = $(k); if (e.type === 'checkbox') e.checked = !!E.S[k]; else e.value = E.S[k] ?? ''; }
  $('modele').innerHTML = mods().map(({ id, conseille }) => `<option value="${id}">${Modeles.liste[id].nom}${conseille ? ' (conseillé)' : ''}</option>`).join(''); $('modele').value = E.S.modele;
  $('doc').value = E.doc; document.querySelectorAll('#exemples button').forEach(b => b.setAttribute('aria-pressed', b.dataset.ex === E.ex)); $('logo-info').textContent = logoDe(E.S.logo) ? '' : 'Sans logo, un monogramme est dessiné avec vos initiales.'; { const l = logoDe(E.S.logo); $('logo-deja').hidden = !l; $('l-logo').hidden = !!l; if (l) $('logo-vu').src = l.src; } options(); barre();
}
function options() {
  const d = Documents.par[E.doc], v = E.D[E.doc];
  $('opts').innerHTML = d.opts.map(o => { const i = 'o-' + d.id + '-' + o.id, a = o.aide ? `<span class="aide">${esc(o.aide)}</span>` : '';
    if (o.type === 'photo') return champPhoto(o, i);
    if (o.type === 'case') return `<label class="case large"><input type="checkbox" id="${i}" data-o="${o.id}"${v[o.id] ? ' checked' : ''}> ${esc(o.nom)}</label>`;
    if (o.type === 'long') return `<label class="champ large">${esc(o.nom)}<textarea id="${i}" data-o="${o.id}" rows="${o.rang || 6}">${esc(o.id === 'colonnes' && !v.colonnes ? d.REGISTRES[v.type][1] : v[o.id])}</textarea>${a}</label>`;
    if (o.type === 'choix') return `<label class="champ large">${esc(o.nom)}<select id="${i}" data-o="${o.id}">${o.choix.map(([k, n]) => `<option value="${k}"${v[o.id] === k ? ' selected' : ''}>${esc(n)}</option>`).join('')}</select>${a}</label>`;
    return `<label class="champ${o.type === 'nombre' ? '' : ' large'}">${esc(o.nom)}<input id="${i}" data-o="${o.id}"${o.type === 'nombre' ? ' type="number" min="1"' : ''} value="${esc(v[o.id])}">${a}</label>`; }).join('') || '<p class="large aide">Ce document reprend simplement votre en-tête.</p>';
}
/* --- Photo d'identité ---
   L'image est recadrée au format du cadre, à 700 dpi au plus. L'originale reste en mémoire le temps
   de la visite, pour changer le cadrage. pp : points par pouce réels une fois imprimée. */
let brute = null;
const cadreDe = o => typeof o.cadre === 'function' ? o.cadre(E.D[E.doc]) : o.cadre, pixels = (o, dpi) => cadreDe(o).map(mm => Math.ceil(mm / 25.4 * dpi / 10) * 10), nettete = v => v.pp >= 295 ? ['ok', 'Photo nette à l’impression.'] : v.pp >= 195 ? ['moyen', 'Qualité correcte. Une photo plus grande serait plus nette.'] : ['flou', `Photo trop petite : elle sera floue une fois imprimée. Choisissez-en une plus grande${brute?.z > 100 ? ', ou réduisez le zoom' : ''}.`];
function champPhoto(o, i) {
  if (o.si && !E.D[E.doc][o.si]) return ''; if (E.D[E.doc][o.id] && brute?.rendu === E.D[E.doc][o.id].src && brute.forme !== cadreDe(o).join()) cadrer(); const v = E.D[E.doc][o.id], [w, h] = pixels(o, 300), [W, H] = pixels(o, 600), n = v && nettete(v), r = v && brute?.rendu === v.src, g = (k, t, min, max) => `<label class="champ large">${t}<input type="range" id="${i}-${k}" data-ph="${k}" min="${min}" max="${max}" step="1" value="${brute[k]}"></label>`;
  return `<fieldset class="large photo"><legend>${esc(o.nom)}</legend>${v ? `<div class="deja"><img id="${i}-vue" src="${v.src}" alt="Photo choisie"><div><p class="nettete ${n[0]}" id="${i}-n" role="status">${n[1]}</p><button type="button" class="b" data-photo="choisir">Changer de photo</button><button type="button" class="b" data-photo="retirer">Retirer</button></div></div>${r ? g('z', 'Zoom', 100, 300) + g('x', 'Déplacer de gauche à droite', 0, 100) + g('y', 'Déplacer de haut en bas', 0, 100) : '<p class="aide">Pour changer le cadrage, choisissez de nouveau la photo.</p>'}` : `<button type="button" class="b fort" data-photo="choisir">Choisir la photo</button>`}
    <input type="file" id="${i}" data-photo-fichier hidden accept="image/png,image/jpeg,image/webp"><p class="etat" id="${i}-e" role="status"></p>
    <ul class="aide"><li>JPG, PNG ou WebP, comme une photo d’identité.</li><li>Au moins ${w} × ${h} pixels. Idéal : ${W} × ${H} pixels ou plus.</li><li>Taille imprimée : ${cadreDe(o).join(' × ')} mm.</li><li>Visage de face, bien éclairé, sur fond clair et uni. L’outil recadre la photo tout seul.</li><li>L’outil vous dit tout de suite si la photo est assez nette pour l’impression.</li></ul>${v ? '' : '<p class="aide">Sans photo, le cadre reste vide et vous pourrez en coller une.</p>'}</fieldset>`;
}
const optPhoto = () => Documents.par[E.doc].opts.find(o => o.type === 'photo');
/* Sans marge dans ce sens, la photo ne peut pas bouger : un léger zoom en crée une. */
function aisance(k) {
  const b = brute, C = cadreDe(optPhoto()), q = C[0] / C[1], w = Math.min(b.w, b.h * q), plein = k === 'x' ? w / b.w : w / q / b.h, z = Math.min(300, Math.ceil(plein * 100 / .78)); if (b.z < z) { b.z = z; const e = $(`o-${E.doc}-${optPhoto().id}-z`); if (e) e.value = z; }
}
/* Glisser la photo au doigt ou à la souris. */
$('opts').addEventListener('pointerdown', e => {
  const im = e.target.closest('.deja img'), o = im && optPhoto(); if (!o || !brute || brute.rendu !== E.D[E.doc][o.id]?.src) return; e.preventDefault(); im.setPointerCapture(e.pointerId); const b = brute, d = { x: e.clientX, y: e.clientY, bx: b.x, by: b.y }, i = `o-${E.doc}-${o.id}`; let vu = '';
  const bouge = v => { const dx = v.clientX - d.x, dy = v.clientY - d.y; for (const [k, t, a] of [['x', dx, d.bx], ['y', dy, d.by]]) { if (Math.abs(t) < 4) continue; if (!vu.includes(k)) { vu += k; aisance(k); } const C = cadreDe(o), q = C[0] / C[1], w = Math.min(b.w, b.h * q) * 100 / b.z, r = im.getBoundingClientRect(), reste = k === 'x' ? b.w - w : b.h - w / q, ech = w / r.width; b[k] = Math.max(0, Math.min(100, a - t * ech / Math.max(1, reste) * 100)); $(`${i}-${k}`).value = b[k]; } const v2 = cadrer(), n = nettete(v2); im.src = v2.src; $(i + '-n').className = `nettete ${n[0]}`; $(i + '-n').textContent = n[1]; bientot(); };
  const fin = () => { im.removeEventListener('pointermove', bouge); im.removeEventListener('pointerup', fin); im.removeEventListener('pointercancel', fin); }; im.addEventListener('pointermove', bouge); im.addEventListener('pointerup', fin); im.addEventListener('pointercancel', fin);
});
function cadrer() {
  const o = optPhoto(), b = brute, C = cadreDe(o), q = C[0] / C[1]; b.forme = C.join(); const k = 100 / b.z, w = Math.min(b.w, b.h * q) * k, h = w / q, W = Math.round(Math.min(w, C[0] / 25.4 * 700)), c = document.createElement('canvas'); c.width = W; c.height = Math.round(W / q); const x = c.getContext('2d'); x.imageSmoothingQuality = 'high'; x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height); x.drawImage(b.im, (b.w - w) * b.x / 100, (b.h - h) * b.y / 100, w, h, 0, 0, c.width, c.height);
  b.rendu = c.toDataURL('image/jpeg', .9); return E.D[E.doc][o.id] = { src: b.rendu, w: c.width, h: c.height, pp: Math.round(w / b.reduit / (C[0] / 25.4)) };
}
$('opts').addEventListener('click', e => { const a = e.target.closest('[data-photo]')?.dataset.photo; if (!a) return; const o = optPhoto(), i = `o-${E.doc}-${o.id}`; if (a === 'choisir') return $(i).click(); E.D[E.doc][o.id] = null; brute = null; options(); bientot(); $('opts').querySelector('[data-photo]').focus(); });
$('opts').addEventListener('change', async e => {
  if (!('photoFichier' in e.target.dataset)) return; const fi = e.target.files[0], id = E.doc, i = `o-${id}-${optPhoto().id}`; if (!fi) return; $(i + '-e').textContent = 'Préparation de la photo…';
  try {
    const u = URL.createObjectURL(fi), im = new Image(); im.src = u; await im.decode(); const k = Math.min(1, 2400 / Math.max(im.naturalWidth, im.naturalHeight)), c = document.createElement('canvas'); c.width = Math.round(im.naturalWidth * k); c.height = Math.round(im.naturalHeight * k); c.getContext('2d').drawImage(im, 0, 0, c.width, c.height); URL.revokeObjectURL(u); if (E.doc !== id) return;
    brute = { im: c, w: c.width, h: c.height, reduit: k, z: 100, x: 50, y: 30 }; cadrer(); options(); bientot(); $('opts').querySelector('[data-photo]').focus({ preventScroll: true });
  } catch { if ($(i + '-e')) $(i + '-e').textContent = 'Cette photo ne s’ouvre pas. Enregistrez-la en JPG ou en PNG, puis réessayez.'; }
});
$('opts').addEventListener('input', e => { const k = e.target.dataset.ph; if (!k || !brute) return; brute[k] = +e.target.value; if (k !== 'z') aisance(k); const v = cadrer(), i = `o-${E.doc}-${optPhoto().id}`, n = nettete(v); $(i + '-vue').src = v.src; $(i + '-n').className = `nettete ${n[0]}`; $(i + '-n').textContent = n[1]; bientot(); });
$('logo-autre').onclick = () => $('logo').click();
$('opts').addEventListener('input', e => { const k = e.target.dataset.o; if (!k) return; const v = E.D[E.doc], avant = v[k]; v[k] = e.target.type === 'checkbox' ? e.target.checked : e.target.type === 'number' ? +e.target.value : e.target.value; if (k === 'metier') { v.metier = avant; choisir(e.target.value); remplir(); } if (k === 'type') { choisirType(e.target.value, avant); options(); } if (k === 'style' || k === 'avecphoto') options(); bientot(); });
$('panneau').addEventListener('input', e => { const k = e.target.id; if (!CHAMPS.includes(k)) return; if (k === 'modele') { poserModele(e.target.value); mesDocs(); } else E.S[k] = e.target.type === 'checkbox' ? e.target.checked : e.target.value; if (k === 'forme') remplir(); bientot(); });
$('panneau').addEventListener('submit', e => e.preventDefault());
$('doc').addEventListener('change', e => choisirDoc(e.target.value));
function poserDoc(id) { E.doc = id; E.S.modele = modeleDe(id); }
/* Dans l'atelier, ouvrir un autre document l'ajoute à la liste ; s'il n'y en avait qu'un, il le remplace. */
function ouvrirDoc(id) { if (!E.choix.includes(id)) E.choix = plusieurs() ? [...E.choix, id] : [id]; poserDoc(id); }
$('mes-docs').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; if ('plus' in b.dataset) return ecran('doc'); choisirDoc(b.dataset.d); dessiner(); $('mes-docs').querySelector(`[data-d="${b.dataset.d}"]`).focus({ preventScroll: true }); });
$('m-partout').onclick = () => { poserPartout(E.S.modele); remplir(); dessiner(); garder(); };
function choisirDoc(id) { ouvrirDoc(id); if (E.vue === 'situation') E.scene = 'seul'; remplir(); bientot(); }
function aller(v) { E.vue = v; barre(); dessiner(); garder(); }
document.querySelector('.vues').addEventListener('click', e => { const b = e.target.closest('button'); if (b) aller(b.dataset.vue); });
$('vue').addEventListener('click', e => { const j = e.target.closest('[data-j]')?.dataset.j; if (j) { choisir(j); remplir(); dessiner(); garder(); return viser('vue', j); } const b = e.target.closest('.galerie button'); if (!b) return; if (b.dataset.s) { E.D[E.doc].style = b.dataset.s; options(); } else if ('y' in b.dataset) { if (b.dataset.y) choisirType(b.dataset.y); options(); } else if (b.dataset.m) { poserModele(b.dataset.m); $('modele').value = b.dataset.m; } else { ouvrirDoc(b.dataset.d); remplir(); } aller('document'); $('vue').focus({ preventScroll: true }); });
$('barre').addEventListener('change', e => { if (e.target.id === 'rempli') E.rempli = e.target.checked; else E.scene = e.target.value; dessiner(); garder(); });
$('exemples').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; E.S = structuredClone(EXEMPLES[b.dataset.ex]); E.ex = b.dataset.ex; E.nouveau = false; poserPartout(E.S.modele); remplir(); dessiner(); garder(); });
$('palettes').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return;[E.S.c1, E.S.c2] = palettes()[b.dataset.p]; $('c1').value = E.S.c1; $('c2').value = E.S.c2; refaireTexte(); bientot(); });

/* --- Logo du client : marges vides retirées, taille réduite, couleurs proposées --- */
/* Forme : encre hors de l'ellipse inscrite, puis contour présent tout autour (36 secteurs). */
function formeDe(x, w, h) {
  const k = Math.min(1, 160 / Math.max(w, h)), W = Math.max(8, Math.round(w * k)), H = Math.max(8, Math.round(h * k)), c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d'); g.drawImage(x, 0, 0, W, H); const a = g.getImageData(0, 0, W, H).data;
  let dehors = 0, tot = 0; const sec = new Set(); for (let y = 0; y < H; y++) for (let q = 0; q < W; q++) { const i = (y * W + q) * 4, encre = a[i + 3] > 60 && !(a[i] > 244 && a[i + 1] > 244 && a[i + 2] > 244), u = (q + .5) / W * 2 - 1, v = (y + .5) / H * 2 - 1, d = Math.hypot(u, v); if (d > 1.05) { tot++; if (encre) dehors++; } else if (encre && d > .84) sec.add(Math.floor((Math.atan2(v, u) + Math.PI) / Math.PI * 17.99)); }
  const q = w / h; if (dehors / Math.max(1, tot) < .08 && sec.size >= 29) { if (q > .88 && q < 1.14) return 'rond'; if (q > .55 && q < 1.85) return 'ovale'; } return q > 1.45 ? 'large' : q < .7 ? 'haut' : 'carre';
}
$('logo').addEventListener('change', e => { charger(e.target.files[0], 'logo-info'); e.target.value = ''; });
$('logo2').addEventListener('change', e => { charger(e.target.files[0], 'logo2-info'); e.target.value = ''; });
/* L'image d'origine reste en mémoire le temps de la visite : on peut reprendre le détourage à tout moment. */
let source = null;
const DITS = { enleve: 'Le fond a été enlevé.', utile: 'Le fond est gardé : ce logo est clair, il disparaîtrait sur du papier blanc.', complexe: 'Le fond est trop chargé pour s’enlever tout seul. Touchez-le sur l’image pour l’effacer, ou envoyez une photo bien à plat, sur fond uni.', deja: '', garde: 'Le fond est gardé.' };
async function charger(fi, ou) {
  if (!fi) return; const dit = t => { $(ou).textContent = t; };
  try {
    dit('Préparation du logo…'); const u = URL.createObjectURL(fi), im = new Image(), svg = fi.type.includes('svg'); await new Promise((r, j) => { im.onload = r; im.onerror = j; im.src = u; });
    let w = im.naturalWidth || 1200, h = im.naturalHeight || 600; const k = (svg ? 1800 : Math.min(1800, Math.max(w, h))) / Math.max(w, h); w = Math.round(w * k); h = Math.round(h * k);
    const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(im, 0, 0, w, h); URL.revokeObjectURL(u); await new Promise(r => setTimeout(r, 30));
    const avant = source; source = { px: x.getImageData(0, 0, w, h).data, w, h, ou, petite: !svg && Math.max(im.naturalWidth, im.naturalHeight) < 500, o: { enlever: undefined, force: 'normale', trous: true, points: [] } };
    if (!poserLogo(true)) source = avant;
  } catch { dit('Ce fichier ne s’ouvre pas. Essayez un PNG, un JPG ou un SVG.'); }
}
/* Détoure, recadre et pose le logo. nouveau : reprend aussi ses couleurs et sa forme. */
function poserLogo(nouveau) {
  const { w, h, ou, o } = source, dit = t => { $(ou).textContent = t; }, f = Fond.detourer(source.px, w, h, o), r = Couleurs.analyser(f.px, w, h, f.etat === 'garde');
  if (!r) { dit(o.points.length ? 'Il ne resterait plus rien du logo : retouche annulée.' : 'Ce logo est tout blanc : il ne se verrait pas sur le papier. Envoyez la version en couleur.'); return false; }
  const c = document.createElement('canvas'); c.width = w; c.height = h; c.getContext('2d').putImageData(new ImageData(f.px, w, h), 0, 0); const [x0, y0, lw, lh] = r.boite, q = document.createElement('canvas'); q.width = lw; q.height = lh; q.getContext('2d').drawImage(c, -x0, -y0);
  if (E.S.origine === 'texte') E.S.afficherNom = true; E.S.origine = 'fourni'; E.S.styleTexte = ''; source.etat = f.etat; source.boite = r.boite; const memes = E.S.couleurs.join() === r.couleurs.join();
  E.S.logo = { src: source.rendu = q.toDataURL('image/png'), w: lw, h: lh }; E.S.forme = formeDe(q, lw, lh); E.ex = ''; if (nouveau || !memes) { E.S.couleurs = r.couleurs; [, E.S.c1, E.S.c2] = combis()[0]; }
  remplir(); dit([`Logo ${FORMES[E.S.forme].toLowerCase()}.`, DITS[f.etat], r.perdu ? 'Ses lettres blanches ne se verraient pas sur du papier blanc : seule la partie en couleur est gardée. Envoyez la version en couleur si vous l’avez.' : 'Ses couleurs sont reprises dans tous les modèles.', source.petite ? 'Attention : cette image est petite, elle risque d’être floue une fois imprimée.' : ''].filter(Boolean).join(' ')); dessiner(); garder(); return true;
}
function dessinerFond() {
  const s = E.S.logo && E.S.logo.src === source?.rendu ? source : null, on = !!s && (s.etat === 'enleve' || s.etat === 'deja'); $('b-fond').hidden = !s || (s.etat === 'deja' && !s.o.points.length); $('montre').classList.toggle('damier', !!s && on); $('montre').classList.toggle('viser', !!s && s.etat !== 'garde' && s.etat !== 'utile'); if (!s) return;
  for (const b of $('b-fond').querySelectorAll('[data-f]')) b.setAttribute('aria-pressed', (b.dataset.f === 'oui') === on); for (const b of $('b-fond').querySelectorAll('[data-force]')) b.setAttribute('aria-pressed', b.dataset.force === s.o.force); $('f-trous').checked = s.o.trous; $('f-annuler').hidden = !s.o.points.length; $('f-regler').hidden = !on && s.etat !== 'complexe';
}
const retoucher = m => { if (!source) return; const o = source.o; source.o = { ...o, ...m }; if (!poserLogo(false)) source.o = o; };
$('b-fond').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; if (b.dataset.f) retoucher({ enlever: b.dataset.f === 'oui', points: [] }); else if (b.dataset.force) retoucher({ force: b.dataset.force }); else retoucher({ points: source.o.points.slice(0, -1) }); });
$('f-trous').addEventListener('change', e => retoucher({ trous: e.target.checked }));
$('montre').addEventListener('click', e => { if (!source || e.target.tagName !== 'IMG' || !$('montre').classList.contains('viser') || source.o.points.length > 19) return; const r = e.target.getBoundingClientRect(), [x0, y0, lw, lh] = source.boite, k = Math.min(r.width / lw, r.height / lh), x = (e.clientX - r.left - (r.width - lw * k) / 2) / k, y = (e.clientY - r.top - (r.height - lh * k) / 2) / k; if (x < 0 || y < 0 || x > lw || y > lh) return; retoucher({ points: [...source.o.points, [x0 + x, y0 + y]] }); });

/* --- Compte ---
   Créer et voir est gratuit et sans compte. La connexion est demandée au moment de prendre le
   document : télécharger, imprimer ou partager. L'action demandée reprend juste après.
   Dans la boutique, ce dialogue devient la connexion du service comptes (voir LISEZMOI.md). */
const CLE_I = 'papeterie-bibou-compte-1'; let compte = null, apres = null;
try { const x = JSON.parse(localStorage.getItem(CLE_I)); if (x && typeof x.nom === 'string' && typeof x.tel === 'string') compte = { nom: x.nom.slice(0, 120), tel: x.tel.slice(0, 30), mail: String(x.mail || '').slice(0, 160), rappels: !!x.rappels, nouvelles: !!x.nouvelles }; } catch { /* pas de compte */ }
function ecrireCompte(x) { compte = x; try { if (x) localStorage.setItem(CLE_I, JSON.stringify(x)); else localStorage.removeItem(CLE_I); } catch { /* la connexion dure alors le temps de la page */ } barreCompte(); }
const barreCompte = () => { $('b-compte').textContent = compte ? compte.nom.split(/\s+/)[0] : 'Se connecter'; $('b-compte').setAttribute('aria-label', compte ? `Mon compte, ${compte.nom}` : 'Se connecter'); };
function ouvrirCompte(pour) { $('i-titre').textContent = compte ? 'Mon compte' : 'Se connecter'; $('i-texte').textContent = compte ? 'Changez ici vos coordonnées, vos rappels et la newsletter.' : pour ? `Votre document est prêt, et il est gratuit. Connectez-vous pour le ${pour}. Vous retrouverez vos créations dans « Mes commandes ».` : 'Retrouvez vos créations et vos commandes.'; const c = compte || { nom: '', tel: '', mail: '' }; $('i-nom').value = c.nom; $('i-tel').value = c.tel; $('i-mail').value = c.mail; $('i-rappels').checked = !!c.rappels; $('i-nouvelles').checked = !!c.nouvelles; $('i-etat').textContent = ''; $('i-sortir').hidden = !compte; $('i-ok').textContent = compte ? 'Enregistrer' : 'Continuer'; $('d-compte').showModal(); }
const connecte = pour => compte ? Promise.resolve(true) : new Promise(r => { apres = r; ouvrirCompte(pour); });
$('d-compte').addEventListener('close', () => { const r = apres; apres = null; r?.(!!compte); });
$('b-compte').onclick = () => ouvrirCompte();
$('i-ok').onclick = () => { const nom = $('i-nom').value.trim(), tel = $('i-tel').value.trim(), mail = $('i-mail').value.trim(), d = t => { $('i-etat').textContent = t; }; if (nom.length < 2) return d('Indiquez votre nom.'); if (tel.replace(/\D/g, '').length < 8) return d('Indiquez votre téléphone.'); if (mail && !$('i-mail').checkValidity()) return d('Vérifiez votre e-mail.'); ecrireCompte({ nom, tel, mail, rappels: $('i-rappels').checked, nouvelles: $('i-nouvelles').checked }); $('d-compte').close(); };
$('i-sortir').onclick = () => { ecrireCompte(null); $('d-compte').close(); };
$('d-compte').addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.matches('input:not([type=checkbox])')) { e.preventDefault(); $('i-ok').click(); } });
barreCompte();
/* Ce que le client emporte reste dans « Mes commandes », prêt à être imprimé par l'atelier. */
function garderCreation(ids) { const l = ids.map(courant), x = lireC(); x.liste = x.liste.filter(c => !(c.nature === 'creation' && l.some(s => s.doc === c.doc && memeNom(s.S.structure, c.S.structure)))); garderC('creation', l.map(s => ({ s, contact: { nom: compte?.nom || '', tel: compte?.tel || '' } }))); }

/* --- Sorties --- */
const dansClaude = !!window.claude?.use, peutSauver = () => !dansClaude || !!dl;
async function sauver(blob, nom) {
  if (dansClaude) { await dl.save({ filename: nom, data: blob }); return; }
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = nom; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}
const refus = e => e?.code === 'declined' ? 'Téléchargement annulé.' : 'Le fichier n’a pas pu être enregistré. Réessayez, ou ouvrez l’outil dans un navigateur.';
const nomFichier = (x, ext, s = E.S.structure) => `${(s || 'papeterie').normalize('NFD').replace(/[^\w ]/g, '').trim().replace(/\s+/g, '-').toLowerCase()}_${x}.${ext}`;
const MODES = { a4: ['Sur mon imprimante', 'Feuilles A4, avec repères pour découper les petits formats.'], reel: ['Au format réel', 'Une page par document, à sa taille exacte.'], imprimeur: ['Pour l’imprimeur', 'Fond perdu de 3 mm et traits de coupe. Couleurs RVB, à convertir en CMJN.'] };
const mode = () => document.querySelector('[name=mode]:checked').value;
function infoExport() {
  $('n-doc').textContent = plusieurs() ? `Mettre mes ${E.choix.length} documents dans le même PDF` : `Mettre les ${L.length} documents dans le même PDF`; const d = Documents.par[E.doc], tous = $('tous').checked, sp = !E.S.verifie && (tous || Documents.controle(E.doc, E.D[E.doc])), rv = tous || d.rv; $('b-svg').disabled = tous;
  $('e-info').textContent = [d.num && !tous ? 'Chaque exemplaire porte le numéro suivant.' : '', !compte ? 'C’est gratuit. La connexion est demandée au moment de prendre le document.' : '', rv && mode() === 'a4' ? 'Recto verso : retournez sur le bord long, sans mise à l’échelle.' : '', sp ? 'Mention SPÉCIMEN sur les documents du prescripteur et les cachets, tant que l’équipe n’a pas vérifié.' : ''].filter(Boolean).join(' ');
}
$('b-export').onclick = () => { $('e-etat').textContent = ''; $('b-pdf').hidden = $('b-svg').hidden = $('b-partager').hidden = !peutSauver(); $('b-imprimer').hidden = dansClaude; infoExport(); $('d-export').showModal(); };
$('d-export').addEventListener('input', infoExport);
const feuilles = () => ($('tous').checked ? plusieurs() ? E.choix : L.map(d => d.id) : [E.doc]).flatMap(id => Feuilles.composer({ ...reglages(false), modele: modeleDe(id) }, id, E.D[id], mode(), $('n').value));
$('b-pdf').onclick = async e => {
  const b = e.target, s = $('e-etat'); if (!await connecte('télécharger')) return; b.disabled = true; s.textContent = 'Préparation du PDF…'; await new Promise(r => setTimeout(r, 40));
  try { feuilles(); await Encre.attendre(); const tous = $('tous').checked, bl = await Feuilles.pdf(feuilles(), E.S.structure, (i, n) => { s.textContent = `Page ${i} sur ${n}`; }); try { await sauver(bl, nomFichier((tous ? 'papeterie' : E.doc) + '_' + mode(), 'pdf')); emporter(); s.textContent = 'PDF prêt. Il est aussi gardé dans « Mes commandes ».'; } catch (x) { s.textContent = refus(x); } }
  catch (x) { console.error(x); s.textContent = 'Le PDF n’a pas pu être créé. Essayez avec moins d’exemplaires.'; } b.disabled = false;
};
const emporter = () => garderCreation($('tous').checked && plusieurs() ? E.choix : [E.doc]);
/* Partage par le téléphone quand il sait envoyer un fichier, sinon le PDF est enregistré. */
$('b-partager').onclick = async e => {
  const b = e.target, s = $('e-etat'); if (!await connecte('partager')) return; b.disabled = true; s.textContent = 'Préparation du PDF…'; await new Promise(r => setTimeout(r, 40));
  try { feuilles(); await Encre.attendre(); const nom = nomFichier($('tous').checked ? 'papeterie' : E.doc, 'pdf'), bl = await Feuilles.pdf(feuilles(), E.S.structure, (i, n) => { s.textContent = `Page ${i} sur ${n}`; }), f = new File([bl], nom, { type: 'application/pdf' }); let fait = false;
    if (navigator.canShare?.({ files: [f] })) try { await navigator.share({ files: [f], title: E.S.structure }); fait = true; s.textContent = 'Document partagé.'; } catch (x) { if (x.name === 'AbortError') { fait = true; s.textContent = 'Partage annulé.'; } }
    if (!fait) { await sauver(bl, nom); s.textContent = 'PDF enregistré : joignez-le à votre message WhatsApp ou à votre e-mail.'; } if (s.textContent !== 'Partage annulé.') emporter(); }
  catch (x) { s.textContent = refus(x); } b.disabled = false;
};
$('b-svg').onclick = async () => { const s = $('e-etat'); if (!await connecte('télécharger')) return; try { feuilles(); await Encre.attendre(); const ps = Feuilles.pages({ ...reglages(false), exemple: false }, E.doc, E.D[E.doc]); for (const [i, p] of ps.entries()) await sauver(new Blob([Feuilles.svgAtelier(p)], { type: 'image/svg+xml' }), nomFichier(E.doc + (ps.length > 1 ? (i ? '_2' : '_1') : ''), 'svg')); s.textContent = ps.length > 1 ? 'Deux fichiers SVG : un par face.' : 'Fichier SVG prêt.'; } catch (x) { s.textContent = refus(x); } };
$('b-imprimer').onclick = async () => { if (!await connecte('imprimer')) return; feuilles(); await Encre.attendre(); const f = feuilles(); if (f.some(x => x.L !== f[0].L || x.H !== f[0].H)) { $('e-etat').textContent = 'Ces documents n’ont pas tous la même taille : téléchargez le PDF, puis imprimez-le.'; return; } $('d-export').close(); emporter(); Feuilles.imprimer(f); };
$('barre').addEventListener('click', async e => { if (e.target.id !== 'b-image') return; const b = e.target; if (!await connecte('télécharger')) return; b.disabled = true; try { await sauver(await Scene.png(Scene.scene(E.scene, reglages(false), E.doc, E.D), MANUSCRIT), nomFichier('en-situation', 'png')); } catch (x) { $('info').textContent = refus(x); } b.disabled = false; });

/* --- Commandes gardées ---
   Chaque commande garde une copie figée du design : la recommander redonne exactement le même
   document. Les logos sont rangés à part, une seule fois chacun.
   Dans la boutique, ce rangement passe sur le compte du client (voir LISEZMOI.md). */
const CLE_C = 'papeterie-bibou-commandes-1'; let memoire = null;
function lireC() { if (memoire) return memoire; let x; try { x = JSON.parse(localStorage.getItem(CLE_C)); } catch { /* illisible */ } memoire = { logos: x?.logos && typeof x.logos === 'object' ? x.logos : {}, liste: Array.isArray(x?.liste) ? x.liste.filter(c => c && Documents.par[c.doc] && c.S) : [] }; return memoire; }
function ecrireC(x) { const u = new Set(x.liste.flatMap(c => [c.S.logo, c.photo])); x.logos = Object.fromEntries(Object.entries(x.logos).filter(([k]) => u.has(k))); try { localStorage.setItem(CLE_C, JSON.stringify(x)); memoire = x; return true; } catch { return false; } }
const cleLogo = s => { let a = 5381, b = 52711; for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); a = (a * 33) ^ c; b = (b * 31 + c) | 0; } return `logo:${(a >>> 0).toString(36)}${(b >>> 0).toString(36)}`; };
const deplier = c => ({ ...c.S, logo: typeof c.S.logo === 'string' && c.S.logo.startsWith('logo:') ? lireC().logos[c.S.logo] || null : c.S.logo });
/* Une commande relue passe par le même contrôle qu'un fichier de projet. */
const design = c => { const e = reprendre({ S: deplier(c), D: { [c.doc]: c.D }, doc: c.doc }); return { S: e.S, D: e.D[c.doc], doc: c.doc }; };
const EX_C = [{ id: 'EXEMPLE-2', exemple: true, le: '2026-11-18', nature: 'commande', doc: 'ordonnance', qte: 4, debut: 201, fin: 400, contact: { nom: '', tel: '' }, S: { ...EXEMPLES.clinique }, D: {} }, { id: 'EXEMPLE-1', exemple: true, le: '2026-09-03', nature: 'commande', doc: 'visite', qte: 2, contact: { nom: '', tel: '' }, S: { ...EXEMPLES.clinique, modele: 'verticale' }, D: {} }];
const toutes = () => { const l = lireC().liste; return l.length ? l : EX_C; };
const nb = n => (+n).toLocaleString('fr-FR'), jour = s => { const [a, m, j] = s.split('-').map(Number); return new Date(a, m - 1, j).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' }); };
const memeNom = (a, b) => String(a).trim().toLocaleLowerCase('fr') === String(b).trim().toLocaleLowerCase('fr');
/* La numérotation reprend après le plus grand numéro déjà commandé pour ce document. */
const suivant = (doc, st) => toutes().filter(c => c.nature === 'commande' && c.doc === doc && c.fin && memeNom(c.S.structure, st)).reduce((m, c) => Math.max(m, c.fin + 1), 0);
let src = null; // design de la demande de modification : { S, D, doc, de }
const courant = (id = E.doc) => ({ S: { ...structuredClone(E.S), modele: modeleDe(id) }, D: structuredClone(E.D[id]), doc: id });
const apercu = (s, i) => figure(s.doc, { ...s.S, logo: logoDe(s.S.logo), exemple: false }, s.D, i);
/* Une commande peut porter plusieurs documents : une ligne chacun, sous le même numéro. */
function garderC(nature, lignes) {
  const x = structuredClone(lireC()), d = new Date(), le = [d.getFullYear(), d.getMonth() + 1, d.getDate()].map(n => String(n).padStart(2, '0')).join('-');
  let n = 1; const base = 'B' + le.replace(/-/g, '').slice(2) + '-'; while (x.liste.some(c => c.id === base + n)) n++;
  x.liste.unshift(...lignes.map(({ s, ...plus }) => { const S = structuredClone(s.S); if (S.logo && typeof S.logo === 'object') { const k = cleLogo(S.logo.src); x.logos[k] = S.logo; S.logo = k; } if (plus.photo) { const k = cleLogo(plus.photo.src); x.logos[k] = plus.photo; plus.photo = k; } return { id: base + n, le, nature, doc: s.doc, S, D: s.D, de: s.de || '', ...plus }; }));
  return ecrireC(x) ? { id: base + n } : null;
}
const PLEIN = 'Rien n’a été enregistré : la mémoire de ce navigateur est pleine ou bloquée.';
const manque = s => { if (String(s.S.structure).trim().length < 2) return ['structure', 'Il manque le nom de votre structure.']; const d = Documents.par[s.doc]; if (s.doc === 'visite' && !(s.D.nom || s.S.prescripteur).trim()) return ['o-visite-nom', 'Il manque le nom à écrire sur la carte.']; if (Documents.controle(s.doc, s.D) === 'ordre' && !(s.S.prescripteur.trim() && s.S.numeroOrdre.trim())) return ['prescripteur', 'Il manque le nom du prescripteur ou son numéro d’inscription à l’Ordre.']; return null; };
let panier = []; // lignes de la commande ouverte : { s, q, d }
function ouvrirCommande(l, avant) {
  for (const s of l) { const m = manque(s); if (!m) continue; if (E.ecran !== 'atelier') ouvrirDesign(l); if (E.doc !== s.doc) { poserDoc(s.doc); remplir(); dessiner(); } $('info').textContent = l.length > 1 ? `${Documents.par[s.doc].nom} : ${m[1][0].toLowerCase()}${m[1].slice(1)}` : m[1]; const c = $(m[0]), t = c.closest('details'); if (t) t.open = true; c.focus(); return; }
  panier = l.map((s, i) => ({ s, q: avant?.[i].qte || 1, d: suivant(s.doc, s.S.structure) || s.D.debut || 1 })); const c = avant?.[0]?.contact;
  const neuve = !avant || avant[0].nature === 'creation'; $('k-titre').textContent = !neuve ? 'Recommander à l’identique' : 'Commander'; $('k-nom').value = c?.nom || $('k-nom').value || compte?.nom || ''; $('k-tel').value = c?.tel || $('k-tel').value || compte?.tel || ''; $('k-relu').checked = false; $('k-etat').textContent = ''; $('k-texte').textContent = `${l[0].S.structure}. ${avant && neuve ? `Votre création du ${jour(avant[0].le)}.` : avant ? `Même design que la commande du ${jour(avant[0].le)}.` : l.length > 1 ? 'Une seule commande pour tous vos documents.' : ''}`; lignes(); $('d-commande').showModal();
}
function lignes() {
  $('k-lignes').innerHTML = panier.map(({ s, q, d }, i) => { const D = Documents.par[s.doc], T = D.types?.[s.D.type]?.nom; return `<div class="ligne"><i>${apercu(s)}</i><div><b>${D.nom}</b><p class="aide">${T ? esc(T) + ', m' : 'M'}odèle ${nomModele(s.doc, s.S.modele, s.D)}${precisions(s.doc, s.D) ? `<br>${esc(precisions(s.doc, s.D))}` : ''}</p><div class="grille"><label class="champ">Quantité<input type="number" data-q="${i}" min="1" max="999" value="${q}"><span class="aide">${D.unite}</span></label>${D.feuillets ? `<label class="champ">Premier numéro<input type="number" data-n="${i}" min="1" max="9999999" value="${d}"><span class="aide" data-plage="${i}"></span></label>` : ''}</div></div>${panier.length > 1 ? `<button type="button" class="b" data-sup="${i}" aria-label="Retirer ${D.nom} de la commande">Retirer</button>` : ''}</div>`; }).join(''); plage();
}
const fin = p => { const f = Documents.par[p.s.doc].feuillets; return f ? p.d + p.q * f - 1 : 0; };
function plage() { for (const e of $('k-lignes').querySelectorAll('[data-plage]')) { const p = panier[e.dataset.plage]; e.textContent = p.q > 0 && p.d > 0 ? `Du n° ${nb(p.d)} au n° ${nb(fin(p))}` : ''; } }
$('k-lignes').addEventListener('input', e => { const { q, n } = e.target.dataset; if (q) panier[q].q = Math.round(+e.target.value); if (n) panier[n].d = Math.round(+e.target.value); plage(); });
$('k-lignes').addEventListener('click', e => { const i = e.target.closest('[data-sup]')?.dataset.sup; if (i) { panier.splice(i, 1); lignes(); $('k-titre').focus(); } });
$('k-ok').onclick = () => {
  const s = $('k-etat'), nom = $('k-nom').value.trim(), tel = $('k-tel').value.trim(), de = p => panier.length > 1 ? `${Documents.par[p.s.doc].nom} : ` : '';
  for (const p of panier) { if (!(p.q >= 1 && p.q <= 999)) return s.textContent = `${de(p)}la quantité va de 1 à 999.`; if (fin(p) && !(p.d >= 1 && fin(p) <= 9999999)) return s.textContent = `${de(p)}vérifiez le premier numéro.`; }
  if (tel.replace(/\D/g, '').length < 8) return s.textContent = 'Indiquez un téléphone pour vous joindre.'; if (!$('k-relu').checked) return s.textContent = panier.length > 1 ? 'Relisez les documents, puis cochez la case.' : 'Relisez le document, puis cochez la case.';
  const c = garderC('commande', panier.map(p => { const f = fin(p); if (f) p.s.D.debut = p.d; return { s: p.s, qte: p.q, ...(f ? { debut: p.d, fin: f } : {}), contact: { nom, tel } }; })); if (!c) return s.textContent = PLEIN;
  $('d-commande').close(); ecran('commandes'); $('c-etat').textContent = `Commande ${c.id} enregistrée sur cet appareil.`;
};
/* Papier, finition, coins, encre… : tout ce que l'atelier doit savoir en plus du dessin. */
const precisions = (id, D) => (id === 'badge' || D.avecphoto ? [D.photo ? 'avec photo' : 'sans photo, cadre vide'] : []).concat(Documents.par[id].opts.filter(o => ['papier', 'finition', 'coins', 'format', 'encre', 'monture'].includes(o.id)).filter(o => D[o.id] !== o.def || ['papier', 'encre', 'monture', 'format'].includes(o.id)).map(o => `${o.nom.toLowerCase()} : ${(o.choix.find(c => c[0] === D[o.id]) || ['', ''])[1].replace(/^[A-ZÀ-Þ](?=[a-zà-ÿ])/, m => m.toLowerCase())}`)).join(', ');
const quantite = c => { const d = Documents.par[c.doc]; return `${nb(c.qte)} ${+c.qte > 1 ? d.unite.replace(/^\S+/, '$&s') : d.unite}${c.fin ? `<br>N° ${nb(c.debut)} à ${nb(c.fin)}` : ''}`; };
function dessinerCommandes() {
  const vide = !lireC().liste.length; $('c-info').textContent = vide ? 'Vous n’avez pas encore de commande. Voici l’historique d’une clinique inventée, pour essayer « Recommander ».' : 'Vos commandes et vos demandes, gardées dans ce navigateur pour l’essai. Dans la boutique, vous les retrouverez en vous connectant avec votre téléphone.';
  const gr = []; toutes().forEach((c, i) => { const g = gr.at(-1); if (g && c.nature === 'commande' && g[0][0].nature === 'commande' && g[0][0].id === c.id) g.push([c, i]); else gr.push([[c, i]]); });
  const badge = (c, s) => c.exemple ? 'Exemple' : c.nature === 'modification' ? 'Modification demandée' : c.nature === 'creation' ? 'Créé, pas encore imprimé' : !s.S.verifie && Documents.controle(c.doc, s.D) ? Documents.controle(c.doc, s.D) === 'ordre' ? 'N° d’Ordre à vérifier' : 'Établissement à vérifier' : 'Enregistrée', bt = (a, i, t, f) => `<button type="button" class="b${f ? ' fort' : ''}" data-${a}="${i}">${t}</button>`;
  $('c-liste').innerHTML = gr.map(g => { const [c, i] = g[0], s = design(c), d = Documents.par[c.doc], mod = c.nature === 'modification', cr = c.nature === 'creation';
    if (g.length > 1) { const tous = g.map(x => x[1]).join(); return `<article class="fiche groupe"><div><h3>${g.length} documents, commande ${c.id}</h3><p>${esc(s.S.structure)}, ${jour(c.le)}</p><div class="puces">${bt('r', tous, 'Recommander le tout', 1)}${bt('o', tous, 'Rouvrir le tout')}</div></div>${g.map(([c, i]) => { const s = design(c); return `<div class="ligne"><i>${apercu(s)}</i><div><b>${Documents.par[c.doc].nom}</b><p>${quantite(c)}${precisions(c.doc, s.D) ? `<br>${esc(precisions(c.doc, s.D))}` : ''}</p><span class="badge">${badge(c, s)}</span><div class="puces">${bt('r', i, 'Recommander')}${bt('o', i, 'Changer un détail')}${bt('x', i, 'Demander une modification')}</div></div></div>`; }).join('')}</article>`; }
    if (c.nature === 'service') { const ph = lireC().logos[c.photo]?.src; return `<article class="fiche"><i>${ph ? `<img src="${ph}" alt="Photo envoyée">` : picto('coche')}</i><div><h3>${SERVICES[c.genre]?.nom || 'Service'}</h3><p>${esc(c.contact.nom)}, ${jour(c.le)}${c.quoi ? `<br>${esc(c.quoi)}` : ''}</p>${c.texte ? `<p>« ${esc(c.texte)} »</p>` : ''}<p>${esc(prixDe(c.genre))}</p><span class="badge">${c.quoi === 'Ordonnancier' || c.quoi === 'Cachet' ? 'Demande reçue, n° d’Ordre à vérifier' : 'Demande reçue'}</span></div></article>`; }
    return `<article class="fiche"><i>${apercu(s)}</i><div><h3>${d.nom}</h3><p>${esc(s.S.structure)}, modèle ${nomModele(c.doc, s.S.modele, s.D)}${precisions(c.doc, s.D) ? `<br>${esc(precisions(c.doc, s.D))}` : ''}</p><p>${jour(c.le)}${mod || cr ? '' : `, ${quantite(c)}`}</p>${mod ? `<p>« ${esc(c.texte)} »</p>` : ''}<span class="badge">${badge(c, s)}</span><div class="puces">${mod ? '' : bt('r', i, cr ? 'Faire imprimer' : 'Recommander', 1)}${bt('o', i, mod ? 'Ouvrir le design' : 'Changer un détail')}${bt('x', i, 'Demander une modification')}${peutSauver() ? bt('p', i, 'Fichier du projet') : ''}</div></div></article>`; }).join('');
}
function ouvrirDesign(l) { const s = l.find(x => !Modeles.liste[x.S.modele].carte) || l[0]; E.S = structuredClone(s.S); poserPartout(s.S.modele); E.choix = l.map(x => x.doc); for (const x of l) { E.D[x.doc] = structuredClone(x.D); if (x.S.modele !== E.commun) E.mods[x.doc] = x.S.modele; } poserDoc(l[0].doc); E.ex = ''; E.nouveau = false; E.vue = 'document'; ecran('atelier'); }
$('c-liste').addEventListener('click', async e => { const b = e.target.closest('button'); if (!b) return; const { r, o, x, p } = b.dataset, cs = (r ?? o ?? x ?? p).split(',').map(i => toutes()[i]), l = cs.map(c => ({ ...design(c), de: c.id })); if (r) ouvrirCommande(l, cs); else if (o) ouvrirDesign(l); else if (x) ouvrirModif(l[0]); else try { await projet(l[0], cs[0].texte || ''); } catch (z) { $('c-etat').textContent = refus(z); } });
$('b-commander').onclick = () => ouvrirCommande(E.choix.map(courant));

/* --- Services faits par l'équipe : créer ou redessiner un logo, refaire un imprimé d'après photo --- */
const SERVICES = {
  creation: { nom: 'Création de logo', intro: 'Dites-nous qui vous êtes et ce que vous aimez. Nous dessinons votre logo, puis vous revenez le mettre sur vos documents.', demande: 'Nom exact, activité, couleurs et idées', note: 'Une image qui vous plaît peut nous guider. Nous ferons un dessin à vous, sans copier celui d’un autre.' },
  redessin: { nom: 'Logo à redessiner', fichier: 1, intro: 'Logo flou, trop petit ou perdu ? Envoyez la meilleure image que vous avez, même une photo. Nous le redessinons net, à toutes les tailles.', demande: 'Ce qu’il faut garder ou changer', photo: 1, note: 'Ce logo doit être le vôtre, ou vous devez avoir l’accord de son propriétaire.' },
  impression: { nom: 'PDF à imprimer et relier', intro: 'Choisissez votre PDF et la reliure. Nous vérifions les pages avec vous avant d’imprimer.', demande: 'Ce que vous voulez en plus : titre sur la couverture, nom, couleur, date voulue', fichier: 1, pdf: 1, case: 'Ce document est à moi, ou j’ai le droit de l’imprimer. Aucun malade n’y est nommé.', plus: [['couverture', 'Reliure', ['Spirale', 'Dos collé, couverture souple', 'Couverture rigide', 'Agrafé', 'Sans reliure']], ['papier', 'Format', ['A4', 'A5', 'A6, format de poche']], ['encre', 'Impression', ['Noir et blanc', 'Couleur', 'Couverture en couleur, intérieur noir']], ['faces', 'Pages', ['Recto verso', 'Recto seul']], ['exemplaires', 'Exemplaires', 1]], note: 'Un livre du commerce ne peut pas être copié sans l’accord de son éditeur.' },
  livre: { nom: 'Livre ou brochure à préparer', intro: 'Vous avez un texte, un manuscrit ou une mise en page déjà faite ? Dites où vous en êtes, nous faisons le reste.', demande: 'Titre, sujet, public, nombre de pages environ, date voulue', texte: 1, pdf: 1, case: 'Je suis l’auteur, ou j’ai l’accord de l’auteur. Aucun malade n’est nommé ni reconnaissable.', plus: [['travail', 'Ce qu’il faut faire', ['Couverture seulement', 'Mise en page et couverture', 'Recopier le texte, mise en page et couverture', 'Tout, jusqu’à l’impression']], ['ouvrage', 'Type', ['Livre', 'Brochure', 'Recueil de protocoles', 'Cours, polycopié', 'Mémoire, thèse', 'Calendrier ou agenda sur mesure']], ['papier', 'Format', ['A5', '160 × 240 mm', 'A4', 'À conseiller']], ['exemplaires', 'Exemplaires', 50]], note: 'Vous relisez et validez une épreuve avant l’impression.' },
  reproduction: { nom: 'Imprimé à refaire', case: 'C’est un exemplaire vierge : aucun nom de patient, aucun diagnostic, aucune signature.', fichier: 1, intro: 'Prenez votre imprimé en photo, bien à plat et à la lumière. Nous le refaisons au propre, avec votre logo et vos coordonnées.', demande: 'Ce qu’il faut garder ou corriger', photo: 1, doc: 1, note: 'Pour un ordonnancier ou un cachet, notre équipe vérifie d’abord votre numéro d’inscription à l’Ordre. Nous refaisons seulement les imprimés de votre propre structure.' },
};
const prixDe = k => CONFIG.prix?.[k] || 'Prix donné avant de commencer.'; let genre = '', photo = null;
document.addEventListener('click', e => { const k = e.target.closest?.('[data-service]')?.dataset.service; if (!k) return; const s = SERVICES[genre = k]; photo = null; $('s-vue').innerHTML = ''; $('s-photo').value = ''; $('s-texte').value = k === 'creation' ? E.S.structure : ''; $('s-vierge').checked = false; $('s-titre').textContent = s.nom; $('s-intro').textContent = s.intro; $('s-l-texte').textContent = s.demande; $('s-l-doc').hidden = !s.doc; $('s-l-vierge').hidden = !s.case; $('s-t-vierge').textContent = s.case || ''; $('s-photo').accept = s.pdf ? 'application/pdf,.pdf,.doc,.docx,image/png,image/jpeg' : 'image/png,image/jpeg,image/webp'; $('s-l-fichier').textContent = k === 'impression' ? 'Votre PDF' : s.fichier ? 'Votre photo' : 'Un fichier, si vous en avez un'; $('s-plus').innerHTML = (s.plus || []).map(([i, n, v]) => `<label class="champ">${n}${Array.isArray(v) ? `<select data-plus="${n}">${v.map(x => `<option>${x}</option>`).join('')}</select>` : `<input type="number" min="1" max="5000" value="${v}" data-plus="${n}">`}</label>`).join(''); $('s-prix').textContent = prixDe(k); $('s-note').textContent = `${s.note} Version d’essai : la demande reste sur cet appareil.`; $('s-etat').textContent = ''; if (compte) { $('s-nom').value ||= compte.nom; $('s-tel').value ||= compte.tel; } $('d-service').showModal(); $('d-service').scrollTop = 0; });
$('s-photo').addEventListener('change', async e => { const fi = e.target.files[0]; photo = null; $('s-vue').innerHTML = ''; if (!fi) return; $('s-etat').textContent = ''; if (SERVICES[genre].pdf && !/^image\//.test(fi.type)) { let n = 0; if (/pdf$/i.test(fi.type) || /\.pdf$/i.test(fi.name)) try { const t = new TextDecoder('latin1').decode(await fi.arrayBuffer()); if (!t.startsWith('%PDF')) { $('s-etat').textContent = 'Ce fichier n’est pas un vrai PDF. Enregistrez-le de nouveau en PDF.'; return; } n = (t.match(/\/Type\s*\/Page(?![s\w])/g) || []).length || Math.max(0, ...[...t.matchAll(/\/Count\s+(\d+)/g)].map(m => +m[1])); } catch { n = 0; } photo = { fichier: `${fi.name.slice(0, 90)}, ${(fi.size / 1048576).toFixed(1).replace('.', ',')} Mo${n ? `, environ ${n} page${n > 1 ? 's' : ''}` : ''}` }; $('s-vue').innerHTML = `<p class="etat">${esc(photo.fichier)}</p>`; return; } try { const u = URL.createObjectURL(fi), im = new Image(); im.src = u; await im.decode(); const k = Math.min(1, 1400 / Math.max(im.naturalWidth, im.naturalHeight)), c = document.createElement('canvas'); c.width = Math.round(im.naturalWidth * k); c.height = Math.round(im.naturalHeight * k); const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height); x.drawImage(im, 0, 0, c.width, c.height); URL.revokeObjectURL(u); photo = { src: c.toDataURL('image/jpeg', .8), w: c.width, h: c.height }; $('s-vue').innerHTML = `<img src="${photo.src}" alt="Photo choisie">`; } catch { $('s-etat').textContent = 'Cette image ne s’ouvre pas. Essayez un JPG ou un PNG.'; } });
$('s-ok').onclick = () => {
  const s = SERVICES[genre], d = t => { $('s-etat').textContent = t; }, texte = $('s-texte').value.trim(), nom = $('s-nom').value.trim(), tel = $('s-tel').value.trim(); if (s.fichier && !photo) return d(s.pdf ? 'Ajoutez votre PDF.' : 'Ajoutez la photo.'); if (genre === 'creation' && texte.length < 3) return d('Donnez au moins le nom à écrire.'); if (s.texte && texte.length < 3) return d('Décrivez votre projet en une ligne.'); if (!nom) return d('Indiquez votre nom.'); if (tel.replace(/\D/g, '').length < 8) return d('Indiquez un téléphone pour vous joindre.'); if (s.case && !$('s-vierge').checked) return d(s.doc ? 'Envoyez un exemplaire vierge, puis cochez la case.' : 'Cochez la case si c’est bien le cas.');
  const c = garderC('service', [{ s: { ...courant('ordonnance') }, genre, quoi: s.doc ? $('s-doc').value : [...document.querySelectorAll('[data-plus]')].map(x => `${x.dataset.plus} : ${x.type === 'number' ? Math.max(1, Math.round(+x.value) || 1) : x.value}`).concat(photo?.fichier ? [`Fichier : ${photo.fichier}`] : []).join(', '), texte, ...(photo?.src ? { photo } : {}), contact: { nom, tel } }]); if (!c) return d(PLEIN); const avant = E.ecran; $('d-service').close(); ecran('commandes'); $('c-etat').innerHTML = `Demande ${esc(c.id)} enregistrée sur cet appareil. Pour l’essai, elle ne nous est pas encore envoyée. ${ECRANS[avant] && avant !== 'commandes' ? `<button type="button" class="lien" data-retour="${avant}">Revenir où j’étais</button>` : ''}`;
};

$('c-etat').addEventListener('click', e => { const r = e.target.dataset.retour; if (r) ecran(r); });

/* --- Logo en texte --- */
const icMetier = () => Sante.METIERS[E.S.activite]?.ic || 'croix';
function dessinerTextes() { const on = $('b-texte').getAttribute('aria-expanded') === 'true'; $('textes').hidden = !on; if (!on) return; const S = { ...E.S, structure: E.S.structure || 'Votre nom' }; $('textes').innerHTML = LogoTexte.styles.map(([k, n]) => { const d = LogoTexte.dessiner(k, S, icMetier()); return `<button type="button" data-x="${k}" aria-pressed="${E.S.origine === 'texte' && E.S.styleTexte === k}"><svg viewBox="0 0 ${d.L} ${d.H}" role="img" aria-label="${n}">${d.svg}</svg><small>${n}</small></button>`; }).join('') + `<p class="aide">${esc(prixDe('texte'))}</p>`; }
let tour = 0;
async function poserTexte(k) {
  if (E.S.structure.trim().length < 2) { $('logo2-info').textContent = 'Écrivez d’abord le nom de votre structure.'; return $('structure2').focus(); }
  const n = ++tour, d = LogoTexte.dessiner(k, E.S, icMetier()), W = Math.round(1500 * Math.min(1, d.L / d.H / 2)), H = Math.round(W * d.H / d.L), b = await Scene.png(d, MANUSCRIT, W, H), src = await new Promise(r => { const l = new FileReader(); l.onload = () => r(l.result); l.readAsDataURL(b); }); if (n !== tour) return;
  if (E.S.origine !== 'texte') E.S.couleurs = [E.S.c1, E.S.c2]; Object.assign(E.S, { logo: { src, w: W, h: H }, forme: k === 'rond' ? 'rond' : d.L / d.H > 1.45 ? 'large' : 'carre', origine: 'texte', styleTexte: k, afficherNom: false }); E.ex = ''; $('logo2-info').textContent = 'Votre nom sert de logo. Changez de style ou de couleurs quand vous voulez.'; remplir(); dessiner(); garder();
}
const refaireTexte = () => { if (E.S.origine === 'texte' && E.S.styleTexte) poserTexte(E.S.styleTexte); };
$('b-texte').onclick = e => { const b = e.currentTarget; b.setAttribute('aria-expanded', b.getAttribute('aria-expanded') !== 'true'); if (E.S.origine !== 'texte' && !logoDe(E.S.logo) && E.S.activite) [E.S.c1, E.S.c2] = Sante.METIERS[E.S.activite].c; dessinerTextes(); };
$('textes').addEventListener('click', e => { const k = e.target.closest('[data-x]')?.dataset.x; if (k) poserTexte(k); });

/* --- Demande de modification --- */
const message = () => ['Bonjour, je voudrais adapter un document de papeterie.', `Structure : ${src.S.structure}`, `Document : ${Documents.par[src.doc].nom}`, `Modèle : ${Modeles.liste[src.S.modele].nom}, couleurs ${src.S.c1} et ${src.S.c2}`, ...(src.de ? [`Commande d’origine : ${src.de}`] : []), `À changer : ${$('m-texte').value.trim() || '(à préciser)'}`, `Contact : ${$('m-contact').value.trim() || '(à préciser)'}`].join('\n');
const projet = async (s, demande) => { if (!await connecte('télécharger')) throw { code: 'declined' }; return sauver(new Blob([JSON.stringify({ S: s.S, D: { [s.doc]: s.D }, doc: s.doc, demande }, null, 1)], { type: 'application/json' }), nomFichier('projet_' + s.doc, 'json', s.S.structure)); };
function ouvrirModif(s) { src = s; $('m-etat').textContent = ''; $('m-projet').hidden = !peutSauver(); $('d-modif').showModal(); }
$('b-modif').onclick = () => ouvrirModif(courant());
$('m-garder').onclick = () => { const t = $('m-texte').value.trim(); if (t.length < 4) return $('m-etat').textContent = 'Décrivez ce qu’il faut changer.'; const c = garderC('modification', [{ s: src, texte: t.slice(0, 1500), contact: { nom: $('m-contact').value.trim(), tel: '' } }]); if (!c) return $('m-etat').textContent = PLEIN; $('m-texte').value = ''; $('d-modif').close(); ecran('commandes'); $('c-etat').textContent = `Demande ${c.id} enregistrée sur cet appareil. Pour l’essai, elle ne nous est pas encore envoyée.`; };
$('m-copier').onclick = async () => { try { await navigator.clipboard.writeText(message()); $('m-etat').textContent = 'Message copié : collez-le dans WhatsApp ou dans un e-mail.'; } catch { $('m-etat').textContent = 'La copie est refusée par ce navigateur.'; } if (CONFIG.whatsapp) window.open(`https://wa.me/${CONFIG.whatsapp}?text=${encodeURIComponent(message())}`, '_blank', 'noopener'); };
$('m-projet').onclick = async () => { try { await projet(src, message()); $('m-etat').textContent = 'Fichier prêt : joignez-le à votre message.'; } catch (x) { $('m-etat').textContent = refus(x); } };
$('m-ouvrir').onchange = async e => { try { const x = JSON.parse(await e.target.files[0].text()); if (!x?.S || !Documents.par[x.doc]) throw 0; const n = reprendre(x); ouvrirDesign([{ S: n.S, D: n.D[n.doc], doc: n.doc }]); } catch { $('c-etat').textContent = 'Ce fichier n’est pas un projet de papeterie.'; } e.target.value = ''; };

/* --- Parcours --- */
$('etapes').addEventListener('click', e => { const k = e.target.closest('button')?.dataset.e; if (!k) return; if (k === 'commande') { if (E.ecran !== 'atelier') ecran('atelier'); ouvrirCommande(E.choix.map(courant)); } else ecran(k); });
$('b-accueil').onclick = () => ecran('accueil'); $('b-commandes').onclick = $('p-ancien').onclick = () => { $('c-etat').textContent = ''; ecran('commandes'); };
$('p-nouveau').onclick = () => { const n = neuf(); E = { ...n, nouveau: true, ex: '', vue: 'document', rempli: false, S: { ...n.S, structure: '', sousTitre: '', adresse: '', telephone: '', email: '', prescripteur: '', qualification: '', numeroOrdre: '', logo: null, forme: 'carre', modele: 'medaillon', activite: '', couleurs: [] }, choix: [], commun: 'medaillon', choisi: false }; devine = false; $('logo2-info').textContent = ''; ecran('logo'); };
$('c-nouveau').onclick = () => { const c = lireC().liste[0]; if (c) { const s = design(c); E.S = s.S; E.nouveau = false; E.ex = ''; poserPartout(baseDe(E.S.modele)); E.choix = []; ecran('doc'); } else $('p-nouveau').onclick(); };
$('p-etudiant').onclick = () => { $('p-nouveau').onclick(); E.S.activite = 'etudiant'; ecran('doc'); };
$('p-exemple').onclick = () => { E = neuf(); ecran('atelier'); };
$('v-doc').onclick = () => ecran('doc');
let devine = false, attente = 0; // le nom règle l'activité tant que le client ne l'a pas choisie lui-même
$('structure2').addEventListener('input', e => { E.S.structure = e.target.value; clearTimeout(attente); attente = setTimeout(() => { if (devine || !E.S.activite) { const k = Conseils.deviner(E.S.structure); if (k || devine) { choisirActivite(k); devine = !!k; } } if (E.ecran === 'logo') { dessinerConseils(); dessinerTextes(); refaireTexte(); } garder(); }, 260); });
$('g-metier').addEventListener('click', e => { const j = e.target.closest('[data-j]')?.dataset.j; if (!j) return; devine = false; choisirActivite(j); dessiner(); garder(); viser('g-metier', j); });
$('combis').addEventListener('click', e => { const i = e.target.closest('[data-c]')?.dataset.c; if (!i) return; [, E.S.c1, E.S.c2] = combis()[i]; refaireTexte(); dessiner(); garder(); $('combis').querySelector(`[data-c="${i}"]`).focus({ preventScroll: true }); });
$('demos').innerHTML = Object.entries(DEMOS).map(([k, [n]]) => `<button type="button" class="b" data-l="${k}">${n}</button>`).join('');
$('demos').addEventListener('click', e => { const k = e.target.dataset.l; if (!k) return; Object.assign(E.S, { logo: k, forme: FORMES[k] ? k : k === 'symbole' ? 'rond' : 'large', c1: DEMOS[k][1], c2: DEMOS[k][2], couleurs: DEMOS[k].slice(1), origine: '', styleTexte: '' }); $('logo2-info').textContent = 'Logo d’essai.'; dessiner(); garder(); });
$('formes').addEventListener('click', e => { const k = e.target.dataset.f; if (k) { E.S.forme = k; dessiner(); garder(); } });
for (const t of ['dragover', 'drop']) $('depot').addEventListener(t, e => { e.preventDefault(); if (t === 'drop') charger(e.dataTransfer.files[0], 'logo2-info'); });
$('g-doc').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; const k = b.dataset.d; if (k) E.choix = E.choix.includes(k) ? E.choix.filter(d => d !== k) : [...E.choix, k]; else E.choix = [...new Set([...E.choix, ...Conseils.docs(E.S.activite).map(d => d[0])])]; suiteDocs(); garder(); });
$('v-modele').onclick = () => { for (const d in E.mods) if (!E.choix.includes(d)) delete E.mods[d]; if (!E.choisi) { const d = E.choix.find(commune) || E.choix[0]; poserDoc(d); poserPartout(mods()[0].id); E.choisi = false; } poserDoc(E.choix[0]); portee = 'tous'; ecran('modele'); };
$('v-atelier').onclick = () => { E.choisi = true; E.vue = 'document'; ecran('atelier'); };
$('portee').addEventListener('click', e => { const t = e.target.closest('[data-t]')?.dataset.t; if (!t) return; portee = t; dessiner(); garder(); $('portee').querySelector(`[data-t="${t}"]`).focus({ preventScroll: true }); });
$('s-modele').addEventListener('click', e => { if ('commun' in e.target.dataset) { delete E.mods[portee]; dessiner(); garder(); } });
$('g-modele').addEventListener('click', e => { const j = e.target.closest('[data-j]')?.dataset.j; if (j) { choisir(j); if (E.doc === 'visite' && !plusieurs() && !E.choisi) { poserPartout(mods()[0].id); E.choisi = false; } dessiner(); garder(); return viser('g-modele', j); } const q = e.target.closest('[data-s],[data-y]'); if (q) { if ('s' in q.dataset) E.D[E.doc].style = q.dataset.s; else if (q.dataset.y) choisirType(q.dataset.y); if (plusieurs()) { dessiner(); return garder(); } E.vue = 'document'; return ecran('atelier'); } const b = e.target.closest('[data-m]'); if (!b) return; const m = b.dataset.m; if (partout()) poserPartout(m); else poserModele(m); if (plusieurs()) { dessiner(); garder(); return $('g-modele').querySelector(`[data-m="${m}"]`).focus({ preventScroll: true }); } E.vue = 'document'; ecran('atelier'); });

/* --- Démarrage --- */
$('logo-bibou').src = LOGOS.bibou; $('v-tout').textContent = `${L.length} documents`;
$('exemples').innerHTML = Object.entries(NOMS).map(([k, n]) => `<button type="button" class="b" data-ex="${k}">${n}</button>`).join('');
const gr = [...new Set(L.map(d => d.groupe))]; $('doc').innerHTML = gr.map(g => `<optgroup label="${g}">${L.filter(d => d.groupe === g).map(d => `<option value="${d.id}">${d.nom}</option>`).join('')}</optgroup>`).join('');
$('police').innerHTML = Object.entries(FAMILLES).map(([k, v]) => `<option value="${k}">${v.nom}</option>`).join('');
$('modes').innerHTML = Object.entries(MODES).map(([k, [a, b]], i) => `<label><input type="radio" name="mode" id="mode-${k}" value="${k}"${i ? '' : ' checked'}><span><b>${a}</b><small>${b}</small></span></label>`).join('');
async function demarrer(repris) {
  let x = repris?.E; if (!x) try { x = JSON.parse(localStorage.getItem(CLE)); } catch { /* rien d'enregistré */ }
  E = reprendre(x); if (repris) for (const k of ['m-texte', 'm-contact']) if (repris[k]) $(k).value = repris[k];
  const dec = b => Uint8Array.from(atob(b), c => c.charCodeAt(0)).buffer;
  await Promise.all([...Object.entries(POLICES).map(([k, v]) => [k, dec(v)]), ['Manuscrit', dec(MANUSCRIT.split(',')[1])], ['Fraunces', dec(FRAUNCES.split(',')[1])]].map(async ([k, b]) => { const p = new FontFace(k, b); document.fonts.add(await p.load()); }));
  ecran(E.ecran, false); let l = innerWidth; addEventListener('resize', () => { if (E.ecran === 'atelier' && E.vue === 'document' && (innerWidth !== l || innerWidth > 1000)) { l = innerWidth; bientot(); } });
  if (dansClaude) { dl = await window.claude.use('downloads').catch(() => null); barre(); if (E.ecran === 'commandes') dessiner(); }
}
const h = window.claude?.hot; h?.snapshot?.(() => E ? { E, 'm-texte': $('m-texte').value, 'm-contact': $('m-contact').value } : {});
if (h?.ready) h.ready(demarrer); else demarrer(h?.data?.E ? h.data : null);
let encre = 0; Encre.pret = () => { clearTimeout(encre); encre = setTimeout(() => { if (!E) return; dessiner(); if ($('d-commande').open) lignes(); }, 60); };
window.Papeterie = { get etat() { return E; }, reglages, dessiner, remplir };
})();
