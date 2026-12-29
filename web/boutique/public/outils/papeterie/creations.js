/* Modèles de la troisième série, dessinés pour cet outil : 4 modèles pour tous les documents
   (leurs coins sont dans modeles.js) et 11 cartes de visite. */
(() => {
const { PT, melange, f } = Moteur, { bloc: _b } = Modeles, M = Modeles.liste, { pic, semis, fond, qui, maison, joindre, marque, rayon } = Sante;
const K = (nom, note, base, formes, visite, plus) => ({ nom, note, base, formes, carte: 1, visite, ...plus });
/* Carreaux : quarts de rond, demi-ronds et points sur une grille. */
function carreaux(p, S, x0, y0, nx, ny, u) { const c = [S.c1, S.p1, S.m1, S.c2, S.c1, S.p1]; for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) { const x = x0 + i * u, y = y0 + j * u, n = (i * 5 + j * 7 + i * j) % 6, a = c[n], b = c[(n + 2 + (j % 2)) % 6] === a ? S.m1 : c[(n + 2 + (j % 2)) % 6], t = (i * 3 + j * 5) % 5; p.r(x, y, u + .05, u + .05, a);
  if (t === 0) p.d(`M${f(x)} ${f(y)}H${f(x + u)}A${f(u)} ${f(u)} 0 0 1 ${f(x)} ${f(y + u)}Z`, b); else if (t === 1) p.d(`M${f(x + u)} ${f(y + u)}H${f(x)}A${f(u)} ${f(u)} 0 0 1 ${f(x + u)} ${f(y)}Z`, b); else if (t === 2) p.c(x + u / 2, y + u / 2, u * .3, b); else if (t === 3) p.d(`M${f(x)} ${f(y)}A${f(u / 2)} ${f(u / 2)} 0 0 0 ${f(x + u)} ${f(y)}Z`, b); else p.d(`M${f(x)} ${f(y + u)}L${f(x + u)} ${f(y)}V${f(y + u)}Z`, b); } }
/* Double hélice : deux brins et leurs barreaux, le long d'un axe vertical. */
function helice(p, x, y0, y1, a, pas, c1, c2, c3, e) { const X = (y, s) => x + s * a * Math.sin((y - y0) / pas * Math.PI * 2); for (let y = y0; y < y1; y += pas / 9) { const u = X(y, 1), v = X(y, -1); if (Math.abs(u - v) > a * .35) p.l(u, y, v, y, c3, e * .5); } for (const [s, c] of [[1, c1], [-1, c2]]) { let d = ''; for (let y = y0; y <= y1; y += pas / 24) d += (d ? 'L' : 'M') + f(X(y, s)) + ' ' + f(y); p.d(d, null, { t: c, e }); } }
const feuille = (p, x, y, l, a, c, n) => p.g(`translate(${f(x)} ${f(y)}) rotate(${f(a)})`, () => { p.d(`M0 0C${f(l * .25)} ${f(-l * .32)} ${f(l * .7)} ${f(-l * .3)} ${f(l)} 0C${f(l * .7)} ${f(l * .3)} ${f(l * .25)} ${f(l * .32)} 0 0Z`, c); if (n) p.l(l * .08, 0, l * .86, 0, n, l * .02); });
const branche = (p, S, x, y, l, a) => p.g(`translate(${f(x)} ${f(y)}) rotate(${a})`, () => { p.d(`M0 0Q${f(l * .5)} ${f(-l * .1)} ${f(l)} 0`, null, { t: S.c1, e: l * .014 }); for (let i = 0; i < 5; i++) { const q = .16 + i * .17, X = l * q, Y = -l * .2 * q * (1 - q), t = l * (.34 - i * .03); feuille(p, X, Y, t, -52, i % 2 ? S.m1 : S.c1, '#ffffff'); feuille(p, X, Y, t, 46, i === 2 ? S.c2 : i % 2 ? S.c1 : S.m1, '#ffffff'); } feuille(p, l * .97, 0, l * .28, 0, S.c1, '#ffffff'); });
/* Semis de rosaces, dans l'esprit des tissus imprimés. */
function tissu(p, S, x0, y0, x1, y1, u) { let r = 0; const t = melange(S.c1, S.on1, .3); for (let y = y0; y < y1 + u; y += u * .86, r++) for (let x = x0 - (r % 2) * u / 2; x < x1 + u; x += u) { p.c(x, y, u * .43, null, { t, e: u * .03 }); for (let i = 0; i < 8; i++) { const g = Math.PI / 4 * i; p.c(x + u * .31 * Math.cos(g), y + u * .31 * Math.sin(g), u * .055, t); } p.c(x, y, u * .17, S.c2); p.c(x, y, u * .07, S.c1); } }
const onde = (p, y, h, c, ph) => { const L = p.L; p.d(`M-3 ${f(y)}C${f(L * .2)} ${f(y - h * ph)} ${f(L * .38)} ${f(y + h)} ${f(L * .6)} ${f(y + h * .1)}S${f(L * .9)} ${f(y - h)} ${f(L + 3)} ${f(y - h * .3)}V${p.H + 3}H-3Z`, c); };
const dos = (v, S, i, w = 60, y = 12) => { qui(v, S, i, 6, y, w, S.e1); maison(v, S, 6, y + 12.6, w); return joindre(v, S, i, 6, y + 18.6, w); };

Object.assign(M, {
  connectee: K('QR code', 'Un code à viser pour vous écrire', 'arcs', ['large', 'carre', 'rond'], (r, v, S, i) => {
    const { L, H } = r; fond(r, S.c1); r.c(L * .9, H * 1.02, 34, melange(S.c1, S.on1, .1)); r.c(L * .9, H * 1.02, 22, melange(S.c1, S.on1, .18)); r.r(8, 9, 46, 23, '#ffffff', { rx: 3.4 }); r.logo(11, 11.4, 40, 18.2, 'middle'); marque(r, S, 8, 42, 58, S.on1, 'start', 12, S.on1, 15); r.r(L - 14, 9, 6, 1.2, S.c2);
    v.d(`M${L - 34} -3H${L + 3}V${H + 3}H${L - 34}Z`, S.p1); v.r(L - 34, -3, 1, H + 6, S.c2); Codes.code(v, S, L - 29.5, 9.5, 25, S.e1); v.t('Visez pour écrire', L - 17, 40, 7.6, { f: 'B', c: S.e1, a: 'middle', max: 27 }); v.t('WhatsApp ou site', L - 17, 43.8, 6.4, { c: '#4a4a45', a: 'middle', max: 27 }); dos(v, S, i, L - 45);
  }),
  adn: K('Hélice', 'Une double hélice le long de la carte', 'arcs', ['large', 'carre', 'haut'], (r, v, S, i) => {
    const { L, H } = r; r.r(L - 26, -3, 29, H + 6, S.p1); helice(r, L - 13, -4, H + 4, 8, 30, S.c1, S.c2, S.m1, 1.5); r.logo(7, 7, 45, 22, 'start'); marque(r, S, 7, 41, 48, S.e1, 'start', 12, '#4a4a45', 16);
    v.r(L - 17, -3, 20, H + 6, S.c1); helice(v, L - 7, -4, H + 4, 5, 22, S.on1, S.c2, melange(S.c1, S.on1, .4), 1); dos(v, S, i, L - 28);
  }),
  strates: K('Strates', 'Vagues superposées, du clair au foncé', 'vague', ['large', 'ovale', 'rond'], (r, v, S, i) => {
    const { H, L } = r, t = k => melange('#ffffff', S.c1, k); [[.62, .16], [.7, .34], [.79, .62], [.88, 1]].forEach(([y, k], n) => onde(r, H * y, 6 - n * .6, t(k), n % 2 ? .9 : -.6)); r.c(L - 12, 11, 4.2, S.c2); r.logo(8, 6, 50, 17, 'start'); marque(r, { ...S, sousTitre: '' }, 8, 28.6, 60, S.e1, 'start', 11, '#4a4a45', 9);
    [[.84, .2], [.9, .55], [.95, 1]].forEach(([y, k], n) => onde(v, H * y, 3.6, t(k), n % 2 ? .9 : -.6)); dos(v, S, i, L - 12, 10);
  }),
  cadrefin: K('Cadre fin', 'Double filet, sobre et élégant', 'epure', ['rond', 'haut', 'carre', 'ovale'], (r, v, S, i) => {
    const cad = p => { p.r(3.4, 3.4, p.L - 6.8, p.H - 6.8, null, { t: S.c1, e: .45 }); p.r(4.8, 4.8, p.L - 9.6, p.H - 9.6, null, { t: S.c2, e: .2 }); for (const x of [4.1, p.L - 4.1]) for (const y of [4.1, p.H - 4.1]) { p.r(x - 1.9, y - 1.9, 3.8, 3.8, '#ffffff'); p.g(`translate(${f(x)} ${f(y)}) rotate(45)`, () => p.r(-1, -1, 2, 2, S.c2)); } }; const { L, H } = r;
    cad(r); r.logo(14, 9, L - 28, 21, 'middle'); r.r(L / 2 - 6, 32.6, 12, .4, S.c2); marque(r, S, L / 2, 40.4, L - 22, S.e1, 'middle', 11.5, '#4a4a45', 12.5);
    cad(v); v.t(i.nom, L / 2, 15, 13, { f: 'T', c: S.e1, a: 'middle', max: L - 20 }); v.t(i.fct, L / 2, 19.6, 8.2, { a: 'middle', max: L - 20 }); v.r(L / 2 - 6, 22.4, 12, .4, S.c2); let y = 32.6; for (const t of i.li.slice(0, 4)) { v.t(t, L / 2, y, 7.6, { a: 'middle', max: L - 18 }); y += 4.3; } v.t(S.structure, L / 2, 27.4, 7.6, { f: 'B', c: S.e1, a: 'middle', max: L - 20 });
  }),
  mosaique: K('Mosaïque', 'Carreaux géométriques en couleurs', 'carreaux', ['carre', 'large', 'rond'], (r, v, S, i) => {
    const { L, H } = r, u = 12.2; carreaux(r, S, L + 3 - 3 * u, -3, 3, 5, u); r.logo(7, 8, 38, 21, 'start'); marque(r, S, 7, 40.6, 38, S.e1, 'start', 11.5, '#4a4a45', 17);
    carreaux(v, S, -3, H + 3 - 8.4, 11, 1, 8.4); dos(v, S, i, L - 12, 10);
  }),
  initiales: K('Initiales', 'Vos initiales en très grand', 'arcs', ['large', 'carre', 'haut'], (r, v, S, i) => {
    const { L, H } = r, m = String(S.structure).split(/\s+/).filter(t => t.length > 2 || /^[A-ZÀ-Ý]/.test(t)), ini = (m[0]?.[0] || 'S') + (m[1]?.[0] || ''), g = ini.toLocaleUpperCase('fr'); fond(r, S.c1); r.t(g, L + 2, H + 7, 150, { f: 'T', c: melange(S.c1, S.on1, .13), a: 'end' }); r.r(8, 8, 40, 20, '#ffffff', { rx: 2.6 }); r.logo(10.4, 9.8, 35.2, 16.4, 'middle'); r.r(8, 33, 9, 1, S.c2); marque(r, S, 8, 42, 60, S.on1, 'start', 12, S.on1, 13);
    v.t(g[0], L + 1, H + 5, 120, { f: 'T', c: S.p1, a: 'end' }); v.r(-3, -3, L + 6, 5, S.c1); dos(v, S, i, L - 12, 13);
  }),
  feuillage: K('Feuillage', 'Une branche dessinée, naturel et doux', 'feuilles', ['large', 'rond', 'ovale'], (r, v, S, i) => {
    const { L, H } = r; fond(r, melange(S.c1, '#ffffff', .94)); branche(r, S, L + 4, H + 5, 52, -128); r.logo(7, 7, 44, 21, 'start'); marque(r, S, 7, 41, 44, S.e1, 'start', 12, '#4a4a45', 16); branche(v, S, L + 3, H + 4, 30, -128); dos(v, S, i, L - 24);
  }),
  tissu: K('Tissu', 'Rosaces inspirées des tissus imprimés', 'bogolan', ['rond', 'ovale', 'carre'], (r, v, S, i) => {
    const { L, H } = r; r.r(-3, -3, L + 6, H * .66 + 3, S.c1); r.g('translate(0 0)', () => tissu(r, S, 1, -1, L, H * .5, 11)); r.r(-3, H * .66, L + 6, H, '#ffffff'); r.r(-3, H * .66, L + 6, 1.1, S.c2); r.medaillon(L / 2, H * .36, rayon(S, 14.5, .95), { t: '#ffffff', e: 1.4 }); marque(r, S, L / 2, H * .84, L - 12, S.e1, 'middle', 11.5, '#4a4a45', 12.5);
    v.r(-3, -3, L + 6, 13, S.c1); tissu(v, S, 1, 4.4, L, -4, 9.6); v.r(-3, 10, L + 6, H, '#ffffff'); v.r(-3, 10, L + 6, .9, S.c2); dos(v, S, i, L - 12, 18);
  }),
  battement: K('Battement', 'Un trait qui dessine le pouls puis un cœur', 'pouls', ['large', 'carre', 'haut'], (r, v, S, i) => {
    const { L, H } = r, t = (p, y, k, c, e) => p.d(`M-4 ${y}H${f(p.L * .42)}l${3 * k} ${-6 * k}l${4 * k} ${13 * k}l${4 * k} ${-10 * k}l${2 * k} ${3 * k}h${4 * k}C${f(p.L * .42 + 19 * k)} ${f(y - 4 * k)} ${f(p.L * .42 + 14 * k)} ${f(y - 12 * k)} ${f(p.L * .42 + 20 * k)} ${f(y - 13.5 * k)}C${f(p.L * .42 + 24 * k)} ${f(y - 14.5 * k)} ${f(p.L * .42 + 26 * k)} ${f(y - 11 * k)} ${f(p.L * .42 + 26 * k)} ${f(y - 9.5 * k)}C${f(p.L * .42 + 26 * k)} ${f(y - 11 * k)} ${f(p.L * .42 + 28 * k)} ${f(y - 14.5 * k)} ${f(p.L * .42 + 32 * k)} ${f(y - 13.5 * k)}C${f(p.L * .42 + 38 * k)} ${f(y - 12 * k)} ${f(p.L * .42 + 34 * k)} ${f(y - 4 * k)} ${f(p.L * .42 + 26 * k)} ${y}H${p.L + 4}`, null, { t: c, e });
    r.r(-3, H - 4, L + 6, 7, S.c1); t(r, 43, .95, S.c2, 1.1); r.logo(7, 6, 40, 16, 'start'); marque(r, { ...S, sousTitre: S.sousTitre }, 7, 31, 46, S.e1, 'start', 11, '#4a4a45', 12); fond(v, S.c1); t(v, 49.5, .5, melange(S.c1, S.on1, .5), .7); qui(v, S, i, 6, 11, L - 12, S.on1, 'start', S.on1); maison(v, S, 6, 21.4, L - 12, S.on1); joindre(v, S, i, 6, 27, L - 12, { c: S.on1, fc: S.on1, fp: S.c1, pas: 4.7 });
  }),
  galets: K('Galets', 'Formes rondes et douces', 'bulles', ['rond', 'ovale', 'carre'], (r, v, S, i) => {
    const { L, H } = r, g = (p, x, y, s, a, c) => p.g(`translate(${x} ${y}) rotate(${a}) scale(${s})`, () => p.d('M-10 -2C-10 -9 -3 -11 3 -9.5C10 -8 12 -2 10 4C8 10 1 10.5 -4 9C-9 7.4 -10 3 -10 -2Z', c)); g(r, L - 14, 8, 2.1, 20, S.p1); g(r, L - 6, 30, 1.8, 100, S.m1); g(r, L - 20, 50, 1.5, 200, S.c1); g(r, L - 38, 3, .7, 60, S.c2); g(r, L - 22, 27, 1.05, 10, '#ffffff'); pic(r, i.m.ic, L - 28, 21, 12, S.e1, 1.5); r.logo(7, 8, 38, 20, 'start'); marque(r, S, 7, 40.6, 42, S.e1, 'start', 12, '#4a4a45', 16);
    g(v, L - 4, H - 6, 1.7, 30, S.p1); g(v, L - 2, H - 2, 1.1, 80, S.c1); g(v, L - 16, H - 3, .45, 10, S.c2); dos(v, S, i, L - 24);
  }),
  colline: K('Collines', 'En hauteur, collines et soleil', 'arcs', ['rond', 'haut', 'carre'], (r, v, S, i) => {
    const { L, H } = r; fond(r, S.p1); r.c(L - 14, 15, 7, S.c2); onde(r, H * .62, 5, S.m1, -.8); onde(r, H * .72, 5, melange(S.c1, '#ffffff', .25), .9); onde(r, H * .84, 4, S.c1, -.5); r.medaillon(L / 2, H * .34, rayon(S, 14.5, .9), { t: '#ffffff', e: 1.6 }); marque(r, S, L / 2, H * .9, L - 8, S.on1, 'middle', 10.6, S.on1, 11);
    v.r(-3, -3, L + 6, 8, S.c1); v.t(i.nom, L / 2, 19, 12.5, { f: 'T', c: S.e1, a: 'middle', max: L - 8 }); v.t(i.fct, L / 2, 23.8, 8.2, { a: 'middle', max: L - 8 }); v.r(L / 2 - 5, 27, 10, .8, S.c2); maison(v, S, 6, 36, L - 11); joindre(v, S, i, 6, 42, L - 11); onde(v, H * .94, 2.6, S.m1, -.8); onde(v, H * .97, 2.4, S.c1, .9);
  }, { portrait: 1 }),
});
Sante.liste.splice(3, 0, 'connectee', 'mosaique', 'feuillage', 'adn'); Sante.liste.push('strates', 'cadrefin', 'initiales', 'tissu', 'battement', 'galets', 'colline');

/* --- Logo en texte, pour une structure sans logo ---
   Chaque style rend { L, H, svg } sur fond transparent. */
const mots = t => { const m = t.trim().split(/\s+/); if (m.length < 2) return [t.trim(), '']; let k = 1, best = 1e9; for (let i = 1; i < m.length; i++) { const e = Math.abs(m.slice(0, i).join(' ').length - m.slice(i).join(' ').length); if (e < best) { best = e; k = i; } } return [m.slice(0, k).join(' '), m.slice(k).join(' ')]; };
const ini = t => t.split(/\s+/).filter(m => !/^(du|de|des|la|le|les|et|d|l)$/i.test(m)).slice(0, 2).map(m => m.replace(/^[dl]['’]/i, '')[0] || '').join('').toLocaleUpperCase('fr');
const STYLES = {
  ligne: ['Nom souligné', (p, S, n) => { const [a, b] = mots(n), w = Math.max(p.lg(a, 30, 'T'), p.lg(b, 30, 'T')); p.t(a, 1, 10, 30, { f: 'T', c: S.e1 }); if (b) p.t(b, 1, 21.4, 30, { f: 'T', c: S.e1 }); p.r(1, b ? 27 : 13.6, w * .42, 1.8, S.c2); return [w + 2, b ? 30 : 17]; }],
  deux: ['Deux couleurs', (p, S, n) => { const [a, b] = mots(n), w = Math.max(p.lg(a, 34, 'T'), p.lg(b, 20, 'S')); p.t(a, 1, 11, 34, { f: 'T', c: S.e1 }); if (b) p.t(b, 1, 20.4, 20, { f: 'S', c: S.e2 }); return [w + 2, b ? 24 : 15]; }],
  initiales: ['Initiales et nom', (p, S, n) => { const [a, b] = mots(n), i = ini(n), w = Math.max(p.lg(a, 24, 'T'), p.lg(b, 24, 'T')); p.c(13, 13, 12, S.c1); p.d('M13 25A12 12 0 0 0 25 13H22A9 9 0 0 1 13 22Z', S.c2); p.t(i, 13, 17.4, i.length > 1 ? 34 : 40, { f: 'T', c: S.on1, a: 'middle', max: 16.5 }); p.t(a, 29, b ? 11 : 16, 24, { f: 'T', c: S.e1 }); if (b) p.t(b, 29, 20.4, 24, { f: 'T', c: S.e1 }); return [30 + w, 26]; }],
  dessin: ['Dessin du métier', (p, S, n, ic) => { const [a, b] = mots(n), w = Math.max(p.lg(a, 24, 'T'), p.lg(b, 24, 'T')); p.r(1, 1, 24, 24, S.c1, { rx: 6.4 }); pic(p, ic, 5, 5, 16, S.on1, 1.9); p.t(a, 29, b ? 11 : 16, 24, { f: 'T', c: S.e1 }); if (b) p.t(b, 29, 20.4, 24, { f: 'S', c: S.e2 }); return [30 + w, 26]; }],
  pastille: ['Nom sur couleur', (p, S, n) => { const [a, b] = mots(n), w = Math.max(p.lg(a, 26, 'T'), p.lg(b, 26, 'T')) + 14, h = b ? 27 : 17; p.r(1, 1, w, h, S.c1, { rx: 5 }); p.r(1 + w * .5 - 6, h - 3.4, 12, 1.2, S.c2, { rx: .6 }); p.t(a, 1 + w / 2, b ? 11 : 11.4, 26, { f: 'T', c: S.on1, a: 'middle' }); if (b) p.t(b, 1 + w / 2, 20.6, 26, { f: 'T', c: S.on1, a: 'middle' }); return [w + 2, h + 2]; }],
  rond: ['Emblème rond', (p, S, n, ic) => { p.c(21, 21, 20, S.c1); p.c(21, 21, 12.4, '#ffffff'); p.c(21, 21, 11.2, null, { t: S.c2, e: .7 }); Codes.arc(p, n.toLocaleUpperCase('fr'), 21, 21, 14.6, 13, { c: S.on1, max: 4.6 }); pic(p, ic, 13, 13, 16, S.e1, 1.7); p.c(21, 37.4, 1.1, S.c2); return [42, 42]; }],
};
window.LogoTexte = { styles: Object.entries(STYLES).map(([k, s]) => [k, s[0]]), dessiner(k, S0, ic) { const S = Moteur.preparer(S0), p = new Moteur.Page(100, 42, S), [L, H] = STYLES[k][1](p, S, S.structure.trim() || 'Votre nom', ic); return { L, H, svg: p.svg() }; } };
})();
