/* Les documents. Chacun donne son format fini (L × H, en mm), ses réglages et ses pages.
   Tout est vierge : aucun champ de l'outil ne reçoit le nom ni la santé d'un patient. */
(() => {
const { Page, PT } = Moteur, X = Modeles;
const num = (d, i) => String((+d.debut || 1) + i).padStart(6, '0');
const T = (id, nom, def, a = {}) => ({ id, nom, def, ...a });
const titre = def => T('titre', 'Titre imprimé', def);
const choixType = (k, nom, def) => T('type', nom, def, { type: 'choix', choix: Object.entries(typeof k === 'string' ? Types[k] : k).map(([c, t]) => [c, t.nom]) });
const FORMATS = { a6: [105, 148, 'A6, 105 × 148 mm'], a5: [148, 210, 'A5, 148 × 210 mm'], b5: [175, 250, 'B5, 175 × 250 mm'], a4: [210, 297, 'A4, 210 × 297 mm'] };
const format = (def, ...l) => T('format', 'Format', def, { type: 'choix', choix: l.map(k => [k, FORMATS[k][2]]) }), taille = d => FORMATS[d.format]?.slice(0, 2) || FORMATS.a5;
const debut = T('debut', 'Premier numéro', 1, { type: 'nombre' });

/* Bas de page signé : lieu, date, signature et cachet. */
function signature(p, z, y, S, lib = 'Signature et cachet', k = 1) {
  const w = z.w / 2; p.champ('Fait à', z.x, y, w * .52, S.ville || 'Bamako'); p.champ('le', z.x + w * .55, y, w * .42, '12 / 01 / 2027');
  p.t(lib, z.x + z.w, y, 8.5 * k, { f: 'S', a: 'end' });
  if (S.exemple) p.g(`translate(${z.x + z.w - 24} ${y + 11}) rotate(-7)`, () => { p.c(0, 0, 8, null, { t: '#3b4fae', e: .45 }); p.c(0, 0, 6.6, null, { t: '#3b4fae', e: .2 }); p.t('CACHET', 0, 1, 6.5, { f: 'B', c: '#3b4fae', a: 'middle' }); p.d('M-13 4C-8 -9 -5 -8 -6 1S0 6 3 -3S8 -4 7 2S14 4 18 -2', null, { t: '#1f3a8f', e: .4 }); });
}
const patient = (p, z, y, S, complet) => {
  p.champ('Nom et prénom', z.x, y, z.w, 'Aminata Exemple'); y += 7;
  p.champ('Âge', z.x, y, z.w * .3, '34 ans'); p.champ('Sexe', z.x + z.w * .34, y, z.w * .26, 'F'); p.champ('Poids', z.x + z.w * .64, y, z.w * .36, '61 kg');
  if (complet) { y += 7; p.champ('Adresse', z.x, y, z.w * .56, 'Quartier, rue, porte'); p.champ('Tél.', z.x + z.w * .6, y, z.w * .4, '00 00 00 00'); }
  return y + 7;
};
const liste = t => String(t || '').split('\n').map(s => s.trim()).filter(Boolean);
/* « Libellé : 2 » donne une colonne deux fois plus large qu'une colonne simple. */
const colonnes = t => liste(t).map(s => { const m = s.match(/^(.*?)\s*:\s*([\d.,]+)$/); return m ? [m[1], Math.max(.3, parseFloat(m[2].replace(',', '.')) || 1)] : [s, 1]; }).slice(0, 20);

const { REGISTRES } = Types, { poser, tableGroupee } = Blocs;
/* Coupe une liste de colonnes en deux pages de largeur voisine, sans séparer un groupe. */
function partager(t) {
  const l = liste(t), c = colonnes(t), tot = c.reduce((s, q) => s + q[1], 0), g = i => (l[i] || '').includes('>') && l[i].split('>')[0].trim(); let m = 0, k = 1, best = 1e9; if (c.length < 7) return [t];
  for (let i = 0; i < c.length - 1; i++) { m += c[i][1]; if (g(i) && g(i) === g(i + 1)) continue; const e = Math.abs(m - tot / 2); if (e < best) { best = e; k = i + 1; } } return [l.slice(0, k).join('\n'), l.slice(k).join('\n')];
}
const EX_REG = { consultations: [['1', '12/01', 'Aminata Exemple', '34', 'F', 'Quartier A', 'Fièvre, toux', 'À préciser', 'Voir ordonnance', 'Revoir J+3'], ['2', '12/01', 'Moussa Exemple', '52', 'M', 'Quartier B', 'Contrôle', 'Stable', 'Idem', '']],
  caisse: [['12/01', '000101', 'Consultations du matin', '45 000', '', '45 000', 'OK'], ['12/01', '', 'Achat de gants', '', '12 500', '32 500', 'OK']] };

const VACCINS = 'Naissance : BCG, Polio oral 0, Hépatite B 0\n6 semaines : Penta 1, Polio oral 1, Pneumo 1, Rota 1\n10 semaines : Penta 2, Polio oral 2, Pneumo 2, Rota 2\n14 semaines : Penta 3, Polio oral 3, Pneumo 3, Polio injectable 1\n9 mois : Rougeole-rubéole 1, Fièvre jaune, Méningite A\n15 mois : Rougeole-rubéole 2';
const EXAMENS = 'Hématologie : NFS, Groupage et rhésus, Goutte épaisse, TDR paludisme, VS, Taux de prothrombine\nBiochimie : Glycémie, Créatinine, Urée, Transaminases, Cholestérol, Acide urique\nSérologie : HIV, Ag HBs, Ac anti-HCV, TPHA / VDRL, Widal, Toxoplasmose\nUrines et selles : ECBU, Albumine et sucre, Test de grossesse, Selles KOP\nImagerie : Échographie, Radiographie, Scanner, ECG';
const groupes = t => liste(t).map(s => { const i = s.indexOf(':'); return i < 0 ? [s, []] : [s.slice(0, i).trim(), s.slice(i + 1).split(',').map(v => v.trim()).filter(Boolean)]; });

/* Nom, slogan et titre centrés dans une zone, quand le logo a son propre emplacement. */
function textes(p, S, z, sous) {
  const nom = S.afficherNom !== false, g = p.H > p.L || p.L > 150; let pn = g ? 20 : 12, li, ht; const mes = () => { li = nom ? p.coupe(S.structure, z.w, pn, 'T') : []; ht = li.length * pn * PT * 1.15 + (nom && S.sousTitre ? pn * .62 * PT * 1.7 : 0) + (sous ? pn * .95 * PT * 1.7 : 0); }; mes();
  while ((li.length > 3 || ht > z.h || li.some(t => p.lg(t, pn, 'T') > z.w)) && pn > 5) { pn *= .95; mes(); }
  let y = z.y + (z.h - ht) / 2; const x = z.x + z.w / 2; for (const t of li) { y += pn * PT * .95; p.t(t, x, y, pn, { f: 'T', a: 'middle', c: z.c || S.e1, max: z.w }); y += pn * PT * .2; }
  if (nom && S.sousTitre) { y += pn * .62 * PT * 1.25; p.t(S.sousTitre, x, y, pn * .62, { a: 'middle', c: '#4a4a45', max: z.w }); y += pn * .62 * PT * .45; }
  if (sous) p.t(sous, x, y + pn * .95 * PT * 1.35, pn * .95, { f: 'T', a: 'middle', c: S.e2, max: z.w });
}
/* Face « marque » d'une carte ou d'une couverture. */
function face(p, S, sous) {
  const z = X.liste[S.modele].decor(p, S, 'recto'), L = S.logo; if (z.med) { p.medaillon(z.med[0], z.med[1], z.med[2], z.med[3] ? { t: z.med[3] } : {}); return textes(p, S, z, sous); }
  const haut = p.H > p.L || p.L > 150, nom = S.afficherNom !== false;
  let hl = z.h * (sous || nom ? (haut ? .34 : sous ? .36 : .5) : .7), wl = z.w * (haut ? .8 : .72); if (L) { const k = Math.min(wl / L.w, hl / L.h); wl = L.w * k; hl = L.h * k; } else wl = hl = Math.min(hl, z.w * .34);
  let pn = haut ? 19 : 11.5, li = nom ? p.coupe(S.structure, z.w, pn, 'T') : []; while (li.length > 2 && pn > 5) { pn *= .94; li = p.coupe(S.structure, z.w, pn, 'T'); }
  const hn = li.length * pn * PT * 1.15 + (nom && S.sousTitre ? pn * .68 * PT * 1.3 : 0), hs = sous ? (haut ? 24 : 7) : 0, g = haut ? 7 : 3.4;
  let y = z.y + (z.h - hl - (nom ? hn + g : 0) - hs) / 2; const cx = z.x + z.w / 2, pad = z.pastille ? Math.max(1.8, hl * .16) : 0;
  if (pad && (S.forme === 'rond' || S.forme === 'ovale')) p.medaillon(cx, y + hl / 2, hl / 2 + pad); else { if (pad) p.r(cx - wl / 2 - pad, y - pad, wl + 2 * pad, hl + 2 * pad, '#ffffff', { rx: pad }); p.logo(cx - wl / 2, y, wl, hl, 'middle'); } y += hl + g + pad;
  for (const s of li) { y += pn * PT * .95; p.t(s, cx, y, pn, { f: 'T', a: 'middle', c: z.c || S.e1, max: z.w }); y += pn * PT * .2; }
  if (nom && S.sousTitre) { y += pn * .68 * PT * .9; p.t(S.sousTitre, cx, y, pn * .68, { a: 'middle', c: z.cs || '#4a4a45', max: z.w }); }
  if (sous) { y += haut ? 13 : 5.2; p.t(sous, cx, y, haut ? 21 : 9.5, { f: 'T', a: 'middle', c: z.c || S.e2, max: z.w }); }
}
const rubrique = (p, S, z, y, t) => { p.t(t, z.x, y, 9.5, { f: 'B', c: S.e1 }); p.l(z.x, y + 1.5, z.x + z.w, y + 1.5, S.m1, .3); return y + 7.5; };
const lignes = (p, x, y, w, h, pas) => { for (let v = y; v <= y + h + .01; v += pas) p.l(x, v, x + w, v, '#c4c4bd', .18); };

/* Extérieur d'une carte pliée : la couverture à droite, les conseils à gauche. */
function dosPlie(S, d) {
  const ext = new Page(210, 148, S), c = new Page(105, 148, S); face(c, S, d.titre);
  ext.g('translate(105 0)', () => ext.o.push(c.svg())); ext.r(-3, -3, 108, 154, '#ffffff'); ext.r(-3, 141, 108, 10, S.c1); ext.r(-3, 139.8, 108, 1.2, S.c2);
  let y = 17; const m = 10, w = 85; ext.t('Conseils', m, y, 14, { f: 'T', c: S.e1 }); y += 9;
  for (const t of liste(d.note)) { ext.c(m + 1, y - 1.1, .9, S.c2); y = ext.w(t, m + 4, y, w - 4, 9, { lh: 1.4 }) + 2.4; }
  y += 5; ext.t('Prochains rendez-vous', m, y, 11, { f: 'T', c: S.e1 }); X.table(ext, S, m, y + 3, w, 44, [['Date', 1], ['Heure', .8], ['Motif', 2]], 7);
  let yc = 137 - X.contacts(S).length * 4.3; for (const t of X.contacts(S)) { ext.t(t, m, yc, 8, { max: w }); yc += 4.3; }
  return ext;
}

const DOCS = [
{ id: 'ordonnance', unite: 'carnet de 50', feuillets: 50, nom: 'Ordonnancier', detail: 'A5, B5 ou A4, numéroté', groupe: 'Soins', L: 148, H: 210, presc: 1, num: 1, types: Types.ordonnance, taille,
  opts: [choixType('ordonnance', 'Type d’ordonnance', 'generale'), titre('Ordonnance'), format('a5', 'a5', 'b5', 'a4'), debut, T('disposition', 'Zone d’écriture', 'libre', { type: 'choix', choix: [['libre', 'Libre'], ['lignes', 'Avec des lignes'], ['tableau', 'Tableau : médicament, posologie, durée']] }), T('note', 'Message en bas', 'Rapportez cette ordonnance à votre prochaine consultation.')],
  pages(S, d, i) {
    const p = new Page(...taille(d), S), ty = Types.ordonnance[d.type] || Types.ordonnance.generale, z = X.cadre(p, S, { prescripteur: 1, filigrane: !ty.blocs || ty.blocs.some(b => b.rp) }); let y = X.titre(p, S, z, d.titre, num(d, i)) + 1;
    if (ty.blocs) { if (ty.patient === 0) y -= 4.4; else y = patient(p, z, y, S) - 3.4; const fin = z.y + z.h - (d.note ? 28 : 24); poser(p, S, ty.blocs, z.x, y, z.w, fin - 3, { disposition: d.disposition }); signature(p, z, fin + 2, S); if (d.note) p.t(d.note, z.x, z.y + z.h - 1, 7.4, { c: '#55554f', max: z.w * .62 }); return [p]; }
    y = patient(p, z, y, S);
    const bas = z.y + z.h - (d.note ? 28 : 24), tab = d.disposition === 'tableau'; if (tab) X.table(p, S, z.x, y - 1, z.w, bas - y - 6, [['Médicament', 2.6], ['Posologie', 2], ['Durée', 1], ['Qté', .7]], 10, [['Paracétamol 500 mg', '1 cp, 3 fois / jour', '3 jours', '1 bte'], ['Sérum physiologique', 'Matin et soir', '7 jours', '1 fl.']], { pe: 13 }); else p.t('Rp/', z.x, y + 3.5, 15, { f: 'T', c: S.e2 });
    if (d.disposition === 'lignes') lignes(p, z.x, y + 12, z.w, bas - y - 15, 8);
    if (S.exemple && !tab) ['1. Paracétamol 500 mg, comprimés', '     1 comprimé 3 fois par jour, 3 jours', '2. Sérum physiologique', '     Lavage de nez matin et soir'].forEach((t, j) => p.main(t, z.x + 4, y + 11.2 + j * 8, 15, z.w - 6));
    signature(p, z, bas + 2, S); if (d.note) p.t(d.note, z.x, z.y + z.h - 1, 7.4, { c: '#55554f', max: z.w * .62 }); return [p];
  } },
{ id: 'examens', unite: 'carnet de 50', nom: 'Demande d’examens', detail: 'A5, cases à cocher', groupe: 'Soins', L: 148, H: 210, presc: 1,
  opts: [titre('Demande d’examens'), T('examens', 'Examens (une rubrique par ligne)', EXAMENS, { type: 'long' })],
  pages(S, d) {
    const p = new Page(148, 210, S), z = X.cadre(p, S, { prescripteur: 1 }); let y = patient(p, z, X.titre(p, S, z, d.titre) + 1, S);
    const bas = z.y + z.h - 23; p.champ('Renseignements cliniques', z.x, y, z.w, 'Bilan de contrôle'); y += 6;
    const g = groupes(d.examens), tot = g.reduce((s, [, e]) => s + 1.25 + Math.ceil(e.length / 2), 0), pas = Math.min(5.6, (bas - y - 9) / Math.max(1, tot)), pt = Math.min(8.4, pas / PT * .62); let n = 0;
    for (const [t, e] of g) { y += pas * .9; p.t(t, z.x, y, pt * 1.05, { f: 'B', c: S.e1, max: z.w }); y += pas * .35;
      e.forEach((v, i) => { const x = z.x + (i % 2) * z.w / 2, yy = y + (Math.floor(i / 2) + .7) * pas, c = pt * PT * .92; p.r(x, yy - c * .9, c, c, '#ffffff', { t: '#55554f', e: .22 }); p.t(v, x + c + 1.6, yy, pt, { max: z.w / 2 - c - 4 }); if (S.exemple && [0, 6].includes(n)) p.d(`M${x + .4} ${yy - c * .4}l${c * .35} ${c * .4}l${c * .7} ${-c * 1.1}`, null, { t: '#1f3a8f', e: .5 }); n++; });
      y += Math.ceil(e.length / 2) * pas; }
    p.champ('Autres', z.x, Math.min(y + 7, bas - 3), z.w); signature(p, z, bas + 5, S); return [p];
  } },
{ id: 'certificat', unite: 'carnet de 50', nom: 'Certificat', detail: 'A5 ou A4', groupe: 'Soins', L: 148, H: 210, presc: 1, types: Types.certificat, taille,
  opts: [choixType('certificat', 'Type de certificat', 'medical'), titre('Certificat médical'), format('a5', 'a5', 'a4'), T('texte', 'Texte de fin', Types.certificat.medical.set.texte, { type: 'long', rang: 4 })],
  pages(S, d) {
    const p = new Page(...taille(d), S), ty = Types.certificat[d.type] || Types.certificat.medical, z = X.cadre(p, S, { prescripteur: 1, filigrane: 1 }), y = X.titre(p, S, z, d.titre, '', { pt: d.titre.length > 24 ? 14 : 17 }), pt = 8.6;
    const bas = z.y + z.h - 24, nt = p.coupe(d.texte, z.w, pt).length * pt * PT * 1.4; poser(p, S, [{ c: [['Je soussigné(e), Docteur', 1, S.prescripteur.replace(/^Dr\.?\s*/i, '')]] }, { p: ty.avant }, ...ty.blocs], z.x, y, z.w, bas - nt - 6, { pas: 9.2, pt: 9, mini: 9 });
    p.w(d.texte, z.x, bas - nt, z.w, pt, { lh: 1.4 }); signature(p, z, bas + 4, S); return [p];
  } },
{ id: 'resultats', unite: 'carnet de 50', nom: 'Résultats d’analyses', detail: 'A5 ou A4, laboratoire', groupe: 'Soins', L: 148, H: 210, types: Types.resultats, taille,
  opts: [choixType('resultats', 'Type d’analyses', 'nfs'), titre(Types.resultats.nfs.set.titre), format('a5', 'a5', 'a4'), T('examens', 'Examens (un par ligne, « nom : unité »)', Types.resultats.nfs.set.examens, { type: 'long', aide: 'Les valeurs de référence sont laissées vides : elles dépendent des appareils de votre laboratoire.' })],
  pages(S, d) {
    const p = new Page(...taille(d), S), z = X.cadre(p, S, {}), y = X.titre(p, S, z, d.titre, '', { pt: 15 }) - 3, l = liste(d.examens).slice(0, 24).map(t => { const i = t.lastIndexOf(':'); return i < 0 ? [t] : [t.slice(0, i).trim(), '', t.slice(i + 1).trim()]; });
    const v = poser(p, S, [{ c: [['Nom et prénom', .66, 'Aminata Exemple'], ['N°', .34, '000124']] }, { c: [['Âge', .3, '34 ans'], ['Sexe', .22, 'F'], ['Prescripteur', .48, 'Dr Exemple']] }, { c: [['Prélevé le', .5, '12/01/27'], ['Rendu le', .5, '13/01/27']] }], z.x, y, z.w, y + 23) + 1, bas = z.y + z.h - 38, he = 7;
    X.table(p, S, z.x, v, z.w, bas - v, [['Examen', 2.3], ['Résultat', 1.4], ['Unité', .8], ['Valeurs de référence', 1.5]], l.length ? (bas - v - he) / l.length : 8, l.length ? [] : [['Exemple', '', '', '']], { imprime: l, he, ptl: Math.min(8.4, (bas - v - he) / Math.max(1, l.length) * 1.7) });
    poser(p, S, [{ z: 'Conclusion du biologiste', f: 1, ex: '' }], z.x, bas + 3, z.w, z.y + z.h - 14); p.champ('Date', z.x, z.y + z.h - 9, z.w * .34, '13/01/27'); p.t('Signature et cachet', z.x + z.w, z.y + z.h - 9, 8.5, { f: 'S', a: 'end' }); return [p];
  } },
{ id: 'reference', unite: 'carnet de 50', feuillets: 50, nom: 'Fiche de référence', detail: 'A5, avec contre-référence', groupe: 'Soins', L: 148, H: 210, presc: 1, num: 1,
  opts: [titre('Fiche de référence / évacuation'), debut],
  pages(S, d, i) {
    const p = new Page(148, 210, S), z = X.cadre(p, S, { prescripteur: 1 }); let y = X.titre(p, S, z, d.titre, num(d, i), { pt: 14 }) + 1;
    p.champ('Structure de destination', z.x, y, z.w, 'Hôpital de destination'); y += 7; y = patient(p, z, y, S);
    p.champ('Date et heure de départ', z.x, y, z.w * .56, '12/01 à 10 h 30'); p.champ('Transport', z.x + z.w * .6, y, z.w * .4, 'Ambulance'); y += 7;
    p.champ('TA', z.x, y, z.w * .22, '12/7'); p.champ('Pouls', z.x + z.w * .26, y, z.w * .2, '82'); p.champ('T°', z.x + z.w * .5, y, z.w * .2, '37,2'); p.champ('SpO2', z.x + z.w * .74, y, z.w * .26, '98 %'); y += 8;
    const bas = z.y + z.h - 23, h = (bas - y) / 3; [['Motif de la référence', 'Avis spécialisé'], ['Traitement déjà reçu', 'Voir ordonnance jointe'], ['Contre-référence (à renvoyer à la structure)', '']].forEach(([t, e], j) => { const yy = y + j * h; p.r(z.x, yy, z.w, h - 2.5, j === 2 ? S.p1 : '#ffffff', { t: S.m1, e: .3, rx: 1.2 }); p.t(t, z.x + 2.5, yy + 4.6, 8.4, { f: 'S', c: S.e1, max: z.w - 5 }); p.main(e, z.x + 4, yy + 11, 14, z.w - 8); });
    signature(p, z, bas + 4, S); return [p];
  } },
{ id: 'dossier', unite: 'lot de 100 fiches', feuillets: 100, nom: 'Fiche patient', detail: 'A4, dossier de suivi', groupe: 'Soins', L: 210, H: 297, num: 1,
  opts: [titre('Fiche patient'), debut],
  pages(S, d, i) {
    const p = new Page(210, 297, S), z = X.cadre(p, S, {}); let y = X.titre(p, S, z, d.titre, num(d, i)) + 1; const a = z.w * .54, b = z.x + z.w * .58, c = z.w * .42;
    y = rubrique(p, S, z, y, 'Identité'); p.champ('Nom et prénom', z.x, y, a, 'Aminata Exemple'); p.champ('Date de naissance', b, y, c, '04/03/1992'); y += 8; p.champ('Adresse', z.x, y, a, 'Quartier, rue, porte'); p.champ('Téléphone', b, y, c, '00 00 00 00'); y += 8; p.champ('Profession', z.x, y, a, 'Commerçante'); p.champ('Sexe', b, y, c * .4, 'F'); p.champ('Groupe', b + c * .46, y, c * .54, 'O+'); y += 8; p.champ('Personne à prévenir', z.x, y, a, 'Moussa Exemple'); p.champ('Téléphone', b, y, c, '00 00 00 00'); y += 11;
    y = rubrique(p, S, z, y, 'Antécédents et allergies'); [['Médicaux', 'Néant'], ['Chirurgicaux', 'Néant'], ['Familiaux', ''], ['Allergies', 'Aucune connue']].forEach(([t, e], j) => { p.champ(t, j % 2 ? z.x + z.w * .52 : z.x, y, z.w * .48, e); if (j % 2) y += 8; }); y += 3;
    y = rubrique(p, S, z, y, 'Consultations') - 3; X.table(p, S, z.x, y, z.w, z.y + z.h - y - 1, [['Date', 1], ['TA', .7], ['Poids', .7], ['T°', .6], ['Motif et examen', 3], ['Conduite à tenir', 2.6], ['Visa', .9]], 11, [['12/01', '12/7', '61', '37', 'Contrôle annuel', 'Bilan demandé', '']]); return [p];
  } },
{ id: 'fiche', unite: 'lot de 100 fiches', nom: 'Fiches de service', detail: 'A4, surveillance, sortie, CPN…', groupe: 'Soins', L: 210, H: 297, types: Types.fiche,
  opts: [choixType('fiche', 'Type de fiche', 'surveillance'), titre(Types.fiche.surveillance.set.titre)],
  pages(S, d) { const p = new Page(210, 297, S), z = X.cadre(p, S, {}), y = X.titre(p, S, z, d.titre) - 3; poser(p, S, (Types.fiche[d.type] || Types.fiche.surveillance).blocs, z.x, y, z.w, z.y + z.h, { pas: 8, pt: 9, mini: 18 }); return [p]; } },
{ id: 'rendezvous', unite: 'boîte de 100', nom: 'Carte de rendez-vous', detail: '85 × 55 mm, recto verso', groupe: 'Cartes', L: 85, H: 55, rv: 1,
  opts: [titre('Carte de rendez-vous'), T('note', 'Message en bas', 'En cas d’empêchement, prévenez-nous 24 h avant.')],
  pages(S, d) {
    const r = new Page(85, 55, S); face(r, S, d.titre); const p = new Page(85, 55, S), z = X.liste[S.modele].decor(p, S, 'verso');
    p.champ('Nom', z.x, z.y + 3.6, z.w - (z.coin ? z.coin * 1.5 : 0), 'Aminata Exemple', { pt: 7.5 }); const b = z.y + z.h; p.t([d.note, S.telephone].filter(Boolean).join(' '), z.x, b - .6, 6.2, { c: '#3f3f3a', max: z.w });
    X.table(p, S, z.x, z.y + 7, z.w, z.h - 11, [['Date', 1.1], ['Heure', .9], ['Motif', 2.2], ['Praticien', 1.7]], 5.4, [['12/01', '9 h', 'Contrôle', 'Dr Exemple'], ['26/01', '10 h 30', 'Résultats', 'Dr Exemple']], { pt: 6.8, pe: 9.5 }); return [r, p];
  } },
{ id: 'cartesante', unite: 'boîte de 100', nom: 'Carte de santé', detail: '85 × 55 mm, recto verso', groupe: 'Cartes', L: 85, H: 55, rv: 1, types: Types.cartesante,
  opts: [choixType('cartesante', 'Type de carte', 'patient'), titre(Types.cartesante.patient.set.titre)],
  pages(S, d) {
    const ty = Types.cartesante[d.type] || Types.cartesante.patient, r = new Page(85, 55, S), p = new Page(85, 55, S); face(r, S, d.titre); const z = X.liste[S.modele].decor(p, S, 'verso'), b = z.y + z.h, coin = z.coin ? z.coin * .9 : 0;
    const [un, ...suite] = ty.blocs, y = poser(p, S, [un], z.x, z.y - .5, z.w - coin, z.y + 7, { pas: 6.6, pt: 7.5 }); poser(p, S, suite, z.x, y, z.w, b - 3.4, { pas: 6.6, pt: 7.5, he: 5, ptt: 6.8, large: 1 }); p.t([ty.note, S.telephone].filter(Boolean).join(' '), z.x, b - .6, 6.2, { c: '#3f3f3a', max: z.w }); return [r, p];
  } },
{ id: 'suivi', unite: 'lot de 100', nom: 'Carnet de suivi', detail: 'A5 plié en A6, recto verso', groupe: 'Cartes', L: 210, H: 148, rv: 1, pli: 1, types: Types.suivi,
  opts: [choixType('suivi', 'Type de suivi', 'tension'), titre(Types.suivi.tension.set.titre), T('note', 'Conseils au dos', Types.suivi.tension.set.note, { type: 'long', aide: 'À faire relire par un soignant avant d’imprimer.' })],
  pages(S, d) {
    const ty = Types.suivi[d.type] || Types.suivi.tension, p = new Page(210, 148, S); p.r(-3, -3, 216, 9.5, S.c1); p.r(-3, 6.5, 216, 1, S.c2); p.t(d.titre, 10, 16.5, 12, { f: 'T', c: S.e1, max: 86 }); poser(p, S, ty.gauche, 10, 18.5, 87, 142, { pas: 7.4, pt: 8.2 });
    X.table(p, S, 113, 13, 87, 128, ty.droite, 7.4, ty.ex, { pe: 11, pt: 7.2 }); return [dosPlie(S, d), p];
  } },
{ id: 'vaccination', unite: 'lot de 100', nom: 'Carte de vaccination', detail: 'A5 plié en A6, recto verso', groupe: 'Cartes', L: 210, H: 148, rv: 1, pli: 1,
  opts: [titre('Carte de vaccination'), T('vaccins', 'Calendrier (âge : vaccins)', VACCINS, { type: 'long', aide: 'Exemple à faire valider : suivez le calendrier officiel en vigueur.' }), T('note', 'Conseils au dos', 'Présentez cette carte à chaque visite.\nGardez-la à l’abri de l’eau.\nUne fièvre légère peut suivre un vaccin : en cas de doute, consultez.', { type: 'long' })],
  pages(S, d) {
    const ext = dosPlie(S, d); let y;
    const p = new Page(210, 148, S); p.r(-3, -3, 216, 9.5, S.c1); p.r(-3, 6.5, 216, 1, S.c2); y = 16;
    const z1 = { x: 10, w: 87 }; p.t('Identité de l’enfant', 10, y, 12, { f: 'T', c: S.e1 }); y += 8;
    p.champ('Nom et prénom', 10, y, 87, 'Bébé Exemple'); y += 7; p.champ('Né(e) le', 10, y, 50, '02/01/2027'); p.champ('Sexe', 63, y, 34, 'F'); y += 7; p.champ('Mère', 10, y, 87, 'Aminata Exemple'); y += 7; p.champ('Père', 10, y, 87, 'Moussa Exemple'); y += 7; p.champ('Adresse', 10, y, 50, 'Quartier'); p.champ('Tél.', 63, y, 34, '00 00 00 00'); y += 7;
    const v = groupes(d.vaccins).flatMap(([a, l]) => l.map((x, i) => [i ? '' : a, x])), hG = 141 - y, hD = 128, n1 = Math.max(1, Math.round((v.length + 2) * hG / (hG + hD)) - 1);
    const cols = [['Âge', 1.25], ['Vaccin', 1.75], ['Date', 1.1], ['N° de lot', 1], ['Visa', .8]]; const g = v.slice(0, n1), dr = v.slice(n1); if (dr.length && !dr[0][0]) dr[0] = [[...g].reverse().find(r => r[0])?.[0] + ' (suite)', dr[0][1]];
    const he = 7; X.table(p, S, 10, y, z1.w, hG, cols, (hG - he) / Math.max(1, g.length), [['', '', '02/01', 'AB12', '']], { imprime: g, pe: 10.5, he, ptl: 7.4 }); if (dr.length) X.table(p, S, 113, 13, 87, hD, cols, (hD - he) / dr.length, [], { imprime: dr, he, ptl: 7.4 }); return [ext, p];
  } },
{ id: 'visite', unite: 'boîte de 100', nom: 'Carte de visite', detail: '85 × 55 mm, recto verso', groupe: 'Cartes', L: 85, H: 55, rv: 1,
  opts: [T('metier', 'Métier', 'medecin', { type: 'choix', choix: Object.entries(Sante.METIERS).map(([k, m]) => [k, m.nom]), aide: 'Remplit la fonction et les services, que vous pouvez corriger.' }), T('nom', 'Nom sur la carte', '', { aide: 'Vide : le nom du prescripteur.' }), T('fonction', 'Fonction', ''), T('tel', 'Téléphone direct', ''), T('services', 'Services', Sante.METIERS.medecin.services, { type: 'long', rang: 4, aide: 'Un par ligne. Pour les modèles Services, Contact direct et Badge.' }), T('heures', 'Heures d’ouverture', Sante.HEURES, { type: 'long', rang: 4, aide: 'Pour le modèle Horaires. Exemple : Samedi : 8 h à 13 h. Laissez « … » pour une ligne à remplir à la main.' })],
  pages(S, d) {
    const mod = X.liste[S.modele]; if (mod.visite) { const [a, b] = mod.portrait ? [55, 85] : [85, 55], q = new Page(a, b, S), t = new Page(a, b, S); mod.visite(q, t, S, Sante.carte(S, d)); return [q, t]; }
    const [Lc, Hc] = d.format === 'carre' ? [65, 65] : [85, 55], r = new Page(Lc, Hc, S); face(r, S); const p = new Page(Lc, Hc, S), z = X.liste[S.modele].decor(p, S, 'verso'), a = z.centre ? 'middle' : 'start', x = z.centre ? z.x + z.w / 2 : z.x;
    const nom = d.nom || S.prescripteur || 'Prénom Nom', fct = d.fonction || S.qualification, w = z.w - (z.coin && !z.centre ? z.coin * .9 : 0); let y = z.y + 6.2;
    p.t(nom, x, y, 13.5, { f: 'T', c: S.e1, a, max: w }); y += 5; p.t(fct, x, y, 8.6, { a, max: w }); y += 3.4; p.r(z.centre ? x - 5 : x, y, 10, .7, S.c2);
    const li = [d.tel || S.telephone, S.email, S.site, S.adresse].filter(Boolean), nm = S.structure; let yy = z.y + z.h - (li.length - 1) * 4 - 1; p.t(nm, x, yy - 4.4, 8.4, { f: 'B', a, max: z.w }); li.forEach(t => { p.t(t, x, yy, 7.8, { a, max: z.w }); yy += 4; }); return [r, p];
  } },
{ id: 'entete', unite: 'ramette de 500', nom: 'Papier à en-tête', detail: 'A4', groupe: 'Bureau', L: 210, H: 297,
  opts: [],
  pages(S) {
    const p = new Page(210, 297, S), z = X.cadre(p, S, { filigrane: 1 });
    if (S.exemple) { let y = z.y + 6; p.t('Bamako, le 12 janvier 2027', z.x + z.w, y, 10.5, { a: 'end' }); y += 16; p.t('Objet : exemple de courrier', z.x, y, 10.5, { f: 'S' }); y += 11; for (const t of ['Madame, Monsieur,', 'Ce texte montre comment votre courrier se place sur le papier à en-tête. Il n’est pas imprimé : la feuille livrée reste vierge.', 'Vous écrivez ensuite dans votre traitement de texte, ou à la main, dans la zone laissée libre entre l’en-tête et le pied de page.', 'Veuillez agréer, Madame, Monsieur, nos salutations distinguées.']) y = p.w(t, z.x, y, z.w, 10.5, { lh: 1.5 }) + 4; }
    return [p];
  } },
{ id: 'enveloppe', unite: 'lot de 100', nom: 'Enveloppe', detail: 'DL, 220 × 110 mm', groupe: 'Bureau', L: 220, H: 110,
  opts: [],
  pages(S) {
    const p = new Page(220, 110, S), m = S.modele; let x = 12;
    if (m === 'bandeau') { p.r(-3, 103, 226, 10, S.c1); p.r(-3, 101.6, 226, 1.4, S.c2); } else if (m === 'colonne') { p.r(-3, -3, 12, 116, S.c1); p.r(9, -3, 1.3, 116, S.c2); x = 17; } else if (m === 'epure') { p.l(12, 100, 208, 100, S.c1, .35); p.r(12, 99.4, 22, 1.2, S.c2); } else if (m === 'pouls') X.pouls(p, -3, 223, 98, 9, S.c2, .6); else if (m === 'officiel') { p.r(5, 5, 210, 100, null, { t: S.c1, e: .6 }); p.r(6.3, 6.3, 207.4, 97.4, null, { t: S.c2, e: .2 }); } else if (X.COINS[m]) X.miroir(p, 220, 110, () => X.COINS[m](p, S, 220, 25)); else if (m === 'bogolan') { X.bogolan(p, S, 103, 7); p.r(-3, 109.95, 226, 3.05, S.c1); } else if (m === 'rosace') { p.c(0, 110, 24, S.p1); p.c(-1, 111, 17, S.c1); } else if (m === 'ruban') { p.d('M196 -3H212V24L204 20L196 24Z', S.c1); } else if (m === 'bordure') { p.r(-3, -3, 226, 116, S.c1); p.r(4, 4, 212, 102, '#ffffff', { rx: 4 }); } else { p.r(-3, 105, 98, 8, S.c1); p.r(95, 105, 26, 8, S.c2); }
    X.identite(p, S, x, 11, 95, 17); let y = 35; for (const t of [S.adresse, S.telephone, S.email].filter(Boolean)) { p.t(t, x, y, 8, { max: 90 }); y += 4.2; }
    p.main('Madame Aminata Exemple', 118, 62, 19, 90); p.main('Quartier, rue, porte', 118, 71, 19, 90); p.main('Bamako', 118, 80, 19, 90); return [p];
  } },
{ id: 'registre', unite: 'registre de 200 pages', nom: 'Registre', detail: 'A4 horizontal ou vertical, avec couverture', groupe: 'Bureau', L: 297, H: 210, couverture: 1, types: Types.registre, taille: d => d.sens === 'vertical' ? [210, 297] : [297, 210],
  opts: [T('type', 'Type de registre', 'consultations', { type: 'choix', choix: Object.entries(REGISTRES).map(([k, v]) => [k, v[0]]) }), titre(''), T('sens', 'Sens des pages', 'paysage', { type: 'choix', choix: [['paysage', 'A4 horizontal'], ['vertical', 'A4 vertical, plus simple à relier']], aide: 'En vertical, les colonnes se partagent entre la page de gauche et celle de droite.' }), T('colonnes', 'Colonnes (nom : largeur)', '', { type: 'long', aide: '« Groupe > Colonne » réunit des colonnes. Une ligne « --- » passe à la page de droite.' }), T('ligne', 'Hauteur des lignes (mm)', 9, { type: 'nombre' })],
  REGISTRES,
  pages(S, d, i) {
    const [t, c] = REGISTRES[d.type] || REGISTRES.consultations, nom = d.titre || t, [L, H] = Documents.taille('registre', S, d), cv = new Page(L, H, S); face(cv, S, nom);
    let vues = String(d.colonnes || c).split(/^\s*-{3,}\s*$/m).slice(0, 2); if (L < H && vues.length < 2) vues = partager(vues[0]); const h = Math.max(5, +d.ligne || 9), double = vues.length > 1 ? { he: 9.4, groupes: vues.some(v => v.includes('>')) } : {}; // mêmes en-têtes à gauche et à droite : les lignes se suivent
    return [cv, ...vues.map((v, j) => { const p = new Page(L, H, S), z = X.cadre(p, S, { compact: 1 }), y = X.titre(p, S, z, vues.length > 1 ? `${nom}${j ? ' (suite)' : ''}` : nom, '', { pt: 13 }) - 1; p.t(`Page ${i * vues.length + j + 1}`, z.x + z.w - 2, y - 5.2, 8.5, { f: 'S', a: 'end', c: S.e2 }); tableGroupee(p, S, z.x, y, z.w, z.y + z.h - y, colonnes(v), h, d.colonnes ? [] : (EX_REG[d.type] || []).map(r => j ? r.slice(colonnes(vues[0]).length) : r), double); return p; })];
  } },
{ id: 'recu', unite: 'carnet de 50', feuillets: 50, nom: 'Carnet de reçus', detail: 'A6 avec souche, numéroté', groupe: 'Caisse', L: 190, H: 105, num: 1,
  opts: [titre('Reçu'), debut],
  pages(S, d, i) {
    const p = new Page(190, 105, S), q = new Page(148, 105, S), z = X.cadre(q, S, { compact: 1 }); let y = X.titre(q, S, z, d.titre, num(d, i), { pt: 13 }) + 1; const ex = ['Aminata Exemple', 'cinq mille francs CFA', 'Consultation'];
    const pas = Math.min(8, (z.y + z.h - y - 6) / 4); q.champ('Reçu de', z.x, y, z.w * .6, ex[0]); q.r(z.x + z.w * .65, y - 5, z.w * .35, 7.4, S.p1, { rx: 1.2, t: S.m1 }); q.t('FCFA', z.x + z.w - 2, y, 8, { f: 'S', a: 'end' }); q.main('5 000', z.x + z.w * .68, y + .2, 14, 20); y += pas; q.champ('La somme de', z.x, y, z.w, ex[1]); y += pas; q.champ('Pour', z.x, y, z.w, ex[2]); y += pas;
    q.champ('Reste à payer', z.x, y, z.w * .4, '0'); q.champ('le', z.x + z.w * .43, y, z.w * .22, '12/01/27'); q.t('Signature', z.x + z.w, y, 8.5, { f: 'S', a: 'end' });
    p.g('translate(42 0)', () => p.o.push(q.svg())); p.r(-3, -3, 45, 111, '#ffffff'); for (let v = -3; v < 108; v += 2.6) p.l(42, v, 42, v + 1.4, '#77776f', .25);
    p.t('Souche', 6, 11, 12, { f: 'T', c: S.e1 }); p.t(`N° ${num(d, i)}`, 6, 17, 9, { f: 'S', c: S.e2 }); [['Date', '12/01/27'], ['Nom', ex[0]], ['Motif', ex[2]], ['Montant', '5 000'], ['Reste', '0'], ['Visa', '']].forEach(([a, b], j) => p.champ(a, 6, 29 + j * 11, 30, b, { pt: 8 })); return [p];
  } },
{ id: 'facture', unite: 'carnet de 50', feuillets: 50, nom: 'Facture', detail: 'A5, numérotée', groupe: 'Caisse', L: 148, H: 210, num: 1,
  opts: [titre('Facture'), debut, T('note', 'Message en bas', 'Merci de votre confiance.')],
  pages: (S, d, i) => bon(S, d, i, 'Client', [['Consultation', '1', '5 000', '5 000'], ['Analyse', '1', '3 500', '3 500']], '8 500') },
{ id: 'commande', unite: 'carnet de 50', feuillets: 50, nom: 'Bon de commande', detail: 'A5, numéroté', groupe: 'Caisse', L: 148, H: 210, num: 1,
  opts: [titre('Bon de commande'), debut, T('note', 'Message en bas', 'Merci de rappeler ce numéro sur la facture.')],
  pages: (S, d, i) => bon(S, d, i, 'Fournisseur', [['Gants, boîte de 100', '10', '4 000', '40 000'], ['Compresses', '5', '2 000', '10 000']], '50 000') },
];
function bon(S, d, i, qui, ex, total) {
  const p = new Page(148, 210, S), z = X.cadre(p, S, {}); let y = X.titre(p, S, z, d.titre, num(d, i)) + 1;
  p.champ(qui, z.x, y, z.w * .62, qui === 'Client' ? 'Aminata Exemple' : 'Fournisseur Exemple'); p.champ('Date', z.x + z.w * .66, y, z.w * .34, '12/01/27'); y += 7; p.champ('Adresse', z.x, y, z.w * .62, 'Quartier, rue'); p.champ('Tél.', z.x + z.w * .66, y, z.w * .34, '00 00 00 00'); y += 6;
  const bas = z.y + z.h - 34; y = X.table(p, S, z.x, y, z.w, bas - y, [['Désignation', 3.6], ['Qté', .7], ['Prix unitaire', 1.3], ['Montant (FCFA)', 1.4]], 8, ex, { pe: 13 });
  p.r(z.x + z.w * .52, y + 2.5, z.w * .48, 8.6, S.c1, { rx: 1 }); p.t('Total (FCFA)', z.x + z.w * .52 + 2.5, y + 8, 9, { f: 'B', c: S.on1, max: z.w * .22 }); p.r(z.x + z.w * .76, y + 3.4, z.w * .24 - 1, 6.8, '#ffffff', { rx: .6 }); p.main(total, z.x + z.w * .78, y + 8.3, 14, z.w * .2);
  p.champ('Arrêté à', z.x, y + 18, z.w, 'en toutes lettres'); p.t(d.note, z.x, z.y + z.h - 1, 7.6, { c: '#55554f', max: z.w * .6 }); p.t('Signature et cachet', z.x + z.w, y + 25, 8.5, { f: 'S', a: 'end' }); return [p];
}

window.Documents = { liste: DOCS, par: Object.fromEntries(DOCS.map(d => [d.id, d])),
  /* Format fini d'un document, qui peut dépendre de ses réglages ou du modèle. */
  taille(id, S, d) { const q = DOCS.find(x => x.id === id); if (id === 'visite') { const m = X.liste[S.modele]; return m?.portrait ? [55, 85] : d.format === 'carre' && !m?.visite ? [65, 65] : [85, 55]; } return q.taille ? q.taille(d) : [q.L, q.H]; },
  /* 'ordre' : signé par un prescripteur ; 'structure' : au nom d'un établissement ; '' : libre. */
  controle(id, d) { const v = this.par[id].presc; return typeof v === 'function' ? v(d) : v ? 'ordre' : ''; },
  outils: { T, choixType, liste, face, poser },
  ajouter(l) { for (const d of l) { DOCS.push(d); this.par[d.id] = d; this.defauts[d.id] = Object.fromEntries(d.opts.map(o => [o.id, o.def])); } },
  /* Ajoute des réglages à tous les documents choisis par le filtre. */
  reglage(filtre, opts) { for (const d of DOCS.filter(filtre)) { d.opts.push(...opts); for (const o of opts) this.defauts[d.id][o.id] = o.def; } },
  defauts: Object.fromEntries(DOCS.map(d => [d.id, Object.fromEntries(d.opts.map(o => [o.id, o.def]))])) };
})();
