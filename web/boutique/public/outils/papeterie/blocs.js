/* Contenu d'une page décrit par une liste de blocs. Les blocs à hauteur fixe sont mesurés,
   ceux qui portent f se partagent la place qui reste.
   c champs [[libellé, part, exemple]] ; x cases à cocher (n par ligne, lib) ; r rubrique ;
   p phrase ; t tableau (imp : lignes imprimées, l : hauteur de ligne) ; z cadre à remplir ;
   lignes ; rp zone de prescription ; dents ; temp feuille de température ; sign signature. */
(() => {
const { PT } = Moteur, X = Modeles;
const jeu = 3; // espace entre deux champs d'une même ligne
function hauteur(b, a, w) {
  if (b.f && !b.imp) return 0; const k = a.pas / 7; if (b.hh) return b.hh * Math.min(1, k * 1.05);
  if (b.c) return a.pas; if (b.r) return 9 * k; if (b.p) return a.pas; if (b.sign) return 24;
  if (b.x) return Math.ceil(b.x.length / (b.n || 3)) * a.pas * .82 + (b.lib ? a.pas * .72 : 0) + .8;
  if (b.t) return (a.he || 7) + b.imp.length * b.l * (a.serre || 1) + 4 * k; if (b.dents) return 27; if (b.temp) return 58; return 0;
}
function bloc(p, S, b, x, y, w, h, a) {
  const pt = a.pt, k = a.pas / 7;
  if (b.c) { let xx = x; const tot = b.c.reduce((s, c) => s + c[1], 0), lib = w - jeu * k * (b.c.length - 1); for (const [t, q, e] of b.c) { const l = lib * q / tot; p.champ(t, xx, y + a.pas * .62, l, e, { pt }); xx += l + jeu * k; } }
  else if (b.r) { p.t(b.r, x, y + 5 * k, pt * 1.12, { f: 'B', c: S.e1 }); p.l(x, y + 6.4 * k, x + w, y + 6.4 * k, S.m1, .3); }
  else if (b.p) p.t(b.p, x, y + a.pas * .62, pt, { f: 'S', c: '#3a3a35', max: w });
  else if (b.x) { const n = b.n || 3, l = a.pas * .82, c = pt * PT * .95; if (b.lib) { p.t(b.lib, x, y + a.pas * .5, pt, { f: 'S', c: S.e1, max: w }); y += a.pas * .72; } b.x.forEach((t, i) => { const xx = x + (i % n) * w / n, yy = y + (Math.floor(i / n) + .66) * l; p.r(xx, yy - c * .92, c, c, '#ffffff', { t: '#55554f', e: .22 }); p.t(t, xx + c + 1.4, yy, pt, { max: w / n - c - 2.6 }); if (S.exemple && !i) p.d(`M${xx + c * .15} ${yy - c * .45}l${c * .3} ${c * .35}l${c * .65} ${-c}`, null, { t: '#1f3a8f', e: .5 }); }); }
  else if (b.t) { const l = b.l * (a.serre || 1), H = b.f ? h - 2 * k : (a.he || 7) + b.imp.length * l; X.table(p, S, x, y, w, H, b.t, l, b.ex || [], { imprime: b.imp, he: a.he || (b.f ? 0 : 7), pt: a.ptt, ptl: a.ptt || 7.8, pe: Math.min(13, l * 1.45) }); }
  else if (b.z) { p.r(x, y, w, h - 2 * k, b.plein ? S.p1 : '#ffffff', { t: S.m1, e: .3, rx: 1.2 }); p.t(b.z, x + 2.5, y + 4.6 * Math.max(.85, k), pt * .98, { f: 'S', c: S.e1, max: w - 5 }); p.main(b.ex, x + 4, y + 11, 14, w - 8); }
  else if (b.lignes) { for (let v = y + 5; v < y + h - 3; v += 8) p.l(x, v, x + w, v, '#c4c4bd', .18); if (h > 9) p.main(b.ex, x + 2, y + 4.2, 15, w - 4); }
  else if (b.rp) { p.t('Rp/', x, y + 5, 15, { f: 'T', c: S.e2 }); if (a.disposition === 'lignes') for (let v = y + 13; v < y + h - 2; v += 8) p.l(x, v, x + w, v, '#c4c4bd', .18); if (a.disposition === 'tableau') X.table(p, S, x, y + 8, w, h - 10, [['Médicament', 2.6], ['Posologie', 2], ['Durée', 1], ['Qté', .7]], 10, [['Paracétamol 500 mg', '1 cp, 3 fois / jour', '3 jours', '1 bte']], { pe: 13 }); else p.main('1. Paracétamol, selon le poids', x + 4, y + 12.4, 15, w - 6); }
  else if (b.dess) b.dess(p, S, x, y + 1, w, h - 1, a);
  else if (b.dents) dents(p, S, x, y + 1, w);
  else if (b.temp) temperature(p, S, x, y, w, h - 3);
  else if (b.sign) { p.champ('Fait à', x, y + 6, w * .24, S.ville || 'Bamako', { pt }); p.champ('le', x + w * .27, y + 6, w * .2, '12/01/27', { pt }); p.t(typeof b.sign === 'string' ? b.sign : 'Signature et cachet', x + w, y + 6, pt, { f: 'S', a: 'end' }); }
}
/* Schéma dentaire, numérotation internationale (11 à 48). */
function dents(p, S, x, y, w) {
  const l = w / 16.6, r = l * .36; p.r(x, y, w, 23, null, { t: S.m1, e: .3, rx: 1.2 });
  for (let i = 0; i < 16; i++) { const xx = x + l * (i + .55) + (i > 7 ? l * .5 : 0), h = i < 8 ? 18 - i : 13 + i, b = i < 8 ? 48 - i : 23 + i, s = i < 8 ? i : 15 - i, g = s < 3 ? 1.12 : s < 5 ? .95 : .82; for (const [yy, n, ty] of [[y + 7.6, h, y + 4], [y + 15.4, b, y + 21]]) { p.r(xx - r * g, yy - r, 2 * r * g, 2 * r, '#ffffff', { t: S.c1, e: .35, rx: r * .7 }); p.t(n, xx, ty, 6.4, { f: 'S', a: 'middle', c: '#3a3a35' }); } if (S.exemple && i === 3) p.d(`M${xx - r} ${y + 7.6 - r}l${2 * r} ${2 * r}m0 ${-2 * r}l${-2 * r} ${2 * r}`, null, { t: '#1f3a8f', e: .5 }); }
  p.l(x + w / 2, y + 2, x + w / 2, y + 21.4, S.m1, .3); p.l(x + 1.5, y + 11.5, x + w - 1.5, y + 11.5, S.m1, .3);
}
/* Courbe de température : 10 jours, matin et soir, de 35 à 41 degrés. */
function temperature(p, S, x, y, w, h) {
  const g = 13, he = 9, L = w - g, H = h - he, n = 20, c = L / n, X0 = x + g, Y = t => y + he + H * (41 - t) / 6; p.r(x, y, w, he, S.p1); p.t('Jour', x + 1, y + 3.7, 7, { f: 'S', c: S.e1 }); p.t('M / S', x + 1, y + 7.8, 6.4, { c: S.e1 });
  for (let i = 0; i < n; i++) { p.t(i % 2 ? 'S' : 'M', X0 + c * (i + .5), y + 7.8, 6.2, { a: 'middle', c: S.e1 }); if (!(i % 2)) p.t(i / 2 + 1, X0 + c * (i + 1), y + 3.7, 7, { f: 'S', a: 'middle', c: S.e1 }); }
  for (let t = 35; t <= 41; t += .5) { p.l(X0, Y(t), x + w, Y(t), t % 1 ? '#dcdcd6' : S.m1, t % 1 ? .15 : .22); if (!(t % 1)) p.t(t + '°', x + g - 1.4, Y(t) + (t === 41 ? 2.2 : t === 35 ? -.3 : .9), 7, { a: 'end' }); } p.l(X0, Y(37), x + w, Y(37), S.c2, .45);
  for (let i = 0; i <= n; i++) p.l(X0 + c * i, y + (i % 2 ? he - 4.4 : 0), X0 + c * i, y + h, i % 2 ? '#dcdcd6' : S.m1, i % 2 ? .15 : .25); p.r(x, y, w, h, null, { t: S.c1, e: .35 });
  if (S.exemple) p.d('M' + [38.6, 39, 38.4, 38.7, 37.9, 38.1, 37.4, 37.5, 37].map((t, i) => `${(X0 + c * (i + .5)).toFixed(2)} ${Y(t).toFixed(2)}`).join('L'), null, { t: '#1f3a8f', e: .55 });
}
/* Pose les blocs de y à bas ; tout se resserre un peu si la place manque. */
function poser(p, S, blocs, x, y, w, bas, a = {}) {
  a = { pas: 7, pt: 8.5, ...a }; const flex = blocs.reduce((s, b) => s + (b.imp ? 0 : b.f || 0), 0), dispo = bas - y, mini = flex ? Math.min(dispo * .5, blocs.filter(b => b.f).length * (a.mini || 13)) : 0;
  let g = 0, fixe; const mes = () => (fixe = blocs.reduce((s, b) => s + hauteur(b, a, w), 0)); mes(); while (fixe + mini > dispo && g++ < 14) { a.pas *= .97; a.serre = (a.serre || 1) * .97; if (a.pas < 6.2) a.pt *= .985; mes(); }
  if (a.large && !flex) { const e = Math.min(1.35, dispo / fixe); if (e > 1) { a.pas *= e; a.serre = (a.serre || 1) * e; mes(); } }
  const u = flex ? Math.max(0, dispo - fixe) / flex : 0; for (const b of blocs) { const h = b.f && !b.imp ? b.f * u : hauteur(b, a, w); bloc(p, S, b, x, y, w, h, a); y += h; } return y;
}
/* Tableau dont les colonnes peuvent être groupées : « Groupe > Colonne ». */
function tableGroupee(p, S, x, y, w, h, cols, ligne, ex, a = {}) {
  const parts = cols.map(([t, q]) => { const i = t.indexOf('>'); return i < 0 ? ['', t, q] : [t.slice(0, i).trim(), t.slice(i + 1).trim(), q]; }); if (!a.groupes && !parts.some(c => c[0])) return X.table(p, S, x, y, w, h, cols, ligne, ex, a);
  const tot = cols.reduce((s, c) => s + c[1], 0), hg = 5, st = X.liste[S.modele].table, cl = st === 'plein' ? S.c1 : S.p1, ct = st === 'plein' ? S.on1 : S.e1; let xx = x;
  p.r(x, y, w, hg, cl); for (let i = 0; i < parts.length;) { let j = i, l = 0; while (j < parts.length && (j === i || (parts[i][0] && parts[j][0] === parts[i][0]))) l += w * parts[j++][2] / tot; if (parts[i][0]) { p.t(parts[i][0], xx + l / 2, y + 3.5, 7.4, { f: 'S', a: 'middle', c: ct, max: l - 1.4 }); p.l(xx + .6, y + hg - .3, xx + l - .6, y + hg - .3, ct, .25); } xx += l; i = j; }
  X.table(p, S, x, y + hg, w, h - hg, parts.map(c => [c[1], c[2]]), ligne, ex, a);
}
window.Blocs = { poser, tableGroupee };
})();
