/* Les modèles généraux et 6 cartes de visite (les cartes santé sont dans sante.js). Chacun définit :
   - cadre(p, S, o)  : l'en-tête et le pied d'une page ; renvoie la zone de contenu {x,y,w,h}
   - decor(p, S, cote) : le fond d'une carte ou d'une couverture (cote : 'recto' ou 'verso')
   - titre, table : le style des titres et des tableaux
   o.prescripteur : document signé par un prescripteur ; o.compact : en-tête bas (registres). */
(() => {
const { PT } = Moteur;
const ech = (L, H) => Math.min(1.05, .36 + .64 * Math.sqrt(L * H / 62370));
const contacts = S => [S.adresse, S.telephone, S.email, S.site, S.horaires, S.mentions].filter(Boolean);

/* Logo, nom et sous-titre sur une ligne, centrés dans la hauteur h. */
function identite(p, S, x, y, max, h, a = {}) {
  const nom = S.afficherNom !== false && S.structure;
  let lw;
  if (a.pastille) {
    const L = S.logo, m = h * .13, hl = h - 2 * m, prevu = L ? Math.min(L.w / L.h * hl, max * (nom ? .42 : .8)) : hl;
    if (S.forme === 'rond' || S.forme === 'ovale') lw = 2 * p.medaillon(x + h * (S.forme === 'rond' ? .5 : Math.max(.375, Math.min(.75, L.w / L.h / 2))), y + h / 2, h / 2);
    else { p.r(x, y, prevu + 2 * m, h, '#ffffff', { rx: h * .14 }); p.logo(x + m, y + m, prevu, hl, 'middle'); lw = prevu + 2 * m; }
  } else lw = p.logo(x, y, max * (nom ? .42 : .8), h);
  if (!nom) return;
  const x0 = x + lw + h * .2, w = max - lw - h * .2; let pt = h * .36 / PT;
  pt = Math.min(pt, 24);
  let li = p.coupe(S.structure, w, pt, 'T'); let g = 0;
  while ((li.length > 2 || li.some(s => p.lg(s, pt, 'T') > w)) && g++ < 16) { pt *= .93; li = p.coupe(S.structure, w, pt, 'T'); }
  li = li.slice(0, 2);
  const ps = Math.max(6, pt * .5), hs = S.sousTitre ? ps * PT * 1.5 : 0, ht = li.length * pt * PT * 1.08;
  let yy = y + (h - ht - hs) / 2 + pt * PT * .82;
  for (const s of li) { p.t(s, x0, yy, pt, { f: 'T', c: a.c || S.e1, max: w }); yy += pt * PT * 1.08; }
  if (S.sousTitre) p.t(S.sousTitre, x0, yy - pt * PT * 1.08 + ps * PT * 1.6, ps, { c: a.cs || '#4a4a45', max: w });
}
/* Prescripteur si le document en demande un, sinon les coordonnées de la structure. */
const lignesBloc = (S, o) => o.prescripteur
  ? [[S.prescripteur, 'B'], [S.qualification, 'R'], [S.numeroOrdre && `N° d'Ordre : ${S.numeroOrdre}`, 'R']].filter(l => l[0])
  : [[S.telephone, 'B'], [S.email, 'R'], [S.adresse, 'R']].filter(l => l[0]);
function bloc(p, li, x, y, h, max, pt, a = {}) {
  const pas = pt * PT * 1.42; let yy = y + (h - li.length * pas) / 2 + pt * PT * 1.05;
  li.forEach(([t, k], i) => { p.t(t, x, yy, i ? pt * .9 : pt * 1.08, { f: k, a: a.a, max, c: i ? (a.cs || '#3f3f3a') : (a.c || '#1b1b18') }); yy += pas; });
}
function pied(p, li, x, y, max, pt, a = {}) {
  const out = []; let c = '';
  for (const t of li) { const e = c ? c + '   ·   ' + t : t; if (c && p.lg(e, pt) > max) { out.push(c); c = t; } else c = e; }
  if (c) out.push(c);
  const vu = out.slice(0, 3), pas = pt * PT * 1.45, x0 = a.a === 'middle' ? x + max / 2 : x;
  vu.forEach((s, i) => p.t(s, x0, y - (vu.length - 1 - i) * pas, pt, { a: a.a, c: a.c || '#3f3f3a', max }));
  return y - vu.length * pas;
}
function filigrane(p, S, z, o) {
  if (!S.filigrane || !o.filigrane || !S.logo) return;
  const c = Math.min(z.w, z.h) * (S.forme === 'large' ? .62 : .46); p.logo(z.x + (z.w - c) / 2, z.y + (z.h - c) / 2, c, c, 'middle', .07);
}
function pouls(p, x0, x1, y, h, c, e) {
  const l = x1 - x0, m = x0 + l * .62;
  p.d(`M${x0} ${y}H${m - h * 1.5}l${h * .28} ${-h * .3}l${h * .28} ${h * .3}h${h * .22}l${h * .16} ${h * .22}l${h * .3} ${-h * 1.12}l${h * .34} ${h * 1.5}l${h * .22} ${-h * .6}h${h * .3}l${h * .3} ${-h * .4}l${h * .32} ${h * .4}H${x1}`, null, { t: c, e });
}
/* Formes de coin, dessinées pour le coin haut droit d'une page de largeur L ; s = taille. */
const COINS = {
  vague(p, S, L, s) {
    p.d(`M${L - 2.5 * s} -3C${L - 1.7 * s} ${.62 * s} ${L - .95 * s} ${.12 * s} ${L + 3} ${1.22 * s}V-3Z`, S.m1);
    p.d(`M${L - 2 * s} -3C${L - 1.35 * s} ${.5 * s} ${L - .75 * s} ${.02 * s} ${L + 3} ${.94 * s}V-3Z`, S.c1);
    p.d(`M${L - .62 * s} -3C${L - .45 * s} ${.1 * s} ${L - .2 * s} ${.02 * s} ${L + 3} ${.3 * s}V-3Z`, S.c2);
  },
  cercle(p, S, L, s) {
    p.c(L - .12 * s, -.02 * s, 1.16 * s, S.p1); p.c(L - .05 * s, -.05 * s, .9 * s, S.c1);
    p.c(L - 1.22 * s, .34 * s, .12 * s, S.c2); p.c(L - .05 * s, -.05 * s, .55 * s, null, { t: '#ffffff', e: s * .02 });
  },
  diagonale(p, S, L, s) {
    const T = (a, b, c) => p.d(`M${L - a * s} -3H${L - b * s}L${L + 3} ${b * .66 * s + 1}V${a * .66 * s + 1}Z`, c);
    p.d(`M${L - 1.35 * s} -3H${L + 3}V${1.35 * .66 * s + 1}Z`, S.c1); T(1.62, 1.45, S.c2); T(2.02, 1.72, S.m1);
  },
};
Object.assign(COINS, {
  bulles(p, S, L, s) { p.c(L - .1 * s, .04 * s, .98 * s, S.p1); p.c(L - .42 * s, -.02 * s, .62 * s, S.m1); p.c(L + .02 * s, .2 * s, .62 * s, S.c1); p.c(L - .98 * s, .12 * s, .2 * s, S.c2); p.c(L - 1.36 * s, .3 * s, .08 * s, S.c1); },
  carreaux(p, S, L, s) {
    const u = .42 * s, c = [[0, 0, S.c1, S.c2, 0], [1, 0, S.p1, S.c1, 1], [2, 0, S.m1, S.p1, 2], [3, 0, S.c1, S.m1, 0], [0, 1, S.m1, S.c1, 1], [1, 1, S.c2, S.p1, 2], [0, 2, S.c1, S.p1, 0]];
    for (const [i, j, a, b, t] of c) { const x = L + 3 - (i + 1) * u, y = -3 + j * u; p.r(x, y, u + .05, u + .05, a); p.d(t === 0 ? `M${x} ${y}H${x + u}A${u} ${u} 0 0 1 ${x} ${y + u}Z` : t === 1 ? `M${x + u} ${y + u}H${x}A${u} ${u} 0 0 1 ${x + u} ${y}Z` : `M${x + u / 2} ${y + u * .2}A${u * .3} ${u * .3} 0 1 0 ${x + u / 2} ${y + u * .8}A${u * .3} ${u * .3} 0 1 0 ${x + u / 2} ${y + u * .2}Z`, b); }
  },
  feuilles(p, S, L, s) {
    const T = (a, l, c) => p.g(`translate(${L + 2} ${-2}) rotate(${a})`, () => { p.d(`M0 0C${l * .25} ${-l * .24} ${l * .7} ${-l * .24} ${l} 0C${l * .7} ${l * .24} ${l * .25} ${l * .24} 0 0Z`, c); p.l(l * .1, 0, l * .86, 0, '#ffffff', l * .014); });
    T(174, 1.5 * s, S.m1); T(100, 1.3 * s, S.p1); T(118, 1.42 * s, S.m1); T(157, 1.72 * s, S.c1); T(136, 1.2 * s, S.c2);
  },
  arcs(p, S, L, s) { p.c(L, 0, 1.18 * s, S.p1); p.c(L, 0, .92 * s, null, { t: S.m1, e: .07 * s }); p.c(L, 0, .7 * s, null, { t: S.c1, e: .12 * s }); p.c(L, 0, .46 * s, S.c1); p.c(L, 0, .2 * s, S.c2); },
});
const miroir = (p, L, H, fn) => p.g(`translate(${L} ${H}) rotate(180)`, fn); // coin haut droit -> bas gauche

const HAUT = 34;
const M = {
  bandeau: {
    nom: 'Bandeau', note: 'En-tête plein, très visible', titre: 'pave', table: 'plein',
    cadre(p, S, o) {
      const { L, H } = p, k = ech(L, H), m = Math.max(8, 14 * k), hb = o.compact ? 21 : HAUT * k, r = L * (o.compact ? .3 : .34);
      p.r(-3, -3, L + 6, hb + 3, S.c1); p.r(-3, hb, L + 6, 1.5 * k, S.c2);
      const li = lignesBloc(S, o);
      identite(p, S, m, hb * .16, L - 2 * m - (li.length ? r + 4 : 0), hb * .68, { pastille: 1, c: S.on1, cs: S.on1 });
      bloc(p, li, L - m, 0, hb, r, 9.5 * Math.max(.8, k), { a: 'end', c: S.on1, cs: S.on1 });
      const y = pied(p, contacts(S), m, H - 6.5 * k - 1, L - 2 * m, 8.2 * Math.max(.86, k), { a: 'middle' });
      p.r(m, y - .8, L - 2 * m, .5, S.c1);
      return { x: m, y: hb + 9 * k + 1, w: L - 2 * m, h: y - 4 - hb - 9 * k };
    },
    decor(p, S, cote) {
      const { L, H } = p;
      if (cote === 'recto') { p.r(-3, -3, L + 6, H + 6, S.c1); p.r(-3, H * .86, L + 6, H * .14 + 3, S.c2); return { x: L * .1, y: H * .09, w: L * .8, h: H * .7, pastille: 1, c: S.on1, cs: S.on1 }; }
      p.r(-3, H - 6, L + 6, 9, S.c1); p.r(-3, H - 7, L + 6, 1, S.c2); return { x: 6, y: 5, w: L - 12, h: H - 14 };
    },
  },
  epure: {
    nom: 'Épuré', note: 'Blanc, filets fins, sobre', titre: 'gauche', table: 'filet',
    cadre(p, S, o) {
      const { L, H } = p, k = ech(L, H), m = Math.max(9, 16 * k), hb = o.compact ? 20 : 31 * k, r = L * .32, li = lignesBloc(S, o);
      identite(p, S, m, m * .62, L - 2 * m - (li.length ? r + 4 : 0), hb - m * .72);
      bloc(p, li, L - m, m * .62, hb - m * .72, r, 9 * Math.max(.82, k), { a: 'end', c: S.e1 });
      p.l(m, hb + 1.6, L - m, hb + 1.6, S.c1, .3); p.r(m, hb + 1, 22 * k, 1.2, S.c2);
      const y = pied(p, contacts(S), m, H - 7 * k - 1, L - 2 * m, 8.2 * Math.max(.86, k)); p.l(m, y - .4, L - m, y - .4, S.c1, .3);
      return { x: m, y: hb + 8 * k + 2, w: L - 2 * m, h: y - 4 - hb - 8 * k };
    },
    decor(p, S, cote) {
      const { L, H } = p;
      if (cote === 'recto') { p.l(L * .12, H * .84, L * .88, H * .84, S.c1, .35); p.r(L * .42, H * .84 - .6, L * .16, 1.2, S.c2); return { x: L * .1, y: H * .1, w: L * .8, h: H * .66 }; }
      p.r(6, 0, 14, 1.4, S.c2); p.l(6, H - 4.5, L - 6, H - 4.5, S.c1, .3); return { x: 6, y: 6, w: L - 12, h: H - 12.5 };
    },
  },
  colonne: {
    nom: 'Colonne', note: 'Coordonnées sur le côté', titre: 'gauche', table: 'clair',
    cadre(p, S, o) {
      const { L, H } = p, k = ech(L, H);
      if (o.compact || L > H) {
        const m = 8, x = 11 + m, w = L - x - m, hb = o.compact ? 20 : 29 * k, li = lignesBloc(S, o), r = w * .32;
        p.r(-3, -3, 13, H + 6, S.c1); p.r(10, -3, 1.2, H + 6, S.c2);
        identite(p, S, x, 5, w - (li.length ? r + 4 : 0), hb - 6); bloc(p, li, x + w, 5, hb - 6, r, 9 * Math.max(.82, k), { a: 'end', c: S.e1 });
        const y = pied(p, contacts(S), x, H - 6, w, 7); return { x, y: hb + 5, w, h: y - 3 - hb - 5 };
      }
      const cw = Math.max(37, L * .25), m = 4.5 * k + 1, w = cw - 2 * m;
      p.r(-3, -3, cw + 3, H + 6, S.c1); p.r(cw, -3, 1.3, H + 6, S.c2);
      if (S.forme === 'large' || !S.logo) { p.r(m, m + 2, w, w * .72, '#ffffff', { rx: 2.4 }); p.logo(m + 2.5, m + 4, w - 5, w * .72 - 4, 'middle'); }
      else p.medaillon(m + w / 2, m + 2 + w * .37, w * (S.forme === 'ovale' ? .33 : .38));
      let y = m + 2 + w * .72 + 8 * k;
      if (S.afficherNom !== false) y = p.w(S.structure, m, y, w, 13 * k, { f: 'T', c: S.on1, n: 3, lh: 1.12 });
      y = p.w(S.sousTitre, m, y + .8, w, 8 * k + .4, { c: S.on1, n: 3 });
      if (o.prescripteur && S.prescripteur) {
        y += 5 * k; p.r(m, y, 9 * k, .8, S.on1); y += 7 * k;
        y = p.w(S.prescripteur, m, y, w, 10.5 * k, { f: 'B', c: S.on1, n: 2 }); y = p.w(S.qualification, m, y + .4, w, 8.4 * k + .3, { c: S.on1, n: 3 });
        if (S.numeroOrdre) p.w(`N° d'Ordre : ${S.numeroOrdre}`, m, y + .6, w, 8 * k + .3, { c: S.on1, n: 2 });
      }
      const pt = 7.6 * k + .5, li = contacts(S).flatMap(t => [...p.coupe(t, w, pt), null]); li.pop();
      let yy = H - m - 2 - li.reduce((s, t) => s + (t === null ? 1.2 : pt * PT * 1.32), 0) + pt * PT;
      for (const t of li) { if (t === null) yy += 1.2; else { p.t(t, m, yy, pt, { c: S.on1, max: w }); yy += pt * PT * 1.32; } }
      const x = cw + 8 * k + 1.3; return { x, y: 13 * k, w: L - x - 9 * k, h: H - 24 * k };
    },
    decor(p, S, cote) {
      const { L, H } = p;
      if (cote === 'recto') { p.r(-3, -3, L * .2 + 3, H + 6, S.c1); p.r(L * .2, -3, 1.4, H + 6, S.c2); return { x: L * .27, y: H * .12, w: L * .66, h: H * .76 }; }
      p.r(-3, -3, 10, H + 6, S.c1); p.r(7, -3, 1, H + 6, S.c2); return { x: 13, y: 5.5, w: L - 18, h: H - 11 };
    },
  },
  officiel: {
    nom: 'Officiel', note: 'Centré, cadre double', titre: 'centre', table: 'filet',
    cadre(p, S, o) {
      const { L, H } = p, k = ech(L, H), b = Math.max(4.5, 7 * k), m = b + Math.max(4.5, 7 * k), w = L - 2 * m;
      p.r(b, b, L - 2 * b, H - 2 * b, null, { t: S.c1, e: .7 }); p.r(b + 1.4, b + 1.4, L - 2 * b - 2.8, H - 2 * b - 2.8, null, { t: S.c2, e: .22 });
      let y = m;
      if (o.compact) {
        const li = lignesBloc(S, o), r = w * .3; identite(p, S, m, m - 1.5, w - r - 4, 13); bloc(p, li, L - m, m - 1.5, 13, r, 8.4, { a: 'end', c: S.e1 }); y = m + 13;
      } else {
        if (S.tutelle || S.republique) {
          const pt = 6.6 * k + .6; let a = y + 1.5, c = y + 1.5;
          if (S.tutelle) a = p.w(S.tutelle, m, a, w * .46, pt, { n: 3 });
          if (S.republique) { p.t('RÉPUBLIQUE DU MALI', L - m, c, pt, { f: 'S', a: 'end' }); c += pt * PT * 1.35; p.t('Un Peuple - Un But - Une Foi', L - m, c, pt * .95, { a: 'end' }); c += pt * PT; }
          y = Math.max(a, c) + 1;
        }
        const hl = 15 * k; p.logo(m, y, w, hl, 'middle'); y += hl + 5.6 * k;
        if (S.afficherNom !== false && S.structure) { p.t(S.structure.toLocaleUpperCase('fr'), L / 2, y, 14 * k + 1, { f: 'T', a: 'middle', c: S.e1, max: w }); y += 4.6 * k; }
        if (S.sousTitre) { p.t(S.sousTitre, L / 2, y, 8 * k + .7, { a: 'middle', max: w }); y += 4 * k; }
        if (o.prescripteur && S.prescripteur) {
          y += 1.2 * k; p.t(S.prescripteur, L / 2, y, 9.6 * k + .8, { f: 'B', a: 'middle', max: w }); y += 4 * k;
          const q = [S.qualification, S.numeroOrdre && `N° d'Ordre : ${S.numeroOrdre}`].filter(Boolean).join('   ·   '); p.t(q, L / 2, y, 7.8 * k + .6, { a: 'middle', max: w }); y += 3 * k;
        }
      }
      y += 1; p.l(m, y, L / 2 - 4, y, S.c1, .3); p.l(L / 2 + 4, y, L - m, y, S.c1, .3); p.g(`translate(${L / 2} ${y}) rotate(45)`, () => p.r(-1.1, -1.1, 2.2, 2.2, S.c2));
      const yp = pied(p, contacts(S), m, H - m + .5, w, 8 * Math.max(.86, k), { a: 'middle' }); p.l(m, yp - .4, L - m, yp - .4, S.c1, .25);
      return { x: m, y: y + 6 * k, w, h: yp - 3.5 - y - 6 * k };
    },
    decor(p, S, cote) {
      const { L, H } = p, b = Math.max(2.6, L * .03);
      p.r(b, b, L - 2 * b, H - 2 * b, null, { t: S.c1, e: .6 }); p.r(b + 1.1, b + 1.1, L - 2 * b - 2.2, H - 2 * b - 2.2, null, { t: S.c2, e: .2 });
      const z = b + (cote === 'recto' ? L * .05 : 3.6); return { x: z, y: z, w: L - 2 * z, h: H - 2 * z, centre: 1 };
    },
  },
  pouls: {
    nom: 'Pouls', note: 'Le battement du cœur en filet', titre: 'gauche', table: 'clair',
    cadre(p, S, o) {
      const { L, H } = p, k = ech(L, H), m = Math.max(8, 14 * k), hb = o.compact ? 21 : 33 * k, r = L * .32, li = lignesBloc(S, o), hp = Math.max(9.5, 12 * k);
      identite(p, S, m, m * .55, L - 2 * m - (li.length ? r + 4 : 0), hb - m * .55 - 5 * k);
      bloc(p, li, L - m, m * .55, hb - m * .55 - 5 * k, r, 9 * Math.max(.82, k), { a: 'end', c: S.e1 });
      pouls(p, -3, L + 3, hb, o.compact ? 4.5 : 7.5 * k, S.c2, .55);
      p.r(-3, H - hp, L + 6, hp + 3, S.c1);
      const n = contacts(S), pt = 8.2 * Math.max(.86, k), seul = p.lg(n.join('   ·   '), pt) <= L - 2 * m;
      pied(p, n, m, H - hp / 2 + (seul ? 1 : 2.4), L - 2 * m, pt, { a: 'middle', c: S.on1 });
      return { x: m, y: hb + 8 * k + 1, w: L - 2 * m, h: H - hp - 5 - hb - 8 * k };
    },
    decor(p, S, cote) {
      const { L, H } = p;
      if (cote === 'recto') { p.r(-3, H * .88, L + 6, H * .12 + 3, S.c1); pouls(p, -3, L + 3, H * .74, H > L ? H * .06 : H * .17, S.c2, .7); return { x: L * .1, y: H * .08, w: L * .8, h: H * .5 }; }
      p.r(-3, H - 5, L + 6, 8, S.c1); return { x: 6, y: 5, w: L - 12, h: H - 13 };
    },
  },
};
/* Au dos des cartes, les motifs les plus étendus sont réduits pour laisser la place d'écrire. */
const PETIT = { soleil: .6, petales: .62, origami: .7, ondes: .72, vannerie: .72, alveoles: .72, trame: .8 };
const enCoin = (type, nom, note, titre, table) => ({
  nom, note, titre, table,
  cadre(p, S, o) {
    const { L, H } = p, k = ech(L, H), m = Math.max(8, 14 * k), s = o.compact ? 15 : 29 * k, li = lignesBloc(S, o);
    COINS[type](p, S, L, s); const sb = o.compact ? 9 : 15 * k; miroir(p, L, H, () => COINS[type](p, S, L, sb));
    const place = L - 2 * m - s * (type === 'cercle' ? 1.4 : 1.55) + m * .6; let y = m * .7;
    if (o.compact) { identite(p, S, m, 5, L * .5, 13); const xr = L - s * 2.6 - 4; bloc(p, li, xr, 5, 13, L * .24, 8.2, { a: 'end', c: S.e1 }); y = 21; }
    else {
      identite(p, S, m, y, place, 19 * k); y += 19 * k + 5.5 * k;
      const pt = 9 * k + 1.2, [a, ...b] = li;
      if (a) { const l = Math.min(p.lg(a[0], pt * 1.06, 'B'), L * .42); p.t(a[0], m, y, pt * 1.06, { f: 'B', c: S.e1, max: L * .42 }); p.t(b.map(q => q[0]).join('   ·   '), m + l + 3, y, pt * .9, { c: '#3f3f3a', max: L - 2 * m - l - 3 - (type === 'cercle' ? 0 : 0) }); y += 3 * k; }
      p.l(m, y, L - m, y, S.m1, .3);
    }
    const xp = m + sb * 1.55, yp = pied(p, contacts(S), xp, H - 6 * k - 1, L - m - xp, 8.2 * Math.max(.86, k), {});
    return { x: m, y: y + 7 * k, w: L - 2 * m, h: Math.min(yp, H - sb * 1.25) - 2 - y - 7 * k };
  },
  decor(p, S, cote) {
    const { L, H } = p, s = Math.min(L, H) * (cote === 'recto' ? (H > L ? .5 : .43) * (type === 'alveoles' ? .74 : type === 'ondes' ? .84 : 1) : (L === H ? .19 : .27) * (PETIT[type] || 1));
    COINS[type](p, S, L, s); if (cote === 'recto') miroir(p, L, H, () => COINS[type](p, S, L, s * .55));
    return cote === 'recto' ? { x: L * .1, y: H * (H > L ? .32 : .35), w: L * .8, h: H * (H > L ? .5 : .46) } : { x: 6, y: 5.5, w: L - 12, h: H - 11, coin: s };
  },
});
M.vague = enCoin('vague', 'Vague', 'Courbes douces, accueillant', 'gauche', 'clair');
M.cercle = enCoin('cercle', 'Cercle', 'Grand rond coupé, comme le logo YASAL', 'pave', 'plein');
M.diagonale = enCoin('diagonale', 'Diagonale', 'Angles nets, dynamique', 'gauche', 'plein');

M.bulles = enCoin('bulles', 'Bulles', 'Ronds superposés, doux et gai', 'gauche', 'clair');
M.carreaux = enCoin('carreaux', 'Carreaux', 'Mosaïque géométrique, moderne', 'pave', 'plein');
M.feuilles = enCoin('feuilles', 'Feuilles', 'Feuillage dans l’angle, naturel', 'gauche', 'clair');
M.arcs = enCoin('arcs', 'Arcs', 'Arcs réguliers, net et calme', 'gauche', 'plein');

/* --- Modèles ajoutés en version 2 --- */
/* En-tête bas, commun aux registres et aux reçus. */
function entetePlat(p, S, o, m, y, h) { const li = lignesBloc(S, o), w = p.L - 2 * m, r = w * .3; identite(p, S, m, y, w - (li.length ? r + 4 : 0), h); bloc(p, li, p.L - m, y, h, r, 8.6, { a: 'end', c: S.e1 }); }
const piedSimple = (p, S, m, k, H) => pied(p, contacts(S), m, H, p.L - 2 * m, 8.2 * Math.max(.86, k), { a: 'middle' });
/* Bandeau de motifs inspirés du bogolan : chevrons, losanges, points et traits. */
function bogolan(p, S, y, h) {
  p.r(-3, y, p.L + 6, h, S.c1); const u = h * 1.15, e = h * .075, c = '#ffffff', a = y + h * .2, b = y + h * .8, mi = y + h / 2; let d = '';
  for (let x = -3, i = 0; x < p.L + 3; x += u, i++) { const q = i % 4; if (q === 0) d += `M${x + u * .12} ${b}L${x + u * .5} ${a}L${x + u * .88} ${b}M${x + u * .32} ${b}L${x + u * .5} ${mi}L${x + u * .68} ${b}`; else if (q === 1) d += `M${x + u * .5} ${a}L${x + u * .8} ${mi}L${x + u * .5} ${b}L${x + u * .2} ${mi}Z`; else if (q === 2) d += `M${x + u * .2} ${a}V${b}M${x + u * .4} ${a}V${b}M${x + u * .6} ${a}V${b}M${x + u * .8} ${a}V${b}`; else d += `M${x + u * .2} ${a}L${x + u * .8} ${b}M${x + u * .8} ${a}L${x + u * .2} ${b}`;
    if (q === 1) p.c(x + u * .5, mi, h * .09, S.c2 === S.c1 ? c : c); }
  p.d(d.replace(/\d+\.\d+/g, v => (+v).toFixed(2)), null, { t: c, e });
}
const milieu = (p, S, y, k, w) => { const L = p.L; if (S.afficherNom !== false && S.structure) { p.t(S.structure, L / 2, y, 15 * k + 1, { f: 'T', a: 'middle', c: S.e1, max: w }); y += 4.8 * k; } if (S.sousTitre) { p.t(S.sousTitre, L / 2, y, 8 * k + .8, { a: 'middle', max: w }); y += 4 * k; } return y; };
Object.assign(M, {
  medaillon: {
    nom: 'Médaillon', note: 'Logo au centre, dans sa forme', titre: 'centre', table: 'clair', formes: ['rond', 'ovale', 'carre'],
    cadre(p, S, o) {
      const { L, H } = p, k = ech(L, H), m = Math.max(8, 14 * k); let y;
      if (o.compact) { p.r(-3, -3, L + 6, 6, S.c1); p.r(-3, 3, L + 6, .8, S.c2); entetePlat(p, S, o, m, 6, 13); y = 21; }
      else {
        const hb = 15 * k, R = 16 * k, li = lignesBloc(S, o); p.r(-3, -3, L + 6, hb + 3, S.c1); p.r(-3, hb, L + 6, 1.1 * k, S.c2); p.r(-3, H - 4, L + 6, 7, S.c1);
        const dw = p.medaillon(L / 2, hb + 2 * k, R, { t: S.c1, e: 1.1 * k }), w = L / 2 - m - dw - 4, g = o.prescripteur ? li : li.slice(0, 2), d = o.prescripteur ? [[S.telephone, 'B'], [S.adresse, 'R']].filter(t => t[0]) : li.slice(2);
        bloc(p, g, m, hb + 2, R * .95, w, 8.6 * k + 1, { c: S.e1 }); bloc(p, d, L - m, hb + 2, R * .95, w, 8.6 * k + 1, { a: 'end', c: S.e1 });
        y = milieu(p, S, hb + 2 * k + R + 7.4 * k, k, L - 2 * m); }
      const yp = piedSimple(p, S, m, k, H - 6.5); return { x: m, y: y + 5 * k, w: L - 2 * m, h: yp - 3 - y - 5 * k };
    },
    decor(p, S, cote) {
      const { L, H } = p, haut = H > L;
      if (cote === 'recto') { const y = H * (haut ? .3 : .4); p.r(-3, -3, L + 6, y + 3, S.c1); p.r(-3, y, L + 6, H * .015, S.c2); return { x: L * .06, y: y + H * (haut ? .16 : .28), w: L * .88, h: H * (haut ? .42 : .28), med: [L / 2, y, haut ? L * .19 : H * .25, S.c1] }; }
      p.r(-3, -3, L + 6, 5.4, S.c1); p.r(-3, 2.4, L + 6, .6, S.c2); return { x: 6, y: 6, w: L - 12, h: H - 10.5, centre: 1 };
    },
  },
  rosace: {
    nom: 'Rosace', note: 'Logo dans un grand rond de couleur', titre: 'gauche', table: 'clair', formes: ['rond', 'carre', 'ovale'],
    cadre(p, S, o) {
      const { L, H } = p, k = ech(L, H), m = Math.max(8, 14 * k); let y;
      if (o.compact) { p.c(4, 4, 17, S.p1); p.c(3, 3, 14, S.c1); entetePlat(p, S, o, m + 14, 5, 13); y = 21; }
      else {
        p.c(16 * k, 11 * k, 38 * k, S.p1); p.c(15 * k, 10 * k, 33 * k, S.c1); p.c(51 * k, 37 * k, 2.6 * k, S.c2); p.medaillon(22 * k, 20 * k, 14.5 * k);
        const x = 60 * k, w = L - m - x, li = lignesBloc(S, o); let v = 14 * k;
        if (S.afficherNom !== false) v = p.w(S.structure, x, v, w, 15 * k + 1, { f: 'T', c: S.e1, n: 2, lh: 1.12 }); v = p.w(S.sousTitre, x, v, w, 8 * k + .8, { n: 1 }) + 1.6 * k; bloc(p, li, x, v - 2 * k, 14 * k, w, 8.6 * k + 1, { c: S.e2 }); y = 47 * k; }
      p.c(L, H, 13 * k, S.p1); p.c(L + 1, H + 1, 9 * k, S.c1);
      const yp = pied(p, contacts(S), m, H - 5.5 * k - 1, L - 2 * m - 10 * k, 8.2 * Math.max(.86, k)); return { x: m, y: y + 6 * k, w: L - 2 * m, h: yp - 3 - y - 6 * k };
    },
    decor(p, S, cote) {
      const { L, H } = p;
      if (cote === 'recto') {
        if (H > L) { p.c(L / 2, H * .17, L * .6, S.p1); p.c(L / 2, H * .15, L * .53, S.c1); p.c(L * .9, H * .47, L * .035, S.c2); return { x: L * .06, y: H * .58, w: L * .88, h: H * .3, med: [L / 2, H * .24, L * .22] }; }
        const r = H * .62; p.c(H * .3, H * .5, r * 1.16, S.p1); p.c(H * .28, H * .5, r, S.c1); p.c(H * .3 + r * 1.08, H * .9, H * .045, S.c2); const x = H * .3 + r * 1.2; return { x, y: H * .2, w: L - x - L * .04, h: H * .6, med: [H * .42, H * .5, H * (S.forme === 'ovale' || S.forme === 'large' ? .24 : .29)] }; }
      p.c(L, H, 10, S.p1); p.c(L + 1, H + 1, 7, S.c1); return { x: 6, y: 5.5, w: L - 12, h: H - 11, coin: 0 };
    },
  },
  ruban: {
    nom: 'Ruban', note: 'Logo sur un ruban suspendu', titre: 'gauche', table: 'filet', formes: ['rond', 'carre', 'haut'],
    cadre(p, S, o) {
      const { L, H } = p, k = ech(L, H), m = Math.max(8, 14 * k); let y;
      if (o.compact) { p.r(m, -3, 24, 5.5, S.c1); p.r(m, 2.5, 24, .7, S.c2); entetePlat(p, S, o, m, 5.5, 13); y = 20.5; }
      else {
        const l = 34 * k, h = 41 * k, li = lignesBloc(S, o), x = m + l + 6 * k, w = L - m - x; p.d(`M${m} -3H${m + l}V${h}L${m + l / 2} ${h - 7 * k}L${m} ${h}Z`, S.c1); p.r(m + 1.5 * k, -3, .5, h - 1 * k, S.on1); p.r(m + l - 1.5 * k - .5, -3, .5, h - 1 * k, S.on1); p.medaillon(m + l / 2, 16 * k, S.forme === 'large' ? 8.6 * k : S.forme === 'ovale' ? 10.4 * k : 13.6 * k);
        let v = 14 * k; if (S.afficherNom !== false) v = p.w(S.structure, x, v, w, 15 * k + 1, { f: 'T', c: S.e1, n: 2, lh: 1.12 }); v = p.w(S.sousTitre, x, v, w, 8 * k + .8, { n: 1 }); p.r(x, v - 1 * k, 12 * k, .8, S.c2); bloc(p, li, x, v + .5 * k, 14 * k, w, 8.6 * k + 1, { c: S.e1 }); y = h; }
      const yp = pied(p, contacts(S), m, H - 6 * k - 1, L - 2 * m, 8.2 * Math.max(.86, k)); p.l(m, yp - .4, L - m, yp - .4, S.c1, .4); return { x: m, y: y + 6 * k, w: L - 2 * m, h: yp - 3.5 - y - 6 * k };
    },
    decor(p, S, cote) {
      const { L, H } = p, haut = H > L, R = (x, l, h) => { p.d(`M${x} -3H${x + l}V${h}L${x + l / 2} ${h - l * .2}L${x} ${h}Z`, S.c1); p.r(x + l * .05, -3, .5, h, S.on1); p.r(x + l * .95 - .5, -3, .5, h, S.on1); };
      if (cote === 'recto') { if (haut) { R(L * .28, L * .44, H * .46); return { x: L * .06, y: H * .53, w: L * .88, h: H * .36, med: [L / 2, H * .2, L * .175] }; } R(L * .09, H * .56, H * .84); return { x: L * .09 + H * .62, y: H * .16, w: L * .87 - H * .62, h: H * .68, med: [L * .09 + H * .28, H * .36, H * (S.forme === 'large' ? .15 : S.forme === 'ovale' ? .175 : .235)] }; }
      R(L - 15, 8, 9.5); return { x: 6, y: 5.5, w: L - 12, h: H - 11, coin: 15 };
    },
  },
  bogolan: {
    nom: 'Bogolan', note: 'Motifs maliens en bordure', titre: 'pave', table: 'plein', formes: ['rond', 'ovale', 'carre', 'large', 'haut'],
    cadre(p, S, o) {
      const { L, H } = p, k = ech(L, H), m = Math.max(8, 14 * k), hb = o.compact ? 5 : 8.5 * k, h = o.compact ? 13 : 21 * k, li = lignesBloc(S, o), r = L * .33; bogolan(p, S, -.01, hb); p.r(-3, -3, L + 6, 3.05, S.c1); p.r(-3, hb, L + 6, .9, S.c2);
      const y0 = hb + (o.compact ? 2.5 : 5 * k); if (o.compact) entetePlat(p, S, o, m, y0, h); else { identite(p, S, m, y0, L - 2 * m - (li.length ? r + 4 : 0), h); bloc(p, li, L - m, y0, h, r, 9 * Math.max(.82, k), { a: 'end', c: S.e1 }); }
      const bb = 5.5 * k; bogolan(p, S, H - bb, bb); p.r(-3, H - .05, L + 6, 3.05, S.c1); const yp = piedSimple(p, S, m, k, H - bb - 2.6), y = y0 + h; return { x: m, y: y + 5 * k, w: L - 2 * m, h: yp - 3 - y - 5 * k };
    },
    decor(p, S, cote) {
      const { L, H } = p, h = cote === 'recto' ? Math.min(L, H) * .17 : 5; if (cote === 'recto') { bogolan(p, S, 0, h * .8); p.r(-3, -3, L + 6, 3.05, S.c1); p.r(-3, h * .8, L + 6, h * .07, S.c2); } bogolan(p, S, H - h, h); p.r(-3, H - .05, L + 6, 3.05, S.c1);
      return cote === 'recto' ? { x: L * .08, y: h * 1.05, w: L * .84, h: H - h * 2.2 } : { x: 6, y: 4.5, w: L - 12, h: H - h - 7 };
    },
  },
  bordure: {
    nom: 'Bordure', note: 'Page encadrée de couleur', titre: 'centre', table: 'clair', formes: ['ovale', 'large', 'carre'],
    cadre(p, S, o) {
      const { L, H } = p, k = ech(L, H), b = o.compact ? 4.5 : 5.5 * k, m = b + Math.max(5, 8 * k), li = lignesBloc(S, o), r = L * .31, h = o.compact ? 12 : 22 * k;
      p.r(-3, -3, L + 6, H + 6, S.c1); p.r(b, b, L - 2 * b, H - 2 * b, '#ffffff', { rx: 5 * k }); p.r(b + 1.2, b + 1.2, L - 2 * b - 2.4, H - 2 * b - 2.4, null, { t: S.c2, e: .3, rx: 4.2 * k });
      const y0 = b + (o.compact ? 2.5 : 5 * k); if (o.compact) entetePlat(p, S, o, m, y0, h); else { identite(p, S, m, y0, L - 2 * m - (li.length ? r + 4 : 0), h); bloc(p, li, L - m, y0, h, r, 9 * Math.max(.82, k), { a: 'end', c: S.e1 }); }
      const y = y0 + h + 2 * k; p.l(m, y, L - m, y, S.m1, .4); const yp = piedSimple(p, S, m, k, H - b - 4.4 * k); return { x: m, y: y + 6 * k, w: L - 2 * m, h: yp - 3 - y - 6 * k };
    },
    decor(p, S, cote) { const { L, H } = p, b = cote === 'recto' ? Math.min(L, H) * .075 : 2.6; p.r(-3, -3, L + 6, H + 6, S.c1); p.r(b, b, L - 2 * b, H - 2 * b, '#ffffff', { rx: 3 }); p.r(b + 1, b + 1, L - 2 * b - 2, H - 2 * b - 2, null, { t: S.c2, e: .25, rx: 2.3 }); const z = b + (cote === 'recto' ? L * .04 : 3.4); return { x: z, y: z, w: L - 2 * z, h: H - 2 * z }; },
  },
  duo: {
    nom: 'Duo', note: 'Logo à gauche, coordonnées en couleur', titre: 'gauche', table: 'plein', formes: ['large', 'ovale'],
    cadre(p, S, o) {
      const { L, H } = p, k = ech(L, H), m = Math.max(8, 14 * k), h = o.compact ? 19 : 31 * k, x = L * (o.compact ? .68 : .6), q = 7 * k, li = lignesBloc(S, o);
      p.d(`M${x} -3H${L + 3}V${h}H${x + q}Q${x} ${h} ${x} ${h - q}Z`, S.c1); p.r(x + q, h, L + 3 - x - q, 1.3 * k, S.c2); identite(p, S, m, h * .2, x - m - 5 * k, h * .7); bloc(p, li, x + 6 * k, 0, h, L - x - 6 * k - m * .5, 9 * Math.max(.82, k), { c: S.on1, cs: S.on1 });
      p.r(-3, H - 3.2, L * .4, 6.2, S.c1); p.r(L * .4 - 3, H - 3.2, L * .1, 6.2, S.c2); const yp = pied(p, contacts(S), m, H - 6 * k - 1.4, L - 2 * m, 8.2 * Math.max(.86, k)); return { x: m, y: h + 7 * k, w: L - 2 * m, h: yp - 3 - h - 7 * k };
    },
    decor(p, S, cote) {
      const { L, H } = p; if (cote === 'recto') { if (H > L) { p.r(-3, H * .78, L + 6, H * .22 + 3, S.c1); p.r(-3, H * .77, L + 6, H * .012, S.c2); return { x: L * .08, y: H * .1, w: L * .84, h: H * .6 }; } p.d(`M${L * .74} -3H${L + 3}V${H + 3}H${L * .74 + 8}Q${L * .74} ${H + 3} ${L * .74} ${H - 5}Z`, S.c1); p.r(L * .74 - 1.6, H * .3, 1.6, H * .4, S.c2); return { x: L * .05, y: H * .1, w: L * .65, h: H * .8 }; }
      p.r(-3, H - 3.5, L * .5, 6.5, S.c1); p.r(L * .5 - 3, H - 3.5, L * .14, 6.5, S.c2); return { x: 6, y: 5, w: L - 12, h: H - 11.5 };
    },
  },
});

/* --- Onze modèles de plus : sept motifs d'angle, quatre mises en page --- */
const poly = (x, y, r, n, g = 0) => 'M' + Array.from({ length: n }, (_, i) => { const a = g + i * 2 * Math.PI / n; return `${(x + r * Math.cos(a)).toFixed(3)} ${(y + r * Math.sin(a)).toFixed(3)}`; }).join('L') + 'Z';
Object.assign(COINS, {
  soleil(p, S, L, s) { for (let i = 0; i < 13; i++) { const a = Math.PI / 2 + (i - .5) * Math.PI / 24, b = a + Math.PI / 46, r = (i % 2 ? 1.34 : 1.12) * s; p.d(`M${L + .7 * s * Math.cos(a)} ${.7 * s * Math.sin(a)}L${L + r * Math.cos((a + b) / 2)} ${r * Math.sin((a + b) / 2)}L${L + .7 * s * Math.cos(b)} ${.7 * s * Math.sin(b)}Z`, i % 2 ? S.c1 : S.m1); } p.c(L, 0, .66 * s, S.c1); p.c(L, 0, .5 * s, null, { t: S.on1, e: .02 * s }); p.c(L, 0, .36 * s, S.c2); },
  alveoles(p, S, L, s) { const r = .3 * s, dx = r * Math.sqrt(3) + .04 * s, dy = r * 1.5 + .035 * s; for (const [i, j, c, t] of [[0, 0, S.c1], [1, 0, S.m1], [2, 0, S.c2], [3, 0, S.p1], [0, 1, S.m1], [1, 1, S.c1], [2, 1, 0, 1], [0, 2, S.c2], [1, 2, S.p1], [0, 3, 0, 1]]) { const x = L - .1 * s - i * dx - (j % 2 ? dx / 2 : 0), y = .08 * s + j * dy; p.d(poly(x, y, r, 6, Math.PI / 6), c || null, t ? { t: S.m1, e: .025 * s } : {}); } },
  origami(p, S, L, s) { const P = (a, c) => p.d('M' + a.map(([x, y]) => `${L + 3 - x * s} ${y * s - 3}`).join('L') + 'Z', c); P([[0, 0], [1.9, 0], [1.1, .52]], S.m1); P([[0, 0], [1.1, .52], [.62, 1.02]], S.c1); P([[0, 0], [.62, 1.02], [0, 1.62]], S.p1); P([[1.9, 0], [1.42, .3], [2.25, .18]], S.c2); P([[1.1, .52], [.62, 1.02], [1.16, .98]], S.c2); P([[.62, 1.02], [0, 1.62], [.42, 1.44]], S.m1); },
  ondes(p, S, L, s) { for (let i = 0; i < 9; i++) { const k = (.5 + i * .17) * s, c = i === 2 ? S.c2 : i % 3 === 0 ? S.c1 : S.m1; p.d(`M${L - 1.15 * k} -3C${L - 1.02 * k} ${.52 * k} ${L - .62 * k} ${.34 * k} ${L - .48 * k} ${.6 * k}S${L - .2 * k} ${.98 * k} ${L + 3} ${.92 * k}`, null, { t: c, e: (i === 2 ? .045 : .024) * s }); } p.d(`M${L - .46 * s} -3C${L - .42 * s} ${.2 * s} ${L - .2 * s} ${.16 * s} ${L + 3} ${.44 * s}V-3Z`, S.c1); },
  petales(p, S, L, s) { const f = (x, y, r, a, b) => { for (let i = 0; i < 6; i++) p.g(`translate(${x} ${y}) rotate(${i * 60 + 12})`, () => p.el(0, -r * .58, r * .3, r * .5, i % 2 ? a : b)); p.c(x, y, r * .2, S.c2); }; f(L - .28 * s, .24 * s, .86 * s, S.c1, S.m1); f(L - 1.28 * s, .16 * s, .36 * s, S.m1, S.p1); f(L - .14 * s, 1.16 * s, .3 * s, S.p1, S.m1); },
  trame(p, S, L, s) { const u = .17 * s; for (let j = 0; j < 10; j++) for (let i = 0; i < 13; i++) { const x = L - i * u - (j % 2 ? u / 2 : 0), y = .05 * s + j * u * .9, d = Math.hypot(L - x, y * 1.18) / s, r = u * .5 * (1.12 - d * .72); if (r > .1 * u && d < 1.55) p.c(x, y, r, (i * 3 + j * 5) % 11 === 4 ? S.c2 : d < .75 ? S.c1 : S.m1); } },
  vannerie(p, S, L, s) { const u = .3 * s; for (let j = 0; j < 5; j++) for (let i = 0; i < 6 - j; i++) { const x = L + 3 - (i + 1) * u, y = -3 + j * u, c = [S.c1, S.m1, S.p1, S.c2][(i * 2 + j * 3) % 7 === 5 ? 3 : (i + j) % 3], n = 4; for (let q = 0; q < n; q++) { const e = u / n * .72, v = (q + .14) * u / n; (i + j) % 2 ? p.r(x + u * .05, y + v, u * .9, e, c, { rx: e * .3 }) : p.r(x + v, y + u * .05, e, u * .9, c, { rx: e * .3 }); } } },
});
for (const [k, ...a] of [['soleil', 'Soleil', 'Rayons chauds dans l’angle', 'gauche', 'plein'], ['alveoles', 'Alvéoles', 'Hexagones, idéal pour un laboratoire', 'pave', 'clair'], ['origami', 'Origami', 'Papier plié, facettes nettes', 'gauche', 'plein'], ['ondes', 'Ondes', 'Lignes fines qui ondulent', 'gauche', 'filet'], ['petales', 'Pétales', 'Fleurs rondes, doux et féminin', 'gauche', 'clair'], ['trame', 'Trame', 'Points qui s’effacent, moderne', 'pave', 'clair'], ['vannerie', 'Vannerie', 'Tressage inspiré des paniers', 'pave', 'plein']]) M[k] = enCoin(k, ...a);
/* Pagne : rosaces répétées entre deux filets. */
function pagne(p, S, x, y, w, h, fond = S.c1) { p.r(x, y, w, h, fond); const n = Math.max(1, Math.round(w / h)), u = w / n, r = h * .5; for (let i = 0; i < n; i++) { const cx = x + u * (i + .5), cy = y + h / 2; p.c(cx, cy, r * .82, S.p1); for (let a = 0; a < 8; a++) p.g(`translate(${cx} ${cy}) rotate(${a * 45})`, () => p.el(0, -r * .5, r * .13, r * .25, a % 2 ? S.c2 : S.c1)); p.c(cx, cy, r * .2, S.c1); if (i) p.d(poly(cx - u / 2, cy, r * .2, 4), S.c2); } }
/* Paysage : trois collines et un soleil au bas de la page. */
function savane(p, S, y, h, soleil) { const { L, H } = p; if (soleil) p.c(L * .85, y + h * .4, h * .34, S.c2); p.d(`M-3 ${y + h * .5}Q${L * .24} ${y - h * .1} ${L * .52} ${y + h * .5}T${L + 3} ${y + h * .4}V${H + 3}H-3Z`, S.p1); p.d(`M-3 ${y + h * .78}Q${L * .2} ${y + h * .5} ${L * .46} ${y + h * .72}T${L + 3} ${y + h * .44}V${H + 3}H-3Z`, S.m1); p.d(`M-3 ${y + h * .72}Q${L * .3} ${y + h * 1.12} ${L * .6} ${y + h * .84}T${L + 3} ${y + h * .8}V${H + 3}H-3Z`, S.c1); }
const verso0 = (p, b = 11) => ({ x: 6, y: 5, w: p.L - 12, h: p.H - 5 - b });
Object.assign(M, {
  pagne: { nom: 'Pagne', note: 'Bande de rosaces, chaleureux', titre: 'centre', table: 'clair', formes: ['rond', 'carre', 'large'],
    cadre(p, S, o) { const { L, H } = p, k = ech(L, H), m = Math.max(8, 14 * k), hb = o.compact ? 5 : 9 * k, li = lignesBloc(S, o), h = o.compact ? 14 : 22 * k, r = L * .32; pagne(p, S, -3, -3, L + 6, hb + 3); p.r(-3, hb, L + 6, .9 * k, S.c2); identite(p, S, m, hb + 4 * k, L - 2 * m - (li.length ? r + 4 : 0), h); bloc(p, li, L - m, hb + 4 * k, h, r, 9 * Math.max(.82, k), { a: 'end', c: S.e1 }); pagne(p, S, -3, H - hb * .6, L + 6, hb * .6 + 3); const y = pied(p, contacts(S), m, H - hb * .6 - 3 * k, L - 2 * m, 8.2 * Math.max(.86, k), { a: 'middle' }); return { x: m, y: hb + 4 * k + h + 6 * k, w: L - 2 * m, h: y - 3 - hb - h - 10 * k }; },
    decor(p, S, cote) { const { L, H } = p; if (cote === 'recto') { const b = Math.min(L, H) * .17; pagne(p, S, -3, -3, L + 6, b + 3); pagne(p, S, -3, H - b, L + 6, b + 3); p.r(-3, b, L + 6, b * .1, S.c2); p.r(-3, H - b * 1.1, L + 6, b * .1, S.c2); return { x: L * .08, y: b * 1.35, w: L * .84, h: H - b * 2.7 }; } pagne(p, S, -3, H - 4.6, L + 6, 7.6); return verso0(p, 7.4); } },
  savane: { nom: 'Savane', note: 'Collines et soleil en bas de page', titre: 'gauche', table: 'clair', formes: ['large', 'rond', 'ovale'],
    cadre(p, S, o) { const { L, H } = p, k = ech(L, H), m = Math.max(8, 14 * k), hb = o.compact ? 19 : 31 * k, r = L * .32, li = lignesBloc(S, o), hp = o.compact ? 11 : 21 * k; savane(p, S, H - hp, hp, 1); identite(p, S, m, m * .6, L - 2 * m - (li.length ? r + 4 : 0), hb - m * .7); bloc(p, li, L - m, m * .6, hb - m * .7, r, 9 * Math.max(.82, k), { a: 'end', c: S.e1 }); p.r(m, hb + 1, L - 2 * m, .8 * k, S.c1); const y = pied(p, contacts(S), m, H - hp - 1.6, L - 2 * m, 8.2 * Math.max(.86, k)); return { x: m, y: hb + 8 * k + 1, w: L - 2 * m, h: y - 3 - hb - 8 * k }; },
    decor(p, S, cote) { const { L, H } = p; if (cote === 'recto') { const h = H * (H > L ? .3 : .38); savane(p, S, H - h, h, 1); return { x: L * .08, y: H * (H > L ? .14 : .06), w: L * .84, h: H * (H > L ? .5 : .6) }; } savane(p, S, H - 7, 7); return verso0(p, 9.4); } },
  voute: { nom: 'Voûte', note: 'Logo au centre sous une grande voûte', titre: 'centre', table: 'plein', formes: ['rond', 'haut', 'ovale', 'carre'],
    cadre(p, S, o) { const { L, H } = p, k = ech(L, H), m = Math.max(8, 14 * k); if (o.compact) { const li = lignesBloc(S, o); p.r(-3, -3, L + 6, 5.4, S.c1); p.d(`M${L * .5 - 34} -3H${L * .5 + 34}Q${L * .5 + 30} 17 ${L * .5} 17T${L * .5 - 34} -3Z`, S.c1); p.medaillon(L / 2, 8.2, 6.6); identite({ ...p, __proto__: Object.getPrototypeOf(p), logo: () => 0 }, S, m, 5, L * .36, 12); bloc(p, li, L - m, 4, 14, L * .3, 8.2, { a: 'end', c: S.e1 }); const y = pied(p, contacts(S), m, H - 5, L - 2 * m, 8); return { x: m, y: 22, w: L - 2 * m, h: y - 25 }; }
      const li = lignesBloc(S, o), h = 24 * k; p.d(`M-3 -3H${L + 3}V${h * .34}Q${L * .74} ${h * .5} ${L * .66} ${h * .86}Q${L * .5} ${h * 1.42} ${L * .34} ${h * .86}Q${L * .26} ${h * .5} -3 ${h * .34}Z`, S.c1); p.d(`M-3 ${h * .4}Q${L * .24} ${h * .56} ${L * .32} ${h * .92}Q${L * .5} ${h * 1.54} ${L * .68} ${h * .92}Q${L * .76} ${h * .56} ${L + 3} ${h * .4}`, null, { t: S.c2, e: .7 * k }); p.medaillon(L / 2, h * .6, h * .5); let y = h * 1.36 + 6 * k; if (S.afficherNom !== false) { p.t(S.structure, L / 2, y, 17 * k, { f: 'T', c: S.e1, a: 'middle', max: L - 2 * m }); y += 4.6 * k; if (S.sousTitre) { p.t(S.sousTitre, L / 2, y, 9.4 * k, { c: '#4a4a45', a: 'middle', max: L - 2 * m }); y += 4.4 * k; } } const pt = 9.4 * Math.max(.82, k), t = li.map(l => l[0]).join('   ·   '); if (t) { p.t(t, L / 2, y, pt, { f: 'S', a: 'middle', max: L - 2 * m }); y += 2 * k; } p.r(-3, H - 2.6 * k, L + 6, 2.6 * k + 3, S.c1); const b = pied(p, contacts(S), m, H - 6.4 * k, L - 2 * m, 8.2 * Math.max(.86, k), { a: 'middle' }); return { x: m, y: y + 4 * k, w: L - 2 * m, h: b - 3 - y - 4 * k }; },
    decor(p, S, cote) { const { L, H } = p; if (cote === 'recto') { const h = H * .56; p.d(`M-3 -3H${L + 3}V${h * .5}Q${L * .86} ${h * 1.16} ${L * .5} ${h * 1.16}T-3 ${h * .5}Z`, S.c1); p.d(`M-3 ${h * .6}Q${L * .14} ${h * 1.26} ${L * .5} ${h * 1.26}T${L + 3} ${h * .6}`, null, { t: S.c2, e: H * .014 }); return { med: [L / 2, h * .56, Math.min(L, H) * (H > L ? .23 : .22)], x: L * .08, y: h * 1.3, w: L * .84, h: H - h * 1.36 }; } p.d(`M-3 ${H + 3}V${H - 2}Q${L / 2} ${H - 8} ${L + 3} ${H - 2}V${H + 3}Z`, S.c1); return verso0(p, 8.4); } },
  onglet: { nom: 'Onglet', note: 'En-tête en carte arrondie, comme une application', titre: 'gauche', table: 'clair', formes: ['carre', 'large', 'rond'],
    cadre(p, S, o) { const { L, H } = p, k = ech(L, H), m = Math.max(7, 9 * k), hb = o.compact ? 17 : 30 * k, li = lignesBloc(S, o), r = L * .32, q = 5 * k; p.r(m, m * .7, L - 2 * m, hb, S.p1, { rx: 4 * k + 1 }); p.r(m, m * .7, 2.6 * k + 1, hb, S.c1, { rx: 1.2 * k }); p.r(L - m - 20 * k, m * .7 + hb - 1, 14 * k, 2 * k, S.c2, { rx: k }); identite(p, S, m + q + 3 * k, m * .7 + hb * .16, L - 2 * m - 2 * q - 3 * k - (li.length ? r + 4 : 0), hb * .68, { pastille: 1, cs: '#3f3f3a' }); bloc(p, li, L - m - q, m * .7, hb, r, 9 * Math.max(.82, k), { a: 'end', c: S.e1 }); const hp = 9 * k + 1; p.r(m, H - m * .7 - hp, L - 2 * m, hp, S.c1, { rx: hp / 2 }); const pt = 8 * Math.max(.84, k), t = contacts(S).slice(0, 5).join('   ·   '); p.t(t, L / 2, H - m * .7 - hp / 2 + pt * PT * .34, pt, { c: S.on1, a: 'middle', max: L - 2 * m - 10 * k }); const y = m * .7 + hb + 7 * k, x = m + 3 * k; return { x, y, w: L - 2 * x, h: H - m * .7 - hp - 4 - y }; },
    decor(p, S, cote) { const { L, H } = p, a = Math.min(L, H) * .075; if (cote === 'recto') { p.r(-3, -3, L + 6, H + 6, S.c1); p.r(a, a, L - 2 * a, H - 2 * a, '#ffffff', { rx: a * 1.1 }); p.r(L / 2 - a * 2.4, H - a * 1.25, a * 4.8, a * .5, S.c2, { rx: a * .25 }); return { x: a * 2, y: a * 1.6, w: L - 4 * a, h: H - 3.4 * a }; } p.r(4, H - 5.4, L - 8, 3, S.c1, { rx: 1.5 }); p.r(L - 16, H - 5.4, 12, 3, S.c2, { rx: 1.5 }); return verso0(p, 8); } },
});
Object.entries({ soleil: ['rond', 'large', 'ovale'], alveoles: ['carre', 'large', 'rond'], origami: ['large', 'carre'], ondes: ['large', 'ovale', 'haut'], petales: ['rond', 'ovale', 'haut'], trame: ['large', 'carre', 'haut'], vannerie: ['carre', 'rond', 'large'] }).forEach(([k, v]) => { M[k].formes = v; });
/* Formes de logo qui vont le mieux avec chaque modèle ; le premier de la liste compte le plus. */
Object.entries({ bandeau: ['large', 'carre'], cercle: ['large', 'rond'], epure: ['large', 'haut'], pouls: ['large', 'ovale'], bulles: ['rond', 'ovale', 'large'], carreaux: ['carre', 'large'], feuilles: ['large', 'haut', 'ovale'], arcs: ['rond', 'large', 'carre'], vague: ['large', 'ovale'], colonne: ['rond', 'carre', 'haut'], diagonale: ['carre', 'large'], officiel: ['ovale', 'rond', 'haut'] }).forEach(([k, v]) => { M[k].formes = v; });

/* --- Modèles réservés à la carte de visite : composition libre, recto et verso.
   i = { nom, fct, structure, li } ; base : modèle repris par les autres documents. --- */
const infos = (p, S, i, x, y, w, h, a = {}) => {
  const c = a.c || '#1b1b18', ct = a.ct || S.e1, an = a.a, pas = 3.9, hn = 5.2 + (i.fct ? 4 : 0) + 4, hh = hn + (i.li.length + 1) * pas; let v = y + Math.max(0, (h - hh) / 2) + 4.2;
  p.t(i.nom, x, v, 12.5, { f: 'T', c: ct, a: an, max: w }); v += 4.6; p.t(i.fct, x, v, 8.2, { c, a: an, max: w }); v += 2.6; p.r(an === 'middle' ? x - 4.5 : x, v, 9, .7, a.f || S.c2); v += 5;
  p.t(i.structure, x, v, 8, { f: 'B', c, a: an, max: w }); for (const t of i.li) { v += pas; p.t(t, x, v, 7.5, { c, a: an, max: w }); }
};
const slogan = (p, S, x, y, w, c, a = 'middle') => { let v = y; if (S.structure) { v = p.w(S.structure, x, v, w, 11, { f: 'T', c, a, n: 2, lh: 1.15 }); } p.w(S.sousTitre, x, v + .4, w, 7.6, { c, a, n: 2 }); };
const carte = (nom, note, base, formes, visite, plus) => ({ nom, note, base, formes, carte: 1, visite, ...plus });
Object.assign(M, {
  moitie: carte('Moitié', 'Logo et contacts sur la même face', 'duo', ['carre', 'rond', 'ovale'], (r, v, S, i) => {
    const { L, H } = r; r.r(-3, -3, L * .4 + 3, H + 6, S.c1); r.r(L * .4, -3, 1, H + 6, S.c2); r.medaillon(L * .2, H / 2, S.forme === 'large' ? 9.4 : S.forme === 'ovale' ? 10 : 13); infos(r, S, i, L * .4 + 6, 4, L * .6 - 10, H - 8);
    v.r(-3, -3, L + 6, H + 6, S.c1); v.r(-3, H - 5, L + 6, 8, S.c2); slogan(v, S, L / 2, H * .47, L * .8, S.on1); }),
  nuit: carte('Nuit', 'Fond foncé, texte clair', 'pouls', ['rond', 'carre', 'large'], (r, v, S, i) => {
    const { L, H } = r, n = Moteur.melange(S.c1, '#0d0f14', .8), cl = contrasteClair(S.c1, n), c2 = contrasteClair(S.c2, n); for (const p of [r, v]) p.r(-3, -3, L + 6, H + 6, n); r.medaillon(L / 2, H * .4, 12.5); slogan(r, S, L / 2, H * .78, L * .86, '#ffffff'); r.r(-3, H - 1.6, L + 6, 4.6, S.c1);
    v.r(-3, -3, 7, H + 6, S.c1); infos(v, S, i, 11, 4, L - 17, H - 8, { c: '#ffffff', ct: cl, f: c2 }); }),
  geant: carte('Logo géant', 'Le logo coupé par le bord', 'cercle', ['rond', 'carre'], (r, v, S, i) => {
    const { L, H } = r; r.r(-3, -3, L + 6, H + 6, S.p1); if (S.logo) r.logo(L * .36, -H * .14, H * 1.6, H * 1.28, 'start', .16); r.medaillon(17, 17, 11); slogan(r, S, 6, H * .72, L * .7, S.e1, 'start');
    if (S.logo) v.logo(L * .52, H * .12, H * 1.2, H * 1.05, 'start', .1); infos(v, S, i, 6, 4, L - 14, H - 8); v.r(-3, H - 1.4, L + 6, 4.4, S.c1); }),
  verticale: carte('Verticale', 'Carte en hauteur, logo en haut', 'medaillon', ['rond', 'haut', 'ovale'], (r, v, S, i) => {
    const { L, H } = r; r.r(-3, -3, L + 6, H * .55 + 3, S.c1); r.r(-3, H * .55, L + 6, .9, S.c2); r.medaillon(L / 2, H * .3, S.forme === 'large' ? 13 : 17); slogan(r, S, L / 2, H * .72, L - 9, S.e1);
    v.r(-3, -3, L + 6, 9, S.c1); v.r(-3, 6, L + 6, .7, S.c2); infos(v, S, i, L / 2, 10, L - 8, H - 18, { a: 'middle' }); v.r(-3, H - 3, L + 6, 6, S.c1); }, { portrait: 1 }),
  sceau: carte('Sceau', 'Anneaux concentriques autour du logo', 'officiel', ['rond', 'ovale'], (r, v, S, i) => {
    const { L, H } = r, y = H * .41; for (const [q, c] of [[38, .92], [31, .84], [24.5, .74]]) r.c(L / 2, y, q, Moteur.melange(S.c1, '#ffffff', c)); r.r(-3, H + 3, 1, 1, '#ffffff'); r.medaillon(L / 2, y, 14.5, { t: S.c1, e: .9 }); slogan(r, S, L / 2, H * .82, L * .86, S.e1);
    v.c(L + 2, H / 2, 30, S.p1); v.c(L + 2, H / 2, 22, Moteur.melange(S.c1, '#ffffff', .78)); v.c(L + 2, H / 2, 13, S.c1); infos(v, S, i, 6, 4, L - 24, H - 8); }),
  coupe: carte('Coupe', 'Deux couleurs en biais', 'diagonale', ['large', 'carre'], (r, v, S, i) => {
    const { L, H } = r; r.d(`M-3 ${H * .74}L${L + 3} ${H * .5}V${H + 3}H-3Z`, S.c2); r.d(`M-3 ${H * .8}L${L + 3} ${H * .56}V${H + 3}H-3Z`, S.c1); r.logo(L * .1, H * .09, L * .8, H * .4, 'middle'); r.t(S.structure, L - 6, H * .86, 10.5, { f: 'T', c: S.on1, a: 'end', max: L * .84 }); r.t(S.sousTitre, L - 6, H * .86 + 4.2, 7.4, { c: S.on1, a: 'end', max: L * .84 });
    v.d(`M${L * .72} -3H${L + 3}V${H + 3}H${L * .88}Z`, S.c1); v.d(`M${L * .69} -3H${L * .72}L${L * .88} ${H + 3}H${L * .85}Z`, S.c2); infos(v, S, i, 6, 4, L * .64 - 4, H - 8); }),
});
function contrasteClair(c, fond) { let r = c, i = 0; while (Moteur.contraste(r, fond) < 4.5 && i++ < 30) r = Moteur.melange(r, '#ffffff', .1); return r; }
/* Modèles d'un document, les mieux adaptés à la forme du logo d'abord. */
const ORDRE = ['bandeau', 'medaillon', 'cercle', 'soleil', 'rosace', 'arcs', 'origami', 'epure', 'pagne', 'carreaux', 'voute', 'bogolan', 'ondes', 'feuilles', 'savane', 'pouls', 'petales', 'ruban', 'alveoles', 'vague', 'onglet', 'bulles', 'vannerie', 'trame', 'colonne', 'duo', 'diagonale', 'bordure', 'officiel'], CARTES = ['moitie', 'verticale', 'nuit', 'sceau', 'geant', 'coupe'];
/* Les modèles du métier passent devant, puis ceux qui vont avec la forme du logo. */
function pour(id, forme, metier) {
  const l = id === 'visite' ? [...Sante.liste, ...CARTES.slice(0, 3), ...ORDRE, ...CARTES.slice(3)] : ORDRE, du = id === 'visite' ? Sante.METIERS[metier]?.mod || [] : Conseils.styles(metier).filter(m => M[m].formes.includes(forme)).slice(0, 3);
  return l.map((m, i) => { const f = M[m].formes.indexOf(forme), j = du.indexOf(m); return { id: m, i, n: j >= 0 ? j - 10 : f < 0 ? 9 : f, conseille: j >= 0 ? 'metier' : f === 0 ? 'logo' : '' }; }).sort((a, b) => a.n - b.n || a.i - b.i);
}

const D = window.Modeles = { pour, pagne, bogolan, liste: M, contacts, identite, bloc, pied, pouls, COINS, miroir, ech,
  ordre: ORDRE,
  cadre(p, S, o = {}) { const z = M[S.modele].cadre(p, S, o); filigrane(p, S, z, o); return z; },
  /* Titre du document, numéro éventuel à droite ; renvoie l'ordonnée où commence la suite. */
  titre(p, S, z, txt, num, a = {}) {
    const k = Math.min(1, ech(p.L, p.H) + .06), st = M[S.modele].titre, pt = (a.pt || 17) * k; const n = num ? `N° ${num}` : '';
    const ln = n ? p.lg(n, pt * .66, 'S') + 3 : 0;
    if (st === 'pave') { const h = pt * PT * 1.7; p.r(z.x, z.y, z.w, h, S.p1, { rx: 1.4 }); p.r(z.x, z.y, 1.8, h, S.c1); p.t(txt, z.x + 5, z.y + h * .69, pt * .94, { f: 'T', c: S.e1, max: z.w - 9 - ln }); p.t(n, z.x + z.w - 3, z.y + h * .67, pt * .66, { f: 'S', a: 'end', c: S.e2 }); return z.y + h + 4.5 * k + 1.5; }
    if (st === 'centre') { const y = z.y + pt * PT * .85; const t = txt.toLocaleUpperCase('fr'), w = z.w - 2 * ln; const l = Math.min(p.lg(t, pt * .9, 'T'), w - 6); p.t(t, z.x + z.w / 2, y, pt * .9, { f: 'T', a: 'middle', c: S.e1, max: w - 6 }); p.l(z.x + z.w / 2 - l / 2, y + 1.8, z.x + z.w / 2 + l / 2, y + 1.8, S.c2, .5); p.t(n, z.x + z.w, y, pt * .64, { f: 'S', a: 'end', c: S.e2 }); return y + 6 * k + 2.4; }
    const y = z.y + pt * PT * .8; p.t(txt, z.x, y, pt * 1.12, { f: 'T', c: S.e1, max: z.w - ln }); p.t(n, z.x + z.w, y, pt * .68, { f: 'S', a: 'end', c: S.e2 }); return y + 6 * k + 1.6;
  },
  /* Tableau : cols = [[libellé, part]], lignes vides jusqu'à h ; ex = lignes de l'exemple rempli. */
  table(p, S, x, y, w, h, cols, ligne, ex = [], a = {}) {
    const st = M[S.modele].table, tot = cols.reduce((s, c) => s + c[1], 0); let xx = x; const cs = cols.map(([t, q]) => { const c = { t, x: xx, w: w * q / tot }; xx += c.w; return c; });
    let pt = a.pt || 7.6; const lig = cs.map(c => p.coupe(c.t, c.w - 1.6, pt, 'S')), nb = Math.min(2, Math.max(...lig.map(l => l.length))), he = a.he || (nb * pt * PT * 1.25 + 3);
    const cl = st === 'plein' ? S.c1 : st === 'clair' ? S.p1 : null, ct = st === 'plein' ? S.on1 : S.e1, tr = st === 'plein' ? '#b9b9b2' : S.m1;
    if (cl) p.r(x, y, w, he, cl); else { p.l(x, y, x + w, y, S.c1, .6); p.l(x, y + he, x + w, y + he, S.c1, .35); }
    cs.forEach((c, i) => { let li = lig[i]; if (li.length > 2) li = [li[0], li.slice(1).join(' ')]; const pas = pt * PT * 1.25; let yy = y + (he - li.length * pas) / 2 + pt * PT * .95; li.forEach(s => { p.t(s, c.x + .9, yy, pt, { f: 'S', c: ct, max: c.w - 1.6 }); yy += pas; }); });
    const n = Math.max(1, Math.floor((h - he) / ligne + .01)), lh = a.fixe ? ligne : (h - he) / n;
    for (let i = 1; i <= n; i++) p.l(x, y + he + i * lh, x + w, y + he + i * lh, tr, .2);
    cs.forEach((c, i) => { if (i) p.l(c.x, y + (cl ? he : 0), c.x, y + he + n * lh, tr, .2); }); p.l(x, y + he, x, y + he + n * lh, tr, .2); p.l(x + w, y + he, x + w, y + he + n * lh, tr, .2);
    (a.imprime || []).forEach((r, i) => i < n && r.forEach((t, j) => t && p.t(t, cs[j].x + .9, y + he + i * lh + lh * .5 + 1, a.ptl || 7.6, { f: j ? 'R' : 'S', max: cs[j].w - 1.6 })));
    ex.forEach((r, i) => i < n && r.forEach((t, j) => cs[j] && p.main(t, cs[j].x + 1, y + he + i * lh + lh * .5 + 1.4, a.pe || 12, cs[j].w - 1.8)));
    return y + he + n * lh;
  } };
})();
